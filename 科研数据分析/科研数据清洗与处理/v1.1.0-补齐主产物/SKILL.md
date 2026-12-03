---
name: scientific-data-cleaning
description: >
  Clean one or more transcribed scientific aggregate tables against a data
  dictionary and an explicit cleaning workorder, then deliver a re-computable
  cleaned table (cross-table duplicates deduplicated on the primary key),
  a field-level quality report whose numbers are recomputed from that table and
  which lists duplicate groups and per-action impact scope, and a change log
  with file:line evidence. Unit conversion uses the dictionary's own conversion
  table; machine-readable workorder directives (drop rows, exclude columns,
  extra missing sentinels, primary-key override) are applied. Use when the task
  is data cleaning, missing values, outliers, duplicate records, unit/format
  conversion, or a data-quality report. First tool call: resolve $SKILL (prefer
  /skills/weekly-skill, else the directory of this SKILL.md) and run
  python3 "$SKILL/scripts/run.py". Never impute missing values and never infer
  population statistics.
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

1. **Classify**: find `case.json` and `task.md`, resolve every data table
   named by the case (`data` / `table` / `dataset`, list-valued or multi-key,
   plus the `dictionary` and `workorder`), detect each file's delimiter, and
   read through any of UTF-8 BOM, UTF-8, GB18030 or Latin-1 so storage/encoding
   faults do not stop the run.
2. **Bounded mechanical repair**: driven by the dictionary and workorder — trim
   and collapse whitespace, normalize dates and unit aliases (including the
   Latin-1 mojibake `Î¼g/L`), parse scientific notation and thousands
   separators, classify missing values into `not_detected` /
   `below_detection_limit` / `entry_missing` without ever merging them with a
   true zero, convert to the analyte's canonical unit using the dictionary's
   own conversion table (with a reversible factor), flag out-of-bounds values
   (kept, never deleted), apply machine-readable workorder directives (drop
   rows, exclude columns, extra missing sentinels, primary-key override), and
   deduplicate across all input tables on the declared primary key (keep first,
   log the kept and dropped locators).
3. **Delivery verification**: recompute the quality report's headline numbers
   directly from the cleaned table so the report cannot drift from the data,
   and check the row/missing counts and the duplicate-group totals.
4. **Contract prefill**: copy `case_id` and every field named in the case
   `output_contract`. Known values are filled from the run; unknown fields are
   `null` and listed in `uncertainty` as `draft`. No `FILL` placeholders.
5. **One run command**: `python3 "$SKILL/scripts/run.py"`. Optional `--input`,
   `--work` and `--output` are only for a local fixture.

Every change record carries a `file:line` locator into the source material.
Nothing is imputed, no outlier is silently removed, and a dropped duplicate is
logged with its key.

## Output

`/app/output/result.json` includes `case_id`, `status`, `status_reason`,
`output_contract`, `summary`, `artifacts`, `exceptions`, `uncertainty`,
`sources`, `change_records`, `limits` and `verification`. The other files under
`/app/output` are referenced from `result.json`:

| File | Content |
| --- | --- |
| `cleaned_table.csv` | merged, cleaned table, UTF-8 CSV, original precision preserved |
| `quality_report.json` / `quality_report.md` | field-level missing rates, missing subtypes, outliers, duplicate groups (kept/dropped locators), conversion records and per-action impact scope |
| `change_log.json` | every applied action with `file:line` and before/after values |
| `rules_applied.json` | the policy actually applied on this run, including input tables and applied workorder directives |

Statuses: `success` when cleaning completed with no remaining missing, outlier,
duplicate or unparseable item; `partial` when the table was cleaned but
exceptions remain (the normal case for dirty data); `refused` when no data
table can be found; `undetermined` when the run itself failed. A partial result
states what is absent.

## Limits and failures

- Never impute missing values and never infer population statistics; a true
  measured zero is kept and distinguished from below-detection.
- Outliers are flagged, not deleted. Duplicates are dropped only on the
  declared primary key and logged.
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

Three additional marked EXAMPLE fixtures (not official cases) each exercise one
behavior this version added over the parent:

- `examples/fixture-multitable/` — `materials.data` is a list of two CSV files;
  the skill must merge them and keep the shared record once.
- `examples/fixture-dictconv/` — the dictionary declares a `μg/mL -> μg/L`
  conversion absent from the built-in table; the skill must apply it.
- `examples/fixture-workorder/` — the workorder carries a fenced JSON
  `drop_rows` directive; the skill must apply it.

Run each with the same command, e.g.
`python3 "$SKILL/scripts/run.py" --input "$SKILL/examples/fixture-dictconv"
--work /tmp/wo --output /tmp/oo`.
