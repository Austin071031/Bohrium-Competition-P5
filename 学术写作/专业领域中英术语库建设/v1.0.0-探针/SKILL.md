---
name: domain-term-library
description: >
  Accumulate, verify and maintain a bilingual Chinese-English terminology
  library for a declared scientific domain or sub-field, with stable IDs,
  usage boundaries, short original quotes and locators. Use when Harbor
  mounts this package at /skills/weekly-skill and /input/case.json plus
  task.md (or input.json) require terms.json, pending.json, sources.json,
  evidence.json, changes.json, run-log.json, summary.md and
  /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent terms
  or fabricate quotes to meet a quantity target. Offline materials only.
---

# domain-term-library

Skeleton that audits an existing table, builds a new table from local
source cards, or applies recorded change requests. Unconfirmed rows go
to the pending table with a reason.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes the seven contract files and
`/app/output/result.json` (honest `partial` if verification is incomplete).
Stop only after `result.json` exists. Local tests may override the three
directories. Stdlib only (Python 3.8+).

The challenge content does not name Harbor mount paths. This probe follows
the Period 5 开荒 convention for writing tasks: input at `/input/case.json`
and `/input/task.md`, work at `/app/work`, finals at `/app/output`. Official
case files may also appear as `/input/input.json`, `brief.json`,
`existing-library.json`, `change-requests.json`, `sources.json` and
`source-cards/`. The public `common/output-requirements.md` file was not
available when this skeleton was written; field names follow the content
minimums and any `output_contract` on the case file. Unknown values are
marked `draft` with the observed fact. Do not leave dummy placeholders.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** the case as audit (existing table, C01-like), build
   (source materials, C02-like), or maintain (old table plus change
   requests, C03-like).
2. **Bounded mechanical repair** keeps only bilingual pairs that have a
   short original quote and a specific locator. Exact or justified
   duplicate word forms are merged. Requested additions without local
   evidence go to the pending table. Missing full text is recorded;
   quotes are not invented and rows are not silently deleted.
3. **Delivery check** that `terms.json`, `pending.json`, `sources.json`,
   `evidence.json`, `changes.json`, `run-log.json`, `summary.md` and
   `result.json` exist, that evidence IDs resolve, and that source-card
   and `sources.json` entries for the same paper are linked rather than
   double-counted.
4. **Contract prefill** copies every `output_contract` field from the
   case file into `result.json` together with `case_id`. Unknown fields
   are marked `draft` with the observed fact.
5. **One run command** (above).

Rules:

- Read `case.json` or `input.json`, `task.md`, and the actual material
  files. Do not assume content from a domain label, and do not use the web.
- Keep locators as `file:line` in evidence records.
- `collected` means the organizer included the row. Review status is
  recorded separately and stays `draft` in this skeleton.
- A partial result must name what is missing.
- Do not pad the table to a quantity target.

## Inputs

Harbor is assumed to mount original input at `/input/case.json` and
`/input/task.md`. Materials follow the case. Work in `/app/work`. Write
finals under `/app/output`.

If a material cannot be read, the contract files are still written with
`outcome=partial` or `failed` and a clear reason (`missing`, `unread`,
`access_failed`, or `concept_mismatch`).

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/terms.json` | Stable IDs, Chinese and English, sub-field, definition, usage boundary, aliases, evidence IDs, inclusion status |
| `/app/output/pending.json` | Unconfirmed rows with a stated reason (may be empty) |
| `/app/output/sources.json` | Literature identifiers, paths, read scope, status |
| `/app/output/evidence.json` | Short original quotes, locators, term links |
| `/app/output/changes.json` | Merges, holds, additions, before/after values |
| `/app/output/run-log.json` | Public input, tools, conditions, incomplete parts |
| `/app/output/summary.md` | Short readable rundown |
| `/app/output/result.json` | `case_id`, `output_contract`, status, sources, uncertainties |

`outcome=partial` is expected for this skeleton. Limits are named in
`result.json`. Do not fabricate terms or citations.

## Limits and failures

- Official `common/output-requirements.md` was not bundled with this probe.
  Field names follow the case `output_contract` when present, otherwise
  the minimums stated in the challenge content.
- This skeleton extracts explicit `中文（English）` / `English（中文）`
  pairs and audits provided tables. It does not claim academic review.
- Example fixtures used in local checks are illustrative only. They are
  not official cases.
