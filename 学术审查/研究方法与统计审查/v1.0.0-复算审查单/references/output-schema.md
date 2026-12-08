# Output schema — `result.json` and `audit_report.md`

`result.json` is the primary deliverable. `audit_report.md` is a deterministic
rendering of the same data and never contains a judgement absent from the JSON.
Both are written by `finalize_result.py` under `/app/output`.

## Top level

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `case_id` | string | yes | copied from `/input/case.json`; must equal the batch `case_id` |
| `status` | enum | yes | `success`, `partial`, `failed` |
| `requirements` | array | yes | one object per `REQ-nn` from `task.md` or `case.json` |
| `findings` | array | yes | adjudicated issues; may be empty |
| `evidence` | object | yes | `recompute`, `absence`, `checked_clean`, `uncertainties`, `sources` |
| `coverage` | object | yes | `facets`, `categories`, `sections`, `item_states`, `queue_total`, `adjudicated`, `not_checked` |
| `changes` | array | yes | one object per batch; counts and downgrades |
| `limits` | array of strings | yes | every unresolved or degraded part |
| `output_contract` | object | yes | the original contract object; `{}` when absent |

Contract keys are copied to the **same top level** as these fixed keys. They are
never nested under a new wrapper.

## Finding object

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `finding_id` | `F-nnn` | yes | unique in the result |
| `queue_item` | `Q-nnn` | yes | the queue item adjudicated; one item may yield several findings |
| `facet` | enum | yes | `design`, `variables`, `statistics`, `sample_size`, `reporting` |
| `category` | enum | yes | `fact`, `citation_support`, `method`, `statistics`, `argument`, `norms` |
| `rule_id` | registry id | yes | must exist in `rule-registry.md` |
| `defect_class` | enum | yes | `error`, `insufficient`, `norms`, `suggestion` |
| `state` | enum | yes | `issue`, `needs_review` |
| `severity` | enum | yes | `critical`, `major`, `minor`, `suggestion` |
| `locator` | locator | yes | see grammar below |
| `quote` | string | yes | verbatim from the locator range |
| `reported_values` | array | no | `[{"name","value","locator"}]`; every value must appear in the locator range |
| `recompute` | object | conditional | required when `reported_values` is non-empty, unless `basis` says `not_recomputable` and why |
| `absence` | object | conditional | required for `defect_class: norms`; must be `verified: true` |
| `reported_where` | array/string | no | where a partially reported element does appear |
| `design_fatal` | boolean | no | required for a design-based `critical` |
| `why_main_claim_fails` | string | conditional | required when `design_fatal` is true |
| `also_at` | array | no | `[{"locator","quote"}]` for the same defect at other places |
| `impact` | string | yes | which sentence/conclusion changes; mandatory for `critical` |
| `basis` | string | yes | Chinese reasoning, rule id and guideline item |
| `revision` | string | yes | a replacement sentence or the evidence kind to add |
| `counter_evidence_checked` | boolean | yes for major+ | whole-document search for the missing step |
| `confidence` | enum | yes | `high`, `medium`, `low` |
| `recheck` | string | yes | file, line, command and number a reviewer repeats |

`checked_clean` entries carry `queue_item` (unless `ad_hoc: true`), `locator`,
`facet`, `item`, `basis`, and optionally `category`.

## Enumerations

- `status`: `success | partial | failed`
- `facet`: `design | variables | statistics | sample_size | reporting`
- `category`: `fact | citation_support | method | statistics | argument | norms`
- `defect_class`: `error | insufficient | norms | suggestion`
- `state`: `issue | needs_review`
- `severity`: `critical | major | minor | suggestion`
- `confidence`: `high | medium | low`
- recompute `status`: `consistent | inconsistent | indeterminate | unspecified | computed`
- coverage state: `checked | findings | not_applicable | not_checked`
- requirement state: `answered | not_applicable | not_checked`

## Locator grammar

| Form | Example | Meaning |
| --- | --- | --- |
| line range | `paper.pdf:p6:L182-L184` | page 6, lines 182–184 |
| single line | `paper.pdf:p6:L182` | page 6, line 182 |
| page only | `paper.pdf:p7` | scanned page; the quote is checked against the page text |
| paragraph | `paper.pdf:p7¶2` | page and paragraph when line mapping is unavailable |
| table cell | `paper.pdf:Table 2:r3:c2` | table 2, row 3, column 2 |
| continued table | `paper.pdf:Table 2:r3:c2(cont.)` | continuation page block |

The document name must match a name in `input_inventory.json`. Line numbers are
1-based and global to the extracted document.

## Coverage and accounting

- `facets` has exactly five keys; `categories` exactly six; `sections` includes
  abstract, methods, results, discussion, tables and references.
- A state is `findings` if a finding lands on that axis, `checked` if only clean
  items do, `not_applicable` with a reason when the material has no such content,
  and `not_checked` when budget or material prevented the check.
- `item_states` counts queue items, not findings: `pass` = clean items with a
  `queue_item`; `issue` and `needs_review` = distinct queue items in that state;
  `not_checked` = queue items with no adjudication.
- `pass + issue + needs_review + not_checked == queue_total`.
- `issue + needs_review + pass == adjudicated`.
- `sum(changes[].adjudicated) == coverage.adjudicated`.
- `sum(changes[].findings) == len(findings)`.
- A finding without `queue_item` is rejected; extra clean reads use `ad_hoc`.

## Contract passthrough

| Contract synonym | Receives |
| --- | --- |
| `审查报告` / `review_report` / `issues` / `findings` | `findings[]` |
| `依据与边界` / `evidence` / `basis` | `evidence` and `limits` |
| `结果状态` / `status` / `review_status` | `status` and `coverage.item_states` |
| `待复核项` / `pending` / `to_verify` | `evidence.uncertainties` |
| `uncertainties` | `evidence.uncertainties` |
| `coverage` | `coverage` |

A contract key with no synonym is kept with `null` and named in `limits`. No
No placeholder token is allowed anywhere.

## Status rule

`success` requires every queue item adjudicated, no `not_checked` coverage state,
every requirement answered or `not_applicable`, and every contract key present.
One unadjudicated item or one `not_checked` state makes the result `partial`.
Unreadable material makes it `failed` with a reason. `partial` is never renamed
`success`.

## Determinism

Findings are sorted by `(locator, rule_id, finding_id)`, checks by
`(fact_id, check)`, clean items by `(locator, queue_item, item)`. No timestamp is
written, so repeated finalize runs are byte-identical.
