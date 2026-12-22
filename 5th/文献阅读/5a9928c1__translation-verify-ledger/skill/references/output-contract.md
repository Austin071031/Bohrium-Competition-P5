# Output contract

`/app/output/result.json` always contains:

- `case_id`
- `status` and `status_reason`
- `reading_result.paragraphs` with `para_id`, source, translation, locator, issues
- `term_table`, `alignment`, `review_queue`
- `evidence`, `sources`, `uncertainty`, `change_records`, `limits`
- every original `output_contract` field

Unknown extra contract keys are draft objects. They are never left as `FILL`.
