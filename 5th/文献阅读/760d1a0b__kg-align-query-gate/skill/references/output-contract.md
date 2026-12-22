# Output contract

`/app/output/result.json` always contains:

- `case_id`
- every original `output_contract` field
- `status`, `papers`, `entities`, `relations`, `alignment`, `queries`
- `sources`, `uncertainty`, `change_records`

Partial results list their limits. Sample numbers in `examples/` are synthetic.

This contract note belongs to `kg-align-query-gate` only.
