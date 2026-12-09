# Output schema

`result.json` is the primary deliverable. `audit_report.md` is rendered from it
and must never contain a row that is not in `findings`.

## Top level

```json
{
  "case_id": "from case.json",
  "status": "success | partial | failed",
  "requirements": [ ... ],
  "findings": [ ... ],
  "evidence": { ... },
  "coverage": { ... },
  "changes": [ ... ],
  "limits": [ "..." ],
  "output_contract": { "...": "as given in case.json" }
}
```

Every key named by `case.json`'s `output_contract` is also copied to the top
level under its original name. Synonymous names map as follows:

| Contract name contains | Receives |
| --- | --- |
| `review_report`, `issues`, `审查报告`, `问题` | `findings` |
| `basis`, `evidence`, `依据`, `证据` | `evidence` |
| `status`, `状态` | `status` |
| `coverage`, `覆盖` | `coverage` |
| `requirement`, `检查项`, `要求` | `requirements` |
| `change`, `变更` | `changes` |
| `limit`, `uncertain`, `边界`, `不确定` | `limits` |

A contract key with no known synonym is delivered as `null` and named in
`limits`. It is never silently dropped.

## findings[]

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `finding_id` | string | yes | `F-001`, unique |
| `queue_id` | string | yes | the queue item this answers |
| `facet` | enum | yes | `design`, `variables`, `statistics`, `sample_size`, `reporting` |
| `category` | enum | yes | `fact`, `citation_support`, `method`, `statistics`, `argument`, `norms` |
| `rule_id` | string | yes | must exist in `rule-registry.md` |
| `defect_class` | enum | yes | `error`, `insufficient`, `norms`, `suggestion` |
| `state` | enum | yes | `issue`, `needs_review` |
| `severity` | enum | yes | `critical`, `major`, `minor`, `suggestion` |
| `locator` | string | yes | see `locator-format.md` |
| `quote` | string | yes | verbatim, must appear inside `locator` |
| `also_at` | array | no | `[{"locator": "...", "quote": "..."}]`, each verified |
| `recompute` | object | when numeric | see below |
| `absence` | object | when `norms` | see below |
| `impact` | string | yes | the three severity questions |
| `basis` | string | yes | why this is a defect |
| `revision` | string | yes | executable replacement or evidence to add |
| `recheck` | string | yes | how a third party reproduces the judgement |
| `confidence` | enum | yes | `high`, `medium`, `low` |
| `counter_evidence_checked` | bool | for major and above | true only after searching the rest of the document |

## recompute object

```json
{"check": "S4", "status": "inconsistent", "reported": 0.048, "recomputed": 0.0124,
 "delta": 0.0356, "tolerance": 0.0005, "missing": null, "scale": "linear"}
```

`status` is one of `consistent`, `inconsistent`, `indeterminate`, `unspecified`,
`not_recomputable`. Class coupling enforced by the gate:

- `error` requires `inconsistent`.
- `indeterminate` requires `defect_class: insufficient` and `state: needs_review`.
- `unspecified` supports `insufficient` or `suggestion`.
- `consistent` is never a finding; it belongs in `checked_clean`.

## absence object

```json
{"element_id": "A1", "verified": true, "hits": 0,
 "terms": ["sample size", "power analysis", "样本量", "检验效能"],
 "scope": "document"}
```

Copy `element_id`, `terms` and `hits` from `absence_scan.json`. `verified` is true
only when `hits` is 0 and the element's `applicable` is true for this
`design_type`.

## checked_clean[]

```json
{"queue_id": "Q-007", "locator": "paper.md:L31", "facet": "statistics",
 "category": "statistics", "item": "Two-sample t test matches independent groups",
 "basis": "Design reports two independent arms; R5/S4 consistent within tolerance"}
```

Every item walked with no finding gets one entry. A report with findings only
reads as an incomplete walk and loses completeness marks.

## coverage

```json
{"facets": {"design": "checked|findings|not_applicable|not_checked", "...": "..."},
 "categories": {"fact": "...", "citation_support": "...", "method": "...",
                "statistics": "...", "argument": "...", "norms": "..."},
 "queue_total": 68, "adjudicated": 68, "not_checked": [{"item": "Q-060", "reason": "budget"}],
 "design_type": "cohort", "sections_present": ["abstract", "..."]}
```

`not_checked` entries name a real reason: `budget`, `truncated`, `not_in_input`.

## status

- `success` only when every tier-1 item is adjudicated, no facet or requirement
  is `not_checked`, and every contract key is present.
- `partial` when anything above is missing. Name it in `limits`.
- `failed` when no text could be read from the input.

Never rewrite `not_checked` as `checked` to reach `success`.

## evidence

`evidence.recompute` holds every arithmetic check that was computed, including
`consistent` ones, so a reviewer can see what was verified and not only what
failed. `evidence.absence` holds the full 15-element scan. `evidence.conflicts`
holds every cross-section same-quantity pair from `numeric_conflicts.json`.
`evidence.inference_checks` holds C1–C5, and `evidence.n_reconciliation` holds the
distinct analysed-n values with the locations that carry them.
`evidence.to_recheck` lists every item needing outside evidence with what would
resolve it.
