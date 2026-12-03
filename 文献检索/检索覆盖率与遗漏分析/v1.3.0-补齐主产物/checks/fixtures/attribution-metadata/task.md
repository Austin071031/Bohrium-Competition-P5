# EXAMPLE task (not an official case)

This fixture is an example only. It is not an official hidden case and must not be treated as a formal answer.

Research question: measure coverage of a frozen set whose local import records carry divergent source/year labels.

Do all of the following from organizer-local files only:

1. Compute coverage against the eligible reference set.
2. Attribute each miss to the concrete query, field, or source — using the reference set's own source/year metadata, not the local import's labels.
3. Run a local supplementary search and report whether misses decreased.

Write `/app/output/result.json` with `case_id`, every `output_contract` field, honest status, sources, uncertainty, and change records.
