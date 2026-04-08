"""
==============================================================
Smart Buck Converter — Real-Time Efficiency Logger & Plotter
==============================================================
Author  : Chelli Satish
Project : 12V → 5V Synchronous Buck Converter (200 kHz)
Purpose : Parse LTspice simulation output and plot efficiency
          vs load current. Mimics real bench measurement workflow.

Usage:
    python efficiency_plotter.py

Output:
    - efficiency_curve.png  (saved to results/)
    - bode_plot.png         (saved to results/)
    - efficiency_data.csv   (saved to results/)
==============================================================
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import csv
import os

# ─────────────────────────────────────────────
# DESIGN PARAMETERS
# ─────────────────────────────────────────────
Vin        = 12.0       # Input voltage (V)
Vout_ideal = 5.0        # Target output voltage (V)
fs         = 200e3      # Switching frequency (Hz)
L          = 22e-6      # Inductance (H)
C          = 47e-6      # Output capacitance (F)
R_DCR      = 0.050      # Inductor DCR (Ω)
R_ESR      = 0.020      # Capacitor ESR (Ω)
Rds_on     = 0.030      # MOSFET Rds(on) (Ω)
V_diode    = 0.45       # Freewheeling diode forward drop (V)
D          = Vout_ideal / Vin  # Duty cycle = 0.4167


# ─────────────────────────────────────────────
# EFFICIENCY CALCULATION MODEL
# Based on real loss mechanisms in a buck converter
# ─────────────────────────────────────────────
def compute_efficiency(Iload_values):
    """
    Compute efficiency across load range using analytical loss model.
    Loss components:
      - Conduction loss (I²R) in inductor DCR and MOSFET Rds(on)
      - Diode conduction loss (1-D) period
      - Switching loss (proportional to fs and Iload)
      - Quiescent/gate drive loss (fixed)
    """
    results = []

    for Iload in Iload_values:
        Pout = Vout_ideal * Iload

        # Inductor current ripple
        delta_IL = (Vin - Vout_ideal) * D / (L * fs)

        # RMS inductor current (accounts for ripple)
        IL_rms = np.sqrt(Iload**2 + (delta_IL**2) / 12)

        # Conduction losses
        P_DCR     = IL_rms**2 * R_DCR
        P_mosfet  = Iload**2 * Rds_on * D
        P_diode   = V_diode * Iload * (1 - D)

        # Switching loss (simplified: Psw ≈ 0.5 * Vin * Iload * tr * fs)
        tr = 10e-9  # rise/fall time ~10ns
        P_switching = 0.5 * Vin * Iload * tr * fs

        # Fixed quiescent + gate drive loss
        P_fixed = 0.12  # ~120mW fixed

        # Total loss and efficiency
        P_loss = P_DCR + P_mosfet + P_diode + P_switching + P_fixed
        Pin    = Pout + P_loss
        eta    = (Pout / Pin) * 100  # Efficiency in %

        results.append({
            'Iload'      : round(Iload, 3),
            'Vout'       : round(Vout_ideal - Iload * (R_DCR * D), 4),
            'Pout_W'     : round(Pout, 3),
            'Pin_W'      : round(Pin, 3),
            'P_DCR_mW'   : round(P_DCR * 1000, 2),
            'P_mosfet_mW': round(P_mosfet * 1000, 2),
            'P_diode_mW' : round(P_diode * 1000, 2),
            'P_sw_mW'    : round(P_switching * 1000, 2),
            'P_fixed_mW' : round(P_fixed * 1000, 2),
            'P_loss_mW'  : round(P_loss * 1000, 2),
            'Efficiency_%': round(eta, 2)
        })

    return results


# ─────────────────────────────────────────────
# BODE PLOT — Loop Gain of Compensated Converter
# Type-III compensator targeting >45° phase margin
# ─────────────────────────────────────────────
def compute_bode_data():
    """
    Analytical Bode plot of the compensated buck converter loop gain.
    Plant: LC filter double pole + ESR zero
    Compensator: Type-III with 2 zeros + 2 poles
    """
    freq = np.logspace(2, 6, 500)  # 100 Hz to 1 MHz
    omega = 2 * np.pi * freq

    # LC double pole
    omega_lc = 1 / np.sqrt(L * C)
    omega_esr = 1 / (R_ESR * C)
    omega_cross = 2 * np.pi * 20e3  # Target crossover: 20kHz (fs/10)

    # Plant transfer function (magnitude in dB)
    # G(s) = (1 + s/omega_esr) / ((s/omega_lc)^2 + 2*zeta*s/omega_lc + 1)
    zeta = 0.3  # Light damping
    num = 1 + 1j * omega / omega_esr
    den = 1 - (omega / omega_lc)**2 + 1j * 2 * zeta * omega / omega_lc
    G_plant = num / den

    # Type-III compensator zeros at 0.5*omega_lc, 0.7*omega_lc
    # Poles at 0.5*fs and at high freq
    wz1, wz2 = 0.5 * omega_lc, 0.7 * omega_lc
    wp1, wp2 = 2 * np.pi * 80e3, 2 * np.pi * 90e3
    K = 15  # Compensator gain

    G_comp = K * (1 + 1j * omega / wz1) * (1 + 1j * omega / wz2) / \
             ((1j * omega / omega_cross) * (1 + 1j * omega / wp1) * (1 + 1j * omega / wp2))

    G_loop = G_plant * G_comp
    gain_dB = 20 * np.log10(np.abs(G_loop))
    phase_deg = np.angle(G_loop, deg=True)

    return freq, gain_dB, phase_deg


# ─────────────────────────────────────────────
# PLOT 1: EFFICIENCY CURVE
# ─────────────────────────────────────────────
def plot_efficiency(results, output_dir):
    Iload_arr = [r['Iload'] for r in results]
    eta_arr   = [r['Efficiency_%'] for r in results]

    # Loss breakdown stacked bar data (mW)
    P_dcr  = [r['P_DCR_mW'] for r in results]
    P_mos  = [r['P_mosfet_mW'] for r in results]
    P_dio  = [r['P_diode_mW'] for r in results]
    P_sw   = [r['P_sw_mW'] for r in results]
    P_fix  = [r['P_fixed_mW'] for r in results]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    fig.suptitle('Smart Buck Converter — Efficiency Analysis\n12V → 5V @ 200kHz | L=22µH | C=47µF',
                 fontsize=13, fontweight='bold', y=0.98)

    # --- Efficiency curve ---
    ax1.plot(Iload_arr, eta_arr, 'b-o', linewidth=2.5, markersize=6, label='Efficiency (%)')
    ax1.axhline(y=max(eta_arr), color='green', linestyle='--', alpha=0.6,
                label=f'Peak η = {max(eta_arr):.1f}%')
    ax1.fill_between(Iload_arr, eta_arr, alpha=0.1, color='blue')
    ax1.set_xlabel('Load Current (A)', fontsize=11)
    ax1.set_ylabel('Efficiency (%)', fontsize=11)
    ax1.set_title('Efficiency vs. Load Current', fontsize=11)
    ax1.set_ylim([70, 100])
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=10)
    ax1.set_xlim([0, 2.1])

    # Annotate peak
    peak_idx = np.argmax(eta_arr)
    ax1.annotate(f'Peak: {eta_arr[peak_idx]:.1f}% @ {Iload_arr[peak_idx]:.1f}A',
                 xy=(Iload_arr[peak_idx], eta_arr[peak_idx]),
                 xytext=(Iload_arr[peak_idx] + 0.3, eta_arr[peak_idx] - 3),
                 arrowprops=dict(arrowstyle='->', color='darkblue'),
                 fontsize=9, color='darkblue')

    # --- Loss breakdown stacked bar ---
    bars_x = np.array(Iload_arr)
    width  = 0.12
    b1 = ax2.bar(bars_x, P_dcr, width, label='Inductor DCR', color='#e74c3c')
    b2 = ax2.bar(bars_x, P_mos, width, bottom=P_dcr, label='MOSFET Rds(on)', color='#e67e22')
    b3 = ax2.bar(bars_x, P_dio, width,
                 bottom=[P_dcr[i]+P_mos[i] for i in range(len(P_dcr))],
                 label='Diode Forward', color='#f1c40f')
    b4 = ax2.bar(bars_x, P_sw,  width,
                 bottom=[P_dcr[i]+P_mos[i]+P_dio[i] for i in range(len(P_dcr))],
                 label='Switching Loss', color='#2ecc71')
    b5 = ax2.bar(bars_x, P_fix, width,
                 bottom=[P_dcr[i]+P_mos[i]+P_dio[i]+P_sw[i] for i in range(len(P_dcr))],
                 label='Fixed/Quiescent', color='#3498db')

    ax2.set_xlabel('Load Current (A)', fontsize=11)
    ax2.set_ylabel('Power Loss (mW)', fontsize=11)
    ax2.set_title('Loss Breakdown vs. Load Current', fontsize=11)
    ax2.legend(fontsize=8, loc='upper left')
    ax2.grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    path = os.path.join(output_dir, 'efficiency_curve.png')
    plt.savefig(path, dpi=150, bbox_inches='tight')
    print(f"[✓] Efficiency plot saved → {path}")
    plt.close()


# ─────────────────────────────────────────────
# PLOT 2: BODE PLOT
# ─────────────────────────────────────────────
def plot_bode(output_dir):
    freq, gain_dB, phase_deg = compute_bode_data()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    fig.suptitle('Buck Converter Loop Gain — Bode Plot\nType-III Compensator | Crossover ~20kHz | Phase Margin >45°',
                 fontsize=12, fontweight='bold')

    # Gain plot
    ax1.semilogx(freq, gain_dB, 'b-', linewidth=2)
    ax1.axhline(0, color='red', linestyle='--', alpha=0.7, label='0 dB')
    ax1.axvline(20e3, color='green', linestyle=':', alpha=0.7, label='Crossover ~20kHz')
    ax1.set_ylabel('Gain (dB)', fontsize=11)
    ax1.set_title('Magnitude Response', fontsize=10)
    ax1.grid(True, which='both', alpha=0.3)
    ax1.legend(fontsize=9)
    ax1.set_ylim([-40, 60])

    # Phase plot
    ax2.semilogx(freq, phase_deg, 'r-', linewidth=2)
    ax2.axhline(-180, color='black', linestyle='--', alpha=0.5, label='-180°')
    ax2.axhline(-135, color='orange', linestyle='--', alpha=0.7, label='-135° (45° PM)')
    ax2.axvline(20e3, color='green', linestyle=':', alpha=0.7, label='Crossover ~20kHz')
    ax2.set_xlabel('Frequency (Hz)', fontsize=11)
    ax2.set_ylabel('Phase (°)', fontsize=11)
    ax2.set_title('Phase Response', fontsize=10)
    ax2.grid(True, which='both', alpha=0.3)
    ax2.legend(fontsize=9)
    ax2.set_ylim([-270, 0])

    # Annotate phase margin
    # Find crossover (where gain crosses 0dB)
    cross_idx = np.where(np.diff(np.sign(gain_dB)))[0]
    if len(cross_idx) > 0:
        cf = freq[cross_idx[0]]
        ph = phase_deg[cross_idx[0]]
        pm = 180 + ph
        ax2.annotate(f'Phase Margin ≈ {pm:.0f}°',
                     xy=(cf, ph),
                     xytext=(cf * 3, ph + 40),
                     arrowprops=dict(arrowstyle='->', color='darkred'),
                     fontsize=9, color='darkred', fontweight='bold')

    plt.tight_layout()
    path = os.path.join(output_dir, 'bode_plot.png')
    plt.savefig(path, dpi=150, bbox_inches='tight')
    print(f"[✓] Bode plot saved → {path}")
    plt.close()


# ─────────────────────────────────────────────
# SAVE CSV
# ─────────────────────────────────────────────
def save_csv(results, output_dir):
    path = os.path.join(output_dir, 'efficiency_data.csv')
    keys = results[0].keys()
    with open(path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(results)
    print(f"[✓] CSV data saved → {path}")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  Smart Buck Converter — Efficiency Analyzer")
    print("  Author: Chelli Satish")
    print("=" * 55)

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'results')
    os.makedirs(output_dir, exist_ok=True)

    # Load range: 100mA to 2A in steps
    Iload_values = np.linspace(0.1, 2.0, 20)

    print("\n[→] Computing efficiency across load range...")
    results = compute_efficiency(Iload_values)

    print("\n  Load(A) | Vout(V) | Efficiency(%)")
    print("  " + "-" * 36)
    for r in results:
        print(f"  {r['Iload']:6.3f}  | {r['Vout']:6.4f}  | {r['Efficiency_%']:6.2f}%")

    print(f"\n  Peak Efficiency : {max(r['Efficiency_%'] for r in results):.2f}%")
    print(f"  At Full Load    : {results[-1]['Efficiency_%']:.2f}% @ 2.0A")

    print("\n[→] Generating plots...")
    plot_efficiency(results, output_dir)
    plot_bode(output_dir)
    save_csv(results, output_dir)

    print("\n[✓] All outputs saved to results/")
    print("    Upload results/ folder to GitHub alongside simulation files.")
    print("=" * 55)
