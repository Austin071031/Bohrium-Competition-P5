---
name: remove-defensive-wording
description: >
  Clean a finished scientific discussion of unfounded doubts and empty
  caveats while keeping reported facts, negative results, design limits,
  and author recommendations. Use when Harbor mounts this package at
  /skills/weekly-skill and /input/case.json plus /input/materials/ must
  become /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent facts
  or delete necessary scientific limits.
---

# remove-defensive-wording

Skeleton that lands a complete discussion and the contract JSON. It does
not yet perform rhetorical cleanup of redundant defensive wording.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` and
`/app/output/discussion.md` (honest `partial` / `failed` if the result is
incomplete). Stop only after `result.json` exists. After the file lands,
put the complete discussion text in the final response as well. Local tests
may override the three directories. Stdlib only (Python 3.8+), plus
`pdftotext` when a PDF is present.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** files under `/input/case.json` and `/input/materials/` as
   manuscript, research record, or editorial requirements. Inventory
   discussion sentences as `grounded_in_record` or `manuscript_only`.
2. **Bounded mechanical repair** only: normalize whitespace in the source
   discussion and keep the wording. This skeleton does not delete hedges.
   An already accurate draft may stay as-is.
3. **Delivery check** that `discussion.md` and `result.json` exist and
   parse, and that evidence locators are `source_discussion.txt:line`.
4. **Contract prefill** copies `case_id`, `result.text`, `evidence`,
   `status`, and `uncertainties`, plus every `output_contract` field from
   `case.json`. Unknown fields are marked `draft` with the observed fact.
   No FILL placeholders.
5. **One run command** (above).

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/materials/`.
`/input/task.md` is read when present. Work in `/app/work`. Write finals
under `/app/output`.

`case.json` may name the manuscript, research record, and editorial
requirements, or those files may sit directly under `materials/`. Markdown,
text, JSON, DOCX, and PDF are accepted. Do not use a pre-extracted PDF
sidecar; extract with `pdftotext -layout`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required JSON: `case_id`, `result.text`, `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/output/discussion.md` | Complete discussion body (same text as `result.text`) |
| `/app/work/source_discussion.txt` | Source dump used for `file:line` locators |
| `/app/work/classifications.json` | Sentence inventory (scratch, not a delivery file) |

`status` is `部分完成` / `失败` with `outcome` `partial` / `failed`. This
skeleton normally reports `partial` because it does not claim to have
removed unfounded doubts or empty caveats.

## Rules

- Keep facts, numbers, comparison objects, negative results, author-reported
  limits, and stated recommendations consistent with the study record.
- Do not invent unreported factors as specific defects. Do not fabricate
  files, citations, or scientific data.
- Modification or deletion counts are not a quality target. If the source
  discussion is already appropriate, leaving it unchanged is allowed.
- After `result.json` lands, a later pass may edit wording inside the same
  discussion without adding facts. Name any remaining hedges in
  `uncertainties`.

## Limits and failures

- If the manuscript is missing or unreadable, `result.json` is still
  written with `outcome=failed` and a reason.
- Whitespace normalization is the only mechanical edit. Rhetorical cleanup
  is left for a later pass and is why `outcome` stays `partial`.
- Example fixture output is illustrative only, not an official case result.

Execution budget (from the challenge content): 64 model requests, 900
seconds, 16384 tokens per response including reasoning. Write the outputs
first, then improve only if time remains.
