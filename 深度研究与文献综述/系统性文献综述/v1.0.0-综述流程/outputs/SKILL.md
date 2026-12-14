---
name: systematic-literature-review
description: >
  Run a systematic literature review over the local case at /input/case.json
  and /input/task.md. Use when the case asks to turn a review question into
  searchable concepts and a search expression, write decidable inclusion and
  exclusion criteria, keep two rounds of screening records (title/abstract and
  full text) with a clause, reason and screener per record, appraise each
  included study on a named checklist, and synthesise a review whose every claim
  back-links to a located verbatim quote - rather than a one-shot search plus a
  free-text summary. Works on full-text PDFs (no pre-extracted answer layer),
  plain text and metadata records. First tool call: resolve $SKILL (prefer
  /skills/weekly-skill, else the directory of this SKILL.md) and run
  python3 "$SKILL/scripts/run.py". Do not call live databases, do not use the
  network, and never invent a paper, a quote or a locator.
---

# Systematic literature review

Turns a review question plus local material into a structured, reviewable
systematic review. The pipeline never calls a model and never uses the network:
it extracts, builds the review protocol, screens in two rounds, appraises, and
enforces a fail-closed evidence gate. The agent adds judgement on top by writing
`judgments/*.json`.

## Do this first

```bash
# The evaluator installs the skill at /skills/weekly-skill and copies the same
# files to /app/submission. Try both, then this file's own directory.
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found; expected /skills/weekly-skill or /app/submission" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

If the paths are remapped, pass them explicitly:

```bash
python3 "$SKILL/scripts/run.py" --input <input-dir> --work <work-dir> --output <output-dir>
```

One command runs `prepare -> screen -> adjudicate -> gate -> finalize` and writes
`/app/output/result.json` plus `evidence_matrix.csv` and `run_report.md`. It
completes in a few seconds on nine full-text papers and makes **zero model
requests**, so the main artifact is on disk before any budget is spent.

Runtime paths: input `/input/case.json` and `/input/task.md` plus the material
files under `/input`; work `/app/work`; output `/app/output/result.json`.
Budget: 64 requests, 900 seconds, 16384 tokens per response.

## Flow

1. **prepare** - reads the case envelope schema-agnostically (field aliases,
   camelCase, nested containers), discovers every material file, extracts each
   PDF in two views (`pdftotext` reading order for prose, `pdftotext -layout`
   for benchmark tables) with a `pypdf` fallback, builds sentence-grained
   passages with page+line locators, and then builds the **review protocol**:
   concept blocks (population / intervention / outcome / study design / limits),
   the search expressions (database, field, boolean logic, synonyms, controlled
   vocabulary, time and language limits, and the intent of each expression), and
   the eligibility criteria as decidable clauses with a priority order and a
   conflict rule. The review question is decomposed into ten aspect
   sub-questions.
2. **screen** - runs two rounds. Round 1 screens every candidate on its
   bibliographic record (title/abstract); round 2 screens the survivors against
   the full text. Every record carries `decision`, `clause_id`, `reason`,
   `screener` and a basis locator, so the inclusion set can be recomputed. A
   second independent screener pass (`dual_screening`) marks disagreements.
   PRISMA-style counts are emitted.
3. **appraise** - scores every included study on the `SLR-MQ` 5-domain
   checklist, giving each domain a judgement, the cues it hit, a verbatim basis
   + locator, and an overall level, and states how that level bounds the
   conclusions.
4. **adjudicate** - read `/app/work/candidate_bundles.json`. For each bundle,
   open the named source at the candidate's page/line, decide whether the
   passage answers the sub-question, and write
   `/app/work/judgments/<sub_question_id>.json` following
   `/app/work/judgments.template.json`. Quote **verbatim**; never paraphrase
   into the `quote` field. Deterministic auto-adjudication already fills every
   bundle, and your items only *add* to it.
5. **gate** - checks every item twice, fail closed. The quote must appear
   verbatim in the named source after whitespace/hyphen normalisation, and it
   must sit on the recorded page. A locator that misses but is recoverable on
   exactly one page is repaired and logged; an unrecoverable one is rejected
   with a reason. Rejected items never support a conclusion.
6. **finalize** - writes `result.json` filling **every** key of the case
   `output_contract`, plus the six rubric points below.

### The candidate bundles are a floor, not a ceiling

Deterministic candidates are bounded so the run is reproducible and cheap, but a
review that only reports what a lexical ranker surfaced is incomplete. Before
finalising, do a **per-source reading pass**: for every included source under
`/input`, open the file itself and record every headline finding as an evidence
item with a verbatim quote and its page and line. A finding is headline when it
states, for the source, a comparison outcome against a named baseline, a
reported benchmark number, a stated limitation, or a scope condition. Add these
to the same `judgments/<SQn>.json` files and re-run only the last stages:

```bash
python3 "$SKILL/scripts/run.py" --stage finalize
```

## What the output contains

| Section | Rubric point | Content |
| --- | --- | --- |
| `review_protocol` | 检索式 | concept blocks, search expressions with database/field/boolean/synonyms/limits/intent |
| `eligibility_criteria` | 纳排标准 | inclusion + exclusion clauses, priority order, conflict rule |
| `screening` | 筛选记录 | two rounds of per-record decision + clause + reason + screener + basis, PRISMA counts |
| `dual_screening` | 创新 | second independent screener, agreement rate, disagreement kind |
| `appraisal` | 质量评价 | per domain judgement + cues + basis locator + overall level + effect on conclusions |
| `decomposition` | 问题拆解 | ten aspect sub-questions with dependencies |
| `evidence_matrix` | 证据回链 | source, locator, verbatim quote, claim, stance, screening/inclusion reason, comparison fields |
| `conflicts` | 冲突证据 | both sides verbatim, with strength and scope notes |
| `synthesis` / `research_verdict` | 综合结论 | one consolidated answer plus per-sub-question summaries, each citing evidence ids |
| `research_gaps` | 研究空白 | gaps that name their basis (material-stated, retrieval, replication, material) |
| `uncertainty` | 边界 | conflicts, single-source bias, gaps, undetermined items, material limits |
| `comparison_record` | 增益可验证性 | same-input comparison conditions and the recomputable quantities |
| `degradation_log` | 可靠体验 | explicit handling for each named degraded condition |
| `run_status.status_breakdown` | 诚实状态 | `material_missing` / `undetermined` / `run_failure` stated separately |

`quality_metrics` reports the deterministic numbers a reviewer can recompute:
`quote_veracity`, `locator_veracity`, `back_link_rate`, `source_coverage`,
`sub_question_coverage`, `screening_consistency`, `dual_screener_agreement`.

## Degradation (always lands a main artifact)

| Condition | Behaviour |
| --- | --- |
| No case.json / unparseable case | `result.json` with `run_status.status=failed` and a reason; nothing fabricated |
| Unreadable or corrupt PDF | source kept with `readable=false`; run becomes `partial`; readable sources still produce evidence |
| Empty retrieval / off-topic material | empty evidence matrix, every sub-question reported as an evidence gap, no invented candidates |
| Every PDF unreadable | metadata JSON stays provenance only; evidence matrix is **empty**; skill never substitutes JSON fragments for full text |
| Clause conflict in screening | resolved by `priority_order`, recorded with `clause_conflict=true` |
| Conflicting sources | both sides kept in `conflicts` with verbatim quotes |
| Fabricated quote | rejected by the gate with `quote_not_verbatim`; quote veracity of accepted items stays 1.0 |
| Agent judgement file malformed | reported as a problem, automatic items still finalise the result |
| Unexpected exception | caught in `run.py`; an honest `failed` `result.json` is still written |

## Limits

- Local material only. No live databases, no network, no `requests`.
- The search expressions describe the design; on this fixed corpus they are
  executed against the local files, not a live index. The database field says so
  honestly.
- The pipeline's automatic stance pass is a retrieval aid, not a verdict.
- Numbers reported inside quotes are reported as the source states them; the
  skill does not re-run the source's experiments.
- Metadata-only JSON is provenance and is never quotable evidence (enforced at
  extraction, at candidate selection and at the gate).
- Appraisal levels come from text actually present in the source; a study whose
  report omits a domain is judged `no` on it, not assumed adequate.

`scripts/selftest.py` runs a happy fixture, an off-topic fixture, a corrupt-PDF
fixture, an all-PDF-unreadable metadata fixture, a malformed-judgement fixture
with a fabricated quote, an empty-input fixture and a determinism re-run (PASS
65/65). It asserts quote/locator veracity 1.0, the full review-protocol shape,
two screening rounds, per-domain appraisal with a basis, the three-way run
status, and that an off-topic material set yields an EMPTY evidence matrix.
