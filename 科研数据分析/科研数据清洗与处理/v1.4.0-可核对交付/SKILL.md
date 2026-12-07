---
name: scientific-data-cleaning
description: >
  Clean transcribed scientific aggregate tables against a data dictionary and
  an explicit cleaning workorder, then deliver a re-computable cleaned table, a
  field-level quality report whose numbers are recomputed from that table and a
  change log with file:line evidence. The dictionary may be JSON, a Markdown
  table, a CSV or an xlsx sheet; the data may be delimited text, a SQLite
  database, an xlsx sheet or JSON/JSONL records; a metadata preamble before the
  real header is recorded and skipped; table columns are matched to fields by a
  normalised name. Wide aggregate-table metric columns (e.g. `nitrate_mg_L`) are
  handled per field using each field's own missing sentinels, bounds and an
  explicit unit factor, and an injected group of storage/encoding faults
  (Latin-1/CP1252 mojibake, smart quotes, control characters, Excel apostrophes,
  full-width digits, Unicode minus, thousands separators, NBSP/zero-width) is
  repaired cell by cell. Missing values are classified apart as entry-missing /
  not-detected / below-detection-limit, a true zero is never missing, and nothing
  is ever imputed. Workorder steps that name a target unit or a QC threshold
  become applied rules; delete/impute requests are refused. The report carries a
  per-step workorder ledger, a per-field summary, an eighteen-class fault
  coverage matrix reconciled against the change log, and a recomputed
  consistency block with reversible unit conversions; near-duplicate rows are
  flagged and kept. Every `output_contract` key of the case is filled through an
  explicit synonym map with a three-state basis (filled / zero_observed /
  unresolved), unknown keys stay null and listed; a per-field
  `downstream_handoff[]` states whether each cleaned column can go downstream;
  ten exception codes carry a status and a human `next_step`; and a
  timestamp-free `run_manifest.json` gives the sha256 of every input and every
  deterministic output so a reviewer can recompute the same bytes. Use when the
  task is data cleaning, missing values, outliers, duplicate records,
  unit/format conversion, or a data-quality report. First tool call: resolve
  $SKILL (prefer /skills/weekly-skill, else the directory of this SKILL.md) and
  run python3 "$SKILL/scripts/run.py". Never impute missing values and never
  infer population statistics.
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
case files. Official cases may name a real PDF or other binary material; this
skill reads delimited text, SQLite databases, xlsx sheets and JSON/JSONL records,
and reports anything else it cannot open rather than guessing at it.

## Pipeline (eight responsibilities, one command)

`scripts/run.py` always does all eight:

1. **Classify and read robustly**: find `case.json` and `task.md`, resolve the
   material files named by the case (`data`, `dictionary`, `workorder` and
   common aliases), and read every file through any of UTF-8 BOM, UTF-8,
   GB18030 or Latin-1. A transcribed file may start with title/source/blank
   metadata; the first of the first 20 lines that splits into at least two
   columns with consistent following rows is taken as the header, and every
   skipped line is recorded in `uncertainty` as `metadata_preamble` with a
   `file:line` range instead of being silently discarded. The dictionary is
   accepted as JSON, a Markdown table (`| name | type | ... |`), a CSV or an
   xlsx sheet and is
   normalised into the same `fields`/`primary_key`/`physical_bounds` shape; if
   none parses, the run falls back to mechanical text/unit normalisation and
   records `dictionary_unparsed` with `status_reason: dictionary_unparsed` —
   field types are never
   guessed. A repeated data header name is renamed `<name>__2` and recorded, and
   a data row whose cell count differs from the header is padded or keeps its
   surplus cells in `_extra_cells`, recorded as `ragged_row`, and kept. A table
   column is matched to a field by lower-case + collapse of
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
5. **Contract prefill through an explicit map**: every key named in the case
   `output_contract` is normalised (lower-case, punctuation to one underscore,
   plural suffix dropped) and looked up in a synonym table that maps it onto a
   fact this run already computed. The outcome is exactly one of three states:
   `filled` (the fact has a value), `zero_observed` (the fact family exists but
   this case has nothing to report, so the value is `0` or `[]`, never `null`) or
   `unresolved` (the key maps onto nothing this skill computed: the value is
   `null`, `reason` says the key is outside the fact table, and the key is listed
   in `uncertainty`). No key is ever filled from a merely similar key.
   `contract_map[]` explains every key and `contract_coverage` counts the three
   states.
6. **Fault coverage matrix**: eighteen fixed classes are enumerated in
   `quality_report.fault_matrix[]` whether or not they were hit, each with
   `detected` / `repaired` / `kept` / `status` / `action` / `rule` / `evidence`
   (up to five `file:line`, `truncated` plus `evidence_total` beyond that). The
   `detected` counts come from an independent scan of the material plus the
   parse-time events; the change log is then reconciled class by class, and any
   difference is written to `consistency.fault_matrix_mismatch` and raised as an
   exception instead of editing the cleaned table.
7. **Multi-source reading**: a `.sqlite`/`.sqlite3`/`.db` data file is read with
   the standard library `sqlite3` (named table, else the only table, else a
   `data`/`clean`/`table`-named one, else the largest; the other tables are named
   in `uncertainty` as `other_tables_ignored` and never merged); an `.xlsx`
   dictionary or data sheet is read with `zipfile` + `xml.etree.ElementTree`
   (first worksheet, shared strings resolved); a `.json`/`.jsonl` record table is
   read as an object array. A data row whose cell count differs from the header
   is padded or keeps its surplus cells in `_extra_cells` and is always kept; a
   repeated header name is renamed `<name>__2` so the second column's data
   survives. A container that cannot be read is reported as
   `unsupported_container`, never guessed at.
8. **Verifiable delivery**: a timestamp-free, random-free `run_manifest.json`
   records the sha256 of every input and of every deterministic output; the same
   input run twice produces byte-identical artefacts. Ten exception codes carry
   an explicit status and a human `next_step`, and `status_reason` is one of
   those codes or `ok`. A per-field `downstream_handoff[]` states whether each
   cleaned column can go downstream using counts and flags only — no mean,
   median, quantile or standard deviation appears there.

Every change record carries a `file:line` locator into the source material.
Nothing is imputed, no outlier is silently removed, a dropped duplicate is
logged with its key, and a near-duplicate is flagged without being deleted.

## Output

`/app/output/result.json` includes `case_id`, `status`, `status_reason`,
`status_detail`, `output_contract`, `contract_map`, `contract_coverage`,
`summary`, `artifacts`, `exceptions`, `typed_exceptions`, `uncertainty`,
`sources`, `change_records`, `limits`, `downstream_handoff`, `reproducibility`
and `verification`. The other files under `/app/output` are referenced from
`result.json`:

| File | Content |
| --- | --- |
| `cleaned_table.csv` | cleaned table, UTF-8 CSV, original precision preserved |
| `quality_report.json` / `quality_report.md` | field-level missing rates, a per-field `field_summary[]`, missing subtypes, outliers, duplicate/near-duplicate and conversion counts, a per-step workorder ledger, an eighteen-class `fault_matrix[]`, a per-field `downstream_handoff[]`, and a recomputed `consistency` block |
| `change_log.json` | every applied action with `file:line` and before/after values, including the `fault_class` each detected fault belongs to |
| `rules_applied.json` | the policy actually applied on this run, with `population_statistics_inferred: false` |
| `run_manifest.json` | skill version, the sha256 of every input and of each deterministic output, the determinism statement and the never-impute policy |

`templates/` ships three reusable text templates: a data-dictionary template
(`_comment` keys explain each entry without breaking JSON validity), a workorder
template with an allowed-steps section and a forbidden delete/impute section, and
a quality-report skeleton that states the numbers must be recomputed from the
cleaned table and `imputed_cell_count` must be 0.

Statuses: `success` when cleaning completed with no remaining missing, outlier,
duplicate or unparseable item; `partial` when the table was cleaned but
exceptions remain (the normal case for dirty data), or when a coded exception
resolves to `partial`; `refused` when no readable data table could be produced;
`undetermined` when the case file itself is missing. `status_reason` is one of
the ten exception codes or `ok`, and the free-text explanation lives in
`status_detail`. A partial result states what is absent.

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
  stop. If the data table is missing, write `refused` and stop. Every one of the
  ten coded failures still writes `result.json` and exits 0.
- Binary or unreadable material is reported in `uncertainty`, not silently
  replaced with invented content. A container that yields no table is
  `unsupported_container`; a database with several tables is never merged.
- Official cases may name additional `output_contract` keys; a key outside the
  synonym table is `null` plus an entry in `uncertainty`, and the coverage count
  reports it as `unresolved`. Never fill a key from a merely similar key.

## Two disciplines added in v1.4.0

- **Deterministic artefacts.** Only deterministic files go under `/app/output`:
  no run timestamp, host name, temporary path or random number is written into
  any artefact. The same input run twice into the same output directory produces
  byte-identical files, and `run_manifest.json` gives the sha256 of every input
  and of each listed output so a reviewer can recompute them. Intermediate files
  belong in `/app/work`. The manifest cannot carry its own digest and
  `result.json` embeds it verbatim, so both files are named under
  `excluded_self_references` instead of being listed with a digest that could not
  verify.
- **Three-state contract.** Every contract key ends as `filled`, `zero_observed`
  (`0` or `[]`, a measured absence, never `null`) or `unresolved` (`null`, with a
  reason and an `uncertainty` entry). There is no fourth state and no guessing.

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

A local EXAMPLE run over a real published aggregate table — the WHO *Guidelines
for drinking-water quality* (4th edition, 2017) health-based chemical
reference-value subset, transcribed by hand with three explicitly injected
faults — is kept in the development tree only (never in this package and never
in the repository) and is used to check three things on real data: that the
encoding and detection-limit classes are detected in `fault_matrix`, that
`contract_map` fills `n_rows` and `missing_summary` with real values, and that
the `run_manifest` input digests match the files. It is not one of the platform's
hidden cases and passing there does not imply a platform score.
