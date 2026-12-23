---
name: experiment-plan-duo
description: >-
  Generate or revise source-grounded, executable experiment plans with linked
  hypotheses, measurements, controls, and precommitted decision rules; deliver
  them as contract-complete JSON, readable Markdown, schedules, budgets,
  parameter/risk registers, and verifiable manifests. Use when a research case
  includes actual sources, candidate plan versions, finite parameter domains,
  resource or booking constraints, and requires both evidence audit and
  deterministic delivery. Do not use for literature review alone, existing-data
  analysis, manuscript editing, or replacing safety and ethics review.
---

# Dual-direction experiment planning

This entry point combines two independently usable modules without sharing code
or resources between them:

- `modules/evidence-bound-plan`: upstream source fidelity, candidate disposition,
  finite parameter domains, and safe arithmetic;
- `modules/plan-delivery-studio`: downstream deterministic rendering, hypothesis
  decision-rule linkage, dependency scheduling, decimal budgets, contract
  projection, and byte verification.

The modules remain separate works. This file only orders their execution and
prevents a structurally successful renderer from upgrading an evidence-partial
result to `success`.

## Required startup reading

Read the actual `/input/case.json`, `/input/task.md`, and all supplied materials.
Then read both module `SKILL.md` files and their referenced schemas before using
their scripts. Resolve the installed root from this Skill's location; in the
official harness it is `/skills/weekly-skill`. Do not use the process working
directory to locate resources.

The original case and task always override the synthetic examples. Never infer
source content from a filename or domain label, and never copy a bundled example
as an official answer.

## Output and status contract

- Work in `/app/work`; deliver editable artifacts in `/app/output`.
- Save `/app/output/result.json` early with the exact original `case_id`, every
  original `output_contract` field at the top level, `status: "partial"`,
  `sources`, `uncertainty`, and `change_records`.
- Populate all required fields incrementally with actual, source-grounded
  content. Do not invent facts to make the structure complete.
- `success` requires both module gate sets to pass and no unresolved item that
  blocks execution. Missing sources, unavailable resources, unresolved
  conflicts, or required expert approval produce an honest `partial`.
- Preserve all usable partial artifacts and exact diagnostics. A mechanical pass
  does not establish scientific truth, source quotation fidelity, or safety.

## Stage 1 — evidence and constraint gate

Follow `modules/evidence-bound-plan/SKILL.md`, with the orchestration paths below
used instead of promoting an unverified result to the final output directory.

```bash
ROOT=/skills/weekly-skill
python3 "$ROOT/modules/evidence-bound-plan/scripts/evidence_audit.py" inventory \
  --case /input/case.json --input-dir /input \
  --out /app/work/input-inventory.json
```

Read the actual sources, including PDF pages where applicable. Build
`/app/work/evidence-ledger.json` and `/app/work/evidence-result.json`. Every
`source_fact` citation must include an exact `verbatim` excerpt and an auditable
`anchor`: JSON Pointer for JSON, or 1-based line range for UTF-8 input/extracted
text. For PDF extraction, retain the original page/table locator and extraction
method. Record all candidate versions exactly once, operationalize variables and
controls, preserve finite parameter domains and resource constraints, and declare
every arithmetic expression and operand. Carry the same source IDs and exact
locators into the contract-defined evidence/source fields of the main result.

```bash
python3 "$ROOT/modules/evidence-bound-plan/scripts/evidence_audit.py" audit \
  --case /input/case.json --result /app/work/evidence-result.json \
  --ledger /app/work/evidence-ledger.json \
  --input-dir /input --work-dir /app/work \
  --out /app/work/evidence-audit.json
```

Review every error, warning, and skipped check. If errors or blocking unresolved
items remain, update `/app/output/result.json` from the evidence-partial result,
retain its exact limits, and copy the inventory and audit report to
`/app/output`. Do not run the renderer in a way that overwrites this partial with
`success`. A delivery preview may remain in `/app/work`, clearly not promoted.

## Stage 2 — isolated delivery candidate

Only when the evidence design is ready for compilation, follow
`modules/plan-delivery-studio/SKILL.md`. Create `/app/work/plan.json` from the
actual evidence-grounded design. Put every original contract-defined value under
`deliverable`; include all canonical hypotheses, variables, controls, steps,
resources, risks, sources, uncertainties, and change records. Add one
`deliverable_bindings` entry per non-empty scientific core list (hypotheses,
variables, controls, steps, resources, and risks), targeting an original
contract field. The renderer deep-copies these full records into the scored
payload; do not hand-write an abbreviated or empty second copy. Keep narrative
summaries only as additional keys, never as substitutes for projected records.

Render into an isolated candidate directory, not directly over the early partial:

```bash
python3 "$ROOT/modules/plan-delivery-studio/scripts/render_plan.py" \
  --case /input/case.json --plan /app/work/plan.json \
  --output-dir /app/work/delivery-candidate
python3 "$ROOT/modules/plan-delivery-studio/scripts/verify_delivery.py" \
  --case /input/case.json --plan /app/work/plan.json \
  --output-dir /app/work/delivery-candidate
```

The renderer uses relative-minute DAG scheduling and Decimal line arithmetic. It
does not create wall-calendar bookings, exchange rates, missing prices, or
scientific evidence. Its eight generated artifacts must remain mutually derived
from `plan.json`; never hand-patch only one of them.

## Stage 3 — cross-gate and promotion

Rerun the independent evidence audit against the candidate `result.json` because
normalization can omit or alter required content:

```bash
python3 "$ROOT/modules/evidence-bound-plan/scripts/evidence_audit.py" audit \
  --case /input/case.json \
  --result /app/work/delivery-candidate/result.json \
  --ledger /app/work/evidence-ledger.json \
  --input-dir /input --work-dir /app/work \
  --out /app/work/delivery-evidence-audit.json
```

Promote the candidate to `/app/output` only when:

1. the renderer and delivery verifier both exit zero;
2. the candidate evidence audit exits zero and its warnings/skips are reviewed;
3. the actual Markdown and CSV files have been read for semantic fidelity;
4. no uncertainty or expert confirmation blocks execution.

Copy all eight candidate artifacts together so their manifest remains valid.
Also copy `input-inventory.json`, `evidence-ledger.json`, and
`delivery-evidence-audit.json` as review companions. If any gate fails, correct
`plan.json` or the evidence design and repeat both gates. If the missing input
cannot be corrected, do not promote the candidate: retain a contract-complete
`partial` result and state which gate failed and why.

## Required scientific and operational content

Regardless of rendering, the final plan must contain testable hypotheses,
operational variables, purpose-specific controls, replication units, executable
steps, parameter values with units/domains/bases, actual resource specifications,
time dependencies and costs, interpretation rules, and risk records with
triggers, containment, stop criteria, diagnostics, fallbacks, and owners. For
each hypothesis, link actual independent/dependent variable IDs and control IDs;
write separate comparison, effect, null, inconclusive, exclusion, and scope rules.
The effect rule states the statistic and any direction/threshold with its basis;
the null rule requires valid measurements, while the inconclusive rule handles
technical failure. Do not infer equivalence without a margin or invent a missing
threshold. Each candidate version needs one reasoned disposition and each
substantive revision a change record. Supplied prices and booking contracts are scenario inputs, not
external quotes or approvals.

The skills do not replace accountable researchers' safety, ethics, equipment,
or execution review. No Office, slide, diagram, PDF, or preview is claimed for
this text-only delivery.

## Local evidence, not benchmark claims

Both module directories contain distinct, explicitly synthetic minimal examples
with real generated outputs and intentional failure fixtures. Their local passes
do not represent official cases, measured scientific outcomes, baseline gains,
or platform scores.
