# render_contract.json

Written after the SVG is rendered and before the audit. It is the statement
of what the SVG must contain.

```json
{
  "schema": "curve-svg-render-contract/v1",
  "case_id": "case-001",
  "canvas": {"width": 1000, "height": 680},
  "plot_area": {"x0": 110, "y0": 80, "x1": 955, "y1": 590},
  "x_axis": {"label": "Time (s)", "type": "linear",
             "range": [0, 10],
             "ticks": [{"value": 0, "label": "0"}, "..."]},
  "y_axis": {"label": "Signal", "type": "log",
             "range": [1, 1000],
             "ticks": [{"value": 1, "label": "10^0"}, "..."]},
  "series": [{"name": "control", "color": "#000000", "kind": "line",
              "points": 803, "bars": 0}],
  "legend": {"entries": ["control"], "corner": "upper right",
             "rendered": true},
  "spines": {"left": true, "bottom": true, "top": true, "right": true},
  "grid": {"x": false, "y": false},
  "title": "Example",
  "editability": {"raster_free": true, "editable_text": true,
                  "vector_series": true},
  "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}
}
```

- `plot_area` is the SVG coordinate rectangle where data are drawn; the audit
  uses it to invert the axis transform.
- `x_axis`/`y_axis.range` is the range actually drawn (meta range if present;
  otherwise the calibrated frame range expanded to include declared ticks).
- `x_axis`/`y_axis.ticks` are the ticks actually drawn, with the final text
  label (meta label when supplied, otherwise a formatted value, `10^n` for
  log).
- `series[].points` / `bars` are the counts in the rendered data objects.
- `spines` records the top/right spines present in the source (left and
  bottom are always present in the redraw).
- `grid.x`/`grid.y` records whether detected gridlines were redrawn.
- `output_contract` carries the resolved declared values.

The contract is not an extraction mask: the audit uses only the SVG,
`data.csv` and this contract.
