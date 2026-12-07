---
name: scientific-data-cleaning
description: >
  Clean transcribed scientific aggregate tables against a data dictionary and
  an explicit cleaning workorder, then deliver a re-computable cleaned table, a
  field-level quality report whose numbers are recomputed from that table and a
  change log with file:line evidence. The dictionary may be JSON, a Markdown
  table or a CSV; a metadata preamble before the real header is recorded and
  skipped; table columns are matched to fields by a normalised name. Wide
  aggregate-table metric columns (e.g. `nitrate_mg_L`) are handled per field
  using each field's own missing sentinels, bounds and an explicit unit factor,
  and an injected group of storage/encoding faults (Latin-1/CP1252 mojibake,
  smart quotes, control characters, Excel apostrophes, full-width digits,
  Unicode minus, thousands separators, NBSP/zero-width) is repaired cell by
  cell. Missing values are classified apart as entry-missing / not-detected /
  below-detection-limit, a true zero is never missing, and nothing is ever
  imputed. Workorder steps that name a target unit or a QC threshold become
  applied rules; delete/impute requests are refused. The report carries a
  per-step workorder ledger, a per-field summary, and a recomputed consistency
  block with reversible unit conversions; near-duplicate rows are flagged and
  kept. Use when the task is data cleaning, missing values, outliers, duplicate
  records, unit/format conversion, or a data-quality report. First tool call:
  resolve $SKILL (prefer /skills/weekly-skill, else the directory of this
  SKILL.md) and run python3 "$SKILL/scripts/run.py". Never impute missing values
  and never infer population statistics.
---

# Scientific data cleaning and processing

The skill directory name is `scientific-data-cleaning`, the same as `name`
above. The evaluator usually installs this skill at `/skills/weekly-skill`.
`$ROOT` means that directory, then `/app/submission`, then the directory of
this file.

## Do this first

```bash
SKILL=/skills/weekly-skill
if [ ! -d "$SKILL" ]; then
  SKILL="$(cd "$(dirname "$0")" && pwd)"
fi
python3 "$SKILL/scripts/run.py"
```

Runtime paths: input `/input/case.json` and `/input/task.md` (plus the material
files they name, e.g. the transcribed table, dictionary and workorder); work
`/app/work`; output `/app/output/result.json`. Budget: 64 model requests, 900
seconds, 16384 tokens per response. This script uses no model requests and no
network calls, so the whole budget stays available for anything else.

One command is enough for an honest `partial` or `success` result. Do not
impute missing values, do not infer population statistics, and do not invent
data or software state.

## When to use / when not

Use: a transcribed data table plus a data dictionary (field semantics, missing
sentinels, units, physical bounds, primary key) and/or an explicit cleaning
workorder; the task is cleaning, quality reporting, or making a re-computable
cleaned table.

Do not use: as a statistical modeling / hypothesis-testing pipeline, a chart
beautifier, a database administrator, or a replacement for reading the actual
case files. Official cases may name a real PDF or other binary material; the
skill only touches UTF-8 text and reports what it cannot open.

## Pipeline (five responsibilities, one command)

`scripts/run.py` always does all five:

1. **Classify and read robustly**: find `case.json` and `task.md`, resolve the
   material files named by the case (`data`, `dictionary`, `workorder` and
   common aliases), and read every file through any of UTF-8 BOM, UTF-8,
   GB18030 or Latin-1. A transcribed file may start with title/source/blank
   metadata; the first of the first 20 lines that splits into at least two
   columns with consistent following rows is taken as the header, and every
   skipped line is recorded in `uncertainty` as `metadata_preamble` with a
   `file:line` range instead of being silently discarded. The dictionary is
   accepted as JSON, a Markdown table (`| name | type | ... |`) or a CSV and is
   normalised into the same `fields`/`primary_key`/`physical_bounds` shape; if
   none parses, the run falls back to mechanical text/unit normalisation and
   records `dictionary_unparsed` with `status: partial` — field types are never
   guessed. A table column is matched to a field by lower-case + collapse of
   whitespace/punctuation to `_` (`Nitrate (mg/L)` <-> `nitrate_mg_L`); each
   such match is logged as `field_matched`. Matching is purely lexical and never
   semantic.
2. **Bounded mechanical repair**: driven by the dictionary — trim and collapse
   whitespace, normalize dates and unit aliases, parse scientific notation and
   thousands separators, classify missing values into `not_detected` /
   `below_detection_limit` / `entry_missing` without ever merging them with a
   true zero, convert to the analyte's canonical unit, flag out-of-bounds values
   (kept, never deleted), and deduplicate on the declared primary key (keep
   first, log the drop). An injected group of storage/encoding faults is
   repaired cell by cell with an explicit residue map applied longest-first
   (`Î¼`→`μ`, `Âµ`→`µ`, `Â°`→`°`, `â€™`→`'`, `â€œ`→`"`, … and the direct smart
   quotes), plus removal of NUL/C0 controls, Excel leading apostrophes,
   full-width digits and full stop, a leading Unicode minus and a strict
   thousands separator — each only when the result parses, and each logged as
   `encoding_repair` or `number_repair` with `before_value`/`after_value` and a
   `file:line` locator. A cell that carries no residue is left byte-for-byte
   untouched. `µ`/`μ` and `ug/L`/`mcg/L`/`µg/L`/`μg/L` are the same unit. A
   `number unit` cell is split: the unit is stripped when it already equals the
   canonical unit (`unit_strip`) or converted only with an explicit factor
   (`unit_convert`, reversible); an unrecognised unit leaves the cell unchanged
   and is reported as `unit_unresolved`. A `<0.01` / `≤0.5` cell is classified
   `below_detection_limit` with the original text kept in `<field>_raw` and the
   threshold in the log — a detection limit or half of it is never substituted.
   Wide metric columns (dictionary fields that are `numeric`/`measure` or carry
   `factor`/`multiplier`/`canonical_unit`/`min`/`max`) get this per field.
3. **Workorder rules**: a numbered step that names a target unit with an
   explicit factor (or a `UNIT_FACTORS` pair) is applied as a conversion and
   recorded `applied: true`; a step that names a QC threshold (`大于/超过/不得低于`
   / `must not exceed`) for a field the dictionary leaves unbounded is applied
   as an outlier flag (row kept) with `detail` naming the step. Delete and
   impute requests are recorded as `delete_refused` / `impute_refused` and never
   executed. The dictionary's own bounds are never overridden by the workorder.
4. **Delivery verification**: write the per-step workorder ledger, recompute the
   quality report's headline numbers and the new per-field `field_summary[]`
   directly from the cleaned table, and cross-check table against change log in
   a `consistency` block that includes a `field_summary_total` reconciliation
   and reversible unit conversions; `imputed_cell_count` is always 0.
   Near-duplicate rows (same row key after case/Unicode-whitespace/unit folding,
   different bytes) are recorded as `near_duplicate_flag` with both locators and
   the differing fields and are **kept**; only primary-key duplicates are
   dropped.
5. **Contract prefill**: copy `case_id` and every field named in the case
   `output_contract`. Known values are filled from the run; unknown fields are
   `null` and listed in `uncertainty` as `draft`. No `FILL` placeholders.

Every change record carries a `file:line` locator into the source material.
Nothing is imputed, no outlier is silently removed, a dropped duplicate is
logged with its key, and a near-duplicate is flagged without being deleted.

## Output

`/app/output/result.json` includes `case_id`, `status`, `status_reason`,
`output_contract`, `summary`, `artifacts`, `exceptions`, `uncertainty`,
`sources`, `change_records`, `limits` and `verification`. The other files under
`/app/output` are referenced from `result.json`:

| File | Content |
| --- | --- |
| `cleaned_table.csv` | cleaned table, UTF-8 CSV, original precision preserved |
| `quality_report.json` / `quality_report.md` | field-level missing rates, a per-field `field_summary[]`, missing subtypes, outliers, duplicate/near-duplicate and conversion counts, a per-step workorder ledger, and a recomputed `consistency` block |
| `change_log.json` | every applied action with `file:line` and before/after values |
| `rules_applied.json` | the policy actually applied on this run, with `population_statistics_inferred: false` |

Statuses: `success` when cleaning completed with no remaining missing, outlier,
duplicate or unparseable item; `partial` when the table was cleaned but
exceptions remain (the normal case for dirty data), or when the dictionary
source could not be parsed; `refused` when no data table can be found;
`undetermined` when the run itself failed. A partial result states what is
absent.

## Limits and failures

- Never impute missing values and never infer population statistics; a true
  measured zero is kept and distinguished from below-detection. No LOD/2 or
  LOD/√2 substitution.
- Outliers are flagged, not deleted. Duplicates are dropped only on the
  declared primary key and logged. Near-duplicates are flagged and kept.
- A cell is changed only on an explicit dictionary rule, a workorder step or an
  unambiguous storage/encoding residue; there is no model call and no semantic
  guessing.
- If `case.json` or `task.md` is missing, write an honest `result.json` and
  stop. If the data table is missing, write `refused` and stop.
- Binary or unreadable material is reported in `uncertainty`, not silently
  replaced with invented content.
- Official cases may name additional `output_contract` keys; unknown keys are
  `null` plus `draft` in `uncertainty`.

## Example (illustrative only)

The files under `examples/minimal/` are a marked EXAMPLE fixture, not an
official case and not a formal answer.

```bash
python3 "$SKILL/scripts/run.py" \
  --input "$SKILL/examples/minimal" \
  --work /tmp/cleaning-work \
  --output /tmp/cleaning-output
```

The example table has a UTF-8 BOM and CRLF line endings, a Latin-1 mojibake
unit, blank and `-999` and `未检测` missing values, one true zero, a scientific
notation value, a thousands-separator value, a mixed-unit `mg/L` value that
must be converted to `μg/L`, one out-of-bounds value, and two duplicate rows
(one exact, one with a trailing space in the key). Inspect
`/tmp/cleaning-output/result.json` and the cleaned table next to it.
