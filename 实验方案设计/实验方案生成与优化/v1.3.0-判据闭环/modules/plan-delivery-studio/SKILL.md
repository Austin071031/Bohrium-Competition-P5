---
name: plan-delivery-studio
description: >-
  Turn a source-grounded experiment design into a deterministic, machine-checkable
  delivery with hypothesis-to-variable/control decision linkage, contract-preserving
  result.json, Markdown, dependency schedule, budget, parameter and risk registers,
  and hashed manifest. Use when a plan needs
  executable scheduling, arithmetic cost rollups, consistent editable artifacts,
  or byte-level reproducibility. Do not use as a substitute for reading research
  sources, judging scientific validity, analyzing results, or safety approval.
---

# Experiment-plan delivery studio

Compile an experiment design into a coherent set of text artifacts and verify
that the delivery preserves the original case contract. The controlled risk is
downstream drift: a JSON result, schedule, budget, and narrative disagreeing with
one another or silently omitting required fields. The renderer checks structure
and arithmetic; it does not certify scientific truth.

## Runtime contract

- Resolve all resources relative to the installed Skill directory. In the
  official harness use `/skills/weekly-skill`; do not assume the caller's working
  directory.
- Read the actual `/input/case.json`, `/input/task.md`, and supplied materials.
  Never infer their content from labels or use the bundled synthetic example as
  an official answer.
- Work in `/app/work`; write final artifacts to `/app/output`.
- `/app/output/result.json` must have the exact original `case_id`, every field
  in the original `output_contract` at the top level, `status`, `sources`,
  `uncertainty`, and `change_records`.
- Create a canonical `/app/work/plan.json` and an honest partial result early.
  The renderer writes all available artifacts before returning nonzero on
  validation errors, so recoverable partial work survives failures.
- Python 3 standard library is the only script dependency. Outputs are JSON,
  Markdown, and CSV. No Office, slide, diagram, PDF, or rendered preview is
  claimed or required for this text-only delivery.

## Procedure

### 1. Read and stage an honest partial

Extract the requested research objective, actual source material, three candidate
versions when present, output fields, hard resource/price/booking constraints,
finite parameter domains, and required validation. Preserve the original
`case_id` and `output_contract` without renaming fields.

Create `/app/work/plan.json` according to `references/plan-schema.md`. Put every
original contract-defined output value under `plan.deliverable`, using the exact
original key names. The renderer projects these values to the top level of
`result.json`; canonical sections such as `steps` and `resources` are also
retained. Do not place the sole copy of the main plan in an unrelated file.

Add `deliverable_bindings` using `references/plan-schema.md`. Bind each non-empty
canonical core list—hypotheses, variables, controls, steps, resources, and risks—
exactly once into an original contract object/array field. The renderer creates
these values by deep copy, so do not manually maintain abbreviated or empty
second copies. A contract field that remains only a high-level summary is not a
substitute for the full projected records. If no original contract field can hold
the required structured plan, preserve the limitation as `partial`.

If the design is incomplete, populate what is known and run the renderer to
obtain `status: "partial"` plus a diagnostic report. Do not fill missing prices,
bookings, equipment specifications, or evidence with plausible inventions.

### 2. Complete the scientific content before compilation

The Agent, not the renderer, must read the actual sources and develop or revise
the design. Cover the following in the canonical plan and required deliverable:

- hypotheses with a comparison, measurable response, and conclusion boundary;
  every hypothesis must explicitly link `independent_variable_id`,
  `dependent_variable_id`, and non-empty `control_ids` to declared records.
  Precommit `comparison`, `effect_rule`, `null_rule`, `inconclusive_rule`,
  `exclusion_rule`, and `scope` as separate non-empty fields. State the statistic,
  direction and threshold basis when applicable; distinguish a scientifically
  valid null from technical failure and from equivalence. Never invent a missing
  effect threshold merely to fill the schema;
- independent, dependent, controlled, and confounding variables with operational
  definitions, units, levels/ranges, measurement timing, and assignment method.
  Linked independent variables need explicit levels/value and units; linked
  dependent variables need measurement definitions and units;
- controls matched to the alternative explanations they exclude;
- ordered steps with parameters, sample/replication units, equipment/material
  requirements, decision criteria, and explicit dependencies;
- durations, resource quantities, actual supplied unit prices and currencies;
- observable risk triggers, containment, stop criteria, diagnostics, fallback,
  responsible owner, and required expert confirmations.

Compare every supplied candidate version and record substantive before/after
changes, reasons, source IDs, and effects on feasibility or interpretation. Do
not silently narrow a research question to fit budget or time. If constraints
conflict, retain the conflict in `uncertainty`, identify the decision needed,
and use `partial`.

A `verified` source status means the Agent actually checked that source content
and locator. Use `unverified` or `inaccessible` otherwise. A supplied prospective
price or booking remains a scenario contract, not a vendor quote or confirmed
reservation. No result may claim `scientific_truth_validated: true` merely
because rendering passed.

### 3. Normalize steps and resources for deterministic compilation

Use stable, unique IDs for steps, variables, controls, resources, risks, and
sources. Express step dependencies as a directed acyclic graph in
`depends_on`. Durations are non-negative minutes. The renderer computes relative
earliest start/end times without inventing dates, staff shifts, or bookings.
Parallel branches are valid; a missing dependency or cycle is an error and the
affected rows remain explicitly unresolved.

Express quantities and unit prices as finite non-negative JSON numbers or numeric
strings. Each priced item has a currency. Multiplication uses `Decimal`; totals
are grouped by currency without conversion. An unknown price remains blank and
causes a partial result rather than a fabricated total. Price basis, reusable
versus consumable status, and booking notes belong in the resource record.

Use `success` only after resolving errors that block the requested deliverable.
Use `partial` for missing contract fields, unresolved dependencies, unknown
prices or resources, unreadable sources, or unconfirmed constraints. Keep all
usable artifacts in either state.

### 4. Render

From the installed Skill directory run:

```bash
python3 "$SKILL_DIR/scripts/render_plan.py" \
  --case /input/case.json \
  --plan /app/work/plan.json \
  --output-dir /app/output
```

The deterministic artifact set is:

- `result.json`: original identity and contract fields, canonical plan content,
  status, sources, uncertainty, changes, and validation scope;
- `experiment-plan.md`: readable rendering of the same plan and computed tables;
- `schedule.csv`: dependency rows with relative earliest start/end minutes;
- `budget.csv`: item arithmetic and currency subtotals;
- `parameter-register.csv`: variables, controls, and step parameters;
- `risk-register.csv`: trigger, stop, diagnostic, mitigation, and fallback fields;
- `validation-report.json`: errors, warnings, and explicit validation limits;
- `manifest.json`: byte counts and SHA-256 for every artifact except itself.

Review `validation-report.json` and the actual Markdown/CSV content. A nonzero
exit is not a successful complete delivery. Fix genuine inconsistencies and
rerender, or retain the artifacts as `partial` with the exact unresolved cause.

### 5. Independently verify and inspect

```bash
python3 "$SKILL_DIR/scripts/verify_delivery.py" \
  --case /input/case.json \
  --plan /app/work/plan.json \
  --output-dir /app/output
```

The verifier rereads JSON and CSV, checks all original contract fields and source
status fidelity, independently resolves hypothesis-to-variable/control links and
all projection pointers, compares both scored and embedded values with the
canonical records, validates manifest hashes and sizes, reruns the renderer in a
fresh temporary directory, and compares all eight artifacts byte for byte. It
requires `status: "success"` for a zero exit. For a deliberate partial, inspect
`validation-report.json` and the partial result instead of describing verifier
failure as a platform malfunction.

Finally read `experiment-plan.md` and the tables as a user would. Check that no
required conclusion, caveat, source limitation, confirmation item, or change was
lost during normalization. If editing is needed, edit `plan.json` and rerender;
do not manually patch one derived artifact and leave the others stale.

## Synthetic example

`examples/synthetic/` contains a synthetic recycled-paper abrasion plan with a
three-step DAG and exact Decimal cost arithmetic. It is not an official case or
an empirical result. `broken-plan.json` intentionally omits a contract field and
references a missing dependency to demonstrate partial delivery. Commands are
in the example README.

## Boundaries

The compiler does not verify quotations, select scientifically valid controls,
infer sample size, prove safety, or turn assumptions into observations. No PDF or
Office preview is produced because the deliverables are editable UTF-8 text.
Accountable researchers must approve the scientific design, resource bookings,
safety/ethics requirements, and execution.
