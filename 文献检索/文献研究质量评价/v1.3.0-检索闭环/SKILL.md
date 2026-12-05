---
name: literature-study-quality
description: >
  Appraise local papers (plus local retrieval inputs) into a reviewable
  dimension-judgment-evidence-grade quality table driven by the
  local-study-quality-v1 scale, and write /app/output/result.json. Use when
  this package is installed at /skills/weekly-skill and /input/case.json plus
  task.md and local papers / query logs / Crossref-EuropePMC responses /
  reference graphs must become a reviewable appraisal with a retrieval closed
  loop (queries-candidates-ranking-iterations-gaps), page/line/table locators,
  an overall risk level with a bounds interval, and a human review queue.
  ALWAYS run python3 /skills/weekly-skill/scripts/run.py first (no flags
  needed); the deterministic pass writes a complete result in seconds using
  only local files — no network, no invented papers. A missing sentence stays
  证据不足 or 不可评价; silence is never low risk. Only records with a full
  text layer are graded; abstract-only gets abstract-level rows at most;
  metadata-only records are screened and verified but never appraised.
  NOT for inventing papers, remote search hits, peer review, clinical
  decisions, or a grade the text does not state.
---

# literature-study-quality

Harbor install path: `/skills/weekly-skill`. Frontmatter `name` is
`literature-study-quality`. Scale `local-study-quality-v1`, version 1.3.0.

## Quick start (three lines)

```bash
python3 /skills/weekly-skill/scripts/run.py            # stage 1: full result.json in seconds
python3 /skills/weekly-skill/scripts/run.py --finalize # optional: merge agent fill, recompute
python3 /skills/weekly-skill/scripts/recheck.py --result /app/output/result.json --input-root /input
```

`run.py --help` lists all options (`--case`, `--input-root`, `--work`,
`--output`, `--finalize`, `--self-check`, `--policy`).

## Where the results live

- `/app/output/result.json` — the contract-shaped result (below)
- `/app/output/recheck.json` — independent quote/grade/overall/bounds/queue replay
- `/app/work/span_pack.md` — located text for the agent to read next
- `/app/work/worksheet.json` — rule-layer grades per item
- `/app/work/contrast.json` — local full-vs-generic contrast (if you ran contrast.py)

The result has four families × four enums driven by the scale in
`evidence.scale`; every appraisal row carries `locator` + `rule_id` +
`threshold` + `quote`, so a second reader can reopen the original at the same
spot. `summary` aggregates every counter the reviewer might want
(docs/candidates/rows/decisive_ratio/quotes/gaps/queue).

## One command, three stages

**Stage 1 (default, no model, <30 s)**: run the LOCAL RETRIEVAL LAYER
(`scripts/retrieve.py`) first: research_question → scope (inclusion/exclusion
criteria) → queries (input log, else one local synthetic query) → candidates
(with screening {decision, criteria[], reason, quote, locator} and relevance
{basis, quote}) → ranking (4 ordered criteria) → iterations → gap_notes
(no_result / unreachable / metadata_missing / access_limited / duplicate /
off_scope) + metadata cross-checks (match / mismatch / not_available) +
missing_metadata + access_limits. Then build Documents ONLY for records with a
text layer (`full_text`, `abstract_only`); `metadata_only` records are listed
as candidates with `appraisal_ref=null` and go to
`状态说明.not_appraised[]`. Grade each full-text document with the
deterministic rule layer (including the 8 calc cross-checks and the v1.3.0
pop-rule family), compute `overall{level, bounds}` sensitivity, and write the
complete result.json.

**Stage 2 (agent, capped)**: read `/app/work/span_pack.md`. Only for
`full_text` documents with `decisive_ratio < 0.80` write a fill file
`/app/work/fill/<doc_id>.json` — at most **3 documents, ≤12 rows each,
≤3 model calls total**:

```json
{"doc_id": "paper.pdf", "study_type": "rct_parallel",
 "study_type_quote": "…", "study_type_page": 2,
 "rows": [{"item_id": "blinding_outcome_assessor",
           "judgment": "开放标签，未对结局评估者设盲",
           "grade": "明确存在", "quote": "…", "page": 3, "section": "methods"}],
 "notes": [{"code": "table_unparsable", "detail": "…"}]}
```

`quote` must be copied verbatim from the original (one sentence, ≤200 chars).
Item ids and grade enums are in `docs/SCALE.md`; anything else is rejected at
merge time. Skip the fill step entirely when stage-1 criteria already pass —
do not burn budget for its own sake.

**Stage 3 (`--finalize`)**: merge fill files, validate every row (known item,
enum grade, quote verifiable at its locator), rerun the polarity self-check,
recompute `overall{level,bounds}` and the review queue, rewrite result.json,
and re-run recheck. It is idempotent; if `fill/` is missing or unusable the
stage-1 result stands.

## Retrieval contract (检索结果)

```
research_question{text, locator}
scope{inclusion[], exclusion[], date_range, languages, doc_types, locator}
queries[]{query_id, text, source, fields[], run_date, hits, locator}
candidates[]{cand_id, doc_id, title, authors[], year, doi, pmid,
             source{name, file, locator},
             record_type: full_text|abstract_only|metadata_only,
             screening{decision: include|exclude|unsure, criteria[], reason, quote, locator},
             relevance{basis[], quote, locator}, appraisal_ref}
ranking_or_filter{criterion_order[], order[], rationale, rule_id}
iterations[]{iter, action, query_id, before_hits, after_hits, why, locator}
gap_notes[]{kind, target, why, what_would_resolve}
counts{queries, candidates, included, excluded, unsure, full_text, metadata_only, gaps}
```

`record_type` is the key boundary: `full_text` is appraised; `abstract_only`
only gets abstract-level rows (never decisive grades); `metadata_only` is
screened and verified but never appraised (`appraisal_ref=null`,
`状态说明.not_appraised[]`). Screening never uses "local file exists" as a
reason; `include/exclude/unsure` follow §8.3 of the brief. If the case gives
no query log, one local synthetic query is emitted (`source: local_synthetic`)
and `counts` / `状态说明.resolution_summary` state the degradation — we never
pretend a live network search happened.

## Interval grading, adjudication, verification

- `证据记录.appraisal[].overall.bounds{optimistic, point, pessimistic,
  unresolved[]}` — unresolved bias rows substituted with best/worst case into
  the same threshold ladder; point is the original ladder; the level itself is
  never changed (sensitivity only).
- `证据记录.adjudication[]` — structured dispute records (risk-vs-protect,
  type_conflict, cross-document, metadata) with `ruling`, `rule_id`,
  `reviewer_note` and `scale_amendment` (null when the scale already covers
  the dispute). Rulings never auto-change a grade; they give a human a
  decision entry and a scale-evolution path.
- `证据记录.verification` counts quotes checked/verified/rejected,
  `grade_quote_conflicts` (polarity self-check), overall recomputed match and
  the recheck outcome; `状态说明.self_check` mirrors the failures.

## Exception handling

`状态说明.appraisal_exceptions` flags per document: full_text_unavailable
(scanned PDF → all rows 不可评价, status partial), abstract_only (decisive
grades downgraded, overall never 低风险), table_unparsable, preprint,
non_english, key_evidence_missing. `missing_metadata[]` and `access_limits[]`
are populated from the retrieval layer; `gap_notes` cover no_result /
unreachable / metadata_missing / access_limited / duplicate / off_scope.
A missing `case.json` yields `status=refused` with a written result.json and
exit code 0.

## Recheck

`scripts/recheck.py --result /app/output/result.json --input-root /input`
re-extracts the originals, verifies every quote at its locator, replays
grade-quote consistency with its own pattern table (mirroring the v1.3.0
protection-sentence family), replays the polarity self-check, recomputes the
overall level AND the bounds endpoints, the queue length and the
decisive_ratio, and writes `/app/output/recheck.json`. It does not reuse the
grader's aggregation code. See `docs/RECHECK.md` for the 9-step second-reader
protocol.

## Contrast (local only)

`scripts/contrast.py --case examples/case_a --work work` runs the full v1.3.0
strategy and a deliberately naive "generic summary" baseline on the SAME input
and writes `work/contrast.json` + the `docs/GAIN.md` table. First line of the
table: "本地自建对照，用于说明规则差异，不是平台固定的基础 Agent 白板，也不
代表评审结论。" It is local-only, never written into result.json.

## Self check

`python3 scripts/run.py --self-check` runs the in-package `tests/selftest.py`
assertions over the three illustrative examples (retrieval blocks, screening,
metadata_only exclusion, decisive_ratio ≥ 0.80, bounds, adjudication, recheck
FAIL = 0, determinism); exit code is the assertion result.

## Limits

No remote search and no invented papers; only local files are appraised. The
rule layer keys on explicit sentences, so a paper that says nothing about an
item yields 证据不足/未报告 and a queue entry, not a clearance. `metadata_only`
records are never graded as full papers; `abstract_only` records never get
decisive grades. The scale does not replace peer review, a full
CONSORT/PRISMA checklist, RoB 2/ROBINS-I, or any clinical/policy decision
(`scale.boundary`, `docs/BOUNDARY.md`). Dependencies: `pdftotext` (poppler)
for PDFs; everything else is the Python 3 standard library. `docs/SCALE.md`
holds the full item table, thresholds and applicable study types;
`docs/failure_notes.md` records the five failures this version fixes;
`examples/` are synthetic, illustrative fixtures, not official cases.