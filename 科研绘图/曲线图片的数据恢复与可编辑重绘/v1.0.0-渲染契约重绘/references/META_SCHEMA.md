# meta.json -> render contract

`scripts/spec.py` compiles meta.json into a normalised render contract. Unknown
fields stay absent and become `uncertainty`; nothing is invented.

## Axes

x axis keys: `x_axis`/`xaxis`/`x`/`horizontal` or `axes.x`; y axis:
`y_axis`/`yaxis`/`y`/`vertical` or `axes.y`.

| Field | Aliases | Meaning |
| --- | --- | --- |
| name | `name`/`label`/`title` | axis title (rendered as `<text id=x-label/y-label>`) |
| type | `type`/`scale` | `linear` (default), `log`/`log10`/`logarithmic`, `fraction`/`ratio`/`normalized`/`percent` |
| ticks | `ticks`/`tick_values` | numbers/strings or `{value,label,pixel}` objects |
| range | `range`/`lim`/`limits` | `[lo,hi]`; if absent, derived from tick min/max |

Each contract tick is `{value, label, pixel}`; `pixel` (when complete) is an
authoritative calibration anchor.

## Series

`series`/`curves`/`data_series`: list of objects or dict `name->spec`.
`name`/`label`/`id`; `color`/`colour`/`rgb`/`hex` (`#hex`, `rgb()`, `[r,g,b]`,
CSS name); `type`/`kind`/`chart_type` -> `line` (default) or `bar`/`column`/
`histogram`/`stick`. Contract series carry `name`, `color`, `hex`, `kind`.

## Other

`case_id`/`id`/`case`; `title`; `output_contract` (object/list of names/list of
`{name,path}`) mirrored into `result.json.output_contract`.

## Minimal example

```json
{
  "case_id": "demo",
  "x_axis": {"name": "Wavelength (nm)", "type": "linear", "ticks": [400,500,600,700], "range": [400,700]},
  "y_axis": {"name": "Absorbance", "type": "linear", "ticks": [0,0.5,1.0], "range": [0,1]},
  "series": [{"name": "peakA", "color": "#009688", "type": "line"}],
  "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}
}
```
