# Release-route rules

## Scope and closest non-trigger

This layer selects among reviewed plan versions and specifies what must be completed **before experimental work starts**. It does not replace incident response during execution, statistical analysis, ethics review, or domain-expert authorization.

A release route is a counterfactual statement: **if** the listed actions produce the stated completion evidence, **then** the prospective decision may be reconsidered. It never changes the plan's current `go`, `conditional_go`, `no_go`, or `unknown` decision.

## Reviewer-authored fields

Add these optional top-level fields to `resource_review.json` after completing the seven-dimension review:

- `release_actions`: atomic, pre-start actions;
- `release_routes`: one or more coherent sets of actions for a plan;
- `selection`: the preferred existing version and the reasons alternatives were not selected.

Each action requires:

| Field | Meaning |
|---|---|
| `action_id` | Stable identifier, unique within the case |
| `plan_version` | Exact reviewed version identifier |
| `action_type` | `confirm`, `procure`, `reschedule`, `substitute`, `redesign`, `expert_review`, or another explicit type |
| `action` | Observable work to perform, not “pay attention” or “optimize further” |
| `owner` | Responsible role named in the scenario; do not invent a person or authorization |
| `completion_evidence` | Artifact or observation that allows another reviewer to decide whether the action is complete |
| `dimensions` | Seven-dimension keys addressed by this action |
| `resource_requirements` | Exact `resource_matches.requirement` strings addressed by this action |
| `evidence_ids` | Existing source anchors supporting the need and proposed route |
| `resource_time_cost_impact` | New supported quantities, a qualitative supported effect, or an explicit unknown; never invent prices, lead times, or capacity |

At least one of `dimensions` and `resource_requirements` must be nonempty. Use one action for one independently completable unit of work. Do not hide several procurement, approval, and redesign steps inside a single action.

Each route requires `route_id`, `plan_version`, `action_ids`, `prospective_decision`, `residual_conditions`, and `rationale`.

- `prospective_decision=go` is structurally accepted only when every current `issue`/`unknown` dimension and every `purchase`/`unavailable`/`unknown` resource requirement is addressed by a selected action, and no residual condition remains. This is a completeness check, not scientific certification.
- `prospective_decision=conditional_go` requires explicit residual conditions. Preserve those conditions in the final brief.
- Use `unknown` when the action produces new evidence that must be reviewed before any feasibility conclusion. Use `no_go` when a hard violation remains.
- A redesign creates a new plan version. Do not silently treat edited values as an already approved version; require a fresh seven-dimension review.
- If no source-supported route exists, omit the route and retain the current decision. Do not manufacture a path to `go`.

`selection` requires `preferred_version`, `basis`, and `evidence_ids`. Select only an actually reviewed existing version. Explain relevant scientific, resource, timing, sample, safety, and ethics tradeoffs. The number of blockers or actions is not a quality score; a shorter route does not make a scientifically inferior plan preferable.

## Failure isolation

`release_routes.py` checks route structure, source references, version links, action coverage, and decision-condition consistency. Its diagnostics are written to `route_validation.json` and do not alter the base audit's `result.json`, `validation.json`, scientific decisions, or process exit status. Missing route content therefore remains a specific limitation rather than invalidating an otherwise complete seven-dimension audit.

For standalone route validation, a nonzero exit indicates malformed route content. When called by `resource_audit.py finalize`, these route errors are deliberately non-destructive; correct them and rerun to obtain a complete route artifact.

## Output interpretation

- `release_routes.json`: machine-readable current decisions, open items, actions, routes, and optional version selection.
- `decision_brief.md`: decision-ready rendering with current/prospective decisions visibly separated.
- `route_validation.json`: route-layer errors and warnings only.

The current decision is authoritative for the unmodified input. A prospective decision is not evidence that an action has occurred, a resource has become available, an approval has been granted, or a redesign is feasible.
