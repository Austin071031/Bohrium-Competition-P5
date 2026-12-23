---
name: constraint-search-duo
description: Optimize source-grounded experimental parameters by first certifying three versioned candidates against finite domains, interlocks and budgets, then, when measured response history exists, designing an affordable sequential batch with explicit stopping rules. Use for constrained experimental-parameter recommendations; not for experiment execution, unbounded search, invented measurements, or safety approval.
---

# Constraint proof and budgeted sequential search

This root is only the single-submission orchestrator for two independent works:

- `modules/feasibility-proof-repair`: exact provenance, finite-domain, linear-interlock, version and resource-budget certification; no response predictor.
- `modules/budgeted-sequential-search`: measured-history IDW ranking, exploration, cost-aware diverse batching and stopping; no candidate-version repair.

The modules do not import or read each other's files. Read both module `SKILL.md` files and their references before use. The actual `/input/case.json`, `/input/task.md` and source materials always override every synthetic example.

## Runtime contract

Resolve `ROOT` from the directory containing this file; in the official harness it is `/skills/weekly-skill`. Use Python 3 standard-library scripts only. Work under `/app/work`; final editable artifacts belong under `/app/output`. Save a partial root `result.json` before detailed review. It must contain the exact `case_id`, every original `output_contract` field with its original name and shape, `status`, `sources`, `uncertainty`, and `change_records`. Never copy an example as an official answer or invent a measurement, price, booking, approval, or constraint.

## Stage 1 — feasibility gate and early partial

```bash
ROOT=/skills/weekly-skill
python3 "$ROOT/modules/feasibility-proof-repair/scripts/feasibility_audit.py" prepare \
  --input /input --work /app/work/feasibility --output /app/output \
  --audit /app/work/feasibility/feasibility_audit.normalized.json
```

Read actual sources and author the normalized audit exactly as the module schema requires. Populate the original contract with hypotheses, variables, controls, parameter values/units/domains, response measurement and acceptance definitions, fixed-candidate comparison and stopping rule, resources, exact cost/time basis, assumptions, risks, exceptions, and human-confirmation items. For every response, state objective direction (or `not_declared`), acceptance criterion, validation/replicates, and source-grounded parameter relationships; label each relationship as measured, source-qualitative, hypothesis, or unknown, and never infer causality from constraint feasibility. Label candidate response values as measured, predicted, or not_available. Every explicit prospective resource/price/booking hard clause must either enter a supported deterministic check or the affected plan's `unknowns`; prospective satisfaction is not a confirmed booking. Then run:

```bash
python3 "$ROOT/modules/feasibility-proof-repair/scripts/feasibility_audit.py" finalize \
  --input /input --work /app/work/feasibility --output /app/work/feasibility-output \
  --audit /app/work/feasibility/feasibility_audit.normalized.json
```

Read `validation.json`, `feasibility_certificate.json` and `constraint_report.md`. The main `result.json` now carries the exact certificate in reserved slots of the original summary, parameter, cost, and search-strategy fields; do not leave the computed verdict only in a side artifact. Verify this projection explicitly:

```bash
python3 "$ROOT/modules/feasibility-proof-repair/scripts/contract_projection.py" \
  --case /input/case.json \
  --result /app/work/feasibility-output/result.json \
  --certificate /app/work/feasibility-output/feasibility_certificate.json
```

A nonzero exit from either command or a non-complete feasibility review blocks promotion and sequential optimization. Keep the early root partial and record the precise failed gate. An infeasible or unknown **requested** plan is a plan-level scientific result, not by itself a failed review: the engine records its rejection and certifies the latest feasible declared version (or the sole feasible one), with `fallback_applied=true` and an explicit `selection_basis`. This is a constraint-feasible alternative, not a response optimum. A complete review with no feasible candidate is a valid stop with `selected_plan=null`, not an execution failure; do not force a selection or start Stage 2.

## Stage 2 — sequential search only when supported

Run Stage 2 only when Stage 1 is complete with a feasible selection and the actual case supplies measured history at exact finite-domain settings, all response values/units and measurement definitions, explicit normalization scales, and prospective resource/search controls. If any necessary fact is absent, do not fabricate it: mark the sequential module `not_applicable` with the specific missing precondition; the fixed-candidate review remains the optimization result.

Follow the sequential module schema, then run:

```bash
python3 "$ROOT/modules/budgeted-sequential-search/scripts/sequential_search.py" prepare \
  --input /input --work /app/work/sequential --output /app/work/sequential-output \
  --search-plan /app/work/sequential/search_plan.json
# Author /app/work/sequential/search_plan.json from actual evidence, then:
python3 "$ROOT/modules/budgeted-sequential-search/scripts/sequential_search.py" run \
  --input /input --work /app/work/sequential --output /app/work/sequential-output \
  --search-plan /app/work/sequential/search_plan.json
```

Inspect all candidate scores, measured-versus-predicted labels, selection events, strict budgets and stop reasons. IDW predictions and nearest-distance exploration are ranking heuristics, not observations, confidence intervals, or convergence evidence.

## Stage 3 — publish without upgrading failures

For an applicable sequential review:

```bash
python3 "$ROOT/scripts/publish_duo.py" \
  --case /input/case.json \
  --feasibility-dir /app/work/feasibility-output \
  --sequential-dir /app/work/sequential-output \
  --sequential-state applicable --output /app/output
```

When sequential search is not supported or no feasible candidate exists:

```bash
python3 "$ROOT/scripts/publish_duo.py" \
  --case /input/case.json \
  --feasibility-dir /app/work/feasibility-output \
  --sequential-state not_applicable \
  --reason "State the exact missing precondition or no-feasible-candidate stop." \
  --output /app/output
```

The publisher enforces matching case ids, preserves every original contract field from the feasibility result, adds a top-level `sequential_search` disposition, and never upgrades a failed module. It writes `result.json`, `validation.json`, `run_manifest.json`, `duo_report.md`, and isolated `feasibility/` plus optional `sequential/` artifact directories. Read the root result and report after publication. `complete` requires a complete feasibility review and either a complete applicable sequential review or a documented not-applicable disposition. Missing material, inability to judge, and execution failure remain distinct; no real-world execution or approval is implied.

## Local synthetic evidence

Each module directory contains its own clearly labeled fictional input, invocation, real generated output, and negative-test behavior. They are interface/mechanism checks only, not fixed-case answers, baseline comparisons, measured future responses, or platform scores. Run `python3 modules/feasibility-proof-repair/scripts/selection_recovery_selftest.py` from this root to check accepted, rejected-request fallback, null-request fallback, all-unknown stop, arithmetic preservation, and projection-tamper rejection.
