---
name: xrd-data-truth-audit
description: >
  Audit and repair agreed two-panel XRD figure packages against their
  data.json ground truth: wrong peak (hkl/2theta) labels, swapped sample
  names, wrong PDF standard-card numbers, legend colours that disagree with
  curves. Use when asked to self-check or fix an XRD figure package
  (figure.svg + figure.png + data.json + tools/svg2png.py), to run
  fix_figure.py <package_dir> <output_dir>, or to produce repaired
  figure.svg / figure.png / issues.json / result.json for XRD artwork.
---

# XRD Data-Truth Audit

Expectation-first audit: `data.json` is the only ground truth. Every repair
must cite it. Correct elements are never touched; curve point data is NEVER
modified.

## Runtime contract

- Input package: `/input` (contains `figure.svg`, `data.json`, optionally
  `figure.png` and `tools/svg2png.py`). Work dir: `/app/work`. Output:
  `/app/output`.
- Required outputs in `/app/output`: `figure.svg` (repaired), `figure.png`
  (re-exported from the repaired SVG), `issues.json` (per-element evidence
  ledger), `result.json` (unified contract: `case_id`, all `output_contract`
  fields, honest `status`).
- Entry point (contest-fixed CLI): `fix_figure.py <package_dir> <output_dir>`.

## Run it (do this first)

```bash
SKILL_DIR="$(cd "$(dirname "<path to this SKILL.md>")" && pwd)"
mkdir -p /app/work /app/output
python3 "$SKILL_DIR/fix_figure.py" /input /app/output
```

Then verify, in order:

1. `/app/output/result.json` exists and parses; note `status` and `case_id`.
2. `figure.svg`, `figure.png`, `issues.json` all exist and are non-empty.
3. `issues.json.preservation.violations` is empty and
   `curve_geometry_identical` is true. If not, do NOT deliver the figure as
   repaired: report `partial` with the violations.
4. `result.json.status == "success"` only when every mismatch was fixed,
   preservation holds, and the PNG came from the package's own
   `tools/svg2png.py` (check `issues.json.export.exporter`).

If the package is mounted elsewhere, pass that directory instead of `/input`;
the script is path-agnostic. Never invent a `case_id`: it comes from
`data.json` (`case_id`/`id`) or the package directory name.

## What the pipeline decides (rules you must not override)

1. Compile `data.json` into expectation slots (samples, peaks, cards, legend
   colours, ticks, axis titles) with JSON-pointer citations — schema aliases
   are tolerated, see [references/DATA_SCHEMA.md](references/DATA_SCHEMA.md).
2. Bind each expectation to a figure element by geometry + content
   (axis calibration from tick labels; curve↔sample by pattern correlation;
   peak labels by nearest-pair assignment). Binding evidence is recorded.
3. Adjudicate: `ok` / `mismatch` / `missing` / `ambiguous`. Only unambiguous
   `mismatch` verdicts are repaired, by minimal byte-range splices of text
   content or declared style attributes. `missing`/`ambiguous` are reported,
   never guessed. Verdict classes: [references/EVIDENCE.md](references/EVIDENCE.md).
4. Colour rule: expected legend colour = data.json declared colour, else the
   bound curve's stroke. A curve's stroke is changed ONLY when data.json
   declares its colour and the curve deviates; points are never touched.
5. Re-export PNG with the package's `tools/svg2png.py` (CLI auto-detected).
   Internal fallback is used only if the tool fails, and is disclosed in
   `result.json.uncertainty`.
6. Honesty: missing/unparseable inputs → untouched figure + `status=partial`
   + reason, exit code 0. No fabricated issues, no fabricated repairs.

## If the script cannot run (fallback, still honest)

Do the audit manually with the same rules: read `data.json`; list every
`<text>` in `figure.svg`; compare peak labels, sample names, PDF numbers,
legend colours against it; edit ONLY the wrong character data (keep all
attributes, all curve `points`/`d`, all transforms byte-identical); run
`python3 /input/tools/svg2png.py <repaired.svg> <figure.png>` (read the tool
source for its CLI first); write `issues.json` (element, found, expected,
data.json pointer, action) and `result.json` (`case_id`, `output_contract`
fields, `status: partial` if anything is unverified). Contract details:
[references/CONTRACT.md](references/CONTRACT.md).

## Self-check fixture (SYNTHETIC, not an official case)

```bash
python3 "$SKILL_DIR/fix_figure.py" "$SKILL_DIR/examples/synthetic" /app/work/syn-out
python3 "$SKILL_DIR/scripts/selftest.py"   # 23 checks incl. alias-schema tolerance
```

`examples/synthetic` has 5 injected annotation defects (listed in its
`expected_issues.json`); `examples/clean` must yield zero issues and a
byte-identical SVG.

## Limits

Agreed two-panel XRD template only. No phase identification, no crystal
structure analysis, no new materials conclusions. Stick-position repairs are
gated on high-confidence calibration; otherwise reported only.
