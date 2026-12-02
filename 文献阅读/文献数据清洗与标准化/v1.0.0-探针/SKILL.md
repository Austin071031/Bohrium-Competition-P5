---
name: literature-data-clean
description: >
  Clean and standardize literature extraction records into a statistical table
  while keeping original values, writing numbered conversion rules, and listing
  anomalies for review. Unify synonym field names, convert only known units,
  and never merge rows from different sources or conditions. Use when Harbor
  mounts this package at /skills/weekly-skill and /input/case.json plus
  extraction tables must become /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent missing
  values or scientifically adjudicate conflicts.
---

# literature-data-clean

Skeleton for literature extraction cleaning and standardization.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` (honest `partial` / `failed`
if the result is incomplete). Stop only after that file exists. Local tests may
override the three directories. Stdlib only (Python 3.8+).

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** each input row: missing value, unknown unit, field-name variant,
   format variant, duplicate extraction, or value conflict.
2. **Bounded mechanical repair** using numbered rules only when the condition
   is clear. Original value and unit are never overwritten.
3. **Delivery check** that the table, change log, and pending list exist and
   parse, and that every changed cell cites a rule id plus `file:line`.
4. **Contract prefill** copies every `output_contract` field from `case.json`
   into `result.json` together with `case_id`. Unknown fields are marked
   `draft` with the observed fact. No FILL placeholders.
5. **One run command** (above).

Rules (see comments in `scripts/run.py` for the exact conditions):

| Id | Action |
| --- | --- |
| R01 | Map known synonym field names to a canonical name. Unmapped names stay as-is and are listed. |
| R02 | Convert known units to the canonical unit; record original value, formula, and precision. |
| R03 | Normalize only superficial number format (whitespace, decimal comma). |
| R04 | Keep missing values empty; never impute. |
| R05 | Unknown units go to the pending list; no invented conversion. |
| R06 | Equivalent rows that share the same identity key are flagged as duplicate extractions. |
| R07 | Conflicting values under the same identity are flagged; not adjudicated. |

Identity key: use organizer-provided row identity when present; otherwise
`source_id` + `condition` + `material` + canonical indicator. Rows from
different sources or conditions are never merged.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/task.md`.
Materials follow the case. The script reads `case.json`, `task.md`, and any
JSON / JSONL / CSV extraction tables under `/input` (or paths named inside
`case.json`). Work in `/app/work`. Write finals under `/app/output`.

This probe does not assume official filenames beyond `case.json` and `task.md`.
If a table cannot be found, `result.json` is still written with `outcome=partial`
or `failed` and a clear reason.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `output_contract` fields, status, sources, uncertainty, change records |
| `/app/output/cleaned_table.csv` | Statistical table (canonical fields; original value/unit retained) |
| `/app/output/change_log.json` | Row-level changes with rule id and `file:line` |
| `/app/output/pending_review.json` | Missing, unknown unit, unmapped field, conflict, needs confirmation |

`outcome=partial` is expected for this skeleton. Limits are named in
`result.json`. Do not fabricate scientific data or missing software state.
Example input/output in `examples/` is illustrative only, not an official case.

## Failures

- Missing materials, undetermined items, and run failures are reported separately.
- Unreported or conflicting measurements are not written as facts.
- Literal unit conversion does not replace scientific conflict adjudication.
- Empty tables, undecodable files, and unreadable units are classified and left for review.
