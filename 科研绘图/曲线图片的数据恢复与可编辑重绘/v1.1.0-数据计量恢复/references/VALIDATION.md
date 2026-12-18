# Local validation evidence

All numbers below are from **local synthetic tests** generated during
development. They are not official hidden-case scores.

## A. 22-case Matplotlib-style regression

Generator: local Matplotlib script (development only; not bundled, because
Matplotlib is not a runtime dependency). Each case has a PNG/JPG, a
`meta.json`, an independent `truth.csv` sampled from the plotting function,
and for some a `case.json` contract. The pipeline is invoked with the fixed
three-argument CLI.

Checks per case: exit 0; `case_id`; top-level contract keys/values; series
set; per-series NRMSE (log axes compared in log10 space); x-span; status
success; SVG no raster; at least 6 text nodes; all series colours present;
tick text count; axis labels; legend names; vector group per series.

Result: **22 / 22 PASS**, worst series NRMSE **0.00559** (0.56% of the axis
span). SVG audit: **22 / 22 PASS** (tick text counts, axis names, legend
names, series colours, vector objects, no `<image>`/base64).

Cases:

| case | features |
| --- | --- |
| linear_legend | 2 lines, black + blue, in-plot legend |
| linear_legend_outside | legend outside the plot |
| legend_lower_left | legend at lower left |
| single_legend | one black line, single-entry legend |
| four_series | 4 lines, single-letter legend labels |
| log_y | log-y, 2 lines, minor ticks |
| log_labels | log-y with explicit `10^n` labels |
| fraction_open | frame-fraction y, open axes, no legend |
| wide_limits | x range 0..12, y range 0..1.1, ticks inside |
| gray_black | black + gray + blue, grid, title |
| color_names | CSS colour names instead of hex |
| markers_dashed | markers + dashed line |
| jpg_case | JPG compression |
| bars_black | black grouped bars |
| bars_grouped | two-colour grouped bars |
| bars_log | bars on log y |
| bars_negative | y limits below zero; bars from 0 |
| ticks_inward | inward ticks on both axes |
| meta_pixels | tick pixel anchors in meta; no tick marks |
| labels_only | tick labels supplied as strings |
| contract_case | case.json `data`/`figure` top-level contract |
| no_contract | no contract; default top-level fields |

Worst 5 per-series NRMSE: log_y slow 0.00559, log_labels slow 0.00559,
bars_negative b 0.00551, markers_dashed dashed 0.00332, four_series d 0.00289.

## B. Bundled Pillow selftest

`scripts/selftest.py` renders seven **SYNTHETIC** fixtures with Pillow
(2x supersampling), runs the real CLI, and checks contract, case_id,
series, fidelity against `truth.csv`, SVG editability/style, and the
zero-argument entry point.

Cases: `linear_black_legend`, `log_y`, `fraction_open`, `bars`,
`gray_black`, `jpg_case`, `contract_case`.

Result: **114 / 114 checks PASS**. Worst per-series NRMSE: gray_black gray
0.0114; all cases < 3% self-test threshold.

## C. What is not claimed

No official hidden case was available for these numbers. No leaderboard
score is claimed here. The validation is evidence that the measurement
logic handles these real-plot failure modes, not a guarantee about an
unseen case.
