---
name: citation-fact-audit
description: "Audit a paper for citation and factual problems: whether each cited source supports the sentence that cites it, citation markers against the reference list, source publication status, cross-section numbers and promise delivery, with verbatim locators, stance labels, severity bases and executable revisions. Use when /input contains case.json and task.md plus a manuscript and the task asks for citation checking, reference-list checking or factual/claim verification. First command: python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work. Output: /app/output/result.json with per-finding locator, quote, stance, issue type, severity basis, revision and a citation verdict."
---

# Citation and fact audit

This skill turns a manuscript into an answerable citation-and-fact review sheet.
It does not summarise the paper, polish prose, check reference formatting style,
re-run statistics from raw data, or decide where to submit. Every judgement
points to a line, page, table cell or figure caption, and every citation verdict
names its source.

## One command

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

`prepare_case.py` is the mandatory first action. It reads `/input/case.json` and
`task.md`, extracts every manuscript, writes line/page maps, classifies claims by
stance and strength, parses the reference list, binds citation markers to entries
(orphan, ambiguous, uncited), scans publication/correction/retraction signals,
groups same-quantity numbers, turns `task.md` into numbered requirements, builds a
layered queue, and prints a `NEXT ACTION:` line. It writes no finding and no
verdict.

It also precomputes five evidence artifacts, so no arithmetic or absence claim
has to be made from memory:

| Artifact | Already decided |
| --- | --- |
| `stat_checks.json` | S1 percent vs k/n, S2 CI centre, S3 estimate inside its own CI, S4 statistic+df to p, S7 p vs interval, S8 table row totals, S9 range, S12 percent/proportion scale, each with a `check_id` and a `status` |
| `numeric_conflicts.json` | one named quantity with two values in two sections |
| `interval_conflicts.json` | one point estimate (`est (lo, hi)`) printed in two sections under two different 95% intervals, compared only within the same stratum (overall vs a named subgroup) |
| `absence_scan.json` | nine normative elements with a hit count, hit lines and every synonym searched |
| `citation_contexts.json` | citing sentence paired with its bound entry, the entry's study design, its retraction/preprint/correction signals, any in-input passage, and a design-mismatch flag |

Inconsistent checks, interval conflicts and zero-hit elements are already in the
tier-1 queue.


Default paths are `/input`, `/app/work`, `/app/output`. For a local run:

```bash
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/work
```

## Four steps

1. **Prepare.** Read `input_inventory.json`, `queue.json` and `citations.json`.
   Check `text_completeness.truncated`, `sections_missing`, `degraded`, and the
   tier-1 count. Do not read the whole manuscript again; read the cited line
   intervals.
2. **Adjudicate.** Take queue items in order, eight per batch. For each item write
   one finding or one `checked_clean` entry in `/app/work/findings/batch_NN.json`.
   Copy `queue_ids` for the batch. A batch may not skip an item. For a finding,
   classify `stance` first, then `issue_type`, then `severity` from the three
   questions. Before `major` or `critical`, search the discussion, limitations,
   footnotes and the next sentence for a qualifier; set
   `counter_evidence_checked: true` only after that search. A citation verdict
   requires the cited source passage in the input; otherwise write `to_recheck`
   with `access: not_in_input`.
3. **Gate.** After every batch:

   ```bash
   python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
   ```

   It exits 1 on a missing field, an unverified quote, an unparsable locator, a
   stance violation, an incomplete severity basis, an unexecutable revision, an
   unknown rule, duplicate ids, a `case_id` mismatch, a citation object that fails
   its source check, or a change-count mismatch. Fix only the named field. If the
   same item fails twice, downgrade it to `to_recheck`.
4. **Finalize.** After each passing batch, and again when time is short:

   ```bash
   python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
   ```

   It merges batches, passes the contract through, writes `result.json` and
   renders `review_report.md` from the same data. Repeated runs on the same work
   directory are byte-identical.

## Inputs and outputs

| Path | Role |
| --- | --- |
| `/input/case.json` | case id, materials, `output_contract`, optional review facets |
| `/input/task.md` | requirements that must each receive a state |
| manuscript PDF/MD/TXT | the only source of quotes, numbers and cited passages |
| `/app/work/queue.json` | layered queue, tier 1 first |
| `/app/work/citations.json` | reference entries and marker bindings |
| `/app/work/findings/batch_NN.json` | one adjudication batch |
| `/app/output/result.json` | primary deliverable |
| `/app/output/review_report.md` | row-per-finding rendering |

`result.json` always keeps `case_id`, `status`, `requirements`, `findings`,
`evidence`, `coverage`, `changes`, `limits`, `output_contract`, and every key
named by the input contract at the same level.

## Stance first

The six stances are `author_claim`, `result_report`, `cited_view`, `hypothesis`,
`stated_assumption`, `control_design`. Apply the order in
`references/claim-taxonomy.md`: citation marker, hypothesis marker, assumption
marker, control description (with an allocation/handling verb), results
observation, otherwise author claim.

The common false positives are: a sentence such as "the control group received
vehicle" reported as a defect (it is a design description); "we hypothesized X"
reported as a contradiction (it is a testable prediction); and "Smith et al.
reported X" called an unsupported author claim (it is a cited view — judge the
source, do not blame the authors).

## Citation verdict

Every `citation_support` finding that judges support carries a `citation`
object: `verdict` (`supported`, `partially_supported`, `unsupported`,
`undetermined`), `support_gap`, and a `source` (`work`, `access`, `locator`,
`quote`). The verdict compares the citing sentence against the source passage,
both in the input. If the source is not in the input, write `undetermined` with
`access: not_in_input`, an empty quote and `support_gap: source_not_in_input`;
never call a citation unsupported when you cannot read the source. A binding-only
defect (`orphan_citation`, `citation_ambiguity`) needs no citation object.

## Issue types and rules

`issue_type` is one of `fact_error`, `evidence_gap`, `citation_overreach`,
`citation_chain`, `quote_drift`, `orphan_citation`, `citation_ambiguity`,
`source_status`, `method_design_gap`, `stats_inconsistency`,
`causality_confusion`, `reasoning_gap`, `contradiction`, `linkage_break`,
`norms_issue`, `suggestion`. Every finding carries a `rule_id` from
`references/rule-registry.md`.

Use the rule, not the label:

- `CIT-01` cited source supports the sentence; `CIT-02` citation supports a
  stronger claim than the source; `CIT-03` orphan marker; `CIT-04` uncited
  entry; `CIT-05` ambiguous marker.
- `SRC-01` retracted source; `SRC-02` correction that changes the claim;
  `SRC-03` preprint.
- `LNK-01` promise not delivered; `NUM-01` same quantity, different value;
  `FAC-01`/`FAC-02` factual and numeric errors.
- `RSN-01` to `RSN-07`, `MET-01`, `STA-01`, `CON-01`, `NRM-01` cover the other
  categories.

A causal verdict comes from the design, not the verb. A randomised controlled
design can support "causes"; a cross-sectional survey cannot.

## Three machine-checked blocks

Three queue kinds carry a block the model must fill by copying, never by
re-deriving. The gate compares each field against the artifact:

- **`stat_check`** -> `recompute`: `status` must equal the script's status,
  `reported` and `recomputed` must match to 1e-6, and an `inconsistent` result
  may never be claimed as `absent`. Answering an `inconsistent` check with a
  `checked_clean` entry is rejected.
- **`absence`** -> `absence`: `verified: true`, `hits: 0`, and `terms_searched`
  covering every synonym the scan used. A zero-hit element may not be parked in
  `checked_clean`, and an element with hits may not be claimed absent.
- **`numeric_conflict`** -> `also_at`: a second verified locator for the other
  value. One anchor alone is rejected.
- **`interval_conflict`** -> `also_at`: a second verified locator for the other
  95% interval of the same estimate. One anchor alone is rejected. The item names
  its stratum (`overall` or a subgroup); the two anchors are the same estimate in
  the same stratum, so a subgroup that reuses a pooled estimate is not a conflict.
- **`citation`** -> `citation.source`: an in-input source locator must be the
  entry line or one of the prepared in-input passages, not a locator invented
  from the citing sentence.

## Severity in one line each

`severity_basis` must answer: does it affect the main conclusion; can it be
fixed by one sentence, by added evidence, or not at all; does it affect
reproducibility. Then choose `critical`, `major`, `minor` or `suggestion`.
Do not label a whole batch "medium". See `references/severity-rules.md`.

## Revision in one line

`revision` must be executable: quote the replacement sentence, name the evidence
type after 补 (for example 补充未撤稿的替代来源), or state a strength
replacement such as "proved" -> "suggests". "Strengthen the argument" is
rejected by the gate.

## Truncation and missing material

If `text_completeness.truncated` is true, do not claim a full review. Leave
uncovered sections `not_checked` with reason `truncated`; keep the status
`partial`. If the PDF has no text layer, use page-level locators
(`paper.pdf:p7`). If a cited source, table or figure is not in the input, write
`to_recheck` and name what would resolve it. Never invent a quote, number,
section, DOI or citation.

See `references/failure-modes.md` for the full handling table.

## Boundaries

In scope: whether cited sources support the citing sentences, citation-marker
binding, source publication status, factual and numeric consistency,
method-to-question fit, statistical reporting, reasoning chains, and norms that
affect interpretation. Out of scope: language polishing, plagiarism detection,
reference formatting style, raw-data reanalysis, submission strategy, and
discipline-specific factual rulings that the input cannot support. The report is
not a score and contains no comparison with another agent.
