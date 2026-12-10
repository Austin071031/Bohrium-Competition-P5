---
name: literature-screen-rank
description: >
  Screen, filter and rank local candidate papers against a research question.
  Use when a Harbor case under /input/case.json plus task.md asks for
  literature screening, filtering, or ranking of candidate records. Assigns a
  three-value criterion grid (match/mismatch/unknown) with per-criterion text
  quotes, five tiers (core evidence / method reference / background / pending /
  excluded), a layer-first ranked core set, trial-level dedup (a linked
  secondary report shares its parent trial's study unit, so `unique_studies`
  counts studies, not records), conflict adjudication, stability audit, and an
  independent recheck. First tool call:
  resolve $SKILL (prefer /skills/weekly-skill, else the directory of this
  SKILL.md) and run python3 "$SKILL/scripts/run.py". Do not call live
  databases or invent papers. Labelled synthetic duplicates and conflicting
  opinions are input fixtures, not answers.
---

# Literature screening and ranking

Screens every local candidate with a three-value criterion grid and writes
`/app/output/result.json` with per-criterion evidence, tier labels, ranked core
set, and a self-recheck.

## Do this first

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

Runtime paths: input `/input/case.json` and `/input/task.md` (plus material
files they name); work `/app/work`; output `/app/output/result.json`. Budget:
64 requests, 900 seconds, 16384 tokens per response. The script uses no model
requests and no network. Do not invent papers, live hits, or a human review.

## Five tiers

Core evidence `A_core` (all required criteria match, abstract strong evidence) /
method reference `B_method` (intervention matched, population/object off) /
background `C_context` (context/outcome only, or review under an
original-study question) / pending `E_pending` (missing evidence, unresolved
conflict) / excluded `D_excluded` (E-class exclusion matched with quote). Titles
alone never constitute a match; `unknown` is never treated as `mismatch`.

## Output

`检索结果` (research question, scope, criteria, candidates with `criteria_hits`
quotes + locators, core set, ranking rules, counts where `unique_studies` is
the study-unit count, review queue), `证据记录`
(quote verification, duplicate clusters, conflicts, stability checks,
contrast, recheck), `状态说明` (missing metadata, interface/record errors,
completed vs not completed). `scripts/recheck.py` re-verifies the result
independently; `scripts/selftest.py` runs the 8 trap fixtures (PASS 8/8).

## Exceptions and limits

Empty or damaged inputs still land a `result.json` (status `empty`/`refused`);
permission or interface failures are recorded, never papered over. Finite local
snapshot only: no database access, no full-text reading, no global recall
claim. Examples under `examples/` are marked EXAMPLE fixtures, not official
answers.

## Example (illustrative only)

```bash
python3 "$SKILL/scripts/run.py" \
  --input "$SKILL/examples/minimal" \
  --work /tmp/screen-rank-work \
  --output /tmp/screen-rank-output
```

See `examples/traps/` for the eight failure-mode fixtures and
`python3 "$SKILL/scripts/selftest.py"` for the assertion matrix.