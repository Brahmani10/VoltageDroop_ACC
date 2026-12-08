import pandas as pd

from models.power_model import PowerModel

mock = pd.DataFrame({"time": [0, 10, 20], "toggle_count": [5, 20, 2]})
print("Mock toggle data -> current profile (1 pF per toggle, 1 V, 1 GHz):")
print(PowerModel().calculate_current_profile(mock))

out = PowerModel().calculate_current_profile(mock)
assert (out["current_amps"] >= 0).all() and (out["dynamic_power"] >= 0).all()
ratio = out["current_amps"] / out["toggle_count"]
assert ratio.max() - ratio.min() < 1e-18, "current should scale linearly with toggles"
print("\nChecks passed: values are non-negative and scale linearly with toggles.")

real = pd.read_csv("results/toggles.csv")
pm = PowerModel(supply_voltage=1.0, load_capacitance=40e-12, clock_freq=1e9,
                leakage_current=0.5)
prof = pm.calculate_current_profile(real)
print("\nReal trace (sim/activity.vcd): %d cycles" % len(prof))
print(prof.head(8))
print("Current: min %.2f A, mean %.2f A, max %.2f A"
      % (prof.current_amps.min(), prof.current_amps.mean(), prof.current_amps.max()))
print("Peak cycle:", int(prof.current_amps.idxmax()))
print("\nPower Model Test Successful!")