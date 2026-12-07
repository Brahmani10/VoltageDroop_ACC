"""
Step 1: First-order droop model (RLC power delivery network).

Circuit: Vdd --R--L--+-- die node (v)
                     |
                     C (decap)      load current i_load(t) drawn at die node

Equations:
    L * di/dt = Vdd - R*i - v
    C * dv/dt = i - i_load(t)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # save plots to file, no window needed
import matplotlib.pyplot as plt
from scipy.integrate import solve_ivp

# ---------- Paths (relative to project root) ----------
ROOT = Path(__file__).resolve().parent.parent
PLOTS = ROOT / "results" / "plots"
PROCESSED = ROOT / "data" / "processed"
PLOTS.mkdir(parents=True, exist_ok=True)
PROCESSED.mkdir(parents=True, exist_ok=True)

# ---------- Model parameters (illustrative values) ----------
VDD = 1.0          # supply voltage [V]
R = 3e-3           # series resistance [ohm]
L = 50e-12         # package inductance [H]
C = 100e-9         # on-die decap [F]

I_LOW, I_HIGH = 1.0, 3.0   # load current before/after step [A]
T_STEP = 20e-9             # step start time [s]
T_RISE = 1e-9              # current rise time [s]
T_END = 300e-9             # simulation length [s]


def i_load(t):
    """Load current: I_LOW, then a linear ramp to I_HIGH starting at T_STEP."""
    if t <= T_STEP:
        return I_LOW
    if t >= T_STEP + T_RISE:
        return I_HIGH
    return I_LOW + (I_HIGH - I_LOW) * (t - T_STEP) / T_RISE


def pdn(t, x):
    i, v = x
    di = (VDD - R * i - v) / L
    dv = (i - i_load(t)) / C
    return [di, dv]


# Start from steady state at the low current
x0 = [I_LOW, VDD - R * I_LOW]
t_eval = np.linspace(0, T_END, 6000)
sol = solve_ivp(pdn, (0, T_END), x0, t_eval=t_eval, max_step=0.05e-9, rtol=1e-8)

t = sol.t
v = sol.y[1]
i_l = np.array([i_load(tt) for tt in t])
droop_mv = (VDD - v) * 1000  # droop below nominal Vdd, in mV

# ---------- Key numbers ----------
k = int(np.argmax(droop_mv))
f_res = 1 / (2 * np.pi * np.sqrt(L * C))
print(f"Resonant frequency : {f_res/1e6:.1f} MHz")
print(f"Peak droop         : {droop_mv[k]:.1f} mV at t = {t[k]*1e9:.1f} ns")
print(f"Steady IR drop     : {R*I_HIGH*1000:.1f} mV (after step)")

# ---------- Save data ----------
df = pd.DataFrame({"time_ns": t * 1e9, "i_load_A": i_l, "v_die_V": v, "droop_mV": droop_mv})
df.to_csv(PROCESSED / "droop_step.csv", index=False)

# ---------- Plot ----------
fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(9, 6))
ax1.plot(t * 1e9, i_l, color="tab:orange")
ax1.set_ylabel("Load current (A)")
ax1.set_title("Load current step and resulting voltage droop")
ax1.grid(True)

ax2.plot(t * 1e9, v, color="tab:blue")
ax2.axhline(VDD, color="gray", linestyle="--", label="Nominal Vdd")
ax2.plot(t[k] * 1e9, v[k], "ro", label=f"Peak droop {droop_mv[k]:.0f} mV")
ax2.set_xlabel("Time (ns)")
ax2.set_ylabel("Die voltage (V)")
ax2.legend()
ax2.grid(True)

fig.tight_layout()
fig.savefig(PLOTS / "droop_step.png", dpi=150)
print(f"Saved plot: {PLOTS / 'droop_step.png'}")