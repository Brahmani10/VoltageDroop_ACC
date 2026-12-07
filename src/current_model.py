"""Convert toggle counts per cycle into a current profile (dynamic + leakage)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# --- Model parameters ---
# C_PER_TOGGLE and I_LEAK are calibration values: the 64-bit test design stands in
# for a much larger chip, so they are chosen to give currents in the same 0.5-4 A
# range as the workloads in pdn.py.
VDD = 1.0             # supply voltage, volts
FREQ = 1.0e9          # clock frequency, Hz (testbench clock period is 1 ns)
C_PER_TOGGLE = 40e-12 # switched capacitance per bit toggle, farads (40 pF)
I_LEAK = 0.5          # constant background current, amps


def toggles_to_current(toggles):
    """I = toggles * C * VDD * f  +  I_leak."""
    return toggles * C_PER_TOGGLE * VDD * FREQ + I_LEAK


if __name__ == "__main__":
    df = pd.read_csv("results/toggles.csv")
    df["current_A"] = toggles_to_current(df["toggles"])
    df.to_csv("results/current_profile.csv", index=False)

    print(f"Cycles: {len(df)}")
    print(f"Current: min {df.current_A.min():.2f} A, "
          f"mean {df.current_A.mean():.2f} A, "
          f"max {df.current_A.max():.2f} A")
    print("Peak cycle:", int(df.current_A.idxmax()))

    Path("results/plots").mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(10, 4))
    plt.plot(df.cycle, df.current_A, lw=0.8, color="tab:red")
    plt.xlabel("Clock cycle")
    plt.ylabel("Current (A)")
    plt.title("Estimated supply current per cycle")
    plt.tight_layout()
    plt.savefig("results/plots/current_profile.png", dpi=150)
    print("Saved results/current_profile.csv and results/plots/current_profile.png")