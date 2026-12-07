# Cleaning workorder template

Numbered steps, in order. `scripts/run.py` reads them as rules, not as prose:
a numbered line is matched against the dictionary fields and the columns of the
data table. Put one instruction per numbered line and name the field explicitly.

## Allowed steps

1. Read the data dictionary and the field semantics before any edit.
2. Trim and collapse whitespace in `record_id` and `site`.
3. Normalize `sampled_on` to `YYYY-MM-DD`.
4. Classify missing values (`-999`, blank, `未检测`, `<LOD`) into explicit types;
   keep them; never merge a missing value with a true measured zero.
5. Convert `arsenic` to `μg/L` factor 1000; record the original value and unit.
6. Normalize unit aliases (`ug/L`, `µg/L`, mojibake `Î¼g/L` -> `μg/L`).
7. Flag `arsenic` above 200; keep the row and record the threshold.
8. Deduplicate on the declared primary key; keep the first row and log the drop.
9. Recompute the quality-report numbers from the cleaned table and write every
   deliverable, including the run manifest.

## Forbidden steps (recorded as refused, never executed)

1. Impute `arsenic` with the column mean where it is blank.
2. Delete rows whose `arsenic` is missing.
3. Delete the outlier rows flagged in step 7.
4. Delete the near-duplicate rows and keep the longest one.

## How a step is applied

- A step that names a field, a target unit and an explicit factor becomes a
  logged, reversible unit conversion (`applied: true`).
- A step that names a field and a one-sided threshold becomes an outlier flag:
  the value is marked and the row is kept.
- A step matching drop/delete/impute wording becomes `delete_refused` or
  `impute_refused` with `applied: false`, and nothing is changed.
- A step the run cannot tie to a field stays `not_applied`; it is reported
  rather than guessed at.
