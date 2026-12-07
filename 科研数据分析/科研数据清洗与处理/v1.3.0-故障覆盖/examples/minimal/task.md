# EXAMPLE task: clean a water-quality aggregate table

This is an EXAMPLE fixture, not an official case and not a formal answer. It
mirrors the challenge runtime contract so a human can run the skill end to end.

## Input

- `/input/case.json` — case id, material roles and the output contract.
- `/input/task.md` — this file.
- `/input/materials/water_quality_raw.csv` — a transcribed aggregate table with
  injected storage/encoding faults, missing sentinels, mixed units, duplicates
  and one out-of-range value.
- `/input/materials/dictionary.json` — field semantics, missing sentinels,
  canonical units, physical bounds and primary key.
- `/input/materials/workorder.md` — the explicit cleaning workorder.

## Work order (explicit)

1. Read the dictionary before touching the data.
2. Strip a UTF-8 BOM, normalize line endings, and unify the delimiter.
3. Trim and collapse whitespace in identifier/text fields.
4. Normalize dates to `YYYY-MM-DD`.
5. Distinguish missing-value types and keep them explicit; never impute and
   never merge "not detected" with a true measured zero.
6. Convert each value to the analyte's canonical unit; record the original
   value, unit and factor.
7. Flag values outside the physical bounds; do not delete them.
8. Deduplicate on the declared primary key (record_id, site, sampled_on,
   analyte); keep the first row and log every dropped duplicate.
9. Recompute the quality report numbers from the cleaned table, then write the
   cleaned table, quality report, change log and `result.json`.

## Output contract

`result.json` must contain `case_id` and every field named in the
`output_contract` object of `case.json`, with honest `partial`/`success`/`refused`
status and any limits written explicitly.
