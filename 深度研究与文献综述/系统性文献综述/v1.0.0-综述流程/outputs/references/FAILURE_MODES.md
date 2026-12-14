# Failure modes and handling

| # | Condition | Signal in the run | Action | Field that shows it |
| --- | --- | --- | --- | --- |
| 1 | No `case.json` / unparseable | `case.parse_error` set | write an honest `failed` result, fabricate nothing | `run_status.status=failed`, `run_status.limits` |
| 2 | Empty input directory | no material files discovered | land a `partial`/`failed` result with empty sections | `run_status`, `sources=[]` |
| 3 | Unreadable / corrupt PDF | `pdftotext` and `pypdf` rungs both fail | keep the source `readable=false`, run `partial`, readable sources still give evidence | `sources[].readable`, `degradation_log` |
| 4 | Every PDF unreadable | all sources `readable=false` | evidence matrix EMPTY; metadata JSON stays provenance | `evidence_matrix=[]`, `degradation_log` |
| 5 | Off-topic material | no concept hits, empty retrieval | empty evidence matrix, every sub-question an evidence gap | `research_gaps`, `uncertainty.undetermined_items` |
| 6 | Fabricated quote | gate `quote_not_verbatim` | reject, keep out of the matrix, record the reason | `rejected_evidence`, `gate_report` |
| 7 | Locator off by a page | quote found on exactly one page | repair and log | `gate_report.locator_repairs`, row `gate_reason` |
| 8 | Malformed `judgments/*.json` | `judgement_problems > 0` | report the problem, auto items still finalise | `tool_call_summary`, `run_status` |
| 9 | Clause conflict in screening | one record meets inclusion and exclusion | resolve by `priority_order`, set `clause_conflict` | `screening.records[].clause_conflict` |
| 10 | Conflicting evidence | same proposition, opposite directions | keep both sides verbatim | `conflicts` |
| 11 | Term ambiguity | a record hits only one concept block | expand synonyms/controlled terms; single-block records re-checked at full text | `review_protocol.concept_blocks[].synonyms`, `screening.records` |
| 12 | Permission denied reading a file | `error_class=permission_denied` | mark source unreadable, continue | `tool_calls`, `sources[].errors` |
| 13 | Database/interface timeout | not applicable offline | database field states `local-fixed-corpus`; no network call can hang | `review_protocol.search_strategy.databases` |
| 14 | Unexpected exception | `run.py` catches it | still writes an honest `failed` result; traceback to `run_report.md` | `run_status`, `reproducibility.traceback_present` |

Every row above is also emitted in `degradation_log`, with the signal, the
action and whether it fired on this run.
