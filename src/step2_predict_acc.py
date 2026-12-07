"""
Step 2: Droop predictor + adaptive clock correction (ACC).

1. Simulate random workloads through the PDN (train trace and separate test trace).
2. Train a predictor: from the last W samples of load current and die voltage,
   predict the droop H samples (H*0.5 ns) in the future.
3. Compare three clocking schemes on the unseen test trace:
     a) fixed fast clock          -> fast, but timing violations
     b) static guardband clock    -> safe, but slow
     c) adaptive clock correction -> stretches the period only when droop is predicted
"""
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from numpy.lib.stride_tricks import sliding_window_view
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score

from pdn import VDD, DT, simulate_pdn, random_workload, gate_delay

ROOT = Path(__file__).resolve().parent.parent
PLOTS = ROOT / "results" / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)
(ROOT / "models").mkdir(exist_ok=True)
(ROOT / "data" / "processed").mkdir(parents=True, exist_ok=True)

# ---------- Settings ----------
N = 40000              # samples per trace (20 microseconds)
W = 16                 # history window [samples]
H = 4                  # prediction horizon [samples] = 2 ns (clock-adjust latency)
T_FAST = 0.90e-9       # aggressive fixed clock period [s]
MARGIN = 0.02          # 2 % timing margin on top of the predicted delay
SAFETY_MV = 5.0        # extra droop (mV) added to the prediction for safety
EVENT_MV = 40.0        # droop above this counts as a "droop event"


def make_xy(i, droop_mv, W, H):
    n = len(i)
    X = np.hstack([sliding_window_view(i, W), sliding_window_view(droop_mv, W)])[: n - W + 1 - H]
    y = droop_mv[W - 1 + H:]
    return X, y


def build_trace(seed):
    rng = np.random.default_rng(seed)
    i = random_workload(N, rng)
    v = simulate_pdn(i)
    return i, v, (VDD - v) * 1000.0


# ---------- 1. Data ----------
i_tr, v_tr, d_tr = build_trace(seed=1)
i_te, v_te, d_te = build_trace(seed=2)
X_tr, y_tr = make_xy(i_tr, d_tr, W, H)
X_te, y_te = make_xy(i_te, d_te, W, H)
pd.DataFrame({"i_A": i_te, "v_V": v_te, "droop_mV": d_te}).to_csv(
    ROOT / "data" / "processed" / "test_trace.csv", index=False)

# ---------- 2. Predictor ----------
model = make_pipeline(StandardScaler(), Ridge(alpha=1e-3))
model.fit(X_tr, y_tr)
pred = model.predict(X_te)
joblib.dump(model, ROOT / "models" / "droop_predictor.joblib")

base = d_te[W - 1: len(d_te) - H]            # baseline: "droop stays what it is now"
rmse = np.sqrt(mean_squared_error(y_te, pred))
rmse_base = np.sqrt(mean_squared_error(y_te, base))
ev_true, ev_pred = y_te > EVENT_MV, pred > EVENT_MV
tp = int(np.sum(ev_true & ev_pred))
recall = tp / max(1, int(ev_true.sum()))
precision = tp / max(1, int(ev_pred.sum()))

print("=== Predictor (test trace, horizon %.1f ns) ===" % (H * DT * 1e9))
print(f"RMSE model      : {rmse:.2f} mV   R2 = {r2_score(y_te, pred):.3f}")
print(f"RMSE baseline   : {rmse_base:.2f} mV   (no-prediction baseline)")
print(f"Droop events > {EVENT_MV:.0f} mV: {int(ev_true.sum())}  recall = {recall:.2f}  precision = {precision:.2f}")

# ---------- 3. Clocking schemes ----------
d_true = gate_delay(VDD - y_te / 1000.0)                 # real critical-path delay

viol_fixed = d_true > T_FAST
T_static = float(gate_delay(VDD - y_te.max() / 1000.0)) * (1 + MARGIN)
T_acc = np.maximum(T_FAST, gate_delay(VDD - (pred + SAFETY_MV) / 1000.0) * (1 + MARGIN))
viol_acc = d_true > T_acc

n_s = len(y_te)
print("\n=== Clocking schemes ===")
print(f"{'Scheme':<28}{'Avg period (ns)':>16}{'Violations':>12}{'Rel. speed':>12}")
for name, per, viol in [("Fixed fast clock", T_FAST, viol_fixed.sum()),
                        ("Static guardband", T_static, 0),
                        ("Adaptive clock correction", T_acc.mean(), viol_acc.sum())]:
    print(f"{name:<28}{per*1e9:>16.3f}{int(viol):>12}{T_static/per:>12.3f}x")
print(f"(violations out of {n_s} samples; worst droop in test = {y_te.max():.1f} mV)")

# ---------- Plots ----------
s0, s1 = 2000, 2600                                    # 300 ns window
tt = np.arange(s0, s1) * DT * 1e9
fig, ax = plt.subplots(2, 1, sharex=True, figsize=(10, 6))
ax[0].plot(tt, y_te[s0:s1], label="Actual droop")
ax[0].plot(tt, pred[s0:s1], "--", label="Predicted droop (2 ns ahead)")
ax[0].axhline(EVENT_MV, color="gray", ls=":", label="Event threshold")
ax[0].set_ylabel("Droop (mV)"); ax[0].legend(); ax[0].grid(True)
ax[0].set_title("Droop prediction on unseen test workload")
ax[1].plot(tt, d_true[s0:s1] * 1e9, label="Critical-path delay")
ax[1].plot(tt, T_acc[s0:s1] * 1e9, label="ACC clock period")
ax[1].axhline(T_FAST * 1e9, color="red", ls="--", label="Fixed fast period")
ax[1].axhline(T_static * 1e9, color="gray", ls=":", label="Static guardband period")
ax[1].set_xlabel("Time (ns)"); ax[1].set_ylabel("ns"); ax[1].legend(); ax[1].grid(True)
fig.tight_layout()
fig.savefig(PLOTS / "predictor_and_acc.png", dpi=150)
print("\nSaved:", PLOTS / "predictor_and_acc.png")