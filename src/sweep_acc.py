"""Sweep the fast clock period and ACC safety margin on the VCD-based workload."""
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from numpy.lib.stride_tricks import sliding_window_view

from pdn import VDD, simulate_pdn, gate_delay

ROOT = Path(__file__).resolve().parent.parent

W, H, UP = 16, 4, 2          # must match the trained model; UP = 2 samples per 1 ns cycle
MARGIN = 0.02
SKIP_CYCLES = 20

FAST_PERIODS = np.arange(0.85, 0.8901, 0.005) * 1e-9
SAFETY_LIST = [0.0, 2.0, 5.0, 10.0]


def make_xy(i, droop_mv, W, H):
    n = len(i)
    X = np.hstack([sliding_window_view(i, W), sliding_window_view(droop_mv, W)])[: n - W + 1 - H]
    y = droop_mv[W - 1 + H:]
    return X, y


df = pd.read_csv(ROOT / "results" / "current_profile.csv")
i = np.repeat(df["current_A"].to_numpy(), UP)
droop = (VDD - simulate_pdn(i)) * 1000.0

model = joblib.load(ROOT / "models" / "droop_predictor.joblib")
X, y = make_xy(i, droop, W, H)
pred = model.predict(X)
idx = np.arange(W - 1 + H, len(droop))
keep = idx >= SKIP_CYCLES * UP
y, pred = y[keep], pred[keep]

d_true = gate_delay(VDD - y / 1000.0)
T_static = float(gate_delay(VDD - y.max() / 1000.0)) * (1 + MARGIN)

rows = []
for t_fast in FAST_PERIODS:
    viol_fixed = int((d_true > t_fast).sum())
    for s in SAFETY_LIST:
        T_acc = np.maximum(t_fast, gate_delay(VDD - (pred + s) / 1000.0) * (1 + MARGIN))
        rows.append({
            "fast_ns": round(t_fast * 1e9, 3),
            "safety_mV": s,
            "viol_fixed": viol_fixed,
            "viol_acc": int((d_true > T_acc).sum()),
            "acc_avg_ns": round(T_acc.mean() * 1e9, 4),
            "acc_speed_x": round(T_static / T_acc.mean(), 4),
            "fixed_speed_x": round(T_static / t_fast, 4),
        })

res = pd.DataFrame(rows)
res.to_csv(ROOT / "results" / "sweep_acc.csv", index=False)
print(f"Static guardband period: {T_static*1e9:.3f} ns, samples scored: {len(y)}")
print(res.to_string(index=False))

fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
fx = res.drop_duplicates("fast_ns")
ax[0].plot(fx.fast_ns, fx.viol_fixed, "o-", color="red", label="Fixed fast clock")
for s in SAFETY_LIST:
    r = res[res.safety_mV == s]
    ax[0].plot(r.fast_ns, r.viol_acc, "s--", label=f"ACC, safety {s:g} mV")
ax[0].set_xlabel("Fast clock period (ns)"); ax[0].set_ylabel("Timing violations")
ax[0].set_title("Violations vs fast period"); ax[0].legend(); ax[0].grid(True)

ax[1].plot(fx.fast_ns, fx.fixed_speed_x, "o-", color="red", label="Fixed fast clock")
for s in SAFETY_LIST:
    r = res[res.safety_mV == s]
    ax[1].plot(r.fast_ns, r.acc_speed_x, "s--", label=f"ACC, safety {s:g} mV")
ax[1].axhline(1.0, color="gray", ls=":")
ax[1].set_xlabel("Fast clock period (ns)"); ax[1].set_ylabel("Speed vs static guardband (x)")
ax[1].set_title("Speed vs fast period"); ax[1].legend(); ax[1].grid(True)
fig.tight_layout()
fig.savefig(ROOT / "results" / "plots" / "sweep_acc.png", dpi=150)
print("Saved results/sweep_acc.csv and results/plots/sweep_acc.png")