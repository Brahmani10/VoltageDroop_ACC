"""Section 6: comparison figures (uncorrected vs corrected) and a summary of the key metrics.

Reads the CSV files written by the earlier stages. The settings below must match acc_on_vcd.py.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pdn import VDD, gate_delay

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
PLOTS = RES / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)

# ---------- Settings (same as acc_on_vcd.py) ----------
T_FAST_NS = 0.87
MARGIN = 0.02
SKIP_CYCLES = 20
EVENT_MV = 40.0
ZOOM = (290, 345)      # cycle range around the first burst

tog = pd.read_csv(RES / "toggles.csv")
cur = pd.read_csv(RES / "current_profile.csv")
drp = pd.read_csv(RES / "droop_from_vcd.csv")
acc = pd.read_csv(RES / "acc_on_vcd.csv")

# ---------- Metrics ----------
a = acc[acc.cycle >= SKIP_CYCLES]
err = a.droop_mV - a.pred_mV
rmse = float(np.sqrt((err ** 2).mean()))
r2 = float(1 - (err ** 2).sum() / ((a.droop_mV - a.droop_mV.mean()) ** 2).sum())
viol_fixed = int((a.delay_ns > T_FAST_NS).sum())
viol_acc = int((a.delay_ns > a.acc_period_ns).sum())
t_static_ns = float(gate_delay(VDD - a.droop_mV.max() / 1000.0)) * (1 + MARGIN) * 1e9
acc_avg_ns = float(a.acc_period_ns.mean())
speed_acc = t_static_ns / acc_avg_ns
speed_fixed = t_static_ns / T_FAST_NS
max_droop_scored = float(a.droop_mV.max())
max_droop_all = float((VDD - drp.v_die.min()) * 1000)

metrics = [
    ("VCD cycles parsed", len(tog), "cycles"),
    ("Toggles per cycle (min / mean / max)", f"{tog.toggles.min()} / {tog.toggles.mean():.1f} / {tog.toggles.max()}", "toggles"),
    ("Current (min / mean / max)", f"{cur.current_A.min():.2f} / {cur.current_A.mean():.2f} / {cur.current_A.max():.2f}", "A"),
    ("Max droop, whole trace", f"{max_droop_all:.1f}", "mV"),
    (f"Max droop, after first {SKIP_CYCLES} cycles", f"{max_droop_scored:.1f}", "mV"),
    ("Worst gate delay", f"{a.delay_ns.max():.3f}", "ns"),
    ("Predictor RMSE (2 ns ahead)", f"{rmse:.2f}", "mV"),
    ("Predictor R2", f"{r2:.3f}", ""),
    ("Fixed fast clock period", f"{T_FAST_NS:.3f}", "ns"),
    ("Static guardband period", f"{t_static_ns:.3f}", "ns"),
    ("ACC average period", f"{acc_avg_ns:.3f}", "ns"),
    ("Timing violations, fixed fast clock", viol_fixed, f"of {len(a)} samples"),
    ("Timing violations, ACC", viol_acc, f"of {len(a)} samples"),
    ("Speed vs static guardband, fixed fast clock", f"{speed_fixed:.3f}", "x"),
    ("Speed vs static guardband, ACC", f"{speed_acc:.3f}", "x"),
    ("ACC period (min / median / max)", f"{a.acc_period_ns.min():.3f} / {a.acc_period_ns.median():.3f} / {a.acc_period_ns.max():.3f}", "ns"),
]
summary = pd.DataFrame(metrics, columns=["metric", "value", "unit"])
summary.to_csv(RES / "summary.csv", index=False)

sweep_note = ""
sw_path = RES / "sweep_acc.csv"
if sw_path.is_file():
    sw = pd.read_csv(sw_path)
    sweep_note = (f"Sweep: {len(sw)} settings (fast period {sw.fast_ns.min():.3f} to {sw.fast_ns.max():.3f} ns), "
                  f"fixed-clock violations {int(sw.viol_fixed.min())} to {int(sw.viol_fixed.max())}, "
                  f"ACC violations at most {int(sw.viol_acc.max())}.")


# ---------- Figures ----------
def comparison(ax, xlim=None):
    d = acc if xlim is None else acc[(acc.cycle >= xlim[0]) & (acc.cycle <= xlim[1])]
    v = VDD - d.droop_mV / 1000.0
    bad = d.delay_ns > T_FAST_NS

    ax[0].plot(d.cycle, v, lw=0.9, color="tab:blue", label="Die voltage (identical with and without ACC)")
    ax[0].axhline(VDD, color="gray", ls="--", lw=0.8, label="Nominal Vdd")
    ax[0].set_ylabel("Die voltage (V)")
    ax[0].legend(loc="lower right", fontsize=8); ax[0].grid(True)

    ax[1].plot(d.cycle, d.delay_ns, lw=0.9, color="tab:blue", label="Critical-path delay")
    ax[1].plot(d.cycle, d.acc_period_ns, lw=0.9, color="tab:orange", label="Corrected clock period (ACC)")
    ax[1].axhline(T_FAST_NS, color="red", ls="--", lw=1.0, label="Uncorrected fast clock period")
    ax[1].fill_between(d.cycle, d.delay_ns, T_FAST_NS, where=bad, color="red", alpha=0.35,
                       label="Timing violation (uncorrected)")
    ax[1].set_ylabel("Period / delay (ns)")
    ax[1].legend(loc="lower right", fontsize=8); ax[1].grid(True)

    ax[2].axhline(1.0 / T_FAST_NS, color="red", ls="--", lw=1.0, label="Uncorrected clock")
    ax[2].plot(d.cycle, 1.0 / d.acc_period_ns, lw=0.9, color="tab:orange", label="Corrected clock (ACC)")
    ax[2].set_ylabel("Clock frequency (GHz)"); ax[2].set_xlabel("Clock cycle")
    ax[2].legend(loc="lower right", fontsize=8); ax[2].grid(True)


fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
comparison(ax)
ax[0].set_title("Uncorrected vs corrected clock on the VCD workload")
fig.tight_layout(); fig.savefig(PLOTS / "comparison.png", dpi=150); plt.close(fig)

fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
comparison(ax, ZOOM)
ax[0].set_title(f"Zoom on cycles {ZOOM[0]} to {ZOOM[1]} (first burst)")
fig.tight_layout(); fig.savefig(PLOTS / "comparison_zoom.png", dpi=150); plt.close(fig)

# ---------- Markdown report ----------
lines = ["# Voltage droop prediction and adaptive clock correction: results", "",
         "| Metric | Value | Unit |", "|---|---|---|"]
lines += [f"| {m} | {v} | {u} |" for m, v, u in metrics]
lines += ["", sweep_note, "",
          "![Uncorrected vs corrected](plots/comparison.png)", "",
          "![Zoom on the first burst](plots/comparison_zoom.png)", "",
          "Notes: current scale is calibrated (not measured); the fast clock period and the skipped "
          "first cycles are assumptions; the ACC changes the clock only, so the die voltage is the same "
          "with and without it in this model. The ACC period stays above the fixed fast period most of "
          "the time because its safety margin (predicted droop plus 5 mV, and 2 % timing margin) already "
          "exceeds the fast period at nominal voltage."]
(RES / "report.md").write_text("\n".join(lines), encoding="utf-8")

print("Summary of key metrics")
print(summary.to_string(index=False))
if sweep_note:
    print(sweep_note)
print("Saved results/summary.csv, results/report.md, results/plots/comparison.png, comparison_zoom.png")