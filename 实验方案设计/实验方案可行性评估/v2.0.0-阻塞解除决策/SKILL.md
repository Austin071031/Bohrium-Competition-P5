---
name: release-route-feasibility-review
description: Review and compare versioned experimental plans, then turn feasibility blockers into source-linked pre-start release actions with owners, completion evidence, residual conditions, and an explicit version recommendation. Use for experiment-start readiness, resource shortfall, conditional release, or choosing among candidate plan versions. Not for executing experiments, real-time incident response, statistical analysis, general literature review, or inventing laboratory, vendor, redesign, or approval status.
---

# Release-route feasibility review

Assess the **actual supplied case**, then answer two separate questions: what is feasible now, and what evidence-supported actions could change that decision? The base engine validates evidence anchors, seven-dimension coverage, resources, arithmetic, versions, and the original output contract. The release-route engine organizes pre-start corrective actions without changing current scientific decisions.

## Runtime contract

- Inputs: `/input/case.json`, `/input/task.md`, and every referenced material. Extract or render actual PDFs before citing them; filenames and domain labels are not evidence.
- Work: `/app/work` for extracted text, notes, and `resource_review.json`.
- Outputs: `/app/output`. Preserve every original `output_contract` field in `result.json`, plus `case_id`, `status`, `sources`, `uncertainty`, and `change_records`. Save an honest partial result before substantive review.
- Dependencies: Python 3 standard library only. Resolve both scripts relative to this Skill's installed directory, not the process working directory or an author's machine.
- Budget: one prepare call, bounded source reading, one reviewer-authored JSON, then finalize. Improve the saved result incrementally rather than spending requests on decorative prose.

## Required procedure

1. **Prepare and preserve the contract.** Run:

   ```bash
   python3 <SKILL_DIR>/scripts/resource_audit.py prepare --input /input --work /app/work --output /app/output
   ```

   Read `source_manifest.json`, `resource_review.template.json`, the early `result.json`, `task.md`, and original `case.json`. If `output_contract` is prose rather than machine-readable fields, list its exact required top-level keys in `contract_fields`; never silently rename them.

2. **Bind observations to sources.** Inventory every plan version and the operative source for each hypothesis, control, parameter, resource, price, booking, sample, SOP, risk, and approval statement. Record stable evidence IDs in `sources`. `path` is relative to `/input` or `/app/work`; `locator` is a JSON Pointer for JSON or `L<n>`/`L<n>-L<m>` for extracted text, with a verbatim `quote`. Include PDF page and extraction details where relevant. Separate observed facts, deterministic calculations, reviewer inference, and unknowns.

3. **Review every version across all seven dimensions.** Cover `assumptions_variables`, `controls`, `equipment_materials`, `time_samples_cost`, `parameter_ranges`, `risks_exceptions`, and `ethics_safety`. Use `pass`, `issue`, `unknown`, or `not_applicable`; every row needs a concrete finding and evidence IDs. Absence after a stated search is not proof of satisfaction. Put exact hypotheses, variable roles, control purposes, steps, parameters, and判读标准 in the corresponding contract result or finding. A conditional plan needs observable `conditions` and a responsible `owner`.

4. **Match resources and recompute quantities.** Compare model, capability, accuracy/range, attachments, consumable specification, sample source/amount/storage, and booking window where applicable. Use `available`, `outsource`, `purchase`, `unavailable`, or `unknown`; name equivalence is not capability equivalence. Add consequential sample, volume, cost, elapsed-time, and capacity calculations using the operations in [evidence-resource-rules.md](references/evidence-resource-rules.md). Distinguish labor, equipment occupancy, waiting, turnaround, procurement, and parallel critical paths. Prospective prices and bookings remain prospective.

5. **Audit adjacent versions.** Supply one `change_records` item per adjacent pair with `from`, `to`, `change`, `reason`, `impact`, and `evidence_ids`. Recalculate affected resources and timings. A changed version does not inherit feasibility from its predecessor.

6. **Build pre-start release routes.** Read [release-route-rules.md](references/release-route-rules.md). For each non-`go` version, translate every actionable `issue`/`unknown` and unresolved resource requirement into `release_actions`: `action_id`, `plan_version`, `action_type`, `action`, `owner`, `completion_evidence`, `dimensions`, `resource_requirements`, `evidence_ids`, and `resource_time_cost_impact`. Group coherent actions into `release_routes` with a `prospective_decision`, residual conditions, and rationale. If no source-supported route exists, retain the current decision and say so; do not invent a route to `go`. A redesign is a new version requiring a fresh seven-dimension review, not an approved edit.

7. **Recommend an existing version when evidence permits.** Add `selection` with `preferred_version`, `basis`, and `evidence_ids`. Explain why the selected version is preferred and why alternatives remain conditional, unknown, or blocked. Do not rank scientific quality by blocker count or route length. If no version can be preferred, omit `selection` and state the unresolved tradeoff.

8. **Finalize and inspect both layers.** Put original-contract values in `contract_results`; set `completion_claim=complete` only after the base review is complete. Run:

   ```bash
   python3 <SKILL_DIR>/scripts/resource_audit.py finalize --input /input --work /app/work --output /app/output --review /app/work/resource_review.json
   ```

   This writes the original `result.json`, `resource_ledger.json`, `validation.json`, and `review.md`, plus `release_routes.json`, `route_validation.json`, and `decision_brief.md`. Correct base errors using `validation.json`. Correct route errors using `route_validation.json` and rerun. Route-layer errors do not alter the base verdict, base completion status, or base exit code; do not hide them or claim a complete route when they remain. Never edit validator findings to conceal an error.

## Decision and failure rules

- `go`: all required current start conditions are supported; residual nonblocking issues remain listed.
- `conditional_go`: each blocking uncertainty has a verifiable release condition and responsible owner.
- `no_go`: a confirmed hard constraint is violated and no source-supported route removes it.
- `unknown`: evidence is insufficient even to choose a conditional route.
- A route's `prospective_decision` is counterfactual. It applies only after all listed completion evidence is obtained and rechecked; it never changes the current decision or certifies real approval.
- Base `status=complete` describes review completeness, not plan feasibility. Missing sources, unreadable documents, absent contract keys, or incomplete seven-dimension coverage produce `partial` with specific limits.
- Missing material, inability to judge, and execution failure are different states. Do not fabricate citations, approvals, measurements, availability, future action completion, or benchmark improvements.

## Synthetic minimum example

The bundled example is entirely **synthetic**, not a formal test answer. From the Skill directory:

```bash
python3 scripts/resource_audit.py run \
  --input examples/synthetic/input \
  --review examples/synthetic/resource_review.json \
  --work /tmp/release-route-work \
  --output /tmp/release-route-output
```

It exercises three versions, seven-dimension and evidence review, resource arithmetic, a conditional booking release, an unsupported redesign retained as `unknown`, and selection of the currently feasible version. For standalone route checking:

```bash
python3 scripts/release_routes.py \
  --review examples/synthetic/resource_review.json \
  --output /tmp/release-route-only --synthetic
```
