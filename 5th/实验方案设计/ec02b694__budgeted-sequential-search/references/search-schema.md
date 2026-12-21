# Normalized search-plan schema

The normalized plan is a UTF-8 JSON object derived from the actual case and source materials. It is not a place to fill gaps with guessed scientific facts. See `examples/synthetic/input/search_plan.json` relative to the Skill directory for a complete runnable synthetic instance.

## Identity and provenance

- `schema_version`: currently `"1.0"`.
- `case_id`: required; exact match to actual `case.json.case_id`.
- `synthetic`: required by the runnable example and checked against `case.json` when present. Use `true` only for fictional/synthetic data.
- `title`, `objective`: source-grounded text.
- `evidence`: array of citation objects. Each requires a unique `id`, a `file` relative to the actual input directory, and exactly one supported locator form:
  - `json_pointer`: RFC 6901-style pointer such as `/search_plan/parameters` or `/parameters`; or
  - `line_start` and optional `line_end`: 1-based inclusive line anchors in a UTF-8 text file.
- Optional observation `evidence_ids` link records to citation ids. The verifier checks every citation and rejects observation links to undeclared ids; agents must still ensure each link is relevant.
- Paths outside the input directory, missing files, unresolved pointers, invalid line ranges, and non-JSON pointer targets are errors. Verified hashes/locators are copied into `result.sources`.

## Finite parameters

`parameters` is a nonempty array. Each item has:

- `name`: unique exact setting key;
- `type`: `number`, `integer`, or `enum`;
- `unit`: recommended for numeric parameters; and
- either `allowed_values` (preferred) or, for numeric/integer types, `min`, `max`, `step`.

Numeric values must be finite, numeric steps positive, and max at least min. Enum values are nonempty strings. The tool deduplicates exact values and generates the full Cartesian product only after checking its size. `candidate_cap` defaults to 10,000 and cannot exceed the absolute hard cap of 50,000. Exceeding either cap gives `candidate_cap_exceeded`, nonzero exit, and no fabricated shortlist.

## Responses

`responses` is a nonempty array. Each response requires:

- unique `name`;
- `direction`: `minimize` or `maximize`;
- `unit`: exact unit string used by observations;
- `measurement`: operational measurement definition, including relevant procedure/aggregation;
- `normalization`: numeric `min` and `max`, with `max > min`; and
- `weight`: positive numeric utility weight. Weights are normalized by their sum, so they need not sum to one.

Normalization bounds define a decision scale, not a safety interval or statistical confidence bound. Scores outside the scale are clipped to utility [0,1]. Missing measurement definitions/units and reversed normalization are not silently repaired.

## Historical measured observations

`observations` must contain at least one real measured historical record for a non-synthetic case. Each item requires:

- unique `id`;
- `parameters`: exactly all declared parameter names and no others; every value must belong to its finite domain;
- `responses`: exactly all declared response names; each entry is `{"value": number, "unit": exact_unit}`;
- nonnegative `cost` and `minutes` (default zero only if explicitly omitted in the source normalization); and
- nonnegative integer `round` (default 0), plus optional `evidence_ids` and other provenance fields.

The example uses `record_type: historical_measured_observation`. Output traces enforce this measured label independently of input labels. Never copy a predicted candidate response into this array. Duplicate settings are allowed as genuine replicates, but evaluated settings are excluded from the candidate pool unless top-level `replication_requested` is exactly `true`.

## Budget and search controls

`budget` requires:

| Field | Meaning |
|---|---|
| `per_run_cost`, `per_run_minutes` | Nonnegative resources charged to each proposed run; at least one must be positive |
| `max_cost`, `max_minutes` | Nonnegative total caps; `max_cost` must be positive if cost per run is positive |
| `spent_cost`, `spent_minutes` | Optional authoritative amounts already consumed; defaults to sums of observation costs/minutes |
| `batch_size` | Positive integer maximum number of selected runs this round |
| `rounds_run` | Nonnegative integer number of completed rounds |
| `max_rounds` | Positive integer round cap |
| `exploration_weight` | Nonnegative multiplier for nearest normalized distance |
| `cost_weight` | Nonnegative multiplier for `per_run_cost / max_cost` |
| `acquisition_threshold` | Stop when the best remaining base acquisition is strictly below this value |
| `target_utility` | Optional stop target compared with the best **measured** historical utility |
| `diversity_penalty` | Nonnegative greedy within-batch closeness penalty |

If explicit spent values differ from observation sums, the explicit values are authoritative and should be explained in assumptions/provenance. Batch selection checks both total caps after every proposed addition; a partial batch is allowed when the next run would exceed either cap.

`previous_rounds` is an optional array retained verbatim before the new current-round trace. It should contain actual prior scores, decisions, observations, and resource use when available.

## Original experiment-plan content

Include these source-grounded fields so generated contract outputs remain executable and reviewable:

- `controls`: blanks, reference settings, and held-constant variables;
- `execution_steps`: ordered operational and data-appending steps;
- `resources`: equipment, materials, personnel, availability, and cost/time basis;
- `assumptions`: comparability, interpolation, normalization, and resource assumptions;
- `risks`: response trade-offs, sparse-history risk, measurement risk, and safety boundaries;
- `exceptions`: invalid data, instrument/control failure, missing material, no-budget, and escalation behavior;
- `expert_confirmation`: safety, ethics, calibration, measurement, availability, and expert approvals; and
- `uncertainty`: known limitations. Do not insert confidence intervals or convergence claims without an appropriate external method, which this Skill does not implement.

Arrays of strings are simplest; arrays/objects are retained where report serialization can represent them. Missing plan-context arrays are explicitly marked as requiring expert completion in the report, not filled with scientific claims.

## Output-contract preservation

`case.json.output_contract` may directly map field names to specifications, contain a `fields` mapping/array, or use JSON-Schema-style `properties`. Field list entries can be strings or objects with `name`, `key`, or `field`. The `contract_fields` fallback extracts original names. `type`/`shape`, examples/defaults, `properties`, and `items` inform string, object, array, number, or boolean output shape.

At completion, generated values are stored in `contract_results` and mirrored under each original top-level field name. Semantic field names containing plan/experiment/design, evidence/risk, confirmation/expert, or search/batch/optimization select the corresponding original content. Other names receive a complete deliverable summary. Unsupported or empty contract values must not be represented as complete. Required runtime keys are independent of the contract: `case_id`, `status`, `sources`, `uncertainty`, `change_records`, and `synthetic`.
