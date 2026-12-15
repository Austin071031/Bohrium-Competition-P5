# meta.json tolerant schema

The reader (`scripts/meta.py`) normalises many shapes. Unknown fields stay
`None` and become `uncertainty`, never invented data.

## Axes

Accepted keys for the x axis: `x_axis` / `xaxis` / `x` / `horizontal`, or
`axes.x`. Same for y (`y_axis` / `yaxis` / `y` / `vertical` / `axes.y`).

Each axis object:

| Field | Aliases | Meaning |
| --- | --- | --- |
| name | `name`/`label`/`title` | axis title text |
| type | `type`/`scale`/`axis_type` | `linear` (default), `log`/`log10`/`logarithmic`, `fraction`/`ratio`/`normalized`/`percent`/`height_fraction` |
| ticks | `ticks`/`tick_values`/`tickvals` | list of numbers/strings, or objects `{value,label,pixel}` |
| range | `range`/`lim`/`limits` | `[lo, hi]` axis limits (== plot-box edges) |

Tick objects may carry `pixel`/`pos`/`px`/`x`/`y`; when present and complete
they are authoritative calibration anchors (`source=meta_pixels`).

## Series

`series` / `curves` / `data_series`: a list of objects, or a dict
`name -> spec`. Each series:

| Field | Aliases | Meaning |
| --- | --- | --- |
| name | `name`/`label`/`id` | series label (CSV `series` column) |
| color | `color`/`colour`/`rgb`/`hex` | `#rrggbb`, `#rgb`, `rgb(r,g,b)`, `[r,g,b]`, or a CSS name |
| type | `type`/`kind`/`chart_type`/`plot_type` | `line`/`curve` (default) or `bar`/`column`/`histogram`/`stick` |

## Other

- `case_id` / `id` / `case`: result `case_id` (else file stem).
- `title`: optional figure title.
- `output_contract`: object `{name: path}`, list of names, or list of
  `{name, path}`. EVERY declared field is mirrored into
  `result.json.output_contract` (artifact path or `null` + reason).

## Minimal example

```json
{
  "case_id": "demo",
  "x_axis": {"name": "Time (s)", "type": "linear", "ticks": [0,2,4,6,8,10], "range": [0,10]},
  "y_axis": {"name": "Signal", "type": "linear", "ticks": [0,0.5,1.0], "range": [0,1]},
  "series": [{"name": "a", "color": "#1f77b4", "type": "line"}],
  "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}
}
```
