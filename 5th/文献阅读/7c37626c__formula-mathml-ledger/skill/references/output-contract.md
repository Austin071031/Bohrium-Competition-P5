# Output contract

`/app/output/result.json` always contains:

- `case_id`
- `status` and `status_reason`
- `formulas` with `source_id`, `latex`, `structural_latex`, `annotation_tex`, `evidence`
- `variable_table`, `derivation_steps`, `verification`
- `sources`, `uncertainty`, `change_records`
- every original `output_contract` field

Unknown extra contract keys are draft objects. They are never left as `FILL`.
