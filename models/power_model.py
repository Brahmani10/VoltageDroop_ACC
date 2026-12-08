import pandas as pd


class PowerModel:
    def __init__(self, supply_voltage=1.0, load_capacitance=1e-12, clock_freq=1e9,
                 leakage_current=0.0):
        self.v_dd = supply_voltage
        self.c_load = load_capacitance
        self.freq = clock_freq
        self.i_leak = leakage_current

    def calculate_current_profile(self, toggle_df: pd.DataFrame) -> pd.DataFrame:
        if toggle_df.empty:
            raise ValueError("Toggle DataFrame is empty. Cannot compute power.")

        result_df = toggle_df.copy()

        if "toggle_count" in result_df.columns:
            col = "toggle_count"
        elif "toggles" in result_df.columns:
            col = "toggles"
        else:
            raise KeyError("DataFrame must contain a 'toggle_count' or 'toggles' column.")

        result_df["dynamic_power"] = result_df[col] * self.c_load * (self.v_dd ** 2) * self.freq
        result_df["current_amps"] = result_df["dynamic_power"] / self.v_dd + self.i_leak
        return result_df