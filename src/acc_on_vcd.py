"""Run the trained droop predictor and adaptive clock correction (ACC) on the VCD-based current."""
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from numpy.lib.stride_tricks import sliding_window_view
from sklearn.metrics import mean_squared_error, r2_score

from pdn import VDD, DT, simulate_pdn, gate_delay

ROOT = Path(__file__).resolve().parent.parent
(ROOT / "results" / "plots").mkdir(parents=True, exist_ok=True)

# ---------- Settings (W and H must match the trained model) ----------
W = 16               # history window [samples]
H = 4                # prediction horizon [samples] = 2 ns
UP = 2               # one 1 ns VCD cycle = 2 samples of 0.5 ns
T_FAST = 0.87e-9     # aggressive fixed clock period [s] (must be below ~0.892 ns to see violations)
MARGIN = 0.02
SAFETY_MV = 5.0
EVENT_MV = 40.0
SKIP_CYCLES = 20     # ignore the reset transient when scoring


def make_xy(i, droop_mv, W, H):
    n = len(i)
    X = np.hstack([sliding_window_view(i, W), sliding_window_view(droop_mv, W)])[: n - W + 1 - H]
    y = droop_mv[W - 1 + H:]
    return X, y


# ---------- 1. VCD current -> PDN at 0.5 ns resolution ----------
df = pd.read_csv(ROOT / "results" / "current_profile.csv")
i = np.repeat(df["current_A"].to_numpy(), UP)
v = simulate_pdn(i)                      # uses DT = 0.5 ns from pdn.py
droop = (VDD - v) * 1000.0

# ---------- 2. Predict with the already-trained model ----------
model = joblib.load(ROOT / "models" / "droop_predictor.joblib")
X, y = make_xy(i, droop, W, H)
pred = model.predict(X)
idx = np.arange(W - 1 + H, len(droop))   # sample index of each target
keep = idx >= SKIP_CYCLES * UP

y_s, pred_s = y[keep], pred[keep]
base_s = droop[W - 1: len(droop) - H][keep]

rmse = np.sqrt(mean_squared_error(y_s, pred_s))
rmse_base = np.sqrt(mean_squared_error(y_s, base_s))
ev_true, ev_pred = y_s > EVENT_MV, pred_s > EVENT_MV
tp = int(np.sum(ev_true & ev_pred))
recall = tp / max(1, int(ev_true.sum()))
precision = tp / max(1, int(ev_pred.sum()))

print(f"=== Predictor on VCD workload (horizon {H*DT*1e9:.1f} ns, first {SKIP_CYCLES} cycles skipped) ===")
print(f"RMSE model    : {rmse:.2f} mV   R2 = {r2_score(y_s, pred_s):.3f}")
print(f"RMSE baseline : {rmse_base:.2f} mV   (no-prediction baseline)")
print(f"Droop events > {EVENT_MV:.0f} mV: {int(ev_true.sum())} samples, "
      f"recall = {recall:.2f}, precision = {precision:.2f}")

# ---------- 3. Clocking schemes ----------
d_true = gate_delay(VDD - y / 1000.0)
T_acc = np.maximum(T_FAST, gate_delay(VDD - (pred + SAFETY_MV) / 1000.0) * (1 + MARGIN))
T_static = float(gate_delay(VDD - y_s.max() / 1000.0)) * (1 + MARGIN)

viol_fixed = int((d_true[keep] > T_FAST).sum())
viol_acc = int((d_true[keep] > T_acc[keep]).sum())

print("\n=== Clocking schemes ===")
print(f"{'Scheme':<28}{'Avg period (ns)':>16}{'Violations':>12}{'Rel. speed':>12}")
for name, per, viol in [("Fixed fast clock", T_FAST, viol_fixed),
                        ("Static guardband", T_static, 0),
                        ("Adaptive clock correction", T_acc[keep].mean(), viol_acc)]:
    print(f"{name:<28}{per*1e9:>16.3f}{viol:>12}{T_static/per:>12.3f}x")
print(f"(violations out of {int(keep.sum())} samples; worst droop scored = {y_s.max():.1f} mV)")

# ---------- 4. Save and plot ----------
out = pd.DataFrame({"cycle": idx / UP, "droop_mV": y, "pred_mV": pred,
                    "delay_ns": d_true * 1e9, "acc_period_ns": T_acc * 1e9})
out.to_csv(ROOT / "results" / "acc_on_vcd.csv", index=False)

fig, ax = plt.subplots(2, 1, sharex=True, figsize=(11, 6))
ax[0].plot(out.cycle, out.droop_mV, lw=0.8, label="Actual droop")
ax[0].plot(out.cycle, out.pred_mV, "--", lw=0.8, label="Predicted droop (2 ns ahead)")
ax[0].axhline(EVENT_MV, color="gray", ls=":", label="Event threshold")
ax[0].set_ylabel("Droop (mV)"); ax[0].legend(); ax[0].grid(True)
ax[0].set_title("Predictor and ACC on the VCD-based workload")
ax[1].plot(out.cycle, out.delay_ns, lw=0.8, label="Critical-path delay")
ax[1].plot(out.cycle, out.acc_period_ns, lw=0.8, label="ACC clock period")
ax[1].axhline(T_FAST * 1e9, color="red", ls="--", label="Fixed fast period")
ax[1].axhline(T_static * 1e9, color="gray", ls=":", label="Static guardband period")
ax[1].set_xlabel("Clock cycle"); ax[1].set_ylabel("ns"); ax[1].legend(); ax[1].grid(True)
fig.tight_layout()
fig.savefig(ROOT / "results" / "plots" / "acc_on_vcd.png", dpi=150)
print("\nSaved results/acc_on_vcd.csv and results/plots/acc_on_vcd.png")