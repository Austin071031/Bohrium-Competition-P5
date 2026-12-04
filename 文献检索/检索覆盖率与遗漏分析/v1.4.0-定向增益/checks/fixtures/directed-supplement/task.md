# EXAMPLE task (not an official case)

This fixture is an example only. It is not an official hidden case and must not be treated as a formal answer.

Research question: measure coverage of a frozen set whose misses have two different causes — one record is missed because the query terms are absent and only a synonym is present, and one record is missed because its source was not searched.

Do all of the following from organizer-local files only:

1. Compute coverage against the eligible reference set.
2. Attribute each miss to the concrete query, field, or source.
3. Run a directed local supplementary search: one query per miss class, each pass owning only its own new hits, with a same-reference-set before/after comparison.

Write `/app/output/result.json` with `case_id`, every `output_contract` field, honest status, sources, uncertainty, and change records.
