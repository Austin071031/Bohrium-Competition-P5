---
name: literature-study-quality
description: >
  Appraise local papers into a reviewable dimension-judgment-evidence-grade
  quality table driven by the local-study-quality-v1 scale, extract what each
  study found (key_results), assemble a case-level evidence synthesis that
  answers the research question, and write /app/output/result.json. Use when
  this package is installed at /skills/weekly-skill and /input/case.json plus
  task.md and local papers must become a reviewable appraisal with page/line
  locators, an overall risk level, the reported effect estimates with their
  confidence intervals, and a human review queue. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first (no flags needed); the
  deterministic pass writes a complete result in seconds, then optionally
  refine rows and reword the synthesis claims via /app/work/fill and
  --finalize. A missing sentence stays 证据不足 or 不可评价; silence is never low
  risk, and a number that cannot be found character-identical inside its own
  quote is dropped rather than repaired. NOT for inventing papers, remote
  search hits, peer review, clinical decisions, pooled effects, or a grade the
  text does not state.
---

# literature-study-quality

Harbor install path: `/skills/weekly-skill`. Frontmatter `name` is
`literature-study-quality`. Scale `local-study-quality-v1`, version 1.5.0.

## One command

When `/input/case.json` exists, run this first:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Stage 1 (no model, <30 s) parses `/input/case.json` and `task.md`, extracts
text from every local PDF/MD/TXT (PDFs keep page numbers via `pdftotext`),
grades each document with the deterministic rule layer, runs the arithmetic
cross-checks, reads each study's reported results and assembles the case-level
evidence synthesis, and writes:

- `/app/output/result.json` — complete contract-shaped result (fallback that
  is already a full four-family appraisal plus key_results plus 证据综合, never
  an empty shell)
- `/app/output/recheck.json` — independent quote/grade/overall/key_results
  verification
- `/app/work/span_pack.md` — located text for you to read next
- `/app/work/worksheet.json` — items and the rule layer's current grades

## Two-phase use (stage 2 is you)

1. Read `/app/work/span_pack.md`. For each document write
   `/app/work/fill/<doc_id>.json`:

```json
{"doc_id": "paper.pdf", "study_type": "rct_parallel",
 "study_type_quote": "…", "study_type_page": 2,
 "rows": [{"item_id": "blinding_outcome_assessor",
           "judgment": "开放标签，未对结局评估者设盲",
           "grade": "明确存在", "quote": "…", "page": 3, "section": "methods"}],
 "notes": [{"code": "table_unparsable", "detail": "…"}]}
```

   `quote` must be copied verbatim from the original (one sentence, ≤200
   chars). One file per document, ≤12 rows per file, no long explanations.
   Item ids and grade enums are in `docs/SCALE.md`; anything else is
   rejected at merge time. Optionally write `/app/work/fill/synthesis.json`
   to reword the synthesis answers — `{"answers": [{"index": 0, "claim": "…"}]}`.
   Only the wording may change: a rewrite that alters a single digit is
   rejected and the deterministic claim stands (docs/RESULTS.md §4).

2. Re-run with `--finalize`:

```bash
python3 /skills/weekly-skill/scripts/run.py --finalize
```

   The merge validates every row (known item, enum grade, quote verifiable
   at its page), downgrades abstract-only decisive grades, lets arithmetic
   findings win conflicts, recomputes the overall level and the review
   queue, re-applies only the accepted claim rewrites, rewrites
   `result.json`, and re-runs the recheck. `--finalize` is idempotent; if
   `fill/` is missing or unusable the stage-1 result stands.

## What the result contains

`证据记录.appraisal[]` per document: `study_type` with its naming quote,
`coverage_matrix`, `rows[]` (family, item_id, judgment, grade, locator
{file,page,line,section,table}, quote, rule_id, threshold, absence/abstain/
conflict flags, source, optional calc), `key_results[]`, `not_extractable[]`,
`ambiguous_extractions[]`, `overall` (level, the threshold sentence that fired,
from_items, counts), `review_queue` (row_id, why, opens), `resolved_without_review`,
`human_review_item_count`, and six exception flags. `证据记录.scale` is the
full scale definition; `证据记录.scale_effects` records every grade a rule
changed (abstract_downgrade, absence_not_risk) with before/after grades and
dual quotes; `证据记录.verification` counts checked/verified/rejected quotes,
key_results checks, and the recheck outcome. `output_contract.证据综合` is the
case-level synthesis (a template that names 结论/综合/答案 gets the same block
under its own key).

Grading rules in one paragraph: evidence priority methods/results > body >
abstract, and the abstract can never assign 支持/明确存在/未见迹象; "未实施/
开放标签/由研究者分配" grades 明确存在 while "未描述/未报告" grades 证据不足
(a located absence, not a risk); reporting silence is 未报告 for reporting
items but 证据不足 for bias items; 不可评价 is reserved for no-text documents
and unclear study types; the overall level is computed from the applicable
bias_risk rows only (任一明确存在→高风险, else 任一可能存在→中等风险, else
任一证据不足→证据不足, else ≥3 applicable rows all 未见迹象→低风险, else
不可评价). Rows graded 可能存在/证据不足/不可评价 or carrying a conflict go
to the review queue; `human_review_item_count` always equals its length.

## v1.5.0 result extraction and evidence synthesis

Two blocks are added on top of the v1.4.0 appraisal; not one grade, locator or
contract key of the old table changes (`recheck.py` proves it on every run).

1. **`key_results[]`** — what the study actually found, read from the same
   file but in *reading order* (`pdftotext` without `-layout`; the appraisal
   keeps its layout layer, so a two-column paper no longer splices the columns
   into the result sentences). Each entry carries `kind`
   (primary_outcome|effect_estimate|sample_size|follow_up|harm), `text`, a
   structured `value`, the verbatim `quote`, a locator with
   `text_layer: reading_order`, the `extract_rule` that produced it, and
   `confidence`. Effect values keep `measure/estimate/ci_low/ci_high/p/
   group_a/group_b/n_a/n_b` plus `value_kind` (point|proportion|fold|
   within_group_change|null_result), `unit`, `range_low/range_high`,
   `outcome_label`, and `raws` (the literal spellings checked against the
   quote). Numbers that are not character-identical inside their own quote,
   sentences with several unresolved readings, reference-list lines, power
   calculations and table rows are **not** emitted: they land in
   `ambiguous_extractions`, and a document with nothing parseable writes
   `key_results: []` plus `not_extractable`. Full rules: `docs/RESULTS.md`.
2. **`output_contract.证据综合`** — `research_question`, `included[]` (doc_id,
   overall_level, key_results_refs), `excluded_count`, `unsure_count`,
   `quality_distribution`, `answer[]` (every claim carries at least one
   support pointing at a key_result or an appraisal row), `certainty`
   (mechanical level + rule + inputs), `conflicts[]` with both positions and
   `quality_explains`, `not_poolable` (always states that no quantitative
   pooling was done), `human_review_refs[]`, and the inclusion rule. Inclusion
   is mechanical: 纳入 = readable text and ≥1 located key_result; 待定 =
   readable but no result located; 排除 = no text layer. Risk level does not
   decide inclusion — it feeds `certainty`.

Each appraisal row still carries `rule_id` and `threshold`; `recheck.json`
verifies quotes, replays grades, recomputes overall/queue, replays the
polarity check, and replays every key_result pattern per document.

## External paperwork / exception handling

`状态说明.appraisal_exceptions` flags, per document: full_text_unavailable
(scanned PDF → all rows 不可评价, status partial), abstract_only (decisive
grades downgraded, overall never 低风险), table_unparsable, preprint,
non_english, key_evidence_missing. A missing `case.json` yields
`status=refused` with a written result.json and exit code 0.

## Recheck

`scripts/recheck.py --result /app/output/result.json --input-root /input`
re-extracts the originals, verifies every quote at its locator (result
entries against the reading-order layer they were read from), replays
grade-quote consistency with its own pattern table, replays every key_result
against its own copy of the extraction table, recomputes the overall level and
the queue, and writes `/app/output/recheck.json`. It does not reuse the
grader's aggregation code. See `docs/RECHECK.md` for the 11-step second-reader
protocol.

## Limits

No remote search and no invented papers; only local files are appraised.
The rule layer keys on explicit sentences, so a paper that says nothing
about an item yields 证据不足/未报告 and a queue entry, not a clearance.
The result layer is deliberately conservative: it reports what a sentence
states and abstains otherwise, and it never pools studies or computes a
summary effect. `not_poolable` says so in the artifact itself.
The scale does not replace peer review, a full CONSORT/PRISMA checklist,
RoB 2/ROBINS-I, or any clinical/policy decision (`scale.boundary`).
Dependencies: `pdftotext` (poppler) for PDFs; everything else is the
Python 3 standard library. `docs/SCALE.md` holds the full item table,
thresholds and applicable study types; `docs/RESULTS.md` holds the result
extraction and synthesis rules; `docs/failure_notes.md` records the failures
this version fixes and the local audits. `examples/minimal/` is a synthetic,
illustrative fixture, not an official case.
