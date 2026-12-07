"""Feed the VCD-based current profile into the PDN model and plot the voltage droop."""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pdn import simulate_pdn, gate_delay, VDD

CLK_PERIOD = 1e-9   # testbench clock period, seconds (one VCD cycle = 1 ns)

df = pd.read_csv("results/current_profile.csv")
v = simulate_pdn(df["current_A"].to_numpy(), dt=CLK_PERIOD)
delay = gate_delay(v)

df["v_die"] = v
df["delay_ns"] = delay * 1e9
df.to_csv("results/droop_from_vcd.csv", index=False)

droop_mv = (VDD - v.min()) * 1e3
print(f"Min die voltage: {v.min():.4f} V at cycle {int(v.argmin())}")
print(f"Max droop: {droop_mv:.1f} mV")
print(f"Worst gate delay: {delay.max()*1e9:.3f} ns (clock period {CLK_PERIOD*1e9:.1f} ns)")
print(f"Cycles with delay > clock period: {int((delay > CLK_PERIOD).sum())}")

fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
ax[0].plot(df.cycle, df.current_A, lw=0.8, color="tab:red")
ax[0].set_ylabel("Load current (A)")
ax[0].set_title("VCD-based current and die voltage")
ax[1].plot(df.cycle, df.v_die, lw=0.8, color="tab:blue")
ax[1].axhline(VDD, color="gray", ls="--", lw=0.8)
ax[1].set_ylabel("Die voltage (V)")
ax[1].set_xlabel("Clock cycle")
plt.tight_layout()
plt.savefig("results/plots/droop_from_vcd.png", dpi=150)
print("Saved results/droop_from_vcd.csv and results/plots/droop_from_vcd.png")