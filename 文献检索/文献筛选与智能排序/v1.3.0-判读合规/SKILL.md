---
name: literature-screen-rank
description: >
  Screen, filter and rank local candidate papers against a research question.
  Use when a Harbor case under /input/case.json plus task.md asks for
  literature screening, filtering, or ranking of candidate records. Two-stage
  protocol: `run.py prepare` writes a reading pack, the agent reads each
  candidate's title+abstract and writes verbatim-quoted three-value judgments
  to /app/work/judge/judgments.jsonl, then `run.py finalize` verifies every
  quote and deterministically assembles the five tiers (core evidence /
  method reference / background / pending / excluded), a layer-first ranked
  core set, version-family dedup, conflict adjudication, stability audit and an
  independent recheck. If step 2 does not happen, finalize falls back per
  record to the built-in keyword grid and still writes a complete result.json.
  First tool call: resolve $SKILL (prefer /skills/weekly-skill, else the
  directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py" prepare.
  Do not call live databases or invent papers. Labelled synthetic duplicates
  and conflicting opinions are input fixtures, not answers.
---

# Literature screening and ranking

Screens every local candidate with a three-value criterion grid and writes
`/app/output/result.json` with per-criterion evidence, tier labels, ranked core
set, and a self-recheck.

## Run it in three steps

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"

# 1) write the reading pack (fast, no model call, already lands a full result.json)
python3 "$SKILL/scripts/run.py" prepare

# 2) read /app/work/judge/BATCHES.md and append one JSON line per candidate to
#    /app/work/judge/judgments.jsonl -- three-value state per criterion plus a
#    six-slot profile, every match/mismatch with a quote copied verbatim out of
#    the abstract. A batch may be split across replies; reuse the same file
#    (doc_id is deduplicated, a later line wins). Write only that file
#    (filling judgments.template.jsonl in place also works; untouched lines
#    are ignored, never counted as a reading).

# 3) verify the quotes and assemble the product
python3 "$SKILL/scripts/run.py" finalize
```

Judgment budget: ⌈N/8⌉ replies (about 2 per case), well within the 64-request
budget. Skipping step 2 still leaves a complete product, but relevance decisions
fall back to the keyword grid and ranking quality drops sharply.

Runtime paths: input `/input/case.json` and `/input/task.md` (plus material
files they name); work `/app/work` (reading pack in `/app/work/judge/`); output
`/app/output/result.json`. Budget: 64 requests, 900 seconds, 16384 tokens per
response. The scripts use no model requests and no network; only step 2 does.
Do not invent papers, live hits, or a human review.

## The judgment file (step 2)

`/app/work/judge/BATCHES.md` lists every candidate with its full title and
abstract, the frozen criterion ids, and the profile value enums. For each
candidate write one line:

```json
{"doc_id": "doc-07",
 "profile": {"population": {"value": "adults", "quote": "adults with HFrEF"},
             "design": {"value": "rct", "quote": "This randomized trial"},
             "intervention": {"value": "SGLT2 inhibitor", "quote": "SGLT2 inhibitor"},
             "outcome": {"value": "cardiovascular death", "quote": "cardiovascular death"},
             "year": 2021, "species": {"value": "human", "quote": "patients"}},
 "criteria_hits": [{"id": "I1", "state": "match", "quote": "adults with HFrEF"},
                   {"id": "E1", "state": "unknown", "quote": null}],
 "note": "one line, optional"}
```

Three disciplines, all enforced afterwards by the script:

1. **No evidence -> `unknown`.** Never infer a state the abstract does not state.
2. **`mismatch` needs positive counter-evidence** in the abstract. "Not found"
   is `unknown`, not `mismatch`.
3. **Quotes are verbatim.** Copy them character for character; a quote that is
   not found in the abstract is dropped and that criterion falls back to
   `unknown`. A title quote is never a match.

The gate is fail-closed: `judgment_coverage` in the product reports how many
records were judged, how many fell back, and how many quotes were rejected.

## Five tiers

Core evidence `A_core` (all required criteria match, abstract strong evidence) /
method reference `B_method` (intervention matched, population/object off) /
background `C_context` (context/outcome only, or review under an
original-study question) / pending `E_pending` (missing evidence, unresolved
conflict) / excluded `D_excluded` (E-class exclusion matched with quote). Titles
alone never constitute a match; `unknown` is never treated as `mismatch`.

## Output

`检索结果` (research question, scope, criteria, candidates with `criteria_hits`
quotes + locators and `judgment_source`, core set, ranking rules, counts,
review queue), `证据记录` (quote verification, `judgment_coverage`, duplicate
clusters, conflicts, stability checks, contrast, recheck), `状态说明` (missing
metadata, `judgment_fallbacks`, interface/record errors, completed vs not
completed). `scripts/recheck.py` re-verifies the result independently;
`scripts/selftest.py` runs 8 trap fixtures plus 2 judgment fixtures
(PASS 10/10).

## Exceptions and fallback

**If step 2 does not finish, just run step 3.** `finalize` falls back per
unjudged record to the built-in v1.1.0 keyword grid, so a complete, honest
`result.json` is always produced. Running `python3 "$SKILL/scripts/run.py"` with
no subcommand does prepare + finalize in one go (the all-fallback path); it is a
safety net only, not the recommended workflow.

Empty or damaged inputs still land a `result.json` (status `empty`/`refused`);
permission or interface failures are recorded, never papered over. A damaged or
missing `judgments.jsonl` is never fatal: bad lines are recorded in
`uncertainty` and the affected records fall back. Finite local snapshot only: no
database access, no full-text reading, no global recall claim. Examples under
`examples/` are marked EXAMPLE fixtures, not official answers.

## Example (illustrative only)

```bash
python3 "$SKILL/scripts/run.py" \
  --input "$SKILL/examples/minimal" \
  --work /tmp/screen-rank-work \
  --output /tmp/screen-rank-output
```

See `examples/traps/fixtures.json` for the eight failure-mode fixtures,
`examples/judge/fixtures.jsonl` for the two judgment-path fixtures, and
`python3 scripts/selftest.py` for the assertion matrix (the fixtures are
materialized to a temp dir and run exactly as before).
