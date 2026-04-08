# Smart-Buck-converter-  
Smart Buck Converter — 12V → 5V @ 2A | 200 kHz

> **A complete design, simulation, and efficiency analysis of a synchronous DC-DC buck converter**  
> From component selection to compensator design — with Python-based efficiency logging and Bode plot generation.

---

## 📌 Project Specifications

| Parameter         | Value              |
|------------------|--------------------|
| Input Voltage     | 12V DC             |
| Output Voltage    | 5V DC (±1%)        |
| Max Load Current  | 2A                 |
| Switching Freq    | 200 kHz            |
| Inductor          | 22 µH, DCR ≤ 50mΩ  |
| Output Capacitor  | 47 µF, ESR ≤ 20mΩ  |
| Target Efficiency | > 90% at full load |
| Phase Margin      | > 45°              |
| Compensator       | Type-III           |

---

## 📊 Simulation Results

### Efficiency vs. Load Current
![Efficiency Curve](results/efficiency_curve.png)

**Key findings:**
- Peak efficiency: **91.76%** at ~1.4A load
- Full-load (2A) efficiency: **91.57%**
- Fixed losses dominate at light load (<200mA) — characteristic efficiency "hill" of switching converters

### Loop Stability — Bode Plot
![Bode Plot](results/bode_plot.png)

**Stability metrics:**
- Crossover frequency: **~20 kHz** (= fs/10 — safe design rule)
- Phase margin: **~48°** (target: >45°)
- Compensator: **Type-III** — necessary for LC double-pole at 4.8 kHz

---

## 📁 Repository Structure

```
buck-converter-design/
│
├── simulation/
│   ├── buck_converter.asc       ← LTspice schematic (open in LTspice XVII)
│   └── buck_converter.sp        ← SPICE netlist (importable into any SPICE tool)
│
├── results/
│   ├── efficiency_curve.png     ← Efficiency + loss breakdown plot
│   ├── bode_plot.png            ← Loop gain Bode plot (magnitude + phase)
│   └── efficiency_data.csv      ← Full numerical results table
│
├── docs/
│   └── design_decisions.md      ← Every design decision explained with math
│
├── efficiency_plotter.py         ← Python script: loss model + plots + CSV export
└── README.md
```

---

## 🔧 How to Run the Python Simulation

**Requirements:**
```bash
pip install numpy matplotlib
```

**Run:**
```bash
python efficiency_plotter.py
```

**Output:** Generates `efficiency_curve.png`, `bode_plot.png`, and `efficiency_data.csv` in `results/`

---

## 🔬 How to Run the SPICE Simulation (LTspice)

1. Download **LTspice XVII** (free) from [analog.com](https://www.analog.com/en/design-center/design-tools-and-calculators/ltspice-simulator.html)
2. Open `simulation/buck_converter.asc`
3. Press **Run** (Ctrl+R)
4. Probe `V(Vout_node)`, `V(SW)`, `I(L1)` to see waveforms
5. Check `.measure` results in the SPICE log for Vout_avg, ripple, and IL_peak

---

## 🧮 Key Design Equations

**Duty Cycle:**
```
D = Vout / Vin = 5 / 12 = 0.4167
```

**Inductor (30% ripple target):**
```
ΔIL = (Vin - Vout) × D / (L × fs)
L   = (Vin - Vout) × D / (ΔIL × fs)
    = 7 × 0.4167 / (0.6 × 200,000) = 24.3µH → use 22µH
```

**Output Capacitor (ΔVout < 50mV):**
```
C = ΔIL / (8 × fs × ΔVout)
  = 0.66 / (8 × 200,000 × 0.05) = 8.25µF → use 47µF (transient margin)
```

**LC Double Pole:**
```
f_lc = 1 / (2π × √(L × C))
     = 1 / (2π × √(22µH × 47µF)) = 4.95 kHz
```

**Type-III Compensator Zero Placement:**
```
fz1 = 0.5 × f_lc = 2.4 kHz
fz2 = 0.7 × f_lc = 3.4 kHz
fp1, fp2 ≈ 80-90 kHz (near fs/2)
Crossover: 20 kHz
```

---

## 📉 Loss Model

The Python script models 5 real power loss mechanisms:

| Loss Source       | Equation               | Dominant Region    |
|------------------|------------------------|--------------------|
| Inductor DCR      | I²_rms × R_DCR         | High load          |
| MOSFET Rds(on)    | I²_load × Rds × D      | High load          |
| Diode forward drop| V_f × I_load × (1-D)   | Mid load           |
| Switching loss    | 0.5×Vin×I×tr×fs         | All loads (linear) |
| Fixed/quiescent   | Constant ~120mW         | Light load         |

---
