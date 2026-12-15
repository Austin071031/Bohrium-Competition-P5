# Result contract

Every run writes `result.json` with `case_id` and every key the case declares in
`output_contract`. Keys the case does not declare but this skill produces are
still included, so nothing in the answer is hidden by a contract mismatch.

| Field | Type | Meaning |
| --- | --- | --- |
| `case_id` | string | Echo of the case; `unknown` if the case has none |
| `research_question` | string | The question as the case states it |
| `premise_ledger` | array | One object per premise: id, kind, text, verdict, quote, source, page, line, relevance, note |
| `constraint_matrix` | array | One row per constraint kind: needed, status, granted_by, refuted_by, rejected_by, open_assumptions, evidence |
| `feasibility_verdict` | object | `verdict`, `blocked_by`, `supported_by`, `remaining_assumptions`, `premises_total` |
| `evidence_matrix` | array | Flattened per-premise evidence table, same rows as the ledger |
| `quality_metrics` | object | Counts and rates; `quote_veracity` and `locator_veracity` are 1.0 unless the gate let something through |
| `findings` | array | Sorted by severity: `blocker`, `blocking`, `major`, `open` |
| `uncertainty` | object | Open assumptions, rejected evidence, conflicting evidence, unreadable sources, constraint gaps |
| `sources` | array | Per source: path, readable, method, pages, chars, attempts, reason |
| `run_status` | object | `status` (`success`/`partial`/`failed`), `reason`, `status_breakdown` |
| `contract_map` | object | For each declared key: present or not, and whether a value was reported |
| `reproducibility` | object | Command, determinism, model calls (0), network (false) |

## Verdict values

| Value | Meaning |
| --- | --- |
| `feasible` | Every premise supported by an admissible quote |
| `conditional` | Some premises supported, some still assumptions; the open ids are listed |
| `undetermined` | No premise could be supported; the material or the proposal does not let this be decided |
| `blocked` | A premise is refuted, or a required citation failed the gate; the ids are listed |

## Run status values

| Value | When |
| --- | --- |
| `success` | Every source readable and at least one premise extracted |
| `partial` | No material, no readable source, no checkable premise, or some source unreadable |
| `failed` | An unexpected exception; a parseable result.json is still written and the traceback goes to `audit_report.md` |

`partial` and `failed` are never relabelled. A caller that needs "did it really
work" reads `run_status.status`, not the presence of the file.

## Side files

- `premise_ledger.csv` - the same ledger, one row per premise, for spreadsheet review.
- `audit_report.md` - the same verdict in prose, with the constraint table.
- `/app/work/premises.json` - the extracted premise set, so a reviewer can see
  what the run considered before it started verifying.
