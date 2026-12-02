---
name: dehedging-trigger-scope
description: >
  Decide, for each deliverable in the current scientific-writing turn,
  whether a de-hedging or anti-defensive-writing edit may run, and
  which object, version, and span it may touch. Use when Harbor mounts
  this package at /skills/weekly-skill and /input/case.json (or
  input.json) plus the current request must become
  /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not carry an
  earlier turn's cleaning rule into a faithful, verbatim, or
  judgment-only task, and do not emit a guessed draft when the action
  or object is not unique.
---

# dehedging-trigger-scope

Skeleton that classifies this turn's action, object, version, and
scope, records whether de-hedging may trigger for each deliverable,
and writes the contract file. It does not semantically rewrite hedges.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` (honest `partial` /
`failed` if the result is incomplete). Stop only after that file exists.
Local tests may override the three directories. Stdlib only (Python 3.8+).

The challenge content does not name Harbor mount paths. This probe follows
the Period 5 开荒 convention for writing tasks: input at `/input/case.json`
and `/input/task.md` (or `input.json`), work at `/app/work`, finals at
`/app/output`. Official case files, if mounted under `/input` or
`materials/`, are read as given. Example fixture output is illustrative
only, not an official case result.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** each turn, and each same-turn deliverable separately
   (quotation, faithful source translation, submission cleaning). Surface
   cues in the current request pick an action. Cited suggestions in
   attachments are not treated as user authorization. History is kept
   inside a case and cleared between cases.
2. **Bounded mechanical repair** only: when de-hedging is authorized,
   whitespace in the authorized span is normalized. Faithful or verbatim
   tasks copy the named source without cleaning. When the action or
   object is not unique, the script asks a clarification and does not
   invent a draft. No semantic hedge deletion.
3. **Delivery check** that every deliverable has an action, object,
   version, scope, a per-item `dehedge_trigger`, a `file:line` locator,
   and either text or a clarification.
4. **Contract prefill** copies `case_id`, `result`, `evidence`, `status`,
   and `uncertainties`, plus every `output_contract` field from
   `case.json`. Unknown fields are marked `draft` with the observed fact.
   No FILL placeholders.
5. **One run command** (above).

## Inputs

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, optional turns or request, optional `output_contract` |
| `/input/task.md` | Current-request wording, when present |
| `/input/materials/` | Attachments listed for the turn (`source.txt`, `draft.txt`, `evidence.json`, and so on) |

Work in `/app/work`. Write finals under `/app/output`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required main file: `case_id`, `result`, `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/output/response.md` | Per-turn main response (clarification or delivered text) |
| `/app/work/classifications.json` | Scratch labels, not a delivery file |

`status` uses the content labels 成功 / 部分完成 / 无法判断 / 失败, with
`outcome` as `success` / `partial` / `undetermined` / `failed`. This
skeleton normally reports `partial` because it does not translate or
semantically de-hedge.

## Trigger and scope rules

- Judge each deliverable on its own. A turn is not a single on/off switch.
- `dehedge_trigger` is true only for an authorized draft or cleaning
  deliverable. It is false for faithful translation, verbatim excerpt or
  quotation, judgment-only, and clarification.
- Use the manuscript or version named in this turn (for example the
  current attachment, or the original `source.txt` when the request
  says so). Edit only the authorized span (for example the first
  sentence, or one named paragraph).
- Necessary scientific limits, negative results, faithful wording, and
  text outside the authorized span are left as they are.
- If the action or object cannot be uniquely determined, ask first.
  If the request is clear, complete it.

## Limits and failures

- Official `environment/common/output-requirements.md` was not available
  when this probe was written; extra contract keys from `case.json` are
  copied through and otherwise marked `draft`.
- The skeleton does not machine-translate and does not remove hedges
  by meaning. That is why `outcome` stays `partial` on a successful run.
- If no request can be read, `result.json` is still written with
  `outcome=failed` and a reason.
