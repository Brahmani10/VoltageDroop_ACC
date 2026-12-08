# Voltage droop prediction and adaptive clock correction: results

| Metric | Value | Unit |
|---|---|---|
| VCD cycles parsed | 2001 | cycles |
| Toggles per cycle (min / mean / max) | 0 / 31.1 / 89 | toggles |
| Current (min / mean / max) | 0.50 / 1.74 / 4.06 | A |
| Max droop, whole trace | 46.5 | mV |
| Max droop, after first 20 cycles | 46.5 | mV |
| Worst gate delay | 0.893 | ns |
| Predictor RMSE (2 ns ahead) | 1.21 | mV |
| Predictor R2 | 0.961 |  |
| Fixed fast clock period | 0.870 | ns |
| Static guardband period | 0.910 | ns |
| ACC average period | 0.877 | ns |
| Timing violations, fixed fast clock | 75 | of 3962 samples |
| Timing violations, ACC | 0 | of 3962 samples |
| Speed vs static guardband, fixed fast clock | 1.046 | x |
| Speed vs static guardband, ACC | 1.038 | x |
| ACC period (min / median / max) | 0.870 / 0.876 / 0.914 | ns |

Sweep: 36 settings (fast period 0.850 to 0.890 ns), fixed-clock violations 3 to 3625, ACC violations at most 0.

![Uncorrected vs corrected](plots/comparison.png)

![Zoom on the first burst](plots/comparison_zoom.png)

Notes: current scale is calibrated (not measured); the fast clock period and the skipped first cycles are assumptions; the ACC changes the clock only, so the die voltage is the same with and without it in this model. The ACC period stays above the fixed fast period most of the time because its safety margin (predicted droop plus 5 mV, and 2 % timing margin) already exceeds the fast period at nominal voltage.