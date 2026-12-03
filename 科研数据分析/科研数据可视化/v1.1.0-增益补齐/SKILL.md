---
name: scientific-data-visualization
description: >
  Turn a provided scientific data table (CSV/TSV, or the first table of a
  SQLite database named in the case materials) into a publication-ready
  figure plus plotting code, caption, data summary and an element-by-element
  consistency check, all recorded in /app/output/result.json. Use when the
  task is scientific data visualization: chart selection, encoding choice,
  axis handling, annotation, readability, or publication-grade export. First
  tool call: resolve $SKILL (prefer /skills/weekly-skill, else the directory
  of this SKILL.md) and run python3 "$SKILL/scripts/run.py". The pipeline
  classifies the data, applies bounded mechanical preparation only (no
  imputation, no invented statistics), draws the figure, verifies every
  plotted element against the source, prefills the case output_contract, and
  additionally (a) switches the value axis to log10 when positive magnitudes
  span two or more decades, (b) annotates between-group comparisons with a
  Welch t-test or one-way ANOVA (p value, test name, ns/*/**/***), and
  (c) sizes the canvas to the target journal column width read from task.md.
---

# Scientific data visualization

The skill directory name is `scientific-data-visualization`, the same as
`name` above. The evaluator installs this skill at `/skills/weekly-skill`;
the submission landing path is `/app/submission/SKILL.md`. `$SKILL` means
that directory; fall back to the directory of this file.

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

## What the pipeline does (five responsibilities)

1. **Classify.** Read `case.json` (`case_id`, material roles,
   `output_contract`) and `task.md`. Locate the data material among
   `materials` entries: CSV/TSV (BOM, delimiter and encoding detected) or a
   SQLite database (table listing, first analytic table chosen, query and
   row count logged). Infer each column's type: numeric continuous,
   integer/discrete, unordered categorical, ordered categorical, datetime,
   identifier, or constant. Detect wide vs long shape, missing counts,
   duplicate rows, and category cardinality.
2. **Bounded mechanical preparation only.** Type coercion, date parsing,
   stripping whitespace, removing exact duplicate rows with a logged row
   list. Missing values are counted and reported, never imputed. Outliers
   are reported by descriptive statistics, never deleted. No population
   statistics are inferred; only descriptive numbers come from the data.
3. **Draw the figure.** Chart choice follows the data structure and the
   task purpose (trend/time → line, group comparison of unordered
   categories → bar with baseline at zero, distribution → histogram or
   boxplot, relationship → scatter with n annotated, composition → stacked
   bar; pie is recorded as *not recommended* for unordered multi-category
   comparisons). Encoding uses a color-blind-safe palette (Okabe–Ito) and
   grayscale-distinguishable line styles. Axes carry label + unit guesses
   from the data dictionary or column name, ticks are never truncated for
   bars. When positive encoded magnitudes span ≥2 decades (max/min ≥100) on
   a line/scatter/boxplot, the value axis is switched to log10 and the
   caption states this is a data transform, not a truncation. When the
   figure is a bar/boxplot group comparison with ≥2 groups, a Welch t-test
   (2 groups) or one-way ANOVA (≥3 groups) is run from the source values;
   p, test name, df and the ns/*/**/*** marker are written to the caption
   and drawn as a bracket/text on the figure. A CJK-capable font is selected
   when present. Export: PNG at 300 dpi, plus PDF and SVG vectors; if
   task.md names a journal, column width ("89mm", "单栏", "双栏", or a known
   journal name), the canvas width is matched to it, otherwise the default
   6.5 in box is used.
4. **Verify the delivery.** For every plotted series the script recomputes
   n, mean, sd, min, max from the source file and compares them with the
   values written into the summary and the caption; it checks the figure
   files exist and are non-empty, category counts match the drawn groups,
   and every finding carries a `file:line` locator into the source table or
   the script. Results go to `quality_checks.json`.
5. **Prefill the contract.** `result.json` contains `case_id`, `status`
   (`success` / `partial` / `refused`, honest), all fields named by the
   case `output_contract` (matched by role keywords; a field with no
   measured value is `null` plus an explicit `draft` uncertainty entry,
   never invented), plus `figures`, `plotting_code`, `caption`,
   `data_summary`, `quality_checks`, `exceptions`, `uncertainty`,
   `change_records`, `run_state`. Write `result.json` early (it is written
   even when the figure step fails) and improve artifacts afterwards.

## Outputs under /app/output

- `result.json` — contract-prefilled structured result (see above), plus
  `analysis.axis_transforms` (log10 or null), `analysis.statistical_tests`
  (test record or null) and `analysis.export_spec` (journal width or null).
- `figures/figure_01.png|.pdf|.svg` — 300 dpi raster + vector exports.
- `plot_script.py` — the exact plotting code, rerunnable.
- `reproduce.sh` — one command that reruns the whole chain on the same input.
- `figure_caption.md` — axes, units, n, error-bar definition, statistical
  test, axis transform, palette, export spec, and the chart-selection reason
  with rejected types.
- `data_summary.csv` — per-column descriptive statistics.
- `quality_checks.json` — element-vs-source consistency results.
- `run_log.jsonl` — machine-readable step log with `file:line` evidence.

## Failure handling

- matplotlib missing → statistics, caption and code still written; status
  becomes `partial` with the import error in `exceptions`; no figure is
  faked.
- Data file unreadable / columns absent → status `partial`, the exact path
  and reason are recorded; nothing is silently skipped.
- SQLite query failure → the failed SQL and error are recorded in
  `exceptions`.
- Category cardinality above 12 for a color encoding, or a column with more
  than 80 % missing → recorded as an explicit readability exception with a
  recommendation, and the run continues on what is usable.

## Limits

This skill makes publication-checkable figures from tabular case data. It
does not design experiments, invent statistical tests, do image retouching,
or answer questions whose materials contain no readable table. A `partial`
result names what is missing; treat every number in `result.json` as
re-computable via `reproduce.sh`.
