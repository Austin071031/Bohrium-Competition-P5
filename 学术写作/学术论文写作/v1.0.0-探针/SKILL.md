---
name: academic-manuscript
description: >
  Assemble an editable academic manuscript from the given research materials
  and write /app/output/result.json with case_id, output_contract fields,
  fact-to-source locators, status, and uncertainty. Use when Harbor mounts
  this package at /skills/weekly-skill and /input/case.json plus task.md
  require a methods, results, or other paper draft. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent facts,
  numbers, units, sample sizes, captions, or citations that are not in the
  materials.
---

# academic-manuscript

Skeleton for academic manuscript writing.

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
`/app/output/manuscript.md` (honest `partial` / `failed` if the draft is
incomplete). Stop only after `result.json` exists. Local tests may override
the three directories. Stdlib only (Python 3.8+), plus `pdftotext` when a
PDF is present.

## What it does

Five-step pipeline in `scripts/run.py`:

1. **Classify** the case: task type (generate / revise / format / structure),
   required sections, audience, genre, and which material files are present.
2. **Bounded mechanical repair** reads the actual files, splits them into
   source paragraphs, places each paragraph into a section, and copies the
   wording into `manuscript.md` with a `file:line` (or PDF page) locator.
   Values and sentences that are not in the materials are not added.
3. **Delivery check** that `manuscript.md` and `result.json` exist, parse,
   and that missing sections, material gaps, and value conflicts are listed.
4. **Contract prefill** copies every `output_contract` field from `case.json`
   into `result.json` together with `case_id`. Unknown fields are marked
   `draft` with the observed fact. Do not leave dummy placeholders.
5. **One run command** (above).

Rules:

- Read `case.json`, `task.md`, and the actual material files. Do not assume
  content from a domain label, and do not use a pre-extracted PDF sidecar.
- Extract PDF text with `pdftotext -layout`. Images are noted, not OCR'd.
- Place a paragraph into a required section from a heading, bibliography
  syntax, a figure caption, or a CSV table. Copy source wording; do not
  paraphrase new facts or turn a trend into a cause.
- Leave a required section marked missing when no source paragraph exists.
- Record numeric and bibliographic claims with `file:line` or
  `file:page:line`. Flag same-condition, same-unit value conflicts without
  adjudicating them.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/task.md`.
Materials follow the case (markdown, text, CSV, JSON, BibTeX, PDF, DOCX).
Work in `/app/work`. Write finals under `/app/output`.

If a material cannot be read, `result.json` is still written with
`outcome=partial` or `failed` and a clear reason.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `output_contract` fields, status, sources, uncertainty, change records |
| `/app/output/manuscript.md` | Editable draft with section headings and source tags |
| `/app/output/fact_source_map.json` | Claim-to-locator table (same mapping as in `result.json`) |

`outcome=partial` is expected for this skeleton. Limits are named in
`result.json`. Do not fabricate scientific data or missing software state.

## Limits and failures

- Missing sections, unread PDFs, unparsed images, and value conflicts are
  listed under `version_boundary` and `uncertainty`, not filled in.
- Example files under `examples/` are illustrative only. They are not
  official cases and their sample output must not be treated as a formal
  result.
- The skeleton does not implement journal-template typography, reference
  managers, or the optional topic directions as separate checkers.

Execution budget (from the challenge content): 64 model requests, 900
seconds, 16384 tokens per response including reasoning. Write the outputs
first, then improve only if time remains.
