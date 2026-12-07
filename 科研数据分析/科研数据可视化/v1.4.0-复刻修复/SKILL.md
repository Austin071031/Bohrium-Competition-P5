---
name: scientific-data-visualization
description: >
  Turn a provided scientific data table (CSV/TSV, or a SQLite database or SQL
  text export named in the case materials) into a publication-ready figure plus
  plotting code, caption, data summary, an element-by-element consistency
  manifest and an independent recheck script, all recorded in
  /app/output/result.json. Use when the task is scientific data visualization:
  chart selection, encoding choice, axis handling, annotation, readability, or
  publication-grade export. Do NOT use it for experiment design, statistical
  testing, image retouching, or any case whose materials contain no readable
  table. First tool call: resolve $SKILL (prefer /skills/weekly-skill, else the
  directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py". The
  pipeline classifies the data, applies bounded mechanical preparation only (no
  imputation, no invented statistics), draws the figure, verifies every plotted
  element against the source, prefills the case output_contract, and writes a
  recomputation manifest for every drawn element.
---

# Scientific data visualization

The skill directory name is `scientific-data-visualization`, the same as
`name` above. The evaluator installs this skill at `/skills/weekly-skill`;
the submission landing path is `/app/submission/SKILL.md`. `$SKILL` means
that directory; fall back to the directory of this file.

## When to use it, and when not to

Use it when the case gives a readable data table and asks for a figure: chart
choice, encoding, axis handling, annotation, readability or publication-grade
export.

Do not use it when the case asks for experiment design, statistical inference,
significance testing, image retouching, or prose writing — and do not use it when
the materials contain no readable table. In that last case the pipeline still
runs, writes `result.json` with `status: partial` and says exactly what is
missing; it never draws a figure with no source.

## Do this first (single run command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"   # or the directory of this SKILL.md
python3 "$SKILL/scripts/run.py"
```

With no arguments the script reads `/input/case.json` and `/input/task.md`,
works under `/app/work`, and writes all results under `/app/output`. If
`/input` is absent (local testing) it uses `examples/minimal`. You can also
pass `--input DIR --work DIR --output DIR`. Exit code 0 means a result.json
was written; it does not by itself mean status=success.

Run it once. Its exit code, `result.json` and `element_manifest.json` are the
evidence for everything you report; do not re-derive numbers by hand.

## What the pipeline does (five responsibilities)

1. **Classify.** Read `case.json` (`case_id`, material roles,
   `output_contract`) and `task.md`. Locate the data material among
   `materials` entries: CSV/TSV (BOM, delimiter and encoding detected, including
   UTF-16 by byte-order mark) or a SQLite database / SQL text export (table
   listing, first analytic table chosen, query and row count logged). Infer each
   column's type: numeric continuous, integer/discrete, unordered categorical,
   ordered categorical, datetime, identifier, or constant. Detect wide vs long
   shape, missing counts, duplicate rows, and category cardinality.
2. **Bounded mechanical preparation only.** Type coercion, date parsing,
   stripping whitespace, removing exact duplicate rows with a logged row
   list. Missing values are counted and reported, never imputed. Outliers
   are reported by descriptive statistics, never deleted. No population
   statistics are inferred; only descriptive numbers come from the data.
3. **Draw the figure.** Chart choice follows the data structure and the
   task purpose (trend/time → line, group comparison of unordered
   categories → bar with baseline at zero, distribution → histogram or
   boxplot, relationship → scatter, composition → stacked bar; pie is recorded
   as *not recommended* for unordered multi-category comparisons). Encoding uses
   a color-blind-safe palette (Okabe–Ito) and grayscale-distinguishable line
   styles. Axes carry label + unit guesses from the data dictionary or column
   name, ticks are never truncated for bars, log axes are labelled explicitly. A
   CJK-capable font is selected when present. Export: PNG at 300 dpi, plus PDF
   and SVG vectors.
4. **Verify the delivery.** For every plotted series the script recomputes
   n, mean, sd, min, max from the source file and compares them with the
   values written into the summary and the caption; it checks the figure
   files exist and are non-empty, category counts match the drawn groups,
   and every finding carries a `file:line` locator into the source table or
   the script. Results go to `quality_checks.json`, and a fuller
   per-element recomputation goes to `element_manifest.json` (see below).
5. **Prefill the contract.** `result.json` contains `case_id`, `status`
   (`success` / `partial` / `refused`, honest), all fields named by the
   case `output_contract` (matched by role keywords; a field with no
   measured value is `null` plus an explicit `draft` uncertainty entry,
   never invented), plus `figures`, `plotting_code`, `caption`,
   `data_summary`, `quality_checks`, `exceptions`, `uncertainty`,
   `change_records`, `run_state`. Write `result.json` early (it is written
   even when the figure step fails) and improve artifacts afterwards.

## Outputs under /app/output

- `result.json` — contract-prefilled structured result (see above).
- `figures/figure_01.png|.pdf|.svg` — 300 dpi raster + vector exports.
- `plot_script.py` — the exact plotting code, rerunnable; it redraws the
  delivered figure byte for byte from the embedded aggregates.
- `reproduce.sh` — one portable command that reruns the whole chain on the same
  input (`SKILL=... INPUT_DIR=... ./reproduce.sh`; no build-machine paths).
- `figure_caption.md` — axes, units, n, error-bar definition, palette,
  export spec, the chart-selection reason with rejected types, and one line for
  every figure element the task statement names, including the ones this figure
  does not use.
- `data_summary.csv` — per-column descriptive statistics.
- `quality_checks.json` — element-vs-source consistency results.
- `element_manifest.json` — every plotted element: `source` (`file:line`),
  `recompute` formula, `value`, the `drawn` value, `matches_drawn`, plus input
  SHA-256 digests, the environment, and the cleaning rule that produced them.
- `run_log.jsonl` — machine-readable step log with `file:line` evidence.

## Final answer protocol (follow it exactly)

The platform compares the whole delivery that the loaded skill produces, not a
single file. Report in this order, and take every number from the artifacts —
never recompute one yourself.

1. **State the run.** The one command you ran and its exit code.
2. **Figure paths.** The `figures/figure_01.png`, `.pdf` and `.svg` paths exactly
   as `result.json` → `artifacts` names them.
3. **Caption points.** Restate, in the caption's own order: axis titles and
   units, legend, error-bar meaning, colour-scale range, panel numbering, scale
   bar, export format and resolution, and the chart choice with the rejected
   alternatives. For an element the caption marks *not used*, repeat its reason.
4. **Verification conclusion.** Give the pass/fail counts from
   `quality_checks.json` and, from `element_manifest.json` → `totals`, the number
   of element checks, the observations used and the mismatches; cite both file
   names as the source of those counts.
5. **`uncertainty` verbatim.** Quote `result.json` → `uncertainty` as it stands.
   If it is empty, say so; do not manufacture a caveat and do not drop a real one.
6. **Status and what is missing.** State `result.json` → `status`. If it is
   `partial`, name the exceptions that caused it.

Hard rules for the answer:

- Every number must be copied from `result.json`, `figure_caption.md`,
  `quality_checks.json` or `element_manifest.json`. Do not compute a new
  statistic, and do not round differently from the artifact.
- Never claim a figure element the figure does not draw, and never claim a
  statistical test, a significance mark, a fitted trend or a unit that the
  materials do not provide.
- If `status` is `partial`, do not present the run as complete.

## Independent recheck (for a reviewer, not for the pipeline)

```bash
python3 "$SKILL/scripts/verify_manifest.py" --input /input --output /app/output
```

It re-reads the source table with its own reader, applies the documented cleaning
rule itself, recomputes every element of `element_manifest.json` and prints any
disagreement. Exit 0 = every recomputed value agreed; 1 = a disagreement; 2 = an
artifact or table could not be read. See `references/annotation_export_checklist.md`
for what each field means.

## Failure handling

- matplotlib missing → statistics, caption and code still written; status
  becomes `partial` with the import error in `exceptions`; no figure is
  faked.
- Data file unreadable / columns absent → status `partial`, the exact path
  and reason are recorded; nothing is silently skipped.
- SQLite query failure → the failed SQL and error are recorded in
  `exceptions`.
- Zero or one observation reaching the figure → status `partial` with an
  `insufficient_observations` exception: a one-point trend is not a result.
- Any recomputed element disagreeing with the drawn value → status `partial`
  with an `element_manifest_mismatch` exception.
- Category cardinality above 12 for a color encoding, or a column with more
  than 80 % missing → recorded as an explicit readability exception with a
  recommendation, and the run continues on what is usable.

## Limits

This skill makes publication-checkable figures from tabular case data. It
does not design experiments, invent statistical tests, do image retouching,
or answer questions whose materials contain no readable table. A `partial`
result names what is missing; treat every number in `result.json` as
re-computable via `reproduce.sh`, `plot_script.py` or `verify_manifest.py`.

See `references/chart_selection_matrix.md` for the chart rules that are actually
implemented, and `references/annotation_export_checklist.md` for the annotation,
verification and export checklists.
