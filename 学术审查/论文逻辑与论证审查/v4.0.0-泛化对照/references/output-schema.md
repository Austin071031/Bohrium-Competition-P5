# Output schema

## 1. Files

| Path | Content |
| --- | --- |
| `/app/output/result.json` | primary structured result |
| `/app/output/review_report.md` | rendering of `result.json`, one table row per finding |
| `/app/work/findings/batch_NN.json` | one adjudication batch, temporary |
| `/app/work/*.json` | preparation artifacts, temporary |

`result.json` is UTF-8, indented, newline-terminated. Repeated finalize runs on
the same work directory must be byte-identical. When the input carries a base-agent
`base_result.json`, finalize also writes `result["comparison"]` (see
`references/comparison-evidence.md`); otherwise it writes `"comparison": null` and
notes the absence in `limits`.

## 2. Required top-level keys

`case_id`, `status`, `requirements`, `findings`, `evidence`, `coverage`,
`changes`, `limits`, `output_contract`, plus every key named by the input
`output_contract` at the same level.

- `status`: `success`, `partial`, `failed`.
- `success` only when every tier-1 queue item is adjudicated, all six category
  states are not `not_checked`, all required requirements are not `not_checked`,
  `coverage.not_checked` is empty, no unknown contract key is left null, and the
  text is not truncated. If any queue item is left for budget, the honest status
  is `partial`, even when tier 1 is complete.
- `partial` when any of those fails but readable text exists.
- `failed` when no readable text exists.

## 3. Finding objects

Required fields:

| Field | Type | Rule |
| --- | --- | --- |
| `finding_id` | string | unique, `F-001` style |
| `queue_id` | string | one queue item per finding |
| `issue_type` | enum | see below |
| `category` | enum | `fact`, `citation_support`, `method`, `statistics`, `argument`, `norms` |
| `rule_id` | string | must exist in `rule-registry.md` |
| `claim_id` | string or null | `C-001` when anchored to a prepared claim |
| `stance` | enum | `author_claim`, `result_report`, `cited_view`, `hypothesis`, `stated_assumption`, `control_design` |
| `locator` | string | one of the four forms in `locator-format.md` |
| `quote` | string | verbatim from the locator interval |
| `counter_locator` | string or null | required for a contradiction |
| `counter_quote` | string or null | required for a contradiction |
| `counter_stance` | enum or null | required for a contradiction; must be `author_claim` |
| `evidence_status` | enum | `present_insufficient`, `absent`, `contradictory`, `not_checkable` |
| `severity` | enum | `critical`, `major`, `minor`, `suggestion` |
| `severity_basis` | string | answers all three questions in `severity-rules.md` |
| `revision` | string | executable: a quoted replacement, a named evidence type after 补, or a strength replacement X -> Y |
| `basis` | string | why the rule applies, with the design or comparison fact |
| `counter_evidence_checked` | boolean | true only after a real search of limitations, discussion, footnotes and later sentences |
| `status` | enum | `confirmed`, `to_recheck` |
| `confidence` | enum | `high`, `medium`, `low` |
| `recheck` | string | file, line/page, and the comparison the reviewer should repeat |
| `also_at` | array | optional verified repetitions of the same defect |

`issue_type` enum: `fact_error`, `evidence_gap`, `citation_overreach`,
`method_design_gap`, `stats_inconsistency`, `causality_confusion`,
`reasoning_gap`, `contradiction`, `linkage_break`, `norms_issue`, `suggestion`.

Allowed category by issue type: `fact_error` -> `fact`; `citation_overreach` ->
`citation_support`; `method_design_gap` -> `method`; `stats_inconsistency` ->
`statistics`; `causality_confusion`, `reasoning_gap`, `contradiction`,
`linkage_break` -> `argument`; `norms_issue` -> `norms`; `evidence_gap` ->
`citation_support`, `argument`, `statistics` or `method`; `suggestion` -> any.

Severity combinations:

- `suggestion` issue type is only `suggestion` severity; `suggestion` severity is
  only that issue type.
- `norms_issue` cannot be `critical`.
- `critical` cannot be `evidence_gap`, `norms_issue` or `suggestion`.
- A contradiction needs both stances `author_claim` and both anchors.
- Every `critical` or `major` needs `counter_evidence_checked: true`, unless it is
  downgraded to `to_recheck` with `confidence: low`.

## 4. Batch objects

```json
{
  "batch_id": "B01",
  "case_id": "EXAMPLE-CASE-001",
  "queue_ids": ["Q-001", "Q-002"],
  "findings": [],
  "checked_clean": [
    {"queue_id": "Q-002", "claim_id": "C-002", "category": "argument",
     "locator": "paper.md:L15", "basis": "The sentence is a scope statement, not a result claim."}
  ],
  "linkage": {
    "promises": [{"promise_id": "P-01", "state": "delivered",
                  "delivered_at": "paper.md:L42"}],
    "abstract_vs_body": "checked",
    "figure_table": "checked",
    "cross_section_numbers": "issue"
  },
  "downgraded": []
}
```

Every id in `queue_ids` must have exactly one finding or one `checked_clean`
entry. A batch may not omit an item. A `checked_clean` entry also needs a real
locator and a one-sentence reason.

## 5. Result evidence and coverage

`evidence.claims_summary` counts the six stances. `evidence.linkage.promises`
lists each promise with `state` (`delivered`, `partial`, `not_delivered`; the
honest unresolved value `to_recheck` is allowed only when the delivery location
could not be inspected). `evidence.checked_clean` is the flattened clean list.
`evidence.to_recheck` lists unresolved findings, requirements and promises.

`coverage.categories` values: `checked`, `findings`, `not_applicable`,
`not_checked`. `coverage.linkage` values: `pass`, `issue`, `to_recheck`,
`not_checked`, `not_applicable`. `coverage.sections` uses the category states.
`coverage.not_checked` is a list of `{item, reason}` with `reason` in
`budget`, `truncated`, `not_in_input`, `out_of_scope`.

`evidence.claim_alignment` is the deterministic scan from
`consistency_scan.json` placed on the deliverable: `design`,
`design_allows_causal`, `temporal_order_present`, `author_claims[]` (each with
`support` = `cited`/`number`/`none`), `unsupported_strong[]` and
`direction_conflicts[]`. `coverage.claim_alignment` carries the three counts.
See `references/consistency-scan.md`. Design labels include
`controlled_experiment` (ablation, held-out/benchmark, train-test split), which
lets a causal verb be judged on experimental ML/physical-science papers, not only
on clinical designs.

`requirements[].state`: `pass`, `issue`, `to_recheck`, `not_checked`.

## 6. Changes

One record per batch: `{batch, adjudicated, findings, clean, downgraded}`.
`sum(adjudicated)` equals `coverage.adjudicated`; `sum(findings)` equals the
number of findings. This is process evidence only; it is not an efficiency score.

## 7. Contract pass-through

If `case.json` has `output_contract`, copy it to `result.output_contract` and
place every named key at the top level. Map common aliases: review report ->
`findings`; basis/evidence -> `evidence`; status -> `status`; coverage ->
`coverage`; requirements -> `requirements`; changes -> `changes`; limits ->
`limits`. A key with no honest content gets `null` and a line in `limits`; it is
never removed and never filled with invented content.
