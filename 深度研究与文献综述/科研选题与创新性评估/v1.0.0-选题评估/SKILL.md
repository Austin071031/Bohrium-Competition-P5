---
name: research-topic-novelty-assessment
description: >
  Turn a research proposal plus a fixed local literature base into a
  decision-ready topic assessment: a testable problem statement (object, key
  variables, comparison baseline, expected outcome, falsification condition), a
  prior-work comparison matrix across task / method / data / evaluation /
  conclusion with reasons a comparison is not direct, a novelty increment ledger
  that classifies method / data / scenario / conclusion increments and says
  whether prior work already covers each one, and a conditional feasibility
  verdict whose premises are each supported by a quote or explicitly marked as
  an unverified assumption. Use when a case asks whether a topic is worth doing,
  how it is stated, what is already done, and whether it can be done. Works on
  full-text PDFs (no pre-extracted text layer), plain text and metadata records.
  First tool call: resolve $SKILL (prefer /skills/weekly-skill, else the
  directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py". Do not
  call live databases, do not use the network, and never invent a paper, a
  quote, a locator or a comparison.
---

# Research topic and novelty assessment

Turns a research proposal plus local material into a structured, checkable
topic assessment: the four deliverables the challenge scores (problem
definition, prior-work comparison, novelty identification, feasibility), each
tied to gated evidence with a verbatim quote and a page+line locator. The
pipeline never calls a model; it extracts, plans, retrieves candidates and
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

One command runs `prepare -> adjudicate -> gate -> finalize` and writes
`/app/output/result.json` plus `evidence_matrix.csv` and `run_report.md`. It
completes in a few seconds on nine full-text papers and makes **zero model
requests**, so the main artifact is on disk before any budget is spent.

Runtime paths: input `/input/case.json` and `/input/task.md` plus the material
files under `/input`; work `/app/work`; output `/app/output/result.json`.
Budget: 64 requests, 900 seconds, 16384 tokens per response.

## The four deliverables

| Deliverable | Rubric point | What it is |
| --- | --- | --- |
| `problem_definition` | 研究问题定义 | the proposal restated as a testable problem: object, key variables, comparison baseline, expected conclusion, falsification condition |
| `prior_work_comparison` | 已有工作比较 | a comparison matrix on task / method / data / evaluation / conclusion, plus why a comparison is not direct when it is not |
| `novelty` | 创新点识别 | an increment ledger classifying method / data / scenario / conclusion increments and whether prior work already covers each |
| `feasibility` | 可行性判断 | premises each marked supported-by-a-quote or unverified-assumption, risk statements, and a conditional feasibility verdict |

All four are also written under `topic_assessment`, and `topic_assessment.all_present`
says whether each is `reported` (backed by gated evidence) or only `no_evidence`.

## Why each judgement is checkable

**A problem is testable only when it names what would refute it.** The problem
definition is built from gated evidence whose sentences carry the testability
cues (hypothesis, variable, baseline, predict, falsify, expect). If the material
never states a comparison baseline, the deliverable says so; it does not invent
one to fill the slot.

**A comparison is not direct unless the口径 match.** The comparison matrix
records task, method, data, evaluation and conclusion per source and, where a
sentence makes the difference explicit, the reason the scores are not directly
comparable (different setting, protocol, look-back, metric). Shared口径 that is
not stated stays `null`.

**Novelty is an increment ledger, not an adjective.** Every candidate increment
is typed (`method` / `data` / `scenario` / `conclusion` / `unclassified`) and
carries `covered_by_prior_work` plus the `coverage_basis` sentence that decides
it, so "we are the first to" is checked against what prior work already does.

**A feasibility premise is a fact or an assumption, never a slogan.** Each
premise is either backed by a verbatim quote (`basis=material_stated`,
`supported=true`) or listed as `basis=assumption_unverified`, `supported=false`.
The verdict is therefore `feasible` / `conditional` / `undetermined`, and it
names the unverified premises that must be confirmed first.

## Flow

1. **prepare** - reads the case envelope schema-agnostically (field aliases,
   camelCase, nested containers), discovers every material file, extracts each
   PDF in two views (`pdftotext` reading order for prose, `pdftotext -layout`
   for tables) with a `pypdf` fallback, builds sentence-grained passages with
   page+line locators, decomposes the topic into ten assessment aspects with
   dependencies, plans retrieval with real content-based dedup, and selects
   bounded candidate bundles.
2. **adjudicate** - read `/app/work/candidate_bundles.json`. For each bundle,
   open the named source at the candidate's page/line, decide whether the
   passage answers the sub-question, and write
   `/app/work/judgments/<sub_question_id>.json` following
   `/app/work/judgments.template.json`. Quote **verbatim**; never paraphrase
   into the `quote` field. The template also carries the four optional topic
   blocks (`problem_definition`, `prior_work`, `novelty`, `feasibility`): fill
   what the material supports, leave the rest out, and the auto-assembly fills
   the remainder from gated evidence. Deterministic auto-adjudication already
   fills every bundle, and your items only *add* to it.
3. **gate** - checks every item twice, fail closed. The quote must appear
   verbatim in the named source after whitespace/hyphen normalisation, and it
   must sit on the recorded page. A locator that misses but is recoverable on
   exactly one page is repaired and logged; an unrecoverable one is rejected
   with a reason. Rejected items never support a conclusion.
4. **finalize** - writes `result.json` filling **every** key of the case
   `output_contract`, plus the four deliverables above and the six rubric
   sections below.

### The candidate bundles are a floor, not a ceiling

Deterministic candidates are bounded so the run is reproducible and cheap, but
an assessment that only reports what a lexical ranker surfaced is incomplete.
Before finalising, do a **per-source reading pass**: for every source under
`/input`, open the file itself (`pdftotext <file> -`, and `pdftotext -layout`
for tables) and record every headline finding as an evidence item with a
verbatim quote and its page and line.

A finding is headline when it states, for the source:

- a comparison outcome against a named baseline (who beats whom, and by how
  much);
- a reported benchmark number (dataset, horizon, metric, value) for the main
  experiment;
- a limitation, assumption, or open problem the authors state;
- a scope or setting condition that changes when the claim holds.

Add these to the same `judgments/<SQn>.json` files, attributed to the
sub-question each answers. A source whose full text was read but yields nothing
is a reportable outcome; a source never opened is not.

After writing judgements, re-run only the last stages:

```bash
python3 "$SKILL/scripts/run.py" --stage finalize
```

## What the output contains

| Section | Rubric point | Content |
| --- | --- | --- |
| `topic_assessment` | 四项交付 | the four deliverables plus `all_present`, `deliverables_required` |
| `decomposition` | 问题拆解 | ten assessment-aspect sub-questions, dependency edges, per-sub-question search terms |
| `retrieval_plan` | 检索覆盖 | per-sub-question targets, expression, phase, stop condition, `skip-duplicate` decisions naming the sub-question that already covered them |
| `tool_calls` | 多步工具使用 | one record per invocation: tool, parameters, result summary, status, error class, retries |
| `evidence_matrix` | 证据回链 | source, locator, verbatim quote, claim, stance, inclusion reason, quote/locator veracity |
| `conflicts` | 冲突证据 | both sides verbatim, with a strength note and a scope note that explains the disagreement |
| `synthesis` | 综合结论 | conclusions, each carrying the evidence ids it rests on |
| `research_verdict` | 综合结论 | one consolidated answer: direction, source/evidence counts, the strongest quote, and the bounds it holds under |
| `screening_decisions` | 证据矩阵 | per source: `include`/`exclude`, the rule applied, the reason, and whether it contributed a gated quote |
| `research_gaps` | 研究空白 | each gap names its basis: a material-stated gap quoted at its locator, a retrieval gap with candidate/reject counts, a replication gap, or an unreadable source |
| `uncertainty` | 不确定性 | conflicts, single-source bias, gaps, `undetermined_items` (each with kind + reason), material limits, explicit scope statement |
| `run_status.status_breakdown` | 诚实状态 | `material_missing` / `undetermined` / `run_failure` stated separately, as the task requires |
| `run_status` | 诚实状态 | `success` / `partial` / `failed` plus the exact limits and what a partial result still supports |

`quality_metrics` reports the deterministic numbers a reviewer can recompute:
`sub_question_coverage`, `source_coverage`, `quote_veracity`,
`locator_veracity`, `back_link_rate`, `conflicts_with_two_sides`,
`deduplicated_query_pairs`, `passage_reuse_saved`.

## Degradation (always lands a main artifact)

| Condition | Behaviour |
| --- | --- |
| No case.json / unparseable case | `result.json` with `run_status.status=failed` and a reason; nothing fabricated |
| Unreadable or corrupt PDF | source kept with `readable=false` and the extraction ladder errors; run becomes `partial`; readable sources still produce evidence |
| No lexical match (off-topic material) | empty evidence matrix, every sub-question reported as an evidence gap, `undetermined_items` lists them; no plausible-looking candidates are invented. A relevance gate keeps swept front-matter and a junk filter keeps table rows out of the evidence matrix |
| Every PDF unreadable (no `pdftotext`, no `pypdf`) | sources kept with `readable=false` and `quotable=false`; metadata JSON stays provenance only; evidence matrix is **empty**, all sub-questions become evidence gaps, `run_status.status=partial`. The skill never substitutes JSON fragments for missing full text |
| A premise the material never states | recorded as `basis=assumption_unverified`, `supported=false`; the verdict is `conditional`, not a false "feasible" |
| Agent judgement file malformed | reported as a problem, automatic items still finalise the result |
| Fabricated quote | rejected by the gate with `quote_not_verbatim`; quote veracity of accepted items stays 1.0 |
| Conflicting sources | both sides are kept in `conflicts` with verbatim quotes rather than one side being dropped |
| Unexpected exception | caught in `run.py`; an honest `failed` `result.json` is still written and the traceback goes to `run_report.md` |

## Limits

- Local material only. No live databases, no network, no `requests`.
- The pipeline's automatic stance pass is a retrieval aid, not a verdict:
  direction labels on auto items are heuristics, and the agent's own
  adjudication is what the deliverables should prefer.
- Numbers reported inside quotes are reported as the source states them; the
  skill does not re-run the source's experiments.
- Metadata-only JSON is kept for provenance and is never used as quotable
  evidence. A run where every PDF is unreadable therefore reports an **empty**
  evidence matrix and honest gaps.

`scripts/selftest.py` runs seven fixture groups plus a determinism re-run
(prints `PASS n/n`): one happy fixture, one comparison-fields fixture, two
off-topic/empty-retrieval fixtures, one corrupt-PDF fixture, one
malformed-judgement fixture that also injects a fabricated quote, and one
metadata-only fixture where every PDF is corrupt. It asserts quote/locator
veracity 1.0 on the happy path, that an off-topic material set yields an EMPTY
evidence matrix, that no evidence row can quote a metadata JSON, and that a
fabricated quote is rejected.
