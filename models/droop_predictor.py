import os
import sys

import numpy as np
import pandas as pd
from scipy.signal import cont2discrete

# Make "models" importable when this file is run directly (python models\droop_predictor.py)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from models.power_model import PowerModel


class DroopPredictor:
    """Predicts die voltage from a load-current trace using the RLC power delivery
    network: Vdd --R--L--+-- die node, with decap C at the die node.
    The droop is the load current convolved with the PDN impulse response."""

    def __init__(self, nominal_voltage=1.0, resistance=3e-3, inductance=50e-12,
                 capacitance=100e-9, dt=1e-9):
        self.nominal_voltage = nominal_voltage
        self.R = resistance
        self.L = inductance
        self.C = capacitance
        self.dt = dt          # time between samples (one clock cycle)

    def compute_step_response(self, steps=300):
        """Impulse response h[m] (volts per amp) of die voltage to a load-current
        sample, for an RLC network, exactly discretised with sample time dt."""
        A = np.array([[-self.R / self.L, -1 / self.L], [1 / self.C, 0.0]])
        B = np.array([[1 / self.L, 0.0], [0.0, -1 / self.C]])
        Ad, Bd, _, _, _ = cont2discrete((A, B, np.eye(2), np.zeros((2, 2))),
                                        self.dt, method="zoh")
        h = np.zeros(steps)
        x = Bd[:, 1].copy()              # state after a 1 A load-current sample
        for m in range(1, steps):
            h[m] = x[1]                  # voltage deviation m samples later
            x = Ad @ x
        return h

    def predict_droops(self, power_df, window=300):
        """power_df needs a current column: 'current_amps', 'current_A' or 'current_mA'."""
        if "current_amps" in power_df.columns:
            currents = power_df["current_amps"].to_numpy(dtype=float)
        elif "current_A" in power_df.columns:
            currents = power_df["current_A"].to_numpy(dtype=float)
        elif "current_mA" in power_df.columns:
            currents = power_df["current_mA"].to_numpy(dtype=float) / 1000.0
        else:
            raise ValueError("Power DataFrame must contain 'current_amps', 'current_A' or 'current_mA'.")

        i0 = currents[0]
        # Start at the steady state for the first current: v0 = Vdd - R * i0
        v0 = self.nominal_voltage - self.R * i0

        # Moving-window convolution of the current change with the PDN impulse response
        h = self.compute_step_response(steps=window)
        deviation = np.convolve(currents - i0, h)[:len(currents)]

        predicted_voltage = v0 + deviation

        result_df = power_df.copy()
        result_df["predicted_voltage_V"] = predicted_voltage
        result_df["voltage_droop_V"] = self.nominal_voltage - predicted_voltage
        return result_df


if __name__ == "__main__":
    # Real trace: toggle counts from the VCD parser -> current (Section 3) -> droop
    toggles = pd.read_csv(os.path.join(ROOT, "results", "toggles.csv"))
    power = PowerModel(supply_voltage=1.0, load_capacitance=40e-12, clock_freq=1e9,
                       leakage_current=0.5)
    current_df = power.calculate_current_profile(toggles)

    predictor = DroopPredictor()
    res = predictor.predict_droops(current_df)

    k = int(res["predicted_voltage_V"].idxmin())
    print("Voltage Droop Prediction Complete. Min Voltage: {:.4f}V".format(
        res["predicted_voltage_V"].min()))
    print("Max droop: {:.1f} mV at cycle {} (current {:.2f} A)".format(
        res["voltage_droop_V"].max() * 1000, k, res.loc[k, "current_amps"]))
    print("Mean voltage: {:.4f}V, cycles below 0.98V: {}".format(
        res["predicted_voltage_V"].mean(), int((res["predicted_voltage_V"] < 0.98).sum())))

    # Check against the exact RLC simulation from src/pdn.py, if it is available
    sys.path.insert(0, os.path.join(ROOT, "src"))
    try:
        from pdn import simulate_pdn
        exact = simulate_pdn(current_df["current_amps"].to_numpy(), dt=1e-9)
        err = np.abs(exact - res["predicted_voltage_V"].to_numpy()).max() * 1000
        print("Max difference vs exact PDN simulation: {:.3f} mV".format(err))
    except ImportError:
        pass

    out = os.path.join(ROOT, "results", "droop_predicted.csv")
    res.to_csv(out, index=False)
    print("Saved results/droop_predicted.csv")