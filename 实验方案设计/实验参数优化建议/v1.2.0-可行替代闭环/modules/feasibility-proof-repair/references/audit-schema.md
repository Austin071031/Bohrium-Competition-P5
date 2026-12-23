# Normalized audit schema (version 1.0)

The normalized audit is the agent-authored bridge from actual case material to deterministic checks. It is not a place for prewritten official answers. JSON numbers or decimal strings are accepted for arithmetic fields; decimal strings are recommended. The engine emits all exact decimals as strings and never uses binary floating point for certification.

## Top level

Required for a complete review:

| Field | Meaning |
|---|---|
| `schema_version` | Exactly `"1.0"`. |
| `case_id`, `synthetic` | Must exactly match the actual case. |
| `review_status` | `complete`, `missing_material`, or `cannot_judge`. |
| `citations` | Nonempty evidence-anchor array, described below. |
| `domains` | Nonempty finite parameter-domain array. |
| `plans` | Exactly three versioned plans, listed in source version order from oldest to newest. |
| `linear_constraints` | Array, possibly empty, of exact linear constraints. |
| `resources`, `budgets` | Nonempty resource catalog and explicit budgets. |
| `selected_plan` | Requested plan id or `null`; certification and any declared-version fallback are computed separately. |
| `version_changes` | Nonempty array of declared transitions and exact changed values. |
| `contract_fields`, `contract_results` | Objects keyed only by original `output_contract` names. Authored results take precedence; fields supplies fallback values. |
| `uncertainty`, `change_records` | Arrays disclosing limits and agent normalization actions. |
| `emit_repairs` | Optional boolean; default `true`. |

For `missing_material` or `cannot_judge`, provide nonempty `limitations`, `selected_plan: null`, matching identifiers, and contract mappings. Full scientific certification is skipped and the result honestly retains that status. Unexpected exceptions instead become `execution_failure`.

## Evidence anchors

Each citation has a unique string `id`, a relative `file`, exactly one locator, and `verbatim`:

```json
{"id":"C-TEMP","file":"case.json","pointer":"/material/domain/temperature","verbatim":"..."}
```

or:

```json
{"id":"C-TASK","file":"task.md","lines":"L3-L5","verbatim":"exact text on those lines"}
```

`file` is resolved first below `--input`, then below `--work`; absolute paths, `..`, missing files, and symlink escapes are rejected. JSON Pointer follows RFC 6901 escaping (`~0`, `~1`). For a string value, verbatim is the unquoted string. For any other pointer value, verbatim is compact UTF-8 JSON with sorted keys and no spaces, as produced by `json.dumps(value, sort_keys=True, separators=(",", ":"))`; decimals are represented as strings. For `Lx-Ly`, verbatim is the exact joined text of those inclusive lines without a trailing newline.

Citations are checked against current actual files. Every domain, plan, linear constraint, resource, budgets object, and version change needs a nonempty `evidence` array of citation ids. Any nested `evidence` or `citation_ids` array is checked for unknown ids. Contract narrative should carry item-level evidence anchors wherever practical.

## Finite domains

Common fields: unique `id`, nonempty `unit` (`"1"` for dimensionless), `kind`, and `evidence`.

Numeric range:

```json
{"id":"temperature_C","kind":"numeric","unit":"degC",
 "min":"50","max":"65","min_inclusive":true,"max_inclusive":true,
 "step":"1","origin":"50","evidence":["C-TEMP"]}
```

- Both finite `min` and `max` are required when either bound is used; `min <= max`.
- Inclusivity defaults to `true` when omitted.
- `step` must be positive; `origin` defaults to zero. `origin` without `step` is invalid. A value is on-grid only when `(value-origin)/step` is an integer.
- A numeric domain may instead, or additionally, declare a nonempty finite `allowed` array of unique numeric values. All declared restrictions apply.
- An enum domain requires a nonempty `allowed` array of unique strings and cannot have bounds, step, or origin.

To prevent pathological arithmetic, each decimal is limited to 100 significant digits and adjusted exponent magnitude 100. Arithmetic uses a Decimal context of precision 500; admitted values are not rounded in the declared calculations. Step membership uses exact Decimal remainder, not a rounded floating-point quotient.

## Plans and unresolved facts

```json
{"id":"v1","version":"1.0",
 "parameters":{"temperature_C":"70"},
 "parameter_units":{"temperature_C":"degC"},
 "resource_quantities":{"blend_run":"4"},
 "fixed_minutes":"5","unknowns":[],"evidence":["C-V1"]}
```

There must be exactly three unique plan ids and versions. `parameters` and `parameter_units` must exactly cover all domain ids: missing and unknown parameters are errors, and units must equal domain units. Numeric parameters must be decimal values; enum parameters must be strings. `resource_quantities` must exactly cover all resource ids and be nonnegative. `fixed_minutes` is nonnegative and defaults to zero.

`unknowns` is an optional array of nonempty unresolved reasons. Known violations take precedence and make the plan infeasible; otherwise nonempty unknowns make it unknown; otherwise it is feasible. Every explicit prospective resource/price/booking hard clause must map to a supported deterministic check or appear here with its precise unresolved scope and source citation. Prospective contractual satisfiability never implies an actual booking or current availability.

## Linear cross-parameter constraints

```json
{"id":"interlock","coefficients":{"temperature_C":"0.8","flow_mL_min":"5"},
 "term_units":{"temperature_C":"load_unit","flow_mL_min":"load_unit"},
 "sense":"<=","rhs":"90","unit":"load_unit","evidence":["C-INTERLOCK"]}
```

Coefficient ids must be known numeric parameters; empty, unknown, or enum coefficients are rejected. `sense` is `<=`, `>=`, or `==`. `term_units` must exactly cover coefficient ids and every declared converted term unit must equal the constraint `unit`. This validates the explicit accounting-unit declaration; it does not infer dimensional conversions from coefficient labels. Exact evaluation reports LHS, RHS, signed `lhs-rhs`, unit, and pass/fail reason.

## Resources and budgets

Each resource has a unique `id`, `unit`, common `currency`, nonnegative `unit_cost`, `setup_cost`, and `minutes_per_unit`, plus evidence. For each plan/resource:

- extended cost = `quantity * unit_cost + setup_cost` when quantity is positive, otherwise zero;
- resource minutes = `quantity * minutes_per_unit`;
- plan minutes = `fixed_minutes + sum(resource minutes)`.

Budgets require one currency shared by all resources, nonnegative `total_cost` and `total_minutes`, optional `quantities` ceilings keyed by known resource ids, and evidence. Every cost, minute, and quantity ceiling is checked exactly. `SYN` in the example is a fictional currency label, not a real quote.

## Version changes and selection

```json
{"from_plan":"v1","to_plan":"v2",
 "parameter_changes":{"temperature_C":"62"},
 "reason":"...","evidence":["C-CHANGE-12"]}
```

Endpoints must be distinct known plans. `parameter_changes` must list **exactly** the computed changed parameter ids and each declared value must equal the target plan value. The certificate additionally reports state, cost, and minute changes. Resource-quantity differences remain visible in per-plan breakdowns.

`selected_plan` is a request, not a fact. A feasible requested id is retained when all other validation passes. An infeasible or unknown request is explicitly rejected with `requested_selection_disposition=rejected_infeasible` or `rejected_unknown`, but this plan-level result does not discard the other completed evaluations or fail the whole review. If any declared plan is feasible, the engine certifies the latest feasible id in the required oldest-to-newest plan order; a single feasible id is labeled `sole_feasible_declared_plan`. A null request follows the same fallback. The certificate and main projection record `selection_basis`, `fallback_applied`, and all feasible ids. If no declared plan is feasible, `selected_plan: null` supports a complete review when the rest of the audit and required contract fields are valid. Fallback is limited to the three original versions: it never adopts a scalar repair, resolves an unknown, or claims measured-response superiority/global optimality.

## Original output contract

For each original `output_contract` field, the result preserves the original key and declared top-level shape (`object`, `array`, `string`, `number`, `integer`, or `boolean`). A contract object may directly map names to descriptors, contain a `fields`/`properties`/`outputs` object, or declare a `required_fields`/`required` string list; a top-level list may contain names or objects with `name`/`key`. Descriptor `shape` takes precedence over `type`. `contract_results[name]` takes precedence over `contract_fields[name]`; absent values receive an empty shape only for partial/non-complete output. Complete status requires every original field to be nonempty and shape-correct.

The agent—not the script—must author scientifically meaningful contract content: optimization/comparison summary, parameter values and units, response metric definitions and measurement/validation methods, fixed-candidate search and stopping strategy, cost basis, controls, resources, assumptions, risks/exceptions, and human confirmation. Each response metric should carry objective direction (or `not_declared`), a source-grounded acceptance criterion, validation/replicates, evidence, and parameter relationships classified as measured, source-qualitative, hypothesis, or unknown. Candidate response values must be labeled measured, predicted, or `not_available`; absent relationships remain unknown. Constraint feasibility and cost differences are not evidence of a response effect. The engine validates presence/shape and evidence ids, not whether prose is scientifically adequate. Human review remains necessary.

For the standard object/array fields `optimization_summary`, `parameters`, `cost`, and `search_strategy`, finalize adds deterministic reserved certificate slots. These contain the actual certified selection, requested-selection disposition, fallback basis, every candidate state and reason, per-parameter feasible domains and checks, exact cost/minute/resource/budget arithmetic, and the completed fixed-candidate audit round. The agent must not hand-author these reserved slots. Run `scripts/contract_projection.py` after publication; exit 2 identifies a missing, stale, or altered main-result projection or a top-level/`contract_results` mismatch.
