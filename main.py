"""
Run the whole pipeline with one command:

    VCD trace -> toggle counts -> current -> droop -> predictor -> adaptive clock -> report

Usage (from the project folder, with the .venv active):
    python main.py                      # uses sim/activity.vcd
    python main.py path\\to\\other.vcd    # use another VCD file
    python main.py --no-sweep           # skip the parameter sweep (faster)
    python main.py --retrain            # retrain the droop predictor first
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
MODEL = ROOT / "models" / "droop_predictor.joblib"

parser = argparse.ArgumentParser(description="Voltage droop prediction and adaptive clock correction pipeline")
parser.add_argument("vcd", nargs="?", default=str(ROOT / "sim" / "activity.vcd"), help="VCD trace to analyse")
parser.add_argument("--no-sweep", action="store_true", help="skip the clock/safety-margin sweep")
parser.add_argument("--retrain", action="store_true", help="retrain the droop predictor")
args = parser.parse_args()

vcd = Path(args.vcd)
if not vcd.is_file():
    print(f"ERROR: VCD file not found: {vcd}")
    print("Generate it first, in the Ubuntu (WSL) window:")
    print("  cd /mnt/d/VoltageDroop_ACC && mkdir -p sim")
    print("  verilator --binary --trace --timing -Wno-fatal --top-module tb rtl/activity_core.v rtl/tb.v")
    print("  ./obj_dir/Vtb")
    sys.exit(1)

stages_done = []


def run(title, script, *script_args):
    print(f"\n=== {title} ===", flush=True)
    t0 = time.time()
    result = subprocess.run([sys.executable, str(SRC / script), *script_args], cwd=ROOT)
    if result.returncode != 0:
        print(f"\nFAILED in {script} (exit code {result.returncode}). Fix the error above and run again.")
        sys.exit(result.returncode)
    print(f"[OK] {script} ({time.time() - t0:.1f} s)", flush=True)
    stages_done.append(script)


run("1. Parse VCD: toggle counts per cycle", "vcd_parser.py", str(vcd))
run("2. Current model: toggles to current", "current_model.py")
run("3. PDN model: current to die voltage and gate delay", "droop_from_vcd.py")

if args.retrain or not MODEL.is_file():
    run("4a. Train the droop predictor", "step2_predict_acc.py")
else:
    print(f"\n=== 4a. Droop predictor: using existing {MODEL.relative_to(ROOT)} ===")

run("4b. Predict droop and apply adaptive clock correction", "acc_on_vcd.py")
if not args.no_sweep:
    run("5. Sweep fast clock period and safety margin", "sweep_acc.py")
run("6. Comparison figures and summary report", "report.py")

print("\n" + "=" * 60)
print(f"Pipeline finished: {len(stages_done)} stages OK")
print("Outputs:")
print("  results/summary.csv, results/report.md")
print("  results/plots/comparison.png, comparison_zoom.png")
print("  plus the plots and CSV files of each stage in results/")