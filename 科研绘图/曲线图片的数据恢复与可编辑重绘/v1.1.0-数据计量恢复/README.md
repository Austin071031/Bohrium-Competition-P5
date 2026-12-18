# curve-data-metrology · v1.1.0

A portable skill that turns a 2-D curve or vertical-bar figure (PNG/JPG) plus
`meta.json` into an editable data table and a clean, editable SVG.

## Quick start

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/digitize.py"
```

Inputs are discovered under `/input`; outputs go to `/app/output`:
`data.csv`, `figure.svg`, `result.json`, `metrology.json`, `run.log`.
The script also accepts three positional arguments: image, meta.json,
output directory.

## Why this version

v1.1.0 replaces the v1.0.0 synthetic-only logic with measurements that hold
on real Matplotlib-style plots:

- black/gray data are no longer mistaken for axis ink; anti-aliased edges of
  a darker gray series are removed from a lighter gray series;
- an in-plot legend (swatch + text, including single-letter labels) is found
  and removed before tracking, without treating a data fragment as a legend;
- open axes (no top/right spine), no axis range in meta, log y, frame-fraction
  y, inward ticks, minor ticks, wide limits and hidden edge ticks are handled;
- grouped bars, bar colours, baseline, JPG compression, markers and dashed
  lines are supported;
- `case.json` `case_id` and `output_contract` are read first, and every
  contract field is written at the top level of `result.json` with its
  declared value (not only in a nested object);
- the first command in `SKILL.md` is directly runnable, with no placeholders.

## Files

- `SKILL.md` — the operational instructions.
- `digitize.py` — zero-argument auto-discovery and fixed three-argument CLI.
- `scripts/` — input/spec parsing, frame/tick/colour measurement, SVG
  rendering, output-contract writing, synthetic fixture generator and selftest.
- `references/` — input contract, method, limits, local validation.
- `examples/` — how to regenerate the SYNTHETIC fixtures (no binary files are
  shipped).
- `SUBMISSION.md` — 好任务 / 好作品 / 好效果.

Runtime: Python 3, `numpy`, `Pillow`. No network, no matplotlib/scipy/pandas.

## Local check

```bash
python3 "$SKILL/scripts/selftest.py"
```

Generates seven synthetic Pillow cases in a temporary directory and runs the
real CLI on each (114 checks). The local 22-case Matplotlib-style regression
also passed 22/22, worst data NRMSE 0.56% of axis span; see
`references/VALIDATION.md`. These are synthetic tests, not official hidden
cases.
