# result.json

Required envelope: `case_id`, `status` (`success` | `partial` | `undetermined` |
`refused`), `status_reason`, `sources`, `uncertainty`, `change_records`.

Parse fields: `document`, `pages`, `reading_order`, `unreadable`, `limits`.

Every key listed on the case `output_contract` is present. Unknown extra keys
are `{"draft": true, "note": "..."}`.

Each body block has `text`, `bbox`, `column`, `role`. `sources[].quote` is a
verbatim prefix of extracted text.
