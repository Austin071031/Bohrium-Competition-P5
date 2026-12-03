# EXAMPLE task (not an official case)

This fixture is an example only. It is not an official hidden case and must not be treated as a formal answer.

Research question: measure coverage of a frozen known set that contains one retracted reference.

Do all of the following from organizer-local files only (no live remote search):

1. Load the frozen reference set; keep the retracted item annotated, not silently dropped and not treated as a recoverable retrieval target.
2. Compute coverage against the eligible reference set; the denominator is never the search-result list.
3. Attribute each miss to a concrete query, field, or source — except the retracted item, which must be attributed to its availability status.
4. Run a local supplementary search and report whether recoverable misses actually decreased; the retracted item must remain residual.

Write `/app/output/result.json` with `case_id`, every `output_contract` field, honest status, sources, uncertainty, and change records.
