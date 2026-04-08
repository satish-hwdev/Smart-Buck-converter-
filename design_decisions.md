# Design Decision Log
## Smart Buck Converter — 12V → 5V @ 2A | 200 kHz

> **Why this document exists:**  
> Any engineer can copy a reference design. This log captures *every design decision made*, *why it was made*, and *what was traded off*. This is what separates a design engineer from a component assembler.

---

## 1. Switching Frequency — Why 200 kHz?

**Decision:** fs = 200 kHz

**Options considered:**

| Frequency | Inductor Size | Switching Loss | Thermal Risk | Chosen? |
|-----------|--------------|---------------|-------------|---------|
| 100 kHz   | Large (~47µH) | Low           | Low          | ✗       |
| 200 kHz   | Medium (22µH) | Moderate      | Moderate     | ✓       |
| 500 kHz   | Small (~8µH)  | High          | High         | ✗       |

**Reasoning:**  
200 kHz is the classic "sweet spot" for industrial-grade buck converters. At 100 kHz, inductor size increases to ~47µH — larger PCB footprint and higher DCR losses. At 500 kHz, switching losses rise sharply (P_sw ∝ fs) and the MOSFET thermal budget becomes a concern at 2A load. 200 kHz gives the best efficiency vs. size trade-off.

**Lesson from L&T work:** In the synchronous buck redesign project, we saw that pushing fs beyond 300 kHz with a standard Si MOSFET caused audible interference and thermal hot spots. 200 kHz avoided both.

---

## 2. Inductor Selection — Why 22 µH?

**Decision:** L = 22 µH, DCR ≤ 50 mΩ

**Design equation:**

```
ΔIL = (Vin - Vout) × D / (L × fs)
     = (12 - 5) × 0.4167 / (L × 200,000)

Target: ΔIL = 30% × Iload_max = 0.6A

→ L = 7 × 0.4167 / (0.6 × 200,000) = 24.3 µH
→ Rounded to standard E12 value: 22 µH (gives ΔIL = 0.66A ≈ 33%)
```

**Why 30% ripple target?**  
- < 20% ripple → unnecessarily large inductor, poor transient response
- > 40% ripple → risk of DCM (discontinuous conduction mode) at light load, increased EMI

**DCR choice (≤ 50 mΩ):**  
At 2A, P_DCR = I²R = 4 × 0.05 = 200 mW. Anything higher starts impacting efficiency measurably.

---

## 3. Output Capacitor — Why 47 µF?

**Decision:** Cout = 47 µF, ESR ≤ 20 mΩ

**Minimum capacitor for ripple spec:**

```
ΔVout_target = 50 mV (1% of Vout)

C_min = ΔIL / (8 × fs × ΔVout)
      = 0.66 / (8 × 200,000 × 0.05)
      = 8.25 µF

Chose 47 µF: 5.7× margin for transient load step response
```

**Why the large margin?**  
During a 0% → 100% load step (0A → 2A), the output voltage droops until the inductor current ramps up. The droop is:

```
ΔV_droop ≈ ΔI × (L / Vout) × (1/Cout) × ...

With 47µF: ~80mV droop (acceptable)
With 8µF : ~440mV droop (unacceptable for 5V rail)
```

**ESR impact on ripple:**  
The ESR zero (f_esr = 1/(2π×ESR×C) = 170 kHz) must be above crossover frequency. With ESR = 20 mΩ and C = 47 µF: f_esr = 169 kHz ✓ (above 20 kHz crossover).

---

## 4. Duty Cycle — Open Loop vs. Closed Loop

**Decision:** D = Vout/Vin = 5/12 = 0.4167 (open loop for simulation baseline)

**Why not 0.5?**  
Many reference designs use D = 0.5 for simplicity. At D = 0.5 with Vin = 12V, Vout would be 6V — overshooting our 5V target by 20%.

**Regulation:**  
In a real implementation, a voltage-mode control loop with a Type-III compensator closes the loop. The compensator adjusts D dynamically to maintain Vout = 5V ± 1% across:
- Input voltage variation: 10V–15V
- Load variation: 100mA – 2A
- Temperature: -20°C to +85°C

---

## 5. Compensator Design — Type-III and Why Not Type-II

**Decision:** Type-III voltage-mode compensator

**Why Type-III over Type-II?**

| Compensator | Phase Boost | Complexity | For LC Plants |
|------------|------------|-----------|--------------|
| Type-I     | +90°       | Simple     | Never        |
| Type-II    | +90°       | Moderate   | Only if ESR zero helps |
| Type-III   | +180°      | Complex    | ✓ Best choice |

The LC filter introduces a -180° phase shift at its double pole (f_lc = 1/(2π√LC) = 4.8 kHz). Type-II can only add +90° of phase boost — leaving the system with 0° phase margin at best. Type-III adds +180°, allowing us to place crossover safely above the LC pole while maintaining >45° phase margin.

**Compensator placement:**
```
Zeros at: fz1 = 0.5 × flc = 2.4 kHz
          fz2 = 0.7 × flc = 3.4 kHz
Poles at: fp1 = 80 kHz
          fp2 = 90 kHz  (near fs/2 to attenuate switching noise)
Crossover: 20 kHz (fs/10 — rule of thumb for stable design)
```

**Verified Phase Margin:** ~48° (see bode_plot.png in results/)

---

## 6. MOSFET Selection Criteria (for PCB implementation)

**Key parameters (if building real hardware):**

| Parameter | Requirement | Reasoning |
|-----------|------------|-----------|
| Vds       | ≥ 30V      | 2× Vin margin |
| Id        | ≥ 4A       | 2× Iload margin |
| Rds(on)   | ≤ 30 mΩ    | Conduction loss budget |
| Qg        | ≤ 20 nC    | Gate drive loss at 200 kHz |
| Qrr       | ≤ 30 nC    | Body diode recovery (synchronous) |

**Example part:** IRF7343 dual N-channel MOSFET (or equivalent)

---

## 7. Efficiency Model — What the Numbers Mean

The Python script models 5 real loss mechanisms:

1. **Inductor DCR loss** — Dominant at high load (I²×R, scales with I²)
2. **MOSFET Rds(on)** — Conduction loss in ON-state (scales with I²×D)
3. **Diode forward drop** — Loss in (1-D) period when low-side conducts
4. **Switching loss** — Proportional to fs and I (P ∝ Vin×I×tr×fs)
5. **Fixed/quiescent** — Controller IC bias current, gate driver static power

**Insight:** Peak efficiency (~91.7%) occurs at ~1.4A, not at full load. Below 0.5A, fixed losses dominate. Above 1.6A, I²R losses rise. This characteristic "hill" shape is universal in switching converters.

---

## 8. EMI Considerations (Future Work)

A real 200 kHz buck converter requires:
- **X-capacitor** at input (100nF–1µF) to suppress differential-mode noise
- **Common-mode choke** if input cable is long (>10cm)
- **Layout rule:** Keep high-di/dt loop (Vin → SW → L → Cout → GND) as small as possible
- **Snubber:** RC snubber (10Ω + 10nF) across high-side MOSFET if ringing at SW node exceeds 2×Vin

*Related experience: Designed L-C EMI filter for synchronous buck at L&T — achieved >40dB attenuation at fs.*

---

*Document maintained by: Chelli Satish*  
*Last updated: 2025*  
*Contact: satish4d3@gmail.com*
