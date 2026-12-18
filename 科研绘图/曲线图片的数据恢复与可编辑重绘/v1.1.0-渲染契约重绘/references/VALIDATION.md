# Local validation evidence (B direction)

All numbers are from **local synthetic tests**, not official hidden cases.

## A. 22-case Matplotlib-style regression

Cases and feature matrix are the same as the A direction (linear/log/fraction
axes, legend inside/outside/lower-left/single/four-series, black/gray/colour
names, open axes, no range, inward ticks, wide limits, bars
grouped/black/log/negative, markers+dashed, JPG, meta pixel anchors,
labels-only ticks, case.json contract, no contract).

Checks: exit 0; case_id; top-level contract; series set; per-series NRMSE
(log axes compared in log10); x-span; status success; SVG no raster; text
nodes; colours; tick text count; axis labels; legend names; vector group per
series; **plus B-specific** `render_contract.json` exists, `audit.json`
exists and verdict pass, audit editability and roundtrip pass.

Result: **22 / 22 PASS**. Worst series NRMSE **0.00559** (0.56% of axis
span). **22 / 22 audit verdict pass**, **0 issues**. Worst roundtrip
nrmse **5.84e-6** (bars_grouped); every series has `n_svg == n_csv` and
`max_abs` around 1e-5 or less. Round-trip nrmse is computed in normalised
axis units, with log10 for log axes.

## B. Bundled Pillow audit selftest

`scripts/audit_selftest.py` renders seven SYNTHETIC fixtures with Pillow (2x
supersampling), runs the real CLI, and checks contract, case_id, series,
fidelity against independent `truth.csv`, SVG editability/style, zero-arg
entry, render_contract existence/case_id/tick count, audit verdict,
editability and roundtrip.

Result: **163 / 163 checks PASS**. Worst per-series NRMSE **0.0114**
(gray_black gray), under the 3% self-test threshold.

## C. Audit is not extraction

`scripts/svg_audit.py` imports no extraction module. It parses the SVG with
ElementTree and uses only the SVG, `data.csv` and `render_contract.json`. It
checks E (no raster/base64/foreignObject, real text, vector series), S
(ticks/labels/legend/colours/spines/grid/title) and R (geometry mapped back
to data and compared point by point). A failed audit downgrades success to
partial in `digitize.py`/`recover.py`.

## D. What is not claimed

No official hidden case was available for these numbers. No leaderboard
score is claimed. The round-trip proves internal CSV↔SVG consistency through
the contract, not equality with an unknown original. Fidelity to the original
is tested separately by coverage and synthetic truth data.
