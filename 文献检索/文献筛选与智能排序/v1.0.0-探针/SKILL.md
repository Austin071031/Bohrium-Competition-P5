---
name: literature-screen-rank
description: >
  Screen every local candidate paper against a research question, assign
  keep / pending / exclude, cluster exact identifier or title-author-year
  duplicates, and write a ranked list with a file:line reason for each
  decision. Use when a Harbor case under /input/case.json plus task.md
  asks for literature screening, filtering, or ranking. First tool call:
  resolve $SKILL (prefer /skills/weekly-skill, else the directory of this
  SKILL.md) and run python3 "$SKILL/scripts/run.py". Do not call live
  databases or invent papers. Labelled synthetic duplicates and conflicting
  opinions are input fixtures, not answers.
---

# Literature screening and ranking

A probe skeleton that finishes all-record screening on organizer-local files and writes `/app/output/result.json` early.

## Do this first

```bash
SKILL=/skills/weekly-skill
if [ ! -d "$SKILL" ]; then
  SKILL="$(cd "$(dirname "$0")" && pwd)"
fi
# If this file was opened directly:
# SKILL="$(cd "$(dirname "<absolute path of this SKILL.md>")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

Runtime paths: input `/input/case.json` and `/input/task.md` (plus any material files they name); work `/app/work`; output `/app/output/result.json`. Budget: 64 requests, 900 seconds, 16384 tokens per response. This script uses no model requests.

The command above is enough for an honest partial or complete `result.json`. Do not invent papers, live database hits, or a fabricated human review.

## When to use / when not

Use: a research question or inclusion scope plus a local candidate set to screen, filter, rank, or explain keep / pending / exclude decisions.

Do not use: as a substitute for database connectors, full-text reading, writing, or a formal systematic-review inclusion pipeline. Do not call live APIs. Official cases ship a finite snapshot; if a record is not in those files, say so.

## Pipeline (five responsibilities, one command)

`scripts/run.py` always does all five:

1. **Classify** input files and likely candidate lists (`candidates`, `search_results`, `records`, `papers`, including Chinese aliases and paths under `materials`).
2. **Bounded mechanical repair**: normalize DOI and title keys; cluster exact DOI or title+author+year duplicates (including preprint / published exports); record each change with a `file:line` locator. Labelled fixtures stay as input. No silent deletions.
3. **Delivery verification**: every local record gets a decision; keep + pending + exclude = screened total; every item has a rank and a reason.
4. **Contract prefill**: copy `case_id` and every field named in the case `output_contract`. Known values are filled from the screening. Unknown official fields are left empty and marked `draft` in `uncertainty`. No `FILL` placeholders.
5. **One run command**: `python3 "$SKILL/scripts/run.py"`. Optional `--input`, `--work`, and `--output` are only for a local fixture.

Scoring is term overlap with the research question and inclusion text (title weighted higher than abstract). Missing abstracts, year gaps, and conflicting input opinions go to `pending`. Weak or exclusion-dominated overlap goes to `exclude`. Ties break by decision group, then score, then id.

## Output

`/app/output/result.json` includes `case_id`, `output_contract`, `status`, `status_reason`, `sources`, `uncertainty`, `change_records`, `limits`, and the content-required groups:

| Group | Fields |
| --- | --- |
| Retrieval results | `检索结果` — every candidate, metadata, cluster, rank, decision, source locator |
| Evidence | `证据记录` — criteria, scoring rule, per-item reasons with `file:line` |
| Status | `状态说明` — empty results, input conflicts, missing metadata, permission or interface errors, completed vs not completed |

If the case names English aliases (`retrieval_results`, `evidence_records`, `status_notes`) or other `output_contract` keys, those are prefilled too.

Statuses: `success` when every local record is screened and checks pass; `partial` when the loop ran but something is missing, conflicting, or unverified; `refused` when `case.json` itself is missing or invalid. A partial result lists what is absent.

## Limits and failures

- Finite local snapshot only. No live remote search, global recall, or fabricated human review.
- If `case.json` is missing or invalid, write an honest `result.json` and stop.
- If the candidate set is empty, do not invent papers.
- Permission, timeout, or interface errors are recorded in `状态说明`; records are not invented to fill the gap.
- Official cases may name additional `output_contract` keys; unknown keys are empty + `draft`.
- Gold / expected / whiteboard fields in input, if present, are ignored. Labelled synthetic duplicates and conflicting opinions are input fixtures, not expected answers.

## Example (illustrative only)

The files under `examples/minimal/` are a marked EXAMPLE fixture, not an official case and not a formal answer.

```bash
python3 "$SKILL/scripts/run.py" \
  --input "$SKILL/examples/minimal" \
  --work /tmp/screen-rank-work \
  --output /tmp/screen-rank-output
```

The example set has six synthetic rows: a relevant trial, a labelled duplicate preprint export, an off-topic narrative review, a pediatric exclusion, a title-only record with no abstract, and a relevant trial that carries conflicting reviewer opinions. Inspect `/tmp/screen-rank-output/result.json`.
