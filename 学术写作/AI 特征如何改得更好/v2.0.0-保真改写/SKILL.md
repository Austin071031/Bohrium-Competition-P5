---
name: ai-feature-rewrite
description: >
  Rewrite the numbered, highlighted passages an editor has already flagged in a
  scientific manuscript so the AI-style wording is genuinely better — not just
  trimmed — while every fact, condition, citation placement, evidence relation
  and claim strength of the original is preserved. Delivers a drop-in
  replacement for each target plus a fidelity checklist, and writes
  /app/output/result.json with case_id, result, evidence, status and
  uncertainties. Use when Harbor mounts this package at /skills/weekly-skill and
  a case manuscript (Word .docx or .md) with numbered targets must become a
  rewrite deliverable. ALWAYS run python3 /skills/weekly-skill/scripts/run.py
  first. Never invent facts, never turn a plan, constructed example or
  explanation into a claim of completed research.
---

# ai-feature-rewrite

The editor has already decided *what* to touch. The job is *how well* you rewrite
it: reorganise information inside the sentence, compress content-free repetition,
and turn abstract posturing into a concrete proposition — while the passage keeps
carrying exactly what it carried before.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/run.py
```

This single command always writes `/app/output/result.json` (and
`/app/output/replacements.md`). Two-step use, which is what produces the real gain:

```bash
python3 /skills/weekly-skill/scripts/run.py prepare     # worklist.json + worklist.md + rewrites.json
# ... agent edits /app/work/rewrites.json (replacements only, no new facts) ...
python3 /skills/weekly-skill/scripts/run.py finalize    # guards each rewrite, writes result.json
```

Explicit paths: add `--input /input --work /app/work --output /app/output`.
Stdlib only (Python 3.8+). No flags are required on Harbor.

## Why two steps

`prepare` is deterministic and cannot paraphrase. It extracts every numbered
target, diagnoses which AI tells it carries, records the guards, and emits an
empty rewrite template. You — the agent — then rewrite inside those targets using
your language ability. `finalize` is the safety net: it re-checks every proposal
against the guards and falls back to a conservative deterministic repair when a
proposal breaks fidelity. Never ship a rewrite the guards rejected; the reason is
listed in that target's `pending_review`.

## What it reads

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, manuscript path, optional `expected_target_count`, optional `output_contract` |
| case `.docx` | Word manuscript; yellow highlight marks the flagged expression |
| case `.md` / `.txt` | Same, with `[[...]]` marking the flagged span |

Targets are paragraphs that start with `E01`…`En`. Every other paragraph is
read-only context: it is copied into `worklist.json.locked_paragraphs` so a
rewrite may quote it, and it is never edited.

## What it writes

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required: `case_id`, `result.passages[]` (`target_id`, `replacement`, `fidelity_checklist`), `result.fidelity_table[]`, `evidence`, `status`, `outcome`, `uncertainties` |
| `/app/output/replacements.md` | The eight (or nine) passages in order, ready to paste back into the manuscript |
| `/app/work/worklist.json` | Targets, issues, guards, locked context — the diagnosis record |
| `/app/work/worklist.md` | Same, human-readable, for the rewrite pass |
| `/app/work/rewrites.json` | Your rewrite proposals, keyed by `target_id` |

## The rewrite rules (R1–R4 mapping)

Diagnose before editing; each target declares its own issue list.

**R1 fact and technical fidelity (30).** Keep every number, unit, sample size,
comparison baseline, term definition, method step and its direction. Never add a
number. Never change a unit. A rewrite may reuse a fact stated elsewhere in the
manuscript, but nothing may appear from nowhere.

**R2 evidence and claim fidelity (25).** Keep citations where they are — a
citation is bound to the claim it supports, so moving it to another claim is a
major error. Keep hedges that mark uncertainty, keep negation scope ("did not
increase" is not "decreased"), and keep the distinction between what was
*observed*, what is *interpreted*, what is *planned*, and what is a *constructed
example*. Never turn a plan into a completed study, never add causation to a
correlation, never widen a limited finding into a general one.

**R3 de-AI expression and fit (35).** This is where the score is won. Remove what
carries no proposition: "it is worth noting that", "with the rapid development
of…", "this study provides a comprehensive…", 「综上所述…具有重要的理论意义和实践意义」,
ordinal scaffolding (「首先…其次…最后」) used as filler, and intensifier puffery
(「极大地」「充分证明」「novel」「systematically」). Then **land the abstraction**: a
vague evaluative sentence becomes a statement about the concrete object, method,
condition or result actually in the paragraph. Repetition that reports the same
trend twice gets compressed once. Keep the paragraph's function — background stays
background, plan stays plan, result stays result. Deleting a clause that holds a
unique fact is not an improvement, it is an R1 loss.

**Do not trade specificity for brevity.** When you delete a sweeping claim
("comprehensive", "can be generalized to all…", "provides a theoretical basis"),
do not leave a thin sentence behind. Replace it with the *conditions the manuscript
actually established*: how many sites, which subgroup reached significance, which
exception exists, which boundary applies. A shorter sentence that drops the sample
count, the significance condition and the known exception is worse than the
original, even though it is less AI-flavoured. Scan the whole manuscript for those
anchors before you finalise — the facts you need are usually in a neighbouring
numbered passage, and reusing them is not inventing.

**R4 delivery (10).** One drop-in replacement per target, numbered `E01`…, and a
checklist row that ties original → replacement, names the issue, names what must
not be lost, and gives an honest status.

## Fidelity guards (fail-closed)

`finalize` rejects a proposal and reverts it when any of these fire:

- a number in the original is missing (unless its whole sentence was a contentless repeat);
- a number appears that the original never had;
- a citation is lost, moved, or invented;
- claim strength rises (a hedge becomes an assertion);
- a plan/example/explanation turns into completed research;
- causation, an assertion, or a comparison direction the manuscript does not support appears;
- negation scope or an applicability boundary narrows;
- content-unit overlap with the manuscript drops below 0.55 (hallucination proxy).

A rejected target is written with the conservative deterministic repair and its
reason in `pending_review`, never with the rejected text. That is deliberate: an
honest `partial` beats a fluent fabrication.

## Status semantics

`status` is one of 成功 / 部分完成 / 无法判断 / 失败, mirrored in `outcome` as
success / partial / undetermined / failed. `success` requires every expected target
(8 per fixed case, 9 for a public development case unless the case file says
otherwise) to carry a guarded replacement, with no reverts and no missing target.
Any revert, missing target, or all-targets-unchanged case is `partial` with the
reason stated.

## Limits and failures

- `.docx` reading is the OOXML text layer; headers, comments, text boxes and
  tracked-change insertions outside `w:t` may be missed, and any missing target is
  listed in `uncertainties`.
- The deterministic fallback is deliberately conservative — it only drops
  proposition-free sentences and strips meaningless intensifiers. It will not
  restructure a sentence; that is your job in the rewrite pass.
- The grounding guard is a lexical proxy. A faithful rewrite that introduces new
  vocabulary for the same content can be reverted; when that happens, keep the
  original content words and re-run.
- If no manuscript is readable, `result.json` is still written with `outcome=failed`
  and the reason.
- Example files under `examples/minimal` illustrate the interface; their output is
  not an official case result.

## Reproducibility

Record, in your own run log: the command used, the skill version, the case file
hash, and whether `rewrites.json` came from the agent or from the deterministic
fallback. `result.json` records the same facts per target in `ops_applied` and
`evidence`.
