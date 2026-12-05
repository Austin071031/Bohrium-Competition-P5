---
name: literature-study-quality
description: >
  Appraise local papers into a reviewable dimension-judgment-evidence-grade
  quality table driven by the local-study-quality-v1 scale, and write
  /app/output/result.json. Use when this package is installed at
  /skills/weekly-skill and /input/case.json plus task.md and local papers
  must become a reviewable appraisal with page/line/table locators, an
  overall risk level, and a human review queue. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first (no flags needed); the
  deterministic pass writes a complete result in seconds, then optionally
  refine rows via /app/work/span_pack.md and --finalize. A missing sentence
  stays 证据不足 or 不可评价; silence is never low risk. The scale expands
  protective-sentence recognition (randomization/concealment/blinding/
  attrition/reporting/dual-screening), trims inapplicable bias constructs by
  study type, checks grade-quote polarity, verifies study type against two
  independent readings, and runs 8 arithmetic cross-checks. NOT for inventing
  papers, remote search hits, peer review, clinical decisions, or a grade the
  text does not state.
---

# literature-study-quality

Harbor install path: `/skills/weekly-skill`. Frontmatter `name` is
`literature-study-quality`. Scale `local-study-quality-v1`, version 1.4.0.

## One command

When `/input/case.json` exists, run this first:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Stage 1 (no model, <20 s) parses `/input/case.json` and `task.md`, extracts
text from every local PDF/MD/TXT (PDFs keep page numbers via `pdftotext`),
grades each document with the deterministic rule layer, runs the arithmetic
cross-checks, and writes:

- `/app/output/result.json` — complete contract-shaped result (fallback that
  is already a full four-family appraisal, never an empty shell)
- `/app/output/recheck.json` — independent quote/grade/overall verification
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
   rejected at merge time.

2. Re-run with `--finalize`:

```bash
python3 /skills/weekly-skill/scripts/run.py --finalize
```

   The merge validates every row (known item, enum grade, quote verifiable
   at its page), downgrades abstract-only decisive grades, lets arithmetic
   findings win conflicts, recomputes the overall level and the review
   queue, rewrites `result.json`, and re-runs the recheck. `--finalize` is
   idempotent; if `fill/` is missing or unusable the stage-1 result stands.

## What the result contains

`证据记录.appraisal[]` per document: `study_type` with its naming quote,
`coverage_matrix`, `rows[]` (family, item_id, judgment, grade, locator
{file,page,line,section,table}, quote, rule_id, threshold, absence/abstain/
conflict flags, source, optional calc), `overall` (level, the threshold
sentence that fired, from_items, counts), `review_queue` (row_id, why,
opens{file,page,section,table}), `resolved_without_review`,
`human_review_item_count`, and six exception flags. `证据记录.scale` is the
full scale definition; `证据记录.scale_effects` records every grade a rule
changed (abstract_downgrade, absence_not_risk) with before/after grades and
dual quotes; `证据记录.verification` counts checked/verified/rejected quotes
and the recheck outcome.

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

## v1.4.0 judgment-judging increments

Five ported deltas refine the rule layer without changing the result
contract shape, the input path, or the grading semantics (docs/SCALE.md
§"增量" and docs/failure_notes.md §4 hold the full definitions):

1. **Protection-sentence family** (`EXTRA_PROTECT`/`EXTRA_PRESENT` in
   `appraise.py`, mirrored in `recheck.py`): randomized/concealed/blinded/
   attrition/reporting/dual-screening/funding/data-availability patterns are
   expanded so honest protective sentences are located instead of left 证据不足.
   A protection pattern matched inside an execution-negated continuation
   ("could not be performed", "unable to") is read as a risk signal, never as
   protection; the check is scoped to the pattern's own tail so an unrelated
   "not blinded" earlier in the line cannot invert a later protective sentence.
2. **Applicability trims** (`SKIP_FIXED_BIAS`): observational/cross-sectional/
   diagnostic/case-report designs skip bias constructs they cannot have
   (no allocation, no control arm), so inapplicable areas do not produce rows
   judged 证据不足. Verified: a single-case report drops from 19 to 15 rows and
   its queue from 5 to 1.
3. **Grade–quote polarity self-check** (`_polarity_selfcheck`): a decisive bias
   grade whose own quote contradicts its polarity is downgraded to 证据不足
   (only removes wrong decisive grades, never adds them). `recheck.py` replays
   this independently (`grade_quote_conflicts`).
4. **Arithmetic cross-checks** (`checks.py`, 8 total): adds
   `baseline_imbalance` and `timepoint_missing` to the six v1.2.0 checks;
   ambiguous parses are recorded as `ambiguous_calcs`, never guessed.
5. **Study-type second reading** (`detect_type_secondary` + `study_type_check`):
   the type is read independently from methods/results and from title/abstract;
   disagreement keeps both quotes in `conflicts` (kind `type_conflict`) and is
   left for human adjudication.

Each row still carries `rule_id` and `threshold`; `recheck.json` verifies
quotes, replays grades, recomputes overall/queue, and now also replays the
polarity check per document.

## Exception handling

`状态说明.appraisal_exceptions` flags, per document: full_text_unavailable
(scanned PDF → all rows 不可评价, status partial), abstract_only (decisive
grades downgraded, overall never 低风险), table_unparsable, preprint,
non_english, key_evidence_missing. A missing `case.json` yields
`status=refused` with a written result.json and exit code 0.

## Recheck

`scripts/recheck.py --result /app/output/result.json --input-root /input`
re-extracts the originals, verifies every quote at its locator, replays
grade-quote consistency with its own pattern table, recomputes the overall
level and the queue, and writes `/app/output/recheck.json`. It does not
reuse the grader's aggregation code. See `docs/RECHECK.md` for the 8-step
second-reader protocol.

## Limits

No remote search and no invented papers; only local files are appraised.
The rule layer keys on explicit sentences, so a paper that says nothing
about an item yields 证据不足/未报告 and a queue entry, not a clearance.
The scale does not replace peer review, a full CONSORT/PRISMA checklist,
RoB 2/ROBINS-I, or any clinical/policy decision (`scale.boundary`).
Dependencies: `pdftotext` (poppler) for PDFs; everything else is the
Python 3 standard library. `docs/SCALE.md` holds the full item table,
thresholds and applicable study types; `docs/failure_notes.md` records the
failures this version fixes. `examples/minimal/` is a synthetic,
illustrative fixture, not an official case.
