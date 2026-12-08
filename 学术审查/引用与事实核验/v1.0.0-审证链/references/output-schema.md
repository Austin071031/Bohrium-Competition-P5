# Output schema

`/app/output/result.json` is the primary artifact. `audit_report.md` is a
rendering of the same data; it adds no new judgement. Both are written by
`finalize_result.py`, never hand-edited after the final check.

## Batch input

The reviewer writes one batch file per queue batch:

```json
{
  "case_id": "the same case_id as /input/case.json",
  "batch_id": "B01",
  "findings": [],
  "checked_clean": [],
  "downgraded": [],
  "uncertainties": []
}
```

`downgraded` is a list of `{"finding_id": "...", "why": "quote_unverified"}`.
`uncertainties` is a list of `{"item": "...", "why": "...",
"what_would_resolve": "..."}`. Both are optional.

## Finding object

Required fields (all non-empty except where noted):

| Field | Type | Rule |
| --- | --- | --- |
| `finding_id` | string | Unique across all batches, `F-001` style. |
| `type` | enum | One of the types listed below. |
| `category` | enum | `fact`, `citation_support`, `method`, `statistics`, `argument`, `norms`. |
| `rule_id` | string | An ID present in `references/rule-registry.md`. |
| `claim_id` | string or null | Queue claim ID when available. |
| `claim_locator` | string | One of the four locator syntaxes. |
| `claim_quote` | string | Verbatim text inside the locator range. |
| `source` | object | See below. |
| `verdict` | enum | `supported`, `partially_supported`, `unsupported`, `undetermined`. |
| `support_gap` | string | Required for every verdict except `supported`; name object/scope/direction/magnitude/condition/version. |
| `severity` | enum | `critical`, `major`, `minor`, `suggestion`. |
| `revision` | string | A replaceable sentence, or the exact evidence class to obtain. |
| `basis` | string | Why this verdict, naming the rule. |
| `counter_evidence_checked` | boolean | Must be `true` for every `critical` and `major` finding. |
| `confidence` | enum | `high`, `medium`, `low`. |
| `recheck` | string | Which file, line/page/table, and which comparison. |

The seven hard fields checked by the gate are `claim_locator`, `claim_quote`,
`verdict`, `severity`, `revision`, `basis`, `recheck`.

## Source object

| Field | Type | Notes |
| --- | --- | --- |
| `work` | string | Short work identity, e.g. `Lee 2021`. |
| `publication_status` | enum | `published`, `preprint`, `unknown`. |
| `year` | integer or null | From the input only. |
| `venue` | string | From the input only; empty if absent. |
| `doi_or_id` | string | Exactly as written in the input; empty if absent. |
| `access` | enum | `in_input` or `not_in_input`. |
| `version_status` | enum | `as_cited`, `superseded`, `corrected`, `retracted`, `unknown`. |
| `locator` | string | Evidence locator when in input; `refs.json:ref[n]` when not. |
| `snapshot` | string | `text/<doc>.txt:Lx-Ly | sha256:<hex>` for in-input sources. |
| `quote` | string | Verbatim source passage for in-input sources; empty otherwise. |

For an in-input source, `snapshot` is mandatory and its line range must contain
`source.quote`. For `not_in_input`, `source.quote` must be empty and
`support_gap` must contain `source_not_in_input`.

## Checked-clean object

```json
{"claim_id": "C-002", "claim_locator": "paper.md:L7-L7",
 "basis": "Sample size matches the methods and the table; no issue found."}
```

A check item with no sentence uses the section heading locator and the item ID
as `claim_id`.

## Allowed types

- fact: `fact_mismatch`, `number_inconsistency`, `object_inconsistency`,
  `source_status`, `novelty_overclaim`
- citation_support: `citation_overreach`, `citation_chain`, `quote_drift`,
  `orphan_citation`, `uncited_reference`, `citation_ambiguity`
- method: `method_design`, `missing_control`, `reproducibility_gap`,
  `method_indicator_mismatch`
- statistics: `statistical_inconsistency`, `p_ci_mismatch`,
  `multiplicity_undisclosed`, `precision_unit`, `missing_data`
- argument: `conclusion_jump`, `circular_reasoning`, `overgeneralization`,
  `confounded_inference`, `ignored_counterevidence`
- norms: `authorship`, `duplicate_publication`, `data_availability`,
  `missing_data_availability`, `ethics`, `conflict_of_interest`, `image_reuse`

`suggestion` is limited to `authorship`, `data_availability`,
`missing_data_availability`, `conflict_of_interest`, `reproducibility_gap` and
`precision_unit`. `critical` is limited to the conclusion-reversing and
invalid-source types named in `severity-rules.md`.

## result.json

```json
{
  "case_id": "...",
  "status": "success|partial|failed",
  "requirements": [{"id": "REQ-01", "text": "...", "addressed_by": ["F-001"],
                    "state": "answered|not_applicable|not_checked", "reason": "..."}],
  "findings": [],
  "evidence": {"sources": [], "checked_clean": [], "uncertainties": []},
  "coverage": {
    "categories": {"fact": "checked|findings|not_applicable|not_checked",
                   "citation_support": "...", "method": "...",
                   "statistics": "...", "argument": "...", "norms": "..."},
    "sections": {"abstract": "...", "methods": "...", "results": "...",
                 "discussion": "...", "references": "..."},
    "queue_total": 0, "adjudicated": 0,
    "not_checked": [{"item": "Q-001", "why": "budget"}]
  },
  "changes": [{"batch": "B01", "adjudicated": 8, "findings": 5, "clean": 3,
               "downgraded": []}],
  "limits": [],
  "output_contract": {}
}
```

`not_checked` entries use `reason` (not `why`) in the schemas accepted by this
package: `{"item": "Q-001", "reason": "budget"}`. Extra explanatory keys are
ignored by the checker but must be strings.

## Contract passthrough

`case.json` may name keys in `output_contract`. They are copied to the same
top level as the fixed keys, never nested:

| Contract key (examples) | Receives |
| --- | --- |
| `审查报告`, `review_report`, `findings`, `issues` | `findings` |
| `依据与边界`, `basis`, `evidence` | `evidence` |
| `结果状态`, `status`, `state` | `status` |
| `coverage` | `coverage` |
| `changes`, `change_records` | `changes` |
| `requirements` | `requirements` |
| `case_id` | `case_id` |
| unknown key | `null`, plus one line in `limits` |

The fixed key already satisfies a contract key with the same name. Never emit
an invented value for a missing field; use `null` and explain it in `limits`.

## Status rules

- `success`: every tier-1 queue item was adjudicated, no category is
  `not_checked`, every named contract key is present and non-unknown, and no
  finding is `undetermined`.
- `partial`: a limit remains (budget, absent source, scanned page, unknown
  contract key) but the artifact is readable and useful.
- `failed`: no readable manuscript text was extracted.
- Never rewrite `not_checked` as `checked` to obtain `success`.

## Determinism

`finalize_result.py` sorts findings by `(claim_locator, finding_id)`, sorts
batches by `batch_id`, and writes both artifacts atomically. Three consecutive
runs on the same `work` directory must be byte-identical.
