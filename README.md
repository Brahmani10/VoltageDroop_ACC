# Dynamic Voltage Droop Prediction and Adaptive Clock Correction Modeling Framework

A Python and Verilator framework that turns RTL switching activity into supply-voltage droop,
predicts the droop a few nanoseconds ahead with a machine-learning model, and uses the prediction
to stretch the clock only when needed (adaptive clock correction, ACC).

Author: Kammari Brahmani (233H1A0413@klmcew.ac.in)

## How it works

```
RTL (Verilator) -> VCD trace -> toggles per cycle -> load current -> PDN model -> die voltage
                                                                           |
                                      gate delay <- alpha-power law <------+
                                                                           |
          Ridge-regression droop predictor (2 ns ahead) -> adaptive clock period
```

1. **RTL workload:** `rtl/activity_core.v` is a 64-bit register bank with an LFSR. `rtl/tb.v` drives three workloads and writes VCD traces.
2. **Switching activity:** `src/vcd_parser.py` counts signal toggles per clock cycle.
3. **Current:** `src/current_model.py` converts toggles to current (40 pF per toggle, 0.5 A leakage, 1 GHz).
4. **Power-delivery network:** `src/pdn.py` models series R-L feeding an on-die capacitor (R = 3 mOhm, L = 50 pH, C = 100 nF, resonance about 71 MHz), discretised exactly.
5. **Timing:** gate delay follows the alpha-power law (VT = 0.35 V, alpha = 1.3, 0.85 ns nominal).
6. **Prediction:** `src/step2_predict_acc.py` trains a Ridge regression on a window of 16 samples of current and droop to predict droop 4 samples (2 ns) ahead.
7. **ACC:** `src/acc_on_vcd.py` sets the clock period to the larger of the fast period (0.87 ns) and the predicted gate delay plus a 5 mV safety and 2 % margin.

## Project layout

```
rtl/            Verilog design and testbench
sim/            VCD traces (activity.vcd, steady.vcd, resonant.vcd)
src/            Python models, pipeline stages, report and benchmark scripts
models/         Trained droop predictor
results/        CSV files, plots, summary.csv, report.md, benchmarks.csv
proof/          Numbered screenshots of each step (01 to 16)
main.py         One-command pipeline
```

## Setup

1. Python 3.11 or newer, then:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Verilator in WSL2 Ubuntu (`sudo apt install verilator`).

## Run

Generate the traces (in the Ubuntu/WSL window):
```
cd /mnt/d/VoltageDroop_ACC
mkdir -p sim
verilator --binary --trace --timing -Wno-fatal --top-module tb rtl/activity_core.v rtl/tb.v
./obj_dir/Vtb                                  # bursts  -> sim/activity.vcd
./obj_dir/Vtb +MODE=1 +VCD=sim/steady.vcd      # sustained load
./obj_dir/Vtb +MODE=2 +VCD=sim/resonant.vcd    # on/off every 7 cycles (about 71 MHz)
```

Run the pipeline (in PowerShell, with the virtual environment active):
```
python main.py                  # full pipeline on sim/activity.vcd
python main.py --no-sweep       # skip the parameter sweep
python main.py --retrain        # retrain the predictor first
python src\benchmarks.py        # compare all three workloads
```

## Results

Droop predictor, 2 ns ahead (bursts workload): RMSE 1.21 mV, R2 = 0.961
(5.12 mV for the no-prediction baseline).

| Workload | Max droop | Timing violations, fixed fast clock | Timing violations, ACC | Predictor R2 | ACC average period |
|---|---|---|---|---|---|
| bursts | 46.5 mV | 75 | 0 | 0.961 | 0.877 ns |
| steady | 35.9 mV | 22 | 0 | 0.953 | 0.878 ns |
| resonant | 151.1 mV | 903 | 0 | 0.995 | 0.891 ns |

(3962 samples per workload.) A static guardband that survives the worst droop of all three
workloads needs a 1.038 ns period, so ACC is about 1.17 to 1.18 times faster than that guardband
while keeping zero violations. See `results/benchmarks.csv`, `results/summary.csv`,
`results/report.md` and `results/plots/`.

## Limitations

- The ACC is open-loop: slowing the clock does not reduce the load current in this model, so the
  speed-up is an upper bound and the die voltage is the same with and without ACC.
- The current scale (40 pF per toggle, 0.5 A leakage) is calibrated, not measured.
- The fast clock period (0.87 ns), the 20 skipped start-up cycles and the safety margins are
  assumptions. The sweep in `results/sweep_acc.csv` shows ACC keeps zero violations across fast
  periods 0.85 to 0.89 ns and safety margins 0 to 10 mV.
- The ACC period stays above the fixed fast period most of the time, because the 5 mV safety plus
  2 % margin already exceeds the fast period at nominal voltage. The gain comes from avoiding
  violations while avoiding a worst-case guardband.
- The PDN has no damping or regulator, so the resonant workload shows both droop and overshoot of
  about 150 mV. Treat it as a worst-case stress test.
- Three small synthetic workloads; no real processor trace has been used.