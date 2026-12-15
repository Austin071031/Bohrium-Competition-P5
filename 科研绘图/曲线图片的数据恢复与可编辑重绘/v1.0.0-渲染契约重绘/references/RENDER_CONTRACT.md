# Render contract & SVG document model

The render contract (from meta.json) is the single source of truth the output
SVG must honour. `scripts/svgdoc.py` builds a structured document:

| Group id | Content | Editability |
| --- | --- | --- |
| `title` | figure title (if meta) | `<text>` |
| `plot-frame` | data-box rect (defines the mapping) | `<rect>` |
| `grid` | gridlines at contract ticks | `<line>` |
| `x-ticks` / `y-ticks` | tick marks + `<text class=tick-label data-value=...>` | text |
| `x-label` / `y-label` | axis names (y rotated) | `<text>` |
| `series-<name>` | `data-series` group; `<polyline class=curve>` or `<rect class=bar>` | vectors |
| `legend` | swatch + `<text class=legend-label>` per series | text |

Mapping: the plot-frame rect spans the contract limits. `sx`/`sy` map value ->
SVG coordinate (log axes in log10 space); `inv_x`/`inv_y` invert. The audit
re-derives the inverse from the rendered frame rect, so the round-trip checks
the actual document geometry, not a trusted constant.

Hard rules: no `<image>`, no base64, no `foreignObject`, no text-as-path. Every
label is a real `<text>` node; every datum a real vector primitive. Series
colours equal the contract `hex`. Tick label values equal the contract ticks.
Legend names equal the series names.
