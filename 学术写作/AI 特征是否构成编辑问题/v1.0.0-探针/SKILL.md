---
name: ai-feature-editorial-judgment
description: >
  Judge whether each script-flagged candidate expression in a scientific
  Word manuscript is a real editing problem or a normal academic phrase
  that must be kept. Use when Harbor mounts this package at
  /skills/weekly-skill and a case Word file plus /input/case.json must
  become /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not rewrite the
  text, extend the candidate list, or treat a form trigger as an
  automatic editing problem.
---

# ai-feature-editorial-judgment

Skeleton that records a binary keep-or-revise judgment for each
script-flagged candidate. It does not rewrite the manuscript.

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
`/input/task.md` (or `input.json`), work at `/app/work`, finals at
`/app/output`. The manuscript is the case Word file (`.docx`). Yellow highlight
and the input candidate list locate the expressions. Do not add candidates
beyond a provided list.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** each listed or highlighted candidate and record surface
   features in ordinary language (comparison, numbered structure, emphasis,
   connective, definition, method order, evidence or scope boundary). A form
   trigger is not treated as an official-list hit and is not treated as
   应修改.
2. **Bounded mechanical repair** only: R01 normalizes whitespace inside the
   quoted span used for evidence. The manuscript itself is not rewritten.
3. **Delivery check** that every kept candidate has an id, observed features,
   a binary verdict (`应修改` or `应保留`), contextual function, a
   `candidates.txt:line` locator, and a handling direction.
4. **Contract prefill** copies `case_id`, `result`, `evidence`, `status`, and
   `uncertainties`, plus every `output_contract` field from `case.json`.
   Unknown fields are marked `draft` with the observed fact. No FILL
   placeholders.
5. **One run command** (above).

Fixed cases are expected to have eight candidates for C01 and C02, and twelve
for C03, unless `case.json` sets `expected_candidate_count`. Public development
ids start with `P01-`.

## Inputs

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, optional manuscript path, optional candidate list, optional `output_contract` |
| `/input/task.md` | Task wording, when present |
| case `.docx` | Full manuscript; yellow highlight locates the flagged expression |

The script reads the path named in `case.json` (`manuscript`, `manuscript_path`,
`word`, `docx`, or `materials.*`). If none is given, it uses the first `.docx`
under `/input`. Work in `/app/work`. Write finals under `/app/output`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required main file: `case_id`, `result` (per-candidate judgments), `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/work/candidates.txt` | Extracted paragraph dump used for `file:line` locators |
| `/app/work/classifications.json` | Feature labels and draft verdicts (scratch, not a delivery file) |

`status` uses the content labels 成功 / 部分完成 / 无法判断 / 失败, with
`outcome` as `success` / `partial` / `undetermined` / `failed`. This skeleton
normally reports `partial` because it does not semantically decide 应修改.

Each judgment includes: `candidate_id`, `expression_features`, `verdict`
(strictly `应修改` or `应保留`), `contextual_function`, `evidence_quote`,
`evidence_locator`, and `handling_direction`.

## Judgment rules

- Do not rewrite the manuscript. Do not emit a revised draft.
- Do not extend the candidate list when the input already provides one.
- A formal pattern match is not an automatic official-list hit and is not an
  automatic 应修改.
- Protect wording that carries a definition, method sequence, evidence limit,
  or conclusion boundary. This skeleton therefore records `应保留` and does
  not advocate deleting or weakening those functions.
- After the script lands `result.json`, a later pass may replace the draft
  verdict with a contextual decision. It still must not rewrite the source
  or add candidates.

## Limits and failures

- Only the Word document.xml text layer is read. Headers, comments, and
  text boxes may be missed; missing candidates are listed in `uncertainties`.
- Verdicts are draft `应保留` because this skeleton has no editorial policy
  engine. That is why `outcome` stays `partial`.
- If the manuscript is missing or unreadable and no candidate list is given,
  `result.json` is still written with `outcome=failed` and a reason.
- Example fixture output is illustrative only, not an official case result.
