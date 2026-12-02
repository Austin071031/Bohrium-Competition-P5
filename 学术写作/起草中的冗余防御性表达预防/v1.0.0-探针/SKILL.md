---
name: discussion-draft-prevent
description: >
  Draft an editable scientific discussion from research records and a
  source-tagged outline, keeping established findings and recorded limits
  while leaving unverified questions and future suggestions out of the
  study's stated defects. Use when Harbor mounts this package at
  /skills/weekly-skill and /input/case.json plus task.md require a
  discussion draft and /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent facts
  or add caveats that are not in the given materials.
---

# discussion-draft-prevent

Skeleton for drafting a discussion without turning unverified outline
items into stated defects, and without adding unsupported hedges.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` and an editable
`/app/output/discussion.md` (honest `partial` / `failed` if the draft is
incomplete). Stop only after `result.json` exists. Local tests may override
the three directories. Stdlib only (Python 3.8+).

The challenge content does not name Harbor mount paths. This probe follows
the Period 5 开荒 convention for writing tasks: input at `/input/case.json`
and `/input/task.md`, work at `/app/work`, finals at `/app/output`. Official
case files may also appear as `/input/input.json`. The public
`common/output-requirements.md` file was not available when this skeleton
was written; `result.json` copies every `output_contract` field present in
the case file and adds `case_id`, honest status, sources, and uncertainties.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** outline items by declared source status: established fact,
   recorded design boundary or limitation, negative result, unverified
   question, or future recommendation. Items without a declared status are
   treated as facts only when the same wording appears in the records;
   otherwise they are treated as unverified.
2. **Bounded mechanical drafting** writes those items into `discussion.md`.
   Facts, design boundaries, and negative results are stated directly.
   Unverified questions stay questions. Future suggestions stay future work.
   Sentences that are not in the materials are not added, including vague
   extra caveats.
3. **Delivery check** that `discussion.md` and `result.json` exist, that
   the body does not append a source or self-assessment table, and that a
   requested word or character range is reported when given.
4. **Contract prefill** copies every `output_contract` field from the case
   file into `result.json` together with `case_id`. Unknown fields are marked
   `draft` with the observed fact. Do not leave dummy placeholders.
5. **One run command** (above).

Rules:

- Read `case.json` or `input.json`, `task.md`, and the actual material files.
  Do not assume content from a domain label, and do not use the web.
- Keep source locators (`file:line`) in `result.json`, not as a table in
  the discussion body.
- Retain recorded design boundaries, negative results, and real limits.
  Do not invent missing limitations.
- A partial result must name what is missing.

## Inputs

Harbor is assumed to mount original input at `/input/case.json` and
`/input/task.md`. Materials follow the case (markdown, text, CSV, JSON).
Work in `/app/work`. Write finals under `/app/output`.

If a material cannot be read, `result.json` is still written with
`outcome=partial` or `failed` and a clear reason.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `output_contract` fields, status, sources, uncertainties, item routing |
| `/app/output/discussion.md` | Editable discussion body, without an attached source or self-assessment table |

`outcome=partial` is expected for this skeleton. Limits are named in
`result.json`. Do not fabricate scientific data.

## Limits and failures

- Official `common/output-requirements.md` was not bundled with this probe.
  Field names follow the case `output_contract` when present.
- This skeleton does not implement a hedge-phrase lexicon or other optional
  topic directions as separate checkers.
- Example fixtures used in local checks are illustrative only. They are not
  official cases.
