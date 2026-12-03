# EXAMPLE task (not an official case)

This fixture is an example only. It is not an official hidden case and must not be treated as a formal answer.

Research question: measure coverage of a frozen known set on solid-state battery electrolytes (EXAMPLE fixture).

Do all of the following from organizer-local files only (no live remote search):

1. Load the frozen reference set and keep unavailable or retracted items annotated, not silently dropped.
2. Compare the initial search results with the reference set. The coverage denominator is the eligible reference set, never the search-result list.
3. Classify each miss with a specific query, field, or source.
4. Run a supplementary search only against local imported records and report whether misses actually decreased. A supplementary hit must be a record that is actually present in the local imports.

Write `/app/output/result.json` with `case_id`, every `output_contract` field, honest status, sources, uncertainty, and change records.
