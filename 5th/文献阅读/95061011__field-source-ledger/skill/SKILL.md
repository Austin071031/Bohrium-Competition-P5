---
name: field-source-ledger
description: >
  Build a common-field comparison matrix from the actual papers. Keep every
  reported cell as a verbatim span with source_document_id and paragraph_id.
  Leave missing fields unreported and do not pool unlike papers. Use when
  /input holds comparison-workorder.json plus a multi-document corpus.
  Run python3 /skills/weekly-skill/scripts/run.py first.
---

# field-source-ledger

Upstream data authenticity for multi-document comparison. The skill reads
the actual corpus files. A matrix cell is kept only when its value already
appears in the cited paragraph of the labeled document.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/comparison-workorder.json` | Documents, common fields, optional contract |
| `/input/**` | Actual PDF or text papers |
| `/app/work` | Paragraph splits and scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/field_ledger.json` | Matrix and evidence quotes |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Load `case.json`, `comparison-workorder.json`, and every listed document.
2. Parse PDFs with `pdftotext -layout`. Empty text layers stay empty.
3. Split each document into paragraphs and keep `paragraph_id` plus `file:line`.
4. Extract each common field from a labeled span. Copy the span only if it is a substring of that paragraph.
5. Record units, metric, or dataset when the same paragraph also labels them.
6. Missing or explicitly unreported fields stay `unreported`. Rejected spans are not rewritten as facts.
7. Write `result.json`. Do not pool unlike datasets or dyes.

`status` uses `success|partial|undetermined|refused`.
A single-paper summary is `undetermined`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Unlabeled prose is left unreported rather than guessed.
- Scanned PDFs without a text layer stay `partial` or `undetermined`. OCR is not invented.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
