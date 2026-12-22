# result.json

Envelope: `case_id`, `status`, `status_reason`, `sources`, `uncertainty`,
`change_records`.

Structure fields: `document.markdown`, `sections`, `tables`, `formulas`,
`pages`, `unreadable`, `limits`.

Each table has `cells`, `markdown`, `html`, `page`, `locator`.
Each formula has `text`, `number`, `page`, `locator`.
Unknown `output_contract` keys are draft objects, never `FILL`.
