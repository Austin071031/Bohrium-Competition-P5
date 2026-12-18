# curve-svg-render-contract · v1.1.0

Direction B of the curve-figure task: recover the data **and** make the SVG
redraw a testable contract.

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/digitize.py"
```

`digitize.py` is the contest-fixed entry and forwards to `recover.py`.
Inputs are auto-discovered under `/input`; outputs go to `/app/output`.

## Outputs

- `data.csv` — `series,x,y`.
- `figure.svg` — editable text and vector objects, no embedded raster.
- `result.json` — `case_id`, `status`, all output-contract fields at the top
  level with declared values.
- `render_contract.json` — the expected canvas/plot area, axes, ticks,
  series, legend, spines, grid, title and editability expectations.
- `audit.json` — independent **E**ditability, **S**tyle, **R**ound-trip
  audit; `verdict` is pass/fail with concrete issues.
- `metrology.json`, `run.log`.

`status` is `success` only if the measurement is strong and the audit passes.
A failed audit is downgraded to `partial`, with the issues in `uncertainty`.

## Difference from direction A

A's deliverable is the data-measurement recovery. B additionally writes an
explicit render contract and re-parses the SVG to audit it: real text (not
paths), no raster/base64/foreignObject, every series a vector group, tick
values/labels/axis names/legend entries/colours/spines/grid/title matching the
contract, and geometry mapped back to data and compared with `data.csv`.
The skill tree is independent and shares no files with A.

## Local check

```bash
python3 "$SKILL/scripts/audit_selftest.py"
```

Seven synthetic Pillow fixtures; 163 checks; 22-case Matplotlib-style
regression also passed (see `references/VALIDATION.md`). No official hidden
case is claimed.
