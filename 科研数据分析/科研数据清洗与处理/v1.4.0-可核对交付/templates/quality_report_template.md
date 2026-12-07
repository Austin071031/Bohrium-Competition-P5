# Data quality report template

Fill in the headline numbers by recomputing them from `cleaned_table.csv`.
Never copy a number from this template and never write a number you did not
recompute. `imputed_cell_count` must be 0 on every run.

## Run facts

- Case id:
- Status and status_reason (one of the ten exception codes, or `ok`):
- Source table and its `file` locator:
- Rows in the cleaned table:
- Columns in the cleaned table:

## Missing values

- Total missing (kept, not imputed):
- Subtypes: `entry_missing` / `not_detected` / `below_detection_limit`
- A true measured zero is a zero, never a missing value.
- `imputed_cell_count` must be 0.

## Outliers

- Outlier rows flagged (kept, never deleted):
- Bound source for each flag: field bound, QC bound or workorder step.

## Duplicates

- Rows dropped on the declared primary key:
- Near-duplicate rows flagged and kept:
- Rows deleted as near-duplicate or outlier: 0

## Format and unit conversion

- Conversions applied, each with `before_value`, `before_unit`,
  `after_value`, `after_unit`, `factor`, `inverse_factor`.
- Reversibility check: `after_value * inverse_factor == before_value`.

## Fault coverage matrix

- One row per class: class, detected, repaired, kept, status, action, evidence.
- `sum(detected)` must equal the number of change-log records carrying a
  `fault_class`; a difference is written to
  `consistency.fault_matrix_mismatch` instead of editing the table.

## Downstream handoff

- One row per field: field, unit, scale, n_valid, n_missing, missing subtypes,
  outlier flag present, conversion applied, usable as numeric, blockers.
- Counts only. No distribution statistic belongs in this section.

## Evidence

- `change_log.json` holds every action with a `file:line` locator.
- `run_manifest.json` holds the sha256 of every input and of each deterministic
  output, so a reviewer can recompute the same bytes.
