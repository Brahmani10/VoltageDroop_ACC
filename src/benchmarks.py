"""Section 7: run the same pipeline on several VCD workloads and compare them in one table.

Usage (from the project folder):   python src/benchmarks.py
Needs sim/activity.vcd, sim/steady.vcd and sim/resonant.vcd (see the Verilator commands in the guide).
The last benchmark run is the original 'bursts' one, so results/*.csv end up as after main.py.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pdn import VDD, gate_delay

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
RES = ROOT / "results"
BENCH = RES / "bench"
BENCH.mkdir(parents=True, exist_ok=True)

# same settings as acc_on_vcd.py
T_FAST_NS = 0.87
MARGIN = 0.02
SKIP_CYCLES = 20
EVENT_MV = 40.0

# name, vcd file. 'bursts' goes last so results/ is left in its usual state.
BENCHMARKS = [("resonant", "sim/resonant.vcd"),
              ("steady", "sim/steady.vcd"),
              ("bursts", "sim/activity.vcd")]
STAGE_OUTPUTS = ["toggles.csv", "current_profile.csv", "droop_from_vcd.csv", "acc_on_vcd.csv"]


def run(script, *args):
    r = subprocess.run([sys.executable, str(SRC / script), *args], cwd=ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        print(r.stderr)
        sys.exit(f"FAILED in {script}")


missing = [v for _, v in BENCHMARKS if not (ROOT / v).is_file()]
if missing:
    sys.exit(f"Missing VCD files: {missing}. Generate them first (see the Verilator commands in the guide).")

data = {}
for name, vcd in BENCHMARKS:
    print(f"Running benchmark '{name}' ({vcd}) ...", flush=True)
    run("vcd_parser.py", str(ROOT / vcd))
    run("current_model.py")
    run("droop_from_vcd.py")
    run("acc_on_vcd.py")
    out = BENCH / name
    out.mkdir(exist_ok=True)
    for f in STAGE_OUTPUTS:
        shutil.copy(RES / f, out / f)
    data[name] = {f: pd.read_csv(out / f) for f in STAGE_OUTPUTS}

# A static guardband has to survive the worst droop of ANY workload it will run.
worst_all = max(d["acc_on_vcd.csv"].query("cycle >= @SKIP_CYCLES").droop_mV.max() for d in data.values())
t_static_common = float(gate_delay(VDD - worst_all / 1000.0)) * (1 + MARGIN) * 1e9

rows = []
for name, d in data.items():
    a = d["acc_on_vcd.csv"].query("cycle >= @SKIP_CYCLES")
    err = a.droop_mV - a.pred_mV
    r2 = 1 - (err ** 2).sum() / ((a.droop_mV - a.droop_mV.mean()) ** 2).sum()
    acc_avg = a.acc_period_ns.mean()
    rows.append({
        "benchmark": name,
        "mean_toggles": round(d["toggles.csv"].toggles.mean(), 1),
        "max_current_A": round(d["current_profile.csv"].current_A.max(), 2),
        "max_droop_mV": round(a.droop_mV.max(), 1),
        "samples_over_40mV": int((a.droop_mV > EVENT_MV).sum()),
        "pred_RMSE_mV": round(float(np.sqrt((err ** 2).mean())), 2),
        "pred_R2": round(float(r2), 3),
        "viol_fixed": int((a.delay_ns > T_FAST_NS).sum()),
        "viol_acc": int((a.delay_ns > a.acc_period_ns).sum()),
        "samples": len(a),
        "acc_avg_ns": round(float(acc_avg), 3),
        "static_common_ns": round(t_static_common, 3),
        "acc_speed_x": round(t_static_common / float(acc_avg), 3),
    })
table = pd.DataFrame(rows)
table.to_csv(RES / "benchmarks.csv", index=False)

# ---------- figure: droop per benchmark + violations ----------
fig, ax = plt.subplots(len(data) + 1, 1, figsize=(11, 3 * (len(data) + 1)))
for k, (name, d) in enumerate(data.items()):
    acc = d["acc_on_vcd.csv"]
    ax[k].plot(acc.cycle, acc.droop_mV, lw=0.8, label="Actual droop")
    ax[k].plot(acc.cycle, acc.pred_mV, "--", lw=0.8, label="Predicted (2 ns ahead)")
    ax[k].axhline(EVENT_MV, color="gray", ls=":")
    ax[k].set_ylabel("Droop (mV)"); ax[k].set_title(f"Benchmark: {name}", fontsize=10)
    ax[k].legend(loc="upper right", fontsize=8); ax[k].grid(True)
ax[len(data) - 1].set_xlabel("Clock cycle")
x = np.arange(len(table)); w = 0.38
ax[-1].bar(x - w / 2, table.viol_fixed, w, label="Fixed fast clock", color="tab:red")
ax[-1].bar(x + w / 2, table.viol_acc, w, label="ACC", color="tab:green")
ax[-1].set_xticks(x); ax[-1].set_xticklabels(table.benchmark)
ax[-1].set_ylabel("Timing violations"); ax[-1].legend(); ax[-1].grid(True, axis="y")
fig.tight_layout(); fig.savefig(RES / "plots" / "benchmarks.png", dpi=150)

print("\n=== Benchmark comparison ===")
print(table.to_string(index=False))
print(f"\nStatic guardband (worst droop over all benchmarks = {worst_all:.1f} mV): {t_static_common:.3f} ns")
print("Saved results/benchmarks.csv and results/plots/benchmarks.png")