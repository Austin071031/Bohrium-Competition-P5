# Output contract

`/app/output/result.json` must contain:

- `case_id`
- `status`: `answered` | `partial` | `insufficient_evidence` | `input_error`
- `result`: figures, tables, gaps, reading_result
- `claims[]`: `kind`, `evidence`, `source_id`, `location`
- `uncertainties[]`

Keep every original `output_contract` field. Extra unknown keys are draft objects, never `FILL`.
