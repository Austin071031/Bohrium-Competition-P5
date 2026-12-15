# Audit gates

`scripts/audit.py` re-parses figure.svg and evaluates:

## Editability (E)

| Gate | Pass condition |
| --- | --- |
| `E_no_raster` | no `<image>`, no `base64`, no `foreignObject` |
| `E_tick_text` | count of `<text class=tick-label>` == #x ticks + #y ticks |
| `E_axis_labels` | ids `x-label` and `y-label` exist |
| `E_legend_text` | #`<text class=legend-label>` == #series |
| `E_title` | meta title present => id `title` exists |
| `E_series_vectors` | each series group has >=1 polyline/rect/path |

## Style fidelity (S)

| Gate | Pass condition |
| --- | --- |
| `S_colors` | each series primitive carries the contract hex |
| `S_tick_values` | tick-label `data-value` multiset == contract tick values |
| `S_legend_names` | legend labels == series names (order) |

## Data <-> vector round-trip (R)

| Gate | Pass condition |
| --- | --- |
| `R_lines` | invert polyline points via the SVG frame geometry; normalized RMSE vs data.csv < 0.02 per line series |
| `R_bars` | invert rect centre-x / top-y; normalized error vs data.csv < 0.03 per bar series |

`audit.passed` = all gates true. Any failure forces `status=partial`. The
selftest includes tamper tests (remove a tick text; change a series colour) that
MUST flip the corresponding gate to false, proving the gates are sensitive.
