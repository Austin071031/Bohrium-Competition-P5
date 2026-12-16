---
name: source-admission-gate
description: >
  Admit research-material spans into an editable manuscript before any sentence
  is kept. Use when a case supplies notes, tables, a bibliography, or a draft
  and the manuscript must not gain numbers, causal claims, or citations that
  the materials do not already contain. Runs python3
  /skills/weekly-skill/scripts/admit.py (scripts/run.py is an equivalent
  entrypoint).
---

# source-admission-gate

Upstream admission gate for academic drafting. A span enters the manuscript only after a recorded decision: admit, or hold. This skill does not recompute means, standard deviations, or correlations, and it does not audit DOI strings.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/admit.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/admit.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, and `/app/output`. The script always writes `/app/output/result.json`, `manuscript.md`, and `admission_ledger.json`. `scripts/run.py` accepts the same flags and forwards to `admit.py`. Stdlib only (Python 3.8+). PDF text uses `pdftotext` when it is on PATH; if it is missing, the PDF is recorded as unread and the rest of the case still runs.

## Decisions

| Decision | When |
| --- | --- |
| admit | Source sentence whose non-year numbers have units or already appear as table measurements; citation author-year is in the local bibliography; table row; bibliography entry |
| hold | Draft number absent from sources; draft causal wording that is not a source sentence; citation missing from the local bibliography; number with no unit; a value that belongs to a conflicting measurement |
| conflict | Same table id and column, two numeric values. Both are quoted. Neither is selected and nothing is averaged |

Held text is omitted from the body and listed in `change_records` and `uncertainty`. A required section with no admitted span is `[MISSING]`. `status` is `partial` when any section is missing, any span is held, or any measurement conflicts. `result.json` includes `case_id` and every key of the case `output_contract`.

## Inputs

`/input/case.json` and `/input/task.md`. Materials are the files named by `materials`, plus `/input/materials/`. A file named `draft.md` is a candidate, not the manuscript. Images are not OCR-read. DOCX uses the OOXML text layer.

## Inputs and exceptions

Markdown `#` headings and plain-text section headings (for example `Methods` on its own line) both start a section. DOCX heading styles become Markdown headings. CSV delimiters `,`, `;` and tab are detected; multiple CSV files with different columns are rendered as separate tables. If `case.json` or `task.md` is unreadable, the run still writes `result.json` with `status: partial` and the reason in `uncertainty`.

## Example

`examples/synthetic/` is a synthetic example, not a hidden case. From this skill directory:

```bash
python3 scripts/selftest.py
```
