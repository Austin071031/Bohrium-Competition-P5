---
name: evidence-bound-plan
description: >-
  Generate, compare, or revise experiment plans when research sources, explicit
  resource constraints, finite parameter domains, or multiple candidate versions
  must remain traceable. Use for requests to make a plan executable, validate its
  arithmetic, justify controls and parameters, or reconcile plan revisions with
  evidence. Do not use for a literature review alone, analysis of existing data,
  manuscript editing, or replacing laboratory safety and ethics review.
---

# Evidence-bound experiment planning

Build a plan whose factual premises, parameter choices, candidate dispositions,
and calculations can be independently checked. The main risk controlled here is
unsupported scientific or operational content entering an otherwise polished
plan. This Skill does not provide a rendering pipeline and does not certify that
a proposed experiment is safe or approved.

## Runtime contract

- Resolve supporting files from the installed Skill directory, not the process
  working directory. In the official harness this is `/skills/weekly-skill`.
- Read the actual `/input/case.json`, `/input/task.md`, and every material named
  by the case. Labels and filenames are not evidence of content.
- Use `/app/work` for inventories, notes, the evidence ledger, and audits. Put
  final editable artifacts in `/app/output`.
- `/app/output/result.json` must contain the exact original `case_id`, every
  field declared by the original `output_contract`, `status`, `sources`,
  `uncertainty`, and `change_records`. Do not rename contract fields or hide the
  main plan only in an extra file.
- Save an honest `status: "partial"` result as soon as the contract is known.
  Populate fields incrementally. Use empty structures or explicit unresolved
  objects where their contract permits; never invent content to obtain a
  syntactically complete result.
- Only Python 3 and its standard library are required for the scripts. Source
  PDFs still require the environment's actual PDF reading or rendering tools.

## Procedure

### 1. Freeze identity, scope, and an early partial

Read the full task and case before designing. Record the requested action
(generate, compare, revise, or explain), research question, deliverables, hard
constraints, available materials, and explicit exclusions. Preserve source and
case versions exactly as supplied.

Create `/app/output/result.json` immediately with the original `case_id`, all
`output_contract` fields, `status: "partial"`, empty or provisional source and
change lists, and a concrete statement of what remains unresolved. Update this
file after each substantive stage so a later failure cannot erase all work.

Run the inventory from the resolved Skill directory:

```bash
python3 "$SKILL_DIR/scripts/evidence_audit.py" inventory \
  --case /input/case.json --input-dir /input \
  --out /app/work/input-inventory.json
```

The inventory hashes text and binary files but does not parse them. A hash is not
proof that a source was read. Inspect the inventory for missing files, duplicate
names, and input/contract mismatches before relying on it.

### 2. Establish the evidence ledger before optimizing

Create `/app/work/evidence-ledger.json` using `references/ledger-schema.md`.
For each source, record a stable ID, actual path or citation, source version
where available, and a locator that another reviewer can reopen. Mark `read:
true` only after reading the relevant content. Every source used by a
`source_fact` must also carry `anchor` and `verbatim`: use 1-based `L<n>` or
`L<n>-L<m>` for UTF-8 text and an RFC 6901 JSON Pointer for JSON. Copy a short,
contiguous excerpt exactly; the audit rejects missing anchors and mismatched text.

For PDFs, record the original page and section or table in `locator`. Read the
actual PDF with the environment's tools. When direct text anchoring is
unavailable, save a UTF-8 extraction under `/app/work`, record the original PDF
and extraction method, and anchor the extracted lines. Use rendered pages/OCR
when extraction is incomplete and state that limitation. Do not convert titles,
abstracts, metadata, or filenames into claims about full-text findings.

Classify every important statement:

- `source_fact`: directly supported by an identified, read source and locator;
- `calculation`: recomputed from declared operands and units;
- `assumption`: an explicit premise not established by the supplied material;
- `proposal`: a design choice, not a claimed observed result;
- `unresolved`: missing, conflicting, or illegible information that changes a
  decision.

Keep exact quotations or faithful data transcriptions in working notes when
they are needed to verify a claim. Do not cite a source for a stronger statement
than it supports. Supplied prospective prices, booking windows, and resource
contracts are scenario constraints, not vendor quotations or measured future
performance.

### 3. Translate the objective into a testable design

Write one or more hypotheses with a defined comparison, response, direction or
decision criterion, and scope. Give each hypothesis stable links to its actual
independent variable, dependent variable, and control IDs. Keep the comparison,
effect rule, scientifically valid null rule, technical inconclusive rule,
exclusion rule, and inference scope as separate fields so they can be projected
into the main result without paraphrase. Operationalize variables rather than
listing names:

- independent variables: levels, units, allowed domain, assignment method;
- dependent variables: instrument/assay, measured quantity, unit, timing,
  aggregation and quality-control rule;
- controlled variables: target value or range and monitoring method;
- confounders: plausible causal route and the randomization, blocking, blinding,
  stratification, or control used to limit it.

For every control, state the specific alternative explanation it excludes.
Include blank, negative, positive, vehicle, baseline, or dose/reference controls
only where scientifically relevant; do not add controls as decoration. Tie each
hypothesis to at least one comparison and one interpretable outcome. Define
replication units separately from repeated measurements. Do not claim a power
calculation without its actual inputs.

### 4. Audit all candidate versions exactly once

Discover candidate IDs from the case, including all versioned candidate plans.
Populate `candidate_revisions` with exactly one `retain`, `revise`, or `reject`
per candidate and a reason tied to evidence or a hard constraint.

Compare candidates on hypothesis coverage, variable definitions, control
validity, parameter domains, resource availability, schedule/cost, and failure
handling. A synthesized final plan does not eliminate this bookkeeping. In each
`change_records` entry identify the candidate or prior version, the changed
element, before/after content, reason, evidence IDs, and the consequence for
interpretation or feasibility. Preserve rejected alternatives when they explain
why the selected plan is narrower.

### 5. Make parameters, resources, time, and cost executable

For every critical parameter record value, unit, allowed minimum/maximum or
finite allowed values, source/basis, affected step, and out-of-range action.
Never silently convert units or expand a finite domain. Distinguish:

1. explicit task constraints and safety/ethics boundaries;
2. actual source, equipment, reagent, booking, and budget constraints;
3. candidate-plan choices;
4. proposed optimizations.

A lower-priority preference cannot relax a higher-priority constraint. If
constraints conflict, preserve the conflict, identify the minimum decision or
additional resource needed, and return `partial` rather than silently dropping
a group or exceeding a limit.

Bind steps to supplied equipment capabilities, material specifications,
consumables, sample amounts, durations, dependencies, and personnel needs. A
model number may be reported only when supplied or actually verified. Otherwise
state the required capability and an equipment-availability confirmation item.
Calculate totals, well/sample counts, costs, and durations from explicit operands
in `calculations`; show the unit and do not mix currencies or price bases.

### 6. Precommit interpretation and exception handling

For each primary outcome define the comparison, summary statistic or decision
rule, inclusion/exclusion rule, repeat handling, and conclusion boundary before
the experiment. For every hypothesis, precommit separate `effect_rule`,
`null_rule`, and `inconclusive_rule` values linked to its dependent variable and
controls. State any direction, effect threshold, and threshold basis; if none is
supplied, identify a proposed threshold as a proposal or retain the limitation.
Separate technical failure from a scientifically valid null result, and do not
call a non-significant or zero observed difference evidence of equivalence
without an equivalence margin and suitable analysis.

Each important risk needs an observable trigger, immediate containment action,
stop criterion, diagnostic branch, recovery or fallback, affected outputs, and
owner/confirmation need. Cover relevant contamination, no signal, saturation,
poor reproducibility, missing samples, device unavailability, exhausted budget,
and out-of-range parameters without assuming they apply to every domain. Safety
and ethics items remain expert confirmation items; this Skill does not approve
them.

### 7. Finalize and audit

Write the complete main plan into the contract-defined result fields. A useful
companion `/app/output/experiment-plan.md` may present the same content, but must
not replace required JSON fields. Copy the final ledger and audit report to
`/app/output` when useful for review.

Run:

```bash
python3 "$SKILL_DIR/scripts/evidence_audit.py" audit \
  --case /input/case.json \
  --result /app/output/result.json \
  --ledger /app/work/evidence-ledger.json \
  --input-dir /input --work-dir /app/work \
  --out /app/work/audit-report.json
```

An exit code of `2` means errors remain. Correct genuine errors and rerun. If
the information needed to correct them is unavailable, retain the failed report,
describe the exact limit in the result, and use `partial`. A zero exit means the
encoded checks passed; it does not prove source truth, scientific adequacy, or
safety. `warning` and `skipped` checks must be reviewed rather than described as
passes.

Use `success` only when all required fields are populated, all discovered
candidates have a disposition, arithmetic and parameter checks pass, and no
unresolved item blocks execution. Use `partial` for missing/illegible material,
unresolved constraint conflicts, unavailable equipment or prices, and expert
confirmations that prevent execution. Use `failed` only when no meaningful
contract-shaped result can be produced.

## Synthetic example

`examples/synthetic/` contains a deliberately small, synthetic colorimetry
planning case. It is not an official case, an empirical result, or a benchmark
score. See its `README.md` for the two audit commands and the intentional failure
case.

## Boundaries

Do not infer source content from a domain label, fabricate citations, equipment
specifications, prices, bookings, approvals, or observations, or optimize by
silently weakening the research question. This Skill supports planning and
review; accountable researchers remain responsible for protocol approval,
training, safety, ethics, and final execution decisions.
