# Output contract

`/app/output/result.json` always contains:

- `case_id`
- `status` and `status_reason`
- `comparison_matrix` with `source_document_id` and `paragraph_id` on every cell
- `evidence`, `sources`, `uncertainty`, `change_records`, `limits`
- every original `output_contract` field

Unknown extra contract keys are draft objects. They are never left as `FILL`.
