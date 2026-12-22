# Output contract

`/app/output/result.json` always contains:

- `case_id`, `status`, `status_reason`
- `formulas`, `variable_table`, `derivation_steps`, `verification`
- `sources`, `uncertainty`, `change_records`
- every original `output_contract` field

Unknown extra contract keys are draft objects. They are never left as `FILL`.
