# Input and top-level output contract

The skill looks under `/input` (or the directory of the supplied meta file).

## Inputs

- image: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`;
- `meta.json` or another JSON with axis/series fields;
- optional `case.json` / `task.md` / `task.json` / `contract.json` / `requirements.json`.

`case.json` is preferred for `case_id` and `output_contract`; otherwise
`meta.json` supplies them; the last fallback for the id is the input directory
name. A contract may be a dict, a list, or named entries such as
`{"name": "data", "value": "data.csv"}`; dict entries may carry `type`,
`required`, `value`/`default`.

Typical meta:

```json
{
  "case_id": "case-001",
  "title": "Example",
  "x_axis": {"name": "Time (s)", "type": "linear",
             "ticks": [0, 2, 4, 6, 8, 10], "range": [0, 10]},
  "y_axis": {"name": "Signal", "type": "log",
             "ticks": [1, 10, 100, 1000]},
  "series": [{"name": "control", "color": "#000000", "type": "line"},
             {"name": "treated", "color": "#1f77b4", "type": "line"}],
  "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}
}
```

Accepted aliases: `x_axis`/`xAxis`/`x`/`axes.x`, `name`/`label`,
`type`/`scale`/`kind`, `range`/`limits`/`lim`, `series`/`datasets`. Axis
type may be linear, log/log10, or a frame-fraction spelling (`fraction`,
`ratio`, `proportion`, `percent`, `relative`, `frame_fraction`). A tick may be
a number, a numeric string, or an object with `value`/`val`/`tick`/`label`,
optionally with `pixel`/`pos`/`px`/`position` for a pixel anchor. Series
colour may be hex, an RGB list or a CSS name; chart type may be line or bar.

## Output contract

Every declared contract field is written at the **top level of result.json**
with its declared value. A path field keeps the declared relative string and
the artifact is copied to that path if it is not one of the fixed names. The
nested `output_contract` mirrors the values. With no contract, use
`data.csv` and `figure.svg`.

```json
{
  "case_id": "case-001",
  "status": "success",
  "data.csv": "data.csv",
  "figure.svg": "figure.svg",
  "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"},
  "outputs": {"data.csv": "/app/output/data.csv", "figure.svg": "/app/output/figure.svg",
              "render_contract.json": "/app/output/render_contract.json",
              "audit.json": "/app/output/audit.json"},
  "render_contract": "render_contract.json",
  "audit": "audit.json",
  "summary": {"data_rows": 803, "series_names": ["control", "treated"]},
  "uncertainty": [],
  "run": {"script": "digitize.py", "exit_code": 0}
}
```

`status` is `success` or `partial`. `data.csv` has header `series,x,y`.
`metrology.json` carries box/calibration/masks/validation; `run.log` records
the actual paths and decisions.
