import os
import sys

import pandas as pd

# Make "models" and "src" importable when this file is run directly
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (ROOT, os.path.join(ROOT, "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

from models.droop_predictor import DroopPredictor
from models.power_model import PowerModel
from pdn import gate_delay


class ClockCorrector:
    """Stretches the clock period in any cycle whose predicted voltage is below
    the threshold. The prediction for a cycle uses only earlier current samples."""

    def __init__(self, threshold_v=0.98, fast_period_ns=0.87, stretched_period_ns=0.91):
        self.threshold_v = threshold_v
        self.fast = fast_period_ns
        self.stretched = stretched_period_ns

    def apply(self, droop_df):
        result = droop_df.copy()
        low = result["predicted_voltage_V"] < self.threshold_v
        result["stretched"] = low
        result["clock_period_ns"] = low.map({True: self.stretched, False: self.fast})
        result["path_delay_ns"] = gate_delay(result["predicted_voltage_V"].to_numpy()) * 1e9
        result["violation_fixed"] = result["path_delay_ns"] > self.fast
        result["violation_corrected"] = result["path_delay_ns"] > result["clock_period_ns"]
        return result


if __name__ == "__main__":
    toggles = pd.read_csv(os.path.join(ROOT, "results", "toggles.csv"))
    power = PowerModel(load_capacitance=40e-12, leakage_current=0.5)
    droop = DroopPredictor().predict_droops(power.calculate_current_profile(toggles))

    cc = ClockCorrector()
    res = cc.apply(droop)

    print("Adaptive Clock Correction Complete.")
    print("Threshold: {:.2f} V, clock: {:.2f} ns normal, {:.2f} ns stretched".format(
        cc.threshold_v, cc.fast, cc.stretched))
    print("Cycles stretched: {} of {}".format(int(res["stretched"].sum()), len(res)))
    print("Timing violations, fixed clock: {}".format(int(res["violation_fixed"].sum())))
    print("Timing violations, corrected clock: {}".format(int(res["violation_corrected"].sum())))
    avg = res["clock_period_ns"].mean()
    print("Average period: {:.4f} ns, {:.1f}% faster than always using {:.2f} ns".format(
        avg, (cc.stretched / avg - 1) * 100, cc.stretched))

    res.to_csv(os.path.join(ROOT, "results", "clock_corrected.csv"), index=False)
    print("Saved results/clock_corrected.csv")

    # Table around the first burst: predicted voltage, droop status, stretch factor
    window = res.loc[296:310]
    table = window[["cycle", "predicted_voltage_V"]].copy()
    table["droop_status"] = window["stretched"].map({True: "DROOP", False: "OK"})
    table["stretch_factor"] = window["clock_period_ns"] / cc.fast
    table["clock_period_ns"] = window["clock_period_ns"]
    print("\nCycles 296 to 310 (start of the first burst):")
    print(table.to_string(index=False, formatters={
        "predicted_voltage_V": "{:.4f}".format,
        "stretch_factor": "{:.3f}".format,
        "clock_period_ns": "{:.2f}".format}))