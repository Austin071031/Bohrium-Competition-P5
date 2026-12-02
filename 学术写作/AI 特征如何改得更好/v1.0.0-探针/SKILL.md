---
name: ai-feature-rewrite
description: >
  Rewrite numbered, yellow-highlighted passages in a scientific Word
  manuscript so the wording is clearer while facts, conditions, citation
  placements, evidence relations and claim strength stay in place. Use when
  Harbor mounts this package at /skills/weekly-skill and a case Word file
  plus /input/case.json must become /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent facts or
  turn plans, examples or explanations into claims of completed research.
---

# ai-feature-rewrite

Skeleton for fidelity-preserving rewrite of editor-flagged passages.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` (honest `partial` / `failed`
if the result is incomplete). Stop only after that file exists. Local tests may
override the three directories. Stdlib only (Python 3.8+).

The challenge content does not name Harbor mount paths. This probe follows the
Period 5 开荒 convention for writing tasks: input at `/input/case.json` and
`/input/task.md`, work at `/app/work`, finals at `/app/output`. The manuscript
is the case Word file (`.docx`). Unnumbered paragraphs are out of scope.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** each Word paragraph: numbered target `E01`…`En`, unnumbered
   (leave untouched), messy whitespace, exact consecutive duplicate sentence,
   or already clear.
2. **Bounded mechanical repair** only: R01 collapses internal whitespace;
   R02 drops a sentence that is an exact duplicate of the immediately
   previous sentence; R03 retains an already-clear passage. No filler lexicon
   and no rhetorical rewrite in this skeleton.
3. **Delivery check** that each found target has a drop-in replacement and a
   fidelity checklist, and that evidence locators are `passages.txt:line`.
4. **Contract prefill** copies `case_id`, `result`, `evidence`, `status`, and
   `uncertainties`, plus every `output_contract` field from `case.json`.
   Unknown fields are marked `draft` with the observed fact. No FILL
   placeholders.
5. **One run command** (above).

Fixed cases are expected to have eight numbered targets; a public development
case has nine, unless `case.json` sets `expected_target_count`.

## Inputs

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, optional manuscript path, optional `output_contract` |
| `/input/task.md` | Task wording, when present |
| case `.docx` | Full manuscript; yellow highlight locates the flagged expression |

The script reads the path named in `case.json` (`manuscript`, `manuscript_path`,
`word`, `docx`, or `materials.*`). If none is given, it uses the first `.docx`
under `/input`. Work in `/app/work`. Write finals under `/app/output`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required main file: `case_id`, `result` (per-passage `replacement` + `fidelity_checklist`), `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/work/passages.txt` | Extracted paragraph dump used for `file:line` locators |
| `/app/work/classifications.json` | Issue labels and repairs (scratch, not a delivery file) |

`status` uses the content labels 成功 / 部分完成 / 无法判断 / 失败, with
`outcome` as `success` / `partial` / `undetermined` / `failed`. This skeleton
normally reports `partial` because it does not claim full AI-style rhetorical
improvement.

## Fidelity rules

- Edit only numbered targets. Unnumbered paragraphs stay untouched.
- Keep facts, numbers, conditions, citation placements, evidence relations,
  and claim strength. Do not invent facts.
- Do not turn a plan, constructed example, or explanation into a claim of
  completed research. Do not reverse a comparison, upgrade a description into
  causation, move a citation onto another claim, or generalize a limited
  finding.
- If a target is already a clear, specific statement (as with a reserved
  already-clear passage), retain it and record the reason in the checklist.
- After the script lands `result.json`, a later pass may improve wording
  inside the same targets without adding facts. Do not edit unnumbered text.

## Limits and failures

- Only the Word document.xml text layer is read. Headers, comments, and
  text boxes may be missed; missing targets are listed in `uncertainties`.
- Mechanical cleanup is limited to whitespace and exact consecutive sentence
  duplicates. Non-identical boilerplate is left for a later pass and is why
  `outcome` stays `partial`.
- If the manuscript is missing or unreadable, `result.json` is still written
  with `outcome=failed` and a reason.
- Example fixture output is illustrative only, not an official case result.
