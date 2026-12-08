---
name: literature-screen-rank
description: >
  Screen, filter and rank local candidate papers against a research question in
  one command. Use when a Harbor case under /input/case.json plus task.md asks
  for literature screening, filtering or ranking. First tool call: resolve
  $SKILL (prefer /skills/weekly-skill, else the directory of this SKILL.md) and
  run python3 "$SKILL/scripts/run.py" -- no arguments needed; it reads /input
  and writes a complete /app/output/result.json atomically. It applies a
  three-value criterion grid (match / mismatch / unknown, verbatim quotes), five
  tiers (core evidence / method reference / context / pending / excluded), a
  layer-first ranked core set with k and tie handling, version-family dedup,
  conflict adjudication, a four-variant stability audit, a review queue, an
  independent recheck and a sixteen-cell rubric audit. An optional single flag,
  --with-judgments, lets an Agent reading at /app/work/judge/judgments.json fill
  criteria the grid left unknown -- monotonically: a decided state is never
  rewritten. Do not call live databases or invent papers. Labelled synthetic
  duplicates and conflicting opinions are input fixtures, not answers.
---

# Literature screening and ranking

Screens every local candidate with a three-value criterion grid and writes
`/app/output/result.json`: per-criterion evidence with `rule_id` + verbatim
`span`, tier labels, a ranked core set, a self-recheck and a sixteen-cell audit.

## Run it

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

That is the whole workflow: no subcommand, no prepare/finalize pair. It reads
`/input/case.json`, `/input/task.md` and the material files they name, and it
writes one completed `result.json` (temp file + `os.replace`), so an interrupted
run leaves no half-written product.

**Optional reading acceleration:** `python3 "$SKILL/scripts/run.py" --with-judgments`
additionally reads `/app/work/judge/judgments.json` (a JSON array) and fills only
the criteria the deterministic grid left `unknown`. Without that file the flag
behaves exactly like the plain command; a decided state is never overwritten
(the attempt is recorded in `monotonic_conflicts` instead).

Runtime paths: input `/input`; work `/app/work`; output `/app/output/result.json`.
Budget: 64 requests / 900 s / 16384 tokens per response -- the scripts themselves
use zero model requests and zero network. Do not invent papers, live hits, or a
human review.

## What it decides

- **Three values per criterion per record**: `match` (abstract states it),
  `mismatch` (positive counter-evidence), `unknown` (no evidence -- never treated
  as `mismatch`). Every decided hit carries a quote, a locator and a `rule_id`;
  a title-only hit is `unknown`, never a match.
- **Five tiers**: `A_core` / `B_method` / `C_context` / `E_pending` /
  `D_excluded`. Hard exclusion only through an E-class rule; scope mismatch
  demotes instead of excluding, so recall is kept.
- **Ranking**: layer first, then a decomposable score
  (`coverage/evidence/design/recency/metadata`), `k`, documented tie-breaking,
  and a `k_effective` that grows when the cut splits a tie.
- **Version families**: duplicate / preprint-vs-published / variant / companion,
  with `unique_studies` kept consistent.
- **Stability**: four perturbed re-runs; fragile records enter the review queue.
- **Audit**: `scripts/audit_rubric.py` restates the sixteen grading cells as
  machine assertions (`cells_total / cells_pass / failed[]` in the product).

## Output

`检索结果` (question, scope, criteria, candidates with `criteria_hits`
+ `rule_id`/`span`/`legacy_state`, ranked, core set, ranking rules, counts,
review queue + effort), `证据记录` (quote verification, optional judgment
coverage, monotonic `completion` ledger, duplicate clusters, conflicts,
stability, contrast, recheck), `状态说明` (completed, notes, missing metadata,
interface/record errors, limits), plus `judgment_mode`, `summary` and `审计记录`.

`status` is `success` whenever the screening finished; reservations are listed in
`状态说明.notes[]`, not turned into `partial`. Only a real gap produces
`refused` / `empty`.

## Exceptions and limits

Empty or damaged inputs still land a `result.json` (`status` `empty` / `refused`);
permission and interface failures are recorded, never papered over. A damaged or
malformed `judgments.json` is never fatal: the affected records simply stay on
the deterministic grid. Finite local snapshot only: no database access, no
full-text reading, no global-recall claim. Everything under `examples/` is marked
EXAMPLE and is not an official-case answer.

## Reproduce locally

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/w --output /tmp/o
python3 scripts/recheck.py --result /tmp/o/result.json --input examples/minimal
python3 scripts/audit_rubric.py --result /tmp/o/result.json --input examples/minimal --strict
python3 scripts/selftest.py
```

`docs/AUDIT.md` lists the sixteen cells and their assertions; `docs/METHOD.md`
§13 documents the monotonic completion rules; `docs/CODEBOOK.md` §7 the
abstention codes.
