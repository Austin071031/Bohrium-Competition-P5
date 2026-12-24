# Output contract

`/app/output/result.json` always contains:

- `case_id`
- every original `output_contract` field
- `status`, `sources`, `uncertainty`, `changes`

`reading_result` keeps the parent run and comparison fields, and adds
`parameter_table`, `missing_materials`, `attribution`, and `conclusion`.
Sources use `file:line` locators. Partial results list their limits.
Sample numbers in `examples/` are synthetic.
