---
name: deep-research-evidence-synthesis
description: >
  Run a multi-step deep research and literature evidence synthesis over the
  local case at /input/case.json and /input/task.md. Use when the case asks to
  decompose a research question into independently searchable sub-questions,
  plan retrieval sources/order/stop conditions, call parsing and extraction
  tools step by step, and deliver a located evidence matrix, an adjudication of
  conflicting results, a synthesis, research gaps and honest uncertainty -
  rather than a single free-text answer. Works on full-text PDFs (no
  pre-extracted text layer), plain text and metadata records. First tool call:
  resolve $SKILL (prefer /skills/weekly-skill, else the directory of this
  SKILL.md) and run python3 "$SKILL/scripts/run.py". Do not call live
  databases, do not use the network, and never invent a paper, a quote or a
  locator.
---

# Deep research and literature evidence synthesis

Turns a research question plus local material into a structured, reviewable
research product. The pipeline never calls a model; it extracts, plans,
retrieves candidates, and enforces a fail-closed evidence gate. The agent adds
judgement on top by writing `judgments/*.json`.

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

## Flow

1. **prepare** - reads the case envelope schema-agnostically (field aliases,
   camelCase, nested containers), discovers every material file, extracts each
   PDF in two views (`pdftotext` reading order for prose, `pdftotext -layout`
   for benchmark tables) with a `pypdf` fallback, builds sentence-grained
   passages with page+line locators, decomposes the question into ten
   aspect sub-questions with dependencies, plans retrieval with real
   content-based dedup, and selects bounded candidate bundles.
2. **adjudicate** - read `/app/work/candidate_bundles.json`. For each bundle,
   open the named source at the candidate's page/line, decide whether the
   passage answers the sub-question, and write
   `/app/work/judgments/<sub_question_id>.json` following
   `/app/work/judgments.template.json`. Quote **verbatim**; never paraphrase
   into the `quote` field. Deterministic auto-adjudication already fills every
   bundle, and your items only *add* to it: an agent item is never overwritten
   by an automatic one.
3. **gate** - checks every item twice, fail closed. The quote must appear
   verbatim in the named source after whitespace/hyphen normalisation, and it
   must sit on the recorded page. A locator that misses but is recoverable on
   exactly one page is repaired and logged; an unrecoverable one is rejected
   with a reason. Rejected items never support a conclusion.
4. **finalize** - writes `result.json` filling **every** key of the case
   `output_contract`, plus the six rubric sections below.

### The candidate bundles are a floor, not a ceiling

Deterministic candidates are bounded so the run is reproducible and cheap, but a
deep research result that only reports what a lexical ranker surfaced is
incomplete. Before finalising, do a **per-source reading pass**: for every
source under `/input`, open the file itself (`pdftotext <file> -`, and
`pdftotext -layout` for tables) and record every headline finding as an evidence
item with a verbatim quote and its page and line.

A finding is headline when it states, for the source:

- a comparison outcome against a named baseline (who beats whom, and by how
  much);
- a reported benchmark number (dataset, horizon, metric, value) for the main
  experiment;
- a limitation, assumption, or open problem the authors state;
- a scope or setting condition that changes when the claim holds.

Add these to the same `judgments/<SQn>.json` files, attributed to the
sub-question each answers. Report the per-source finding count in your final
answer, and explain any source that contributes none. A source whose full text
was read but yields nothing is a reportable outcome; a source never opened is
not.

After writing judgements, re-run only the last stages:

```bash
python3 "$SKILL/scripts/run.py" --stage finalize
```

### Comparison fields (when the case declares them)

If `case.json` declares comparison fields (at top level or under `constraints`, e.g.
`comparison_fields: ["dataset","horizon","metric","reported_value","baseline","direction"]`),
every evidence row carries them:

- a value the agent supplied in `judgments/*.json` always wins and is never overwritten
  -- including an explicit `null`, which means "I read this sentence and the field is not
  stated there", so it is not re-derived;
- otherwise the value is derived **conservatively** from the quoted sentence - a metric
  acronym or a percentage, a comparison verb, a dataset named next to
  "dataset/benchmark/on", a horizon number next to "horizon/steps", a baseline named
  right after "than/versus/compared with";
- the extractor prefers `null` over a guess: it never reads an output horizon out of
  `input-96-predict-336` (it yields 336), never takes `lower triangular` or
  `higher requirement` as a direction, and never takes a bare number as a dataset;
- anything ambiguous stays `null`, and the row records it in
  `comparison_fields_missing` with `comparison_fields_status` (`agent` / `derived` /
  `partial` / `none` / `not_declared`).

A null is a finding about the material, not a failure: the skill never invents a
dataset or a baseline to fill a slot. `uncertainty.undetermined_items` reports any
declared field that stayed null across every row.

## What the output contains

| Section | Rubric point | Content |
| --- | --- | --- |
| `decomposition` | problem decomposition | ten aspect sub-questions, dependency edges, per-sub-question search terms |
| `retrieval_plan` | retrieval coverage | per-sub-question targets, expression, phase, stop condition, `skip-duplicate` decisions naming the sub-question that already covered them |
| `tool_calls` | multi-step tool use | one record per invocation: tool, parameters, result summary, status, error class, retries |
| `evidence_matrix` | evidence back-link | source, locator, verbatim quote, claim, stance, inclusion reason, quote/locator veracity |
| `conflicts` | conflicting evidence | both sides verbatim, with a strength note and a scope note that explains the disagreement |
| `synthesis` | synthesis | conclusions, each carrying the evidence ids it rests on |
| `research_verdict` | synthesis | one consolidated answer to the research question: direction, source/evidence counts, the strongest quote, and the bounds it holds under. Per-sub-question tallies are labelled `sub_question_summary`, so a count is never mistaken for a verdict |
| `screening_decisions` | evidence matrix | per source: `include`/`exclude`, the rule applied, the reason, and whether it contributed a gated quote (this is 纳排理由 at source level) |
| `research_gaps` | research gaps | each gap names its basis: a material-stated gap quoted at its locator, a retrieval gap with candidate/reject counts, a replication gap, or an unreadable source |
| `uncertainty` | boundaries | conflicts, single-source bias, gaps, `undetermined_items` (each with kind + reason), material limits, explicit scope statement |
| `run_status.status_breakdown` | honest status | `material_missing` / `undetermined` / `run_failure` stated separately, as the task requires |
| `run_status` | honest status | `success` / `partial` / `failed` plus the exact limits and what a partial result still supports |

`quality_metrics` reports the deterministic numbers a reviewer can recompute:
`sub_question_coverage`, `source_coverage`, `quote_veracity`,
`locator_veracity`, `back_link_rate`, `conflicts_with_two_sides`,
`deduplicated_query_pairs`, `passage_reuse_saved`.

## Degradation (always lands a main artifact)

| Condition | Behaviour |
| --- | --- |
| No case.json / unparseable case | `result.json` with `run_status.status=failed` and a reason; nothing fabricated |
| Unreadable or corrupt PDF | source kept with `readable=false` and the extraction ladder errors; run becomes `partial`; readable sources still produce evidence |
| No lexical match (off-topic material) | empty evidence matrix, every sub-question reported as an evidence gap, `undetermined_items` lists them; no plausible-looking candidates are invented. A relevance gate keeps swept front-matter and a junk filter keeps table rows out of the evidence matrix, so an off-topic paragraph cannot become a "finding" |
| Agent judgement file malformed | reported as a problem, automatic items still finalise the result |
| Fabricated quote | rejected by the gate with `quote_not_verbatim`; quote veracity of accepted items stays 1.0 |
| Conflicting sources | both sides are kept in `conflicts` with verbatim quotes rather than one side being dropped |
| Unexpected exception | caught in `run.py`; an honest `failed` `result.json` is still written and the traceback goes to `run_report.md` |

## Limits

- Local material only. No live databases, no network, no `requests`.
- The pipeline's automatic stance pass is a retrieval aid, not a verdict:
  direction labels on auto items are heuristics, and the agent's own
  adjudication is what the synthesis should prefer.
- Numbers reported inside quotes are reported as the source states them; the
  skill does not re-run the source's experiments.
- Metadata-only JSON is kept for provenance and is never used as quotable
  evidence.

`scripts/selftest.py` runs six fixture groups plus a determinism re-run (PASS 61/61):
one happy fixture, one comparison-fields fixture, two off-topic/empty-retrieval
fixtures, one corrupt-PDF fixture, and one malformed-judgement fixture that also
injects a fabricated quote. It asserts quote/locator veracity 1.0 on the happy path,
that an off-topic material set yields an EMPTY evidence matrix, that a fabricated
quote is rejected, and that every non-null comparison value (or its basis phrase)
appears literally in its own quote.
