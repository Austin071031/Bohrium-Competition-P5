---
name: feasibility-proof-repair
description: Extract finite parameter domains and resource rules from supplied materials, certify three versioned candidate experiment plans with exact Decimal arithmetic and checked evidence anchors, reject infeasible selections, compare versions, and optionally propose but never adopt scalar repairs.
---

# Feasibility proof and repair

## When to trigger

Use this Skill when the supplied case contains **three fixed/versioned candidate plans** and asks for any combination of:

- extraction of numeric bounds, inclusivity, steps/origins, finite allowed sets, units, or equipment interlocks;
- exact feasible/infeasible/unknown certification, linear cross-parameter checks, resource cost/time budgets, or selection validation;
- comparison of declared plan versions, provenance/verbatim evidence checks, or nearest in-domain scalar repair proposals;
- a structured experimental contract covering parameters, response definitions, search/stopping rules, cost, controls, resources, assumptions, risks/exceptions, and human confirmation.

## Do not trigger / boundary

Do **not** use this as a sequential surrogate/Bayesian optimizer, acquisition-function search, new-lab-protocol generator, response predictor, or automatic repair/execution tool. It does not infer missing constraints, certify real-world safety, claim future response performance, or replace scientific review. Cases without versioned candidate plans or without machine-checkable constraints need a different approach; report missing material rather than fabricating structure.

## Required runtime workflow

Resolve `SKILL_DIR` to the directory containing this `SKILL.md`; all Skill resources are resolved from that directory, never from a checkout-specific path. Python 3 and the standard library are the only runtime dependencies.

1. **Read the actual `/input/case.json` and `/input/task.md` and all cited source material.** Do not infer content from a label or reuse the synthetic values.
2. Run prepare with explicit paths. This hashes the input inventory and writes a partial `/app/output/result.json` immediately:

   ```bash
   python3 "$SKILL_DIR/scripts/feasibility_audit.py" prepare \
     --input /input --work /app/work --output /app/output \
     --audit /app/work/feasibility_audit.normalized.json
   ```

3. Read `references/audit-schema.md` and `references/method.md` from `SKILL_DIR`. Author `/app/work/feasibility_audit.normalized.json` from the actual sources. The prepare template contains no answer content.
   - Preserve `case_id`, the synthetic flag, and every original `output_contract` key and declared shape.
   - Put completed agent-authored values in `contract_results`; `contract_fields` is only a fallback for original fields absent there. The final result also exposes each field at the top level.
   - Anchor every domain, plan, constraint, resource, budget, and version change to checked citations. Populate uncertainty, assumptions, controls, response measurement definitions, resources, risks/exceptions, and human-confirmation items in the contract results. Do not present unconfirmed advice as operational approval.
   - Set `selected_plan` only to a proposed plan. The engine must independently compute it feasible or finalize fails. Use `null` when no feasible candidate is selected.
4. Finalize and retain all artifacts:

   ```bash
   python3 "$SKILL_DIR/scripts/feasibility_audit.py" finalize \
     --input /input --work /app/work --output /app/output \
     --audit /app/work/feasibility_audit.normalized.json
   ```

`run` combines prepare and finalize only when `--audit` already names a fully authored audit. Do not run it against an empty prepare template expecting certification.

Finalize also projects the computed certificate into reserved slots in the original `optimization_summary`, `parameters`, `cost`, and `search_strategy` fields when those fields have their documented object/array shapes. Agent-authored response definitions, controls, assumptions, risks, and confirmation items are not rewritten. Independently verify the published main result rather than inspecting only the side certificate:

```bash
python3 "$SKILL_DIR/scripts/contract_projection.py" \
  --case /input/case.json \
  --result /app/output/result.json \
  --certificate /app/output/feasibility_certificate.json
```

The verifier exits 2 if a certified selection, candidate state/reason, feasible domain, exact cost/minute total, budget check, or fixed-candidate audit-round projection is missing, stale, altered, or differs between a top-level field and `contract_results`.

## Outputs and status

The CLI writes `result.json`, `feasibility_certificate.json`, `parameter_audit.csv`, `constraint_report.md`, `validation.json`, and `run_manifest.json`. It uses Decimal arithmetic, exact finite-domain/linear/budget tests, input hashes, version comparisons, and separate cross-constraint what-if checks for proposed repairs. Repairs are always `proposed_not_adopted`.

- `complete`: schema, citations, required contract fields/shapes, hashes, and selection validation all pass. A scientifically valid review in which every candidate is infeasible may still be `complete`, with `selected_plan: null`.
- `missing_material`: required material is absent; explain what is missing.
- `cannot_judge`: validation or unresolved evidence prevents a certified conclusion. Any validation error exits nonzero and preserves partial output plus honest `validation.json`.
- `execution_failure`: an unexpected runtime/IO failure; do not disguise it as an infeasible scientific result.

An explicitly declared `missing_material` or `cannot_judge` review must have limitations and a null selection. Plan-level unresolved items belong in `plans[].unknowns`; a known violation makes a plan infeasible, otherwise unresolved items make it unknown. An infeasible or unknown requested selection is a validation error.

## Runnable synthetic example

The bundled example is **SYNTHETIC, fictional, and benign**. It is not an official answer, real protocol, quote, approval, or measured result. Version v1 violates a scalar temperature domain; v2 passes scalar domains but violates a fictional equipment-interlock equation; v3 is fully feasible and requested for selection. The example includes real CLI-generated artifacts under `examples/synthetic/output`.

From `SKILL_DIR`, reproduce it using disposable work/output directories:

```bash
WORK="$(mktemp -d)"
OUT="$(mktemp -d)"
python3 scripts/feasibility_audit.py run \
  --input examples/synthetic/input --work "$WORK" --output "$OUT" \
  --audit examples/synthetic/feasibility_audit.normalized.json
```

Inspect `validation.json` and the certificate before reusing any result. No external service, credential, installation, or network access is needed.
