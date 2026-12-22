# result.json

Envelope: `case_id`, `status`, `status_reason`, `sources`, `uncertainty`,
`change_records`.

Integrated fields: `document`, `pages`, `reading_order`, `sections`,
`tables`, `formulas`, `audit`, `unreadable`, `limits`.

Unknown `output_contract` keys are draft objects, never `FILL`.
`audit.failed` greater than 0 requires `status` `partial`.
