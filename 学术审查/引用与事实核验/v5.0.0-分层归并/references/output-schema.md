# Output schema

## 1. Files

| Path | Content |
| --- | --- |
| `/app/output/result.json` | primary structured result |
| `/app/output/review_report.md` | rendering of `result.json`, one table row per finding |
| `/app/work/findings/batch_NN.json` | one adjudication batch, temporary |
| `/app/work/*.json` | preparation artifacts, temporary |

`result.json` is UTF-8, indented, newline-terminated. Repeated finalize runs on
the same work directory must be byte-identical.

## 1b. Preparation artifacts the model must read

| File | What it already decided |
| --- | --- |
| `stat_checks.json` | S1/S2/S3/S4/S7/S8/S9/S12 arithmetic, each with `check_id` and a `status` |
| `numeric_conflicts.json` | same named quantity, different value, in two sections |
| `interval_conflicts.json` | same point estimate under two different 95% intervals in two sections, compared within one stratum |
| `absence_scan.json` | nine normative elements with hit count, hit lines and the synonym list |
| `citation_contexts.json` | citing sentence, bound entry, entry designs, status signals, in-input passages, design mismatch |

Each artifact is evidence the model may not contradict. A finding that answers
one of these queue items must copy its numbers; the gate compares.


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
| `citation` | object | required for a judgeable `citation_support` finding; exempt for `orphan_citation` and `citation_ambiguity` |
| `recompute` | object | required on a `stat_check` queue item; copies the script's numbers |
| `absence` | object | required when the scan found zero hits for a normative element |

### The recompute object

A `stat_check` item is answered by copying the deterministic scan, not by
re-deriving the arithmetic. Fields: `status` (`consistent`, `inconsistent`,
`indeterminate`, `unspecified`, `scale_mismatch`), `reported`, `recomputed`,
`tolerance`, `rule` (the S-rule id), `missing`. The gate recomputes nothing new;
it compares each field to `stat_checks.json` and rejects a mismatch. An
`inconsistent` recompute may never carry `evidence_status: absent`.

### The absence object

A zero-hit normative element (ethics, consent, data availability, funding,
sample-size justification, missing-data handling, multiplicity, registration,
software version) is answered with `verified: true`, `hits: 0`,
`terms_searched` covering every synonym the scan used (a subset is rejected),
`element`, `element_id` and `search_scope`. The finding's `issue_type` must be
`norms_issue`, `evidence_gap` or `method_design_gap`, and its
`evidence_status` must be `absent`. If the scan found a hit, claiming absence is
rejected outright, and a zero-hit element cannot be parked in `checked_clean`.
Every absent element needs its own finding at its own locator.


### The citation object

A `citation_support` finding that judges support (not only binding) must carry:

```json
{"verdict": "supported|partially_supported|unsupported|undetermined",
 "support_gap": "required unless verdict=supported",
 "source": {"work": "ref[3] Smith J. Example trial",
            "access": "in_input|not_in_input",
            "locator": "paper.md:L63",
            "quote": "verbatim from the locator"}}
```

- `support_gap` is required for every verdict except `supported`.
- `access: in_input` requires a passage locator and a verbatim quote; a bare
  reference entry (`refs.json:ref[3]`) cannot carry an in-input source.
- `access: not_in_input` requires an empty quote, `support_gap` containing
  `source_not_in_input`, and verdict `undetermined`. The source can only be
  `to_recheck`.
- Any identifier printed in a finding (DOI, arXiv, URL) must already appear in
  the input text; the gate rejects an invented identifier.

`issue_type` enum: `fact_error`, `evidence_gap`, `citation_overreach`,
`citation_chain`, `quote_drift`, `orphan_citation`, `citation_ambiguity`,
`source_status`, `method_design_gap`, `stats_inconsistency`,
`causality_confusion`, `reasoning_gap`, `contradiction`, `linkage_break`,
`norms_issue`, `suggestion`.

Allowed category by issue type: `fact_error` -> `fact`; `citation_overreach`,
`citation_chain`, `quote_drift`, `orphan_citation`, `citation_ambiguity` ->
`citation_support`; `source_status` -> `citation_support` or `fact`;
`method_design_gap` -> `method`; `stats_inconsistency` -> `statistics`;
`causality_confusion`, `reasoning_gap`, `contradiction`, `linkage_break` ->
`argument`; `norms_issue` -> `norms`; `evidence_gap` -> `citation_support`,
`argument`, `statistics` or `method`; `suggestion` -> any.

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
    "citation_support": "issue",
    "citation_binding": "issue",
    "cross_section_numbers": "checked"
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
