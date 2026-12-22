---
name: budgeted-sequential-search
description: Deterministically design the next affordable, diverse experimental batch and stopping decision from finite parameter domains, measured multi-response history, and explicit cost/time budgets. Use for downstream budgeted sequential search, not candidate-plan feasibility or version repair.
---

# Budgeted sequential search

## Trigger when

Use this Skill when the actual case supplies, or lets you faithfully normalize without inventing facts:

- finite numeric or enum parameter domains, preferably explicit `allowed_values`;
- at least one historical **measured** observation at an exact parameter setting, with every required response value and unit;
- one or more response definitions, especially conflicting multi-response objectives, with direction, measurement method, normalization bounds, and positive weights;
- per-run cost/minutes, total and spent budgets, batch size, rounds run/max rounds, and search weights/thresholds; and
- a request to rank unevaluated settings, choose the next affordable batch, preserve round traces, or decide whether to stop.

Typical requests are “given these completed runs and the remaining budget, which two settings should we test next?”, “update the sequential design after this round”, and “should we stop under this acquisition/target rule?”.

## Do not trigger when

- The main task is candidate-plan feasibility review, schema/version migration, or repairing several proposed plan versions. This Skill performs downstream sequential search instead.
- Domains are unbounded/continuous with no organizer-approved discretization, or required measurements/units are absent and would have to be invented.
- The user wants a literature-only protocol, a statistical confidence interval, Bayesian posterior inference, or a claim of model convergence. Nearest-distance exploration here is only a heuristic score.
- The task requires executing equipment, establishing safety approval, or treating predictions as measurements. The tool proposes and records; it does not run an experiment.

## Runtime workflow

1. Read the **actual** `/input/case.json` and `/input/task.md`; do not infer scientific content from a label. Record the original `case_id`, `output_contract`, `synthetic` flag, and source locations.
2. Run `prepare` immediately. It hashes the inputs and writes an honest partial `result.json` before search validation. If `case.json` embeds `search_plan`, `prepare` materializes it only when the declared plan path does not exist; otherwise the agent must author the normalized plan from actual evidence.
3. Create or inspect `/app/work/search_plan.json` using [search-schema.md](references/search-schema.md). Preserve source facts. Include original response measurement definitions, controls, resources, assumptions, risks/exceptions, execution steps, and expert-confirmation items. Every evidence citation must resolve against an actual input file by JSON Pointer or line anchors.
4. Run the deterministic search. Read [acquisition-method.md](references/acquisition-method.md) before explaining rankings or stopping. Do not rename any original output-contract field: the implementation uses a `contract_fields` fallback, places values in `contract_results`, and mirrors them under their original top-level names and declared shapes.
5. Inspect all candidates, the selected batch, strict budget arithmetic, stop reasons, historical observations versus predictions, and current/previous round traces. Run `finalize` after any permitted manual report improvement. Never change a prediction into an observation.
6. After real new measurements arrive, append them with exact settings, response values/units, actual cost/minutes and round; update `rounds_run`, spent budgets, and `previous_rounds`; then rerun. Replication remains excluded unless `replication_requested: true` is explicit.

### Commands

The CLI is standard-library-only Python 3 and uses no randomness:

```bash
python3 -B /skills/weekly-skill/scripts/sequential_search.py prepare \
  --input /input --work /app/work --output /app/output \
  --search-plan /app/work/search_plan.json

python3 -B /skills/weekly-skill/scripts/sequential_search.py run \
  --input /input --work /app/work --output /app/output \
  --search-plan /app/work/search_plan.json

# Standalone final audit; run already calls prepare, execute, and finalize.
python3 -B /skills/weekly-skill/scripts/sequential_search.py finalize \
  --input /input --work /app/work --output /app/output \
  --search-plan /app/work/search_plan.json
```

All four path options are explicit in the interface and default to the shown runtime paths. `run` requires the normalized plan to exist after preparation. Validation errors return nonzero and preserve partial outputs.

## Outputs and completion

The output directory contains:

- `result.json`: `case_id`, `status`, `sources`, `uncertainty`, `change_records`, `synthetic`, every original output-contract field, and `contract_results`;
- `next_batch.json`: selected settings with prediction labels, estimated resources, selection events, and stopping state;
- `candidate_scores.csv`: every remaining candidate, predicted responses, normalized utilities, nearest distance, cost fraction, and acquisition;
- `search_trace.json`: historical measured observations, unmodified `previous_rounds`, and the current scoring/selection round;
- `optimization_report.md`: executable plan context, measurements, controls, resources, assumptions, risks/exceptions, expert confirmation, and arithmetic summary;
- `validation.json`: checks or structured errors; and
- `run_manifest.json`: input/plan/script/artifact hashes and dependency declaration.

`status: complete` is allowed only after all contract fields and validation/artifacts pass. A fully reviewed stop with an empty `next_batch` can still be complete. Use `missing_material` for absent required facts/files, `cannot_judge` for readable but invalid or contradictory scientific/search inputs, and `execution_failure` for runtime/I/O/finalization failures. Never silently repair out-of-domain observations, reversed normalization, unit mismatches, negative costs, or excessive Cartesian products.

## Synthetic local example

The bundled fictional example has two numeric parameters, three synthetic measured observations, two opposite-direction responses, and a real arithmetic budget. From `SKILL_DIR` (the directory containing this `SKILL.md`), reproduce it with disposable work/output directories:

```bash
WORK="$(mktemp -d)"
OUT="$(mktemp -d)"
python3 -B scripts/sequential_search.py run \
  --input examples/synthetic/input \
  --work "$WORK" \
  --output "$OUT" \
  --search-plan examples/synthetic/input/search_plan.json
```

The checked-in outputs are real generated **synthetic** outputs, not formal platform results. The current example selects `(temperature_c=70, airflow_m_s=1.0)` and `(temperature_c=40, airflow_m_s=1.5)`, commits cost 20 and 60 minutes, and leaves both remaining budgets at zero. Predictions still require measurement.

## Boundaries and safety

The absolute Cartesian-product cap is 50,000 candidates; a lower plan `candidate_cap` is also enforced before generation. Calculations use `Decimal`, deterministic sorting, and no random seed. IDW is interpolation rather than a calibrated predictive model; sparse or non-representative history can mislead. Safety thresholds, ethics, calibration, resource availability, measurement suitability, and expert approvals remain explicit confirmation items, never inferred approvals.
