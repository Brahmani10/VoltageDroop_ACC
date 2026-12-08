import os
import pandas as pd
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Visualizer:
    """Generates comparative plots of voltage droop and adaptive clock correction."""

    def __init__(self, threshold_v=0.98, fast_period_ns=0.87):
        self.threshold_v = threshold_v
        self.fast_period_ns = fast_period_ns

    def plot_comparison(self, df, output_path, start_cycle=285, end_cycle=325):
        window = df[(df["cycle"] >= start_cycle) & (df["cycle"] <= end_cycle)].copy()

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
        fig.suptitle(
            f"Voltage Droop & Adaptive Clock Correction (Cycles {start_cycle}–{end_cycle})",
            fontsize=13,
            fontweight="bold",
        )

        # Panel 1: Voltage Waveform
        ax1.plot(
            window["cycle"],
            window["predicted_voltage_V"],
            color="#1f77b4",
            linewidth=2,
            label="Predicted Supply Voltage (V)",
        )
        ax1.axhline(
            self.threshold_v,
            color="#d62728",
            linestyle="--",
            linewidth=1.5,
            label=f"Droop Threshold ({self.threshold_v:.2f} V)",
        )
        ax1.fill_between(
            window["cycle"],
            window["predicted_voltage_V"],
            self.threshold_v,
            where=window["predicted_voltage_V"] < self.threshold_v,
            color="#d62728",
            alpha=0.2,
            label="Droop Region",
        )
        ax1.set_ylabel("Voltage (V)", fontsize=11)
        ax1.set_title("Supply Voltage Profile", fontsize=11)
        ax1.grid(True, linestyle=":", alpha=0.6)
        ax1.legend(loc="lower right")

        # Panel 2: Uncorrected vs. Corrected Clock Waveform
        ax2.axhline(
            self.fast_period_ns,
            color="#7f7f7f",
            linestyle="--",
            linewidth=1.5,
            label=f"Uncorrected Fixed Clock ({self.fast_period_ns:.2f} ns)",
        )
        ax2.step(
            window["cycle"],
            window["clock_period_ns"],
            where="mid",
            color="#2ca02c",
            linewidth=2.2,
            label="Adaptive Corrected Clock (ns)",
        )
        ax2.plot(
            window["cycle"],
            window["path_delay_ns"],
            color="#ff7f0e",
            linestyle=":",
            linewidth=1.8,
            label="Critical Path Delay (ns)",
        )
        ax2.set_xlabel("Clock Cycle", fontsize=11)
        ax2.set_ylabel("Period / Delay (ns)", fontsize=11)
        ax2.set_title("Clock Period Comparison & Path Delay", fontsize=11)
        ax2.grid(True, linestyle=":", alpha=0.6)
        ax2.legend(loc="upper right")

        plt.tight_layout()
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        plt.savefig(output_path, dpi=150)
        plt.close(fig)
        return output_path


if __name__ == "__main__":
    input_csv = os.path.join(ROOT, "results", "clock_corrected.csv")
    output_png = os.path.join(ROOT, "results", "droop_clock_comparison.png")

    df = pd.read_csv(input_csv)
    viz = Visualizer(threshold_v=0.98, fast_period_ns=0.87)
    saved_path = viz.plot_comparison(df, output_png, start_cycle=285, end_cycle=325)

    print("Visualization Complete.")
    print(f"Loaded {len(df)} cycles from results/clock_corrected.csv")
    print(f"Saved comparative plot to: {os.path.relpath(saved_path, ROOT)}")