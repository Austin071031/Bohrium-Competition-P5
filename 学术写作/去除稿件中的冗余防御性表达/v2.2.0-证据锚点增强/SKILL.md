---
name: evidence-anchored-revision
description: >
  Revise a finished scientific discussion by removing redundant defensive
  wording (set-up-then-deny overclaims, unfounded doubts about factors the
  study never reported, empty caveats) while keeping every grounded fact,
  number, negative result, necessary design limit, and author recommendation.
  Works at clause granularity: a mixed sentence loses only its defensive
  clause, parentheses and statistics stay atomic, and defensive wording that
  overlaps a number or a scientific boundary is kept verbatim and reported
  instead of cut. Use when /input/case.json plus /input/materials/ must become
  /app/output/discussion.md and /app/output/result.json with case_id,
  result.text, evidence, changes, status and uncertainties. Run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent facts,
  never delete a necessary limit, never fabricate data.
---

# evidence-anchored-revision

Remove redundant defensive wording from a finished discussion without losing
the facts and limits that must stay. Every clause gets a disposition against the
research record and editorial requirements before any edit, so each deletion
traces to a material line showing why the wording was unsupported.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths (local tests only):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` and
`/app/output/discussion.md`. Stop only after `result.json` exists. Stdlib only
(Python 3.8+), no network.

## What it does

1. **Read** `case.json` (or `input.json`) and every material file the case names
   or that sits under `/input/materials/`. Markdown, text, JSON, DOCX and PDF
   (via `pdftotext -layout`) are accepted.
2. **Route at clause level** (`scripts/revision.py`). The manuscript is split
   into blocks, sentences and clauses; parentheses stay atomic so `(Δ = +0.4,
   95% CI -2.1 to +2.9)` is never broken. Each clause is labelled with
   `references/defensive-taxonomy.md` plus a ground test against the record:
   - *fact* / *necessary limit* / *negative result* / *recommendation* → **KEEP**;
   - *set_up_then_deny* (over-broad claim then denied) → **REMOVE**;
   - *unfounded_doubt* (doubt pinned on a factor the record does not report) →
     **REMOVE**;
   - *empty_caveat* (generic caution / further-research boilerplate) → **REMOVE**.
   - A cautious predicate fused onto a grounded clause at its edge
     (`... (95% CI 4 to 32) should be interpreted with caution`,
     `上述改善（18米，95% CI 4–32）应谨慎解读`) is detached and the factual core
     survives; a lone grounded design modifier (`Given the single-center design`)
     is promoted to a neutral standalone sentence (`The study had a single-center
     design.`); a dangling sentence-initial connective (`However,`) left by a
     deletion is dropped and logged as `edit_transition`.
3. **Bounded edit**: a pure defensive sentence is removed whole. A mixed
   sentence (`Recall did not improve (…), but unmeasured drift might still
   overturn…`) loses only its defensive clause; the grounded clause survives and
   a leading subordinator (`although`, `虽然`, `由于`) is stripped so no
   fragment is left behind. A clause whose defensive wording overlaps a number
   or a reported limit is kept verbatim as `unresolved_defensive` and named in
   `uncertainties` with status `partial`.
4. **Verify**: every protected span must survive in the revised text and no
   numeric token may appear that is absent from the source materials.
5. **Contract**: `result.json` carries `case_id`, `result.text`, `evidence`,
   `changes`, `status` (`success` / `partial` / `failed`) and `uncertainties`,
   and mirrors every field of `output_contract` found in `case.json`.
   `changes` records `action`, `material_id`, `before`, `after` and `reason` for
   each sentence or clause edit.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/materials/`.
Work in `/app/work`. Write finals under `/app/output`.

`case.json` may name the manuscript, research record and editorial
requirements as materials, or those files may sit directly under `materials/`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result.text`, `evidence`, `changes`, `status`, `uncertainties`, plus every `output_contract` field |
| `/app/output/discussion.md` | Complete revised discussion (same text as `result.text`) |
| `/app/work/ledger.json` | Per-sentence and per-clause disposition, signals and ground test (scratch) |

`status.code` is `success` when every edit is resolved and verification passes,
`partial` when something was held verbatim or a material was missing, and
`failed` when no manuscript could be read (a failed `result.json` is still
written, never a fabricated draft).

## Rules

- Keep facts, numbers, comparison objects, negative results, author-reported
  limits and stated recommendations consistent with the study record.
- Do not turn an unreported factor into a specific claimed defect. Do not
  fabricate files, citations or scientific data.
- Modification and deletion counts are not a quality target. An already
  appropriate draft is returned unchanged with `status.code = success`.
- Name any remaining uncertainty in `uncertainties`.

## Self-check and examples

```bash
python3 /skills/weekly-skill/scripts/selfcheck.py   # 65 assertions, local only
```

`examples/synthetic/` is a labeled synthetic example, not an official case; its
`output.sample/` is illustrative, not a formal result.

## Limits

- The ledger decides wording scope, not factual truth: it shows a claim sits in
  the materials at the recorded strength, not that the study is correct.
- Triggers are bilingual phrase and structure patterns; a paraphrase outside the
  tables is kept (`unclassified`), the conservative direction.
- A defensive clause fused in one clause with a grounded limit is held verbatim
  rather than split mid-clause; status becomes `partial`.
- The script cannot invent a smoother synonym; it only deletes and repairs
  connectives. A modifier promoted to a standalone sentence adds only a neutral
  copula (`The study had ...`, `本研究为 ...`) and requires its content tokens
  to appear in the research record; otherwise the sentence stays `unresolved_defensive`.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write the outputs first, then
improve only if time remains.
