---
name: curve-svg-render-contract
description: Recover curve/bar data and an editable SVG from a figure image plus meta.json, then audit the result against an explicit render contract. Use when a task asks for editable scientific figure reconstruction, vector redraw, SVG editability/style audit, or data↔vector round-trip verification, including black/gray series, in-plot legends, open axes, log or fraction y axes, bars, markers and a case output contract.
---

# Curve SVG render contract (direction B: contract + audit)

This direction treats the redraw as a **contract**, not just an image. It
measures the source plot, recovers the data table, writes a clean editable
SVG, states exactly what the SVG is expected to contain in
`render_contract.json`, and then re-parses the SVG in an independent audit to
check editability, style correspondence and geometry→data round-trip.

## Run this first (one command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/digitize.py"
```

`digitize.py` is the contest-fixed entry; it forwards to `recover.py`, the
implementation. The script auto-discovers the inputs under `/input` and writes
the result to `/app/output`. The submission landing path is `/app/submission/SKILL.md`.
It also accepts three positional arguments — image path, `meta.json` path,
output directory — for the contest-fixed CLI, e.g.:

```bash
python3 "$SKILL/digitize.py" /input/figure.png /input/meta.json /app/output
```

## Runtime contract

| item | location |
| --- | --- |
| inputs | `/input` (image, `meta.json`, optional `case.json`/`task.md`) |
| working area | `/app/work` |
| outputs | `/app/output` |
| submission landing | `/app/submission/SKILL.md` |
| installed skill | `/skills/weekly-skill` |

Outputs:

- `data.csv` — `series,x,y`; one row per recovered sample. For a line,
  `(x, y)` is the recovered centreline; for a vertical bar, `x` is the bar
  centre and `y` is the bar top value.
- `figure.svg` — editable vector redraw, real `<text>` plus vector
  `<polyline>`/`<rect>` objects, grouped by series (`data-series`).
- `result.json` — `case_id`, `status`, and every output-contract field at the
  top level with its declared value. Extra top-level fields name
  `render_contract.json` and `audit.json`.
- `render_contract.json` — the expected canvas, plot area, axis labels/types/
  ranges/ticks, series names/colours/kinds/counts, legend entries, present
  spines, grid, title and editability expectations.
- `audit.json` — independent E/S/R audit report:
  - **E** editability: no `<image>`, base64 or foreignObject; real text;
    every series has a vector object;
  - **S** style: tick values and labels, axis labels, legend entries, series
    colours, spines, grid and title match the contract;
  - **R** round-trip: SVG geometry is mapped back through the contract's plot
    area and axis ranges and compared with `data.csv`.
- `metrology.json`, `run.log` — measurement evidence and run record.

## Input discovery and the output contract

1. Read `/input/case.json` (or the task's case/meta file) first. Its
   `case_id` wins. Its `output_contract` wins over `meta.json`. The contract
   may be a dict, a list, or named entries.
2. Otherwise read `meta.json`: axes, scale/type, ticks, axis names, series
   names/colours/chart type, title. Both `x_axis`/`y_axis` and
   `axes.x`/`axes.y` shapes are accepted; colours may be hex, RGB or names.
3. Every contract field must be mirrored at the **top level** of
   `result.json` with its declared value; path fields keep the declared
   relative string. The nested `output_contract` mirrors the values. The
   default contract, when none is supplied, is `data.csv` and `figure.svg`.
4. A failed render audit downgrades an otherwise successful measurement to
   `partial`; the concrete issues are written to `uncertainty` and
   `audit.json`.

## Measurement

The measurement layer handles real-plot failure modes:

- frame detection from neutral ink and long-run extents, so a coloured curve
  crossing a spine does not break the box; open axes (no top/right spine) are
  normal;
- calibration from outward/inward ticks, gridlines, meta pixel anchors and
  frame edges; linear, log and frame-fraction y axes; major ticks preferred
  over minor; range-consistency and a general subset search for a hidden
  edge tick; meta `range` used exactly when present, otherwise the inferred
  range is expanded to include declared ticks;
- colour alpha plus a white→colour residual test, so neutral titles/labels
  do not become coloured series; black and gray series are separated with
  tight cores and anti-aliased edge suppression; light-gray gridlines are
  removed without erasing a mid-gray series;
- in-plot legend detection from small horizontal/bar swatches with text
  evidence (single-letter labels included), swatch area preferred over its
  glyphs, and data fragments without text evidence rejected; the legend box
  is removed before tracking;
- per-column line centre tracking with gap filling, markers/dashed lines,
  and vertical bar-run extraction with the calibrated baseline; grouped and
  black bars, log y and negative y limits are supported.

## Audit is part of the answer

After rendering, `audit.json` is produced by parsing the SVG again (not by
reading the extraction masks). The final status is `success` only when both
axes reach at least medium confidence, every series has enough support, and
the audit verdict is `pass`. Otherwise `status` is `partial` and the audit
issues are included. Do not report a pass without checking `audit.json`.

## Verify before finishing

```bash
python3 -c "import json; a=json.load(open('/app/output/audit.json')); r=json.load(open('/app/output/result.json')); print(a['verdict'], a['roundtrip']['pass'], r['status'], r['case_id'])"
```

Check that every contract key is at the top level of `result.json` with the
declared value, that `audit.json` has `verdict: pass`, that the round-trip
passes, that all series named in the meta have rows in `data.csv`, and that
`figure.svg` has no `<image>` or base64.

## Self-test (optional, no network)

```bash
python3 "$SKILL/scripts/audit_selftest.py"
```

It renders seven **SYNTHETIC** Pillow fixtures (not official cases), runs the
real CLI, and checks the data/contract plus the render contract and E/S/R
audit. It exits 0 when all checks pass.

## References

- `references/INPUT_CONTRACT.md` — input shapes and top-level contract.
- `references/RENDER_CONTRACT.md` — fields of render_contract.json.
- `references/AUDIT.md` — E/S/R audit definitions and pass conditions.
- `references/LIMITS.md` — scope and honest failure modes.
- `references/VALIDATION.md` — local synthetic evidence.
- `examples/README.md` — the synthetic fixture generator.
- `SUBMISSION.md` — 好任务 / 好作品 / 好效果.

Runtime dependencies: Python 3, `numpy`, `Pillow`. Matplotlib, pandas and
scipy are not used. Version 1.1.0.
