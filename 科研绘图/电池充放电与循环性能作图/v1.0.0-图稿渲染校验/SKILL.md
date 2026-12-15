---
name: battery-figure-forge
description: >
  Render a publication-ready battery charge-discharge and cycling-performance
  figure from a cycler CSV plus a JSON spec, then prove the drawn SVG matches
  the computed table by independent read-back. Use when the deliverable is the
  vector figure itself: exact target width, three measured panels (voltage
  profiles, cycling capacity with Coulombic efficiency, capacity retention),
  unit-correct axis labels, legends mapped to the drawn series, a key-values
  card, gap-preserving missing-cycle handling and a verification report. Handles
  English/Chinese column aliases, Ah/mAh/uAh and mAh/g capacity units, mg/g/ug
  active mass, reset/lifetime/incremental counters and current-time integration.
  Do NOT use it for provenance-audit-only reports, XRD/microscopy/statistical
  charts, proprietary binary cycler formats, or multi-cell comparison figures;
  it makes no claim about the cause of degradation.
---

# Battery figure forge

The skill directory is `battery-figure-forge`, the same as `name`. The
evaluator installs it at `/skills/weekly-skill`; the submission landing path is
`/app/submission/SKILL.md`. `$SKILL` below means that directory, falling back
to the directory of this file.

## Do this first (one command)

```bash
SKILL=${SKILL_DIR:-/skills/weekly-skill}
python3 "$SKILL/scripts/plot_cycles.py" <data.csv> <requirements.json> /app/output
python3 "$SKILL/scripts/verify_figure.py" /app/output
```

If the file names are not resolved yet, inspect `/input` and pass the real
paths; with no arguments the script searches `/input` for a CSV and a
requirements/case JSON. An explicitly named but missing input is an error, not a
reason to use another file. The root wrapper `plot_cycles.py` forwards to the
same implementation. The main run already performs the read-back verification;
the second command is the standalone, readable proof.

## Runtime contract

| Item | Contract |
| --- | --- |
| Input | `/input/case.json` and `/input/task.md`; the CSV and requirements JSON they name |
| Work directory | `/app/work` |
| Output directory | `/app/output` |
| Required outputs | `figure.svg` and `result.json` |
| Result metadata | `case_id` and every field named by the case `output_contract`, at the top level and under `output_contract` |
| Status | `success`, `partial` or `blocked`; a failed read-back lowers a success/partial to `partial` with the failed check names |
| Missing data | never interpolated; gaps stay gaps |

The main script writes `figure.svg`, `result.json`, `cycle_metrics.csv`,
`summary.json`, `caption.txt`, `render_spec.json`, `figure_manifest.json`,
`verify_report.json`, `data_notes.json`, `step_ledger.csv` and `notes.md`.
It is standard-library Python 3 only (no pandas, scipy or matplotlib).

## The render pipeline

1. **Normalise the spec.** Read the CSV and the requirements/case JSON; resolve
   the column roles, active mass, capacity branch/basis, counter semantics,
   retention reference, CE numerator/denominator, target/profile cycles and the
   figure width (px/mm/cm/in, or a bare number whose inferred unit is recorded).
2. **Reconstruct the table once.** Identify charge/discharge/rest steps and
   cycles with the evidence hierarchy in `references/config-and-data.md`; handle
   reset, lifetime, incremental and current-integration counters; split a
   summary row carrying both branch columns; compute per-cycle capacities,
   specific capacities, CE and retention. Missing capacity/voltage rows, absent
   cycles and incomplete branches are counted and kept as gaps.
3. **Build a render model.** The layout receives only the computed cycles,
   selected profile branches, labels and settings; it never re-reads the CSV.
   This separation is what makes the verification meaningful.
4. **Render with `svg_engine.py`.** A four-cell figure: (a) charge-discharge
   profiles, (b) cycling capacity + CE, (c) capacity retention, (d) a key-values
   card. Colors encode charge/discharge; dash patterns encode selected cycle;
   gaps are not bridged; the target cycle and retention reference are annotated;
   the SVG keeps real `<text>` elements and contains no raster `<image>`.
5. **Verify by read-back with `verify_figure.py`.** The verifier re-opens
   `figure.svg`, parses it as XML, checks the width, viewBox, panel titles, axis
   labels, no-image rule, placeholder absence, finite in-canvas polylines,
   capacity/CE/retention series counts against the result table, profile series
   against result cycles, and the target/reference/missing-gap annotations. It
   writes `verify_report.json`. If it fails, the main script does not call the
   run a success.
6. **Fill the contract.** Every `output_contract` field is mapped to a computed
   value or a real artifact; an unknown field stays `null` with a reason in
   `contract_map`. `result.json` contains `case_id` and the final status.

Detailed layout rules are in `references/render-spec.md`; the independent checks
are in `references/verification.md`; data/units/counter rules are in
`references/config-and-data.md`.

## Hard rules

- The width attribute must equal the requested figure width; the 2x2 layout is
  used for wide canvases and a readable stacked layout for narrow ones.
- The drawn capacity series must be exactly the configured capacity branch in
  the configured basis; CE and retention must use the configured definitions and
  reference cycle. A missing branch or non-positive denominator stays null.
- Never interpolate a missing cycle, metric or voltage row; never bridge a gap.
- Never claim the figure is verified unless `verify_report.json` says
  `passed: true`. A verification failure is recorded, not hidden.
- Never put credentials, tokens or invented scores in the bundle or output.
- A `blocked` run still writes a minimal figure, `result.json` and a failed
  verification record explaining why no measured figure exists.

## Verify before finishing

```bash
python3 "$SKILL/scripts/selftest.py"
```

The self-test uses temporary directories and prints
`ALL battery-figure-forge SELFTESTS PASSED (6/6)`. It includes a tamper test:
changing the SVG width is caught by the independent verifier.

Also inspect `verify_report.json` and `figure_manifest.json`:
- `passed` true and `failed` empty;
- `capacity_series_points`, `ce_series_points`, `retention_series_points`
  agree with the result table;
- `width` equals the requested attribute;
- expected panel titles and unit labels are present.

## Limits and failure modes

- One cell per CSV; a multi-cell export must be split per cell.
- No proprietary binary formats, no PDF/image parsing, no PNG by default.
- If the cycle role or capacity/current-time roles cannot be identified, the run
  is `blocked`; it still produces the minimal figure and result.
- If the verifier fails, inspect `failed` and the check details, fix the spec or
  input, and rerun; do not hand-edit `figure.svg` to silence a failed check.
- The figure reports the measured record; it does not explain degradation or
  rank materials scientifically.
