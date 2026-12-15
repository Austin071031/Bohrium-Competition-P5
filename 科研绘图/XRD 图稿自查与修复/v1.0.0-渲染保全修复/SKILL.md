---
name: xrd-render-guard-repair
description: >
  Repair agreed two-panel XRD figure packages with byte-level preservation
  proofs and a PNG export consistency gate: wrong peak labels, sample
  names, PDF card numbers, legend colours, axis ticks. Use when asked to
  self-check or fix an XRD figure package (figure.svg + figure.png +
  data.json + tools/svg2png.py), to run fix_figure.py <package_dir>
  <output_dir>, or to produce repaired figure.svg / figure.png /
  issues.json / result.json with preservation and SVG-PNG consistency
  evidence.
---

# XRD Render-Guard Repair

Document-first repair engineering: inventory every SVG element, verify by
template role against `data.json`, splice confirmed change orders at exact
byte ranges, then PROVE (1) nothing else changed, (2) the re-exported PNG
really depicts the repaired SVG, (3) the change log equals the real diff.
Curve point data is never editable.

## Runtime contract

- Input package: `/input` (`figure.svg`, `data.json`, optional `figure.png`,
  `tools/svg2png.py`). Work: `/app/work`. Output: `/app/output`.
- Outputs: `figure.svg`, `figure.png`, `issues.json`, `result.json`
  (`case_id`, all `output_contract` fields, honest `status`).
- Entry point (contest-fixed CLI): `fix_figure.py <package_dir> <output_dir>`.

## Run it (do this first)

```bash
SKILL_DIR="$(cd "$(dirname "<path to this SKILL.md>")" && pwd)"
mkdir -p /app/work /app/output
python3 "$SKILL_DIR/fix_figure.py" /input /app/output
```

Verify afterwards, in order:

1. `result.json` parses; note `status`, `case_id`, `export_consistent`,
   `preservation_ok`, `reconciliation_ok`.
2. All four deliverables exist and are non-empty.
3. `issues.json.preservation.violations == []` and
   `curve_geometry_identical == true`; `reconciliation.ok == true`;
   `export_gate.pass == true` (g1 decode, g2 aspect, g3 byte-deterministic
   re-export, g4 curve-trace coverage ≥ 0.90, g5 swatch colour match).
4. Any failed proof ⇒ deliver as `partial` with the measurements; never
   silence a gate.

## Decision rules (do not override)

1. Roles come from geometry + content (axis lines define panels; stacked
   and side-by-side layouts both work). Ids are used when present, never
   required.
2. Axis calibration is robust: a wrong tick label is dropped as an outlier
   and adjudicated, not allowed to skew the 2θ→px map.
3. Curve↔sample binding by resampled pattern correlation in 2θ space
   (r > 0.80). Peak labels are y-anchored to their own curve and assigned
   globally uniquely — samples in one panel never steal each other's labels.
4. Legend identity is anchored by the legend TEXT (sample name); the swatch
   colour is checked against the declared colour, else the bound curve's
   stroke. A curve stroke changes only when data.json declares its colour.
5. Only confirmed differences become change orders; uncertain cases are
   reported-only. Stick-position edits need calibration residual < 0.5 px
   and deviation > 0.5°.
6. Edits are byte splices: text character data, named style attributes,
   gated stick x pairs. Forbidden: curve points/d, transforms, viewBox,
   element addition/removal/reordering, fonts, layout moves.
7. PNG comes from the package's own `tools/svg2png.py` (CLI probed from its
   argparse source). Stdlib fallback raster is disclosed and forces
   `partial` (text is not rasterised by the fallback).
8. Missing/unparseable inputs ⇒ untouched figure + `partial` + reason,
   exit 0. No fabricated orders, no fabricated proofs.

## If the script cannot run (fallback, still honest)

Inventory manually: list every `<text>`/`<polyline>`/`<line>` with its
position; classify roles; compare against data.json; edit ONLY wrong
character data or declared colours, keeping every other byte identical;
re-export with `python3 /input/tools/svg2png.py <repaired.svg> <png>` (read
its source for the CLI); verify the PNG depicts the SVG (decode, aspect,
curve ink); write `issues.json` (orders + preservation + gate +
reconciliation) and `result.json`. Details:
[references/CONTRACT.md](references/CONTRACT.md),
[references/PRESERVATION.md](references/PRESERVATION.md),
[references/EXPORT.md](references/EXPORT.md).

## Self-check fixtures (SYNTHETIC, not official cases)

```bash
python3 "$SKILL_DIR/fix_figure.py" "$SKILL_DIR/examples/synthetic" /app/work/syn-out
python3 "$SKILL_DIR/scripts/selftest.py"   # 33 checks incl. gate sensitivity
```

`examples/synthetic`: single-column stacked panels, LiFePO4/FePO4, 5
injected defects (numeric peak label, duplicated sample name, PDF number,
legend colour, axis tick) listed in `expected_issues.json`.
`examples/clean`: zero-defect control, must stay byte-identical.

## Limits

Agreed two-panel XRD template only; no phase identification or new
materials conclusions. Gate g4/g5 are sampled measurements, not pixel
exhaustive proofs. Fallback raster omits text. Dense overlapping labels
beyond the 14 px binding window are reported, not guessed.
