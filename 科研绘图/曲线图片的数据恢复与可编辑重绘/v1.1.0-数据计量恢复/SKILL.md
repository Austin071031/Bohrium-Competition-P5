---
name: curve-data-metrology
description: Recover editable data tables and a clean vector SVG from a 2-D curve or vertical-bar figure image plus meta.json. Use when a task asks for curve digitization, data extraction, or editable scientific figure reconstruction from an image, including black/gray series, in-plot legends, open axes, log or frame-fraction y axes, bars, markers, and a case output contract.
---

# Curve data metrology (direction A: data-measurement recovery)

Turn a raster curve/bar figure into **editable data + editable vector**. The
skill measures the plot frame and ticks, separates series by colour and
geometry, recovers the centreline or bar tops in data units, and redraws the
figure as real SVG text and vector primitives. No raster image is embedded.

## Run this first (one command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/digitize.py"
```

The script auto-discovers the inputs under `/input` and writes the result to
`/app/output`. The submission landing path is `/app/submission/SKILL.md`.
It also accepts three positional arguments — image path, `meta.json` path,
output directory — for the contest-fixed CLI, e.g.:

```bash
python3 "$SKILL/digitize.py" /input/figure.png /input/meta.json /app/output
```

The zero-argument form is the normal run. It does not depend on an
agent filling in placeholders, and it does not need network access.

## Runtime contract

| item | location |
| --- | --- |
| inputs | `/input` (image, `meta.json`, optional `case.json`/`task.md`) |
| working area | `/app/work` |
| outputs | `/app/output` |
| submission landing | `/app/submission/SKILL.md` |
| installed skill | `/skills/weekly-skill` |

Required output files:

- `data.csv` — columns `series,x,y`; one row per recovered sample. For a line,
  `(x, y)` is the recovered centreline in data units. For a vertical bar,
  `x` is the bar centre and `y` is the bar top value.
- `figure.svg` — an editable vector redraw with real `<text>` and
  `<polyline>`/`<rect>` objects, grouped by series (`data-series`).
- `result.json` — `case_id`, `status`, and **every output-contract field at
  the top level with its declared value**.
- `metrology.json` and `run.log` — the measurement evidence and run record.

Also written: `output_contract` (nested values), `outputs` (absolute
artifact paths), `summary` (axes, calibration, per-series validation),
`uncertainty`, and `run`.

## Input discovery and the output contract

1. Read `/input/case.json` (or the task's case/meta file) first. If it has a
   `case_id`, that value is used. Its `output_contract` wins over `meta.json`.
   The contract may be a dict, a list, or named entries.
2. Otherwise read `meta.json`: axes, scale/type, ticks, axis names, series
   names/colours/chart type, title. Both `x_axis`/`y_axis` and
   `axes.x`/`axes.y` shapes are accepted; colours may be hex, RGB or names.
3. `case_id` and all contract fields must survive into `result.json` at the
   **top level**. Path fields keep the declared relative string (for example
   `data.csv`); the artifact is copied to the declared path when it differs
   from the fixed filename. The nested `output_contract` mirrors the values.
4. The default contract, when none is supplied, is `data.csv` and
   `figure.svg`.

## What the measurement does

- **Frame**: finds the left/bottom spines from neutral dark ink and long-run
  extents, so a coloured curve crossing a spine does not break the frame.
  Top/right spines are drawn only when actually present. Open axes are normal.
- **Calibration**: uses frame edges, tick positions, gridlines and, when the
  meta gives pixel positions, those positions. Log, linear and
  frame-fraction y axes are supported. Major ticks are preferred over minor
  ticks by length, while the declared tick range constrains the pairing;
  a hidden edge tick is recovered from a contiguous subset.
- **Series**: colour alpha plus a white-to-colour residual test rejects
  neutral titles/axes/labels from coloured masks. Black and gray series are
  separated by tight cores and anti-aliased edge suppression. Legend swatches
  are located from small horizontal/bar-shaped components with text evidence
  and removed before tracking. Gridlines are removed from the data mask.
- **Lines and bars**: per-column centroid tracking for lines (gap filling,
  dashed lines and markers allowed); per-column vertical-run extraction for
  vertical bars, with the baseline read from the calibrated y axis.
- **SVG**: the same calibrated axes, declared tick labels, axis names, title,
  legend entries/colours, detected grid and present spines are redrawn with
  editable text and vector objects. Series colours and data are carried over
  from the measured table. No `<image>`, base64, or foreignObject is emitted.

## Honest status

`status` is `success` only when both axes have high/medium calibration
confidence, every series has enough recovered support, and the mask/column
coverage checks pass. Otherwise the status is `partial` and `uncertainty`
lists the concrete reasons. A partial answer is preferred to a fabricated
success. If no series or no image is found, the script still writes the
contract fields and an empty, explicitly partial result.

## Verify before finishing

```bash
python3 -c "import json; r=json.load(open('/app/output/result.json')); print(r['status'], r['case_id'], r['summary']['data_rows'])"
```

Check that each contract key is at the top level of `result.json` with the
declared value, that every series named in the meta has rows in `data.csv`,
that `figure.svg` contains no `<image>` or base64, and that axis labels,
legend names, tick labels and colours in the SVG match the meta.

## Self-test (optional, no network)

```bash
python3 "$SKILL/scripts/selftest.py"
```

It renders seven **SYNTHETIC** Pillow fixtures (not official cases) covering
black/gray series, an in-plot legend, open axes, no axis range, log and
fraction y axes, grouped bars, JPG, and a case.json contract; runs the real
CLI on each; and checks contract fields, fidelity against an independent
truth, and SVG editability/style. It exits 0 when all checks pass.

## References

- `references/INPUT_CONTRACT.md` — input shapes and output-contract handling.
- `references/METHOD.md` — calibration, masks, legend, bars and validation.
- `references/LIMITS.md` — scope and honest failure modes.
- `references/VALIDATION.md` — local synthetic test matrix and measured errors.
- `examples/README.md` — the synthetic fixture generator.
- `SUBMISSION.md` — 好任务 / 好作品 / 好效果 and evidence.

Runtime dependencies: Python 3, `numpy`, `Pillow`. Matplotlib, pandas and
scipy are not used. Version 1.1.0.
