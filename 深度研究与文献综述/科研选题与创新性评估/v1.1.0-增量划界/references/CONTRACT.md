# Result contract

Every run writes `result.json` with `case_id` and every key the case declares in
`output_contract`. Keys this skill produces but the case does not declare are
also included.

| Field | Type | Meaning |
| --- | --- | --- |
| `case_id` | string | Echo of the case; `unknown` if none |
| `research_question` | string | The question as stated |
| `idea_profile` | object | Five axes plus `origin` per axis (`declared` / `mined` / `unknown`) and `coverage` (axes stated) |
| `comparison_matrix` | array | One row per prior work: `work_id`, `title`, `year`, `relation`, `delta_score`, and for each axis `idea_<axis>`, `<axis>`, `<axis>_relation`, plus `why_not_direct` |
| `increment_ledger` | array | One row per contribution: id, text, `increment_type`, `type_origin`, `axis` |
| `coverage_verdicts` | array | One row per contribution: `axis`, `status`, `covered_by`, `reason` |
| `decision` | object | `decision`, `reason`, `nearest_work`, `nearest_delta`, `must_revise`, `unverifiable` |
| `metrics` | object | Counts: works, comparable works, `max_delta`, contributions by coverage status, `idea_axes_stated` |
| `findings` | array | Sorted: `blocker`, `major`, `info`, `open` |
| `uncertainty` | object | Unstated axes per work, unverifiable and partially covered claims, weak comparisons, scope statement |
| `run_status` | object | `status` (`success`/`partial`/`failed`), `reason`, `status_breakdown` |
| `contract_map` | object | Presence and reporting state of every declared key |
| `reproducibility` | object | Command, determinism, model calls (0), network (false) |

## Decision values

| Value | Meaning |
| --- | --- |
| `go` | No supplied work covers any claim; nearest work differs on >= 2 axes |
| `revise` | A claim is covered or partially covered, or the nearest work is too close |
| `no_go` | Every claimed contribution is already held by a supplied work |
| `undetermined` | No prior work, no contribution, or every claim unverifiable |

## Coverage status values

`covered_by`, `partially_covered`, `not_covered`, `unverifiable`.

## Run status values

| Value | When |
| --- | --- |
| `success` | Every prior work states at least one axis, and contributions exist |
| `partial` | No prior work, no contribution, or some works state no axis |
| `failed` | Unexpected exception; `result.json` still written, traceback in `dossier.md` |

## Side files

- `comparison_matrix.csv` - the matrix, one row per work, for spreadsheet review.
- `dossier.md` - the decision in prose, with the matrix and increment tables.
- `/app/work/profiles.json` - the idea and work profiles before any verdict, so
  a reviewer can see what the run was working from.

## Honest scope

Novelty here is relative to the prior works supplied in the case. No search is
performed. The `uncertainty.scope` field states this in the output itself, so the
result cannot be quoted later as a global novelty claim.
