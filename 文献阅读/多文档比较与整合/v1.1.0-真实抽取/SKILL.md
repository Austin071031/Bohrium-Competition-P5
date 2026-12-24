---
name: field-source-ledger
description: >
  Build a common-field comparison matrix from the actual papers. Prefer
  labeled spans, then section headings and cue sentences. Keep every
  reported cell as a verbatim span with source_document_id, paragraph_id,
  and page when the source is a PDF. Test task, metric, units, material,
  pollutant, and budget before any pooling. Use when /input holds
  comparison-workorder.json plus a multi-document corpus.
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
| `/app/output/field_ledger.json` | Matrix, evidence quotes, comparability |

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
3. Split each document into paragraphs. PDF locators keep page and line.
4. Extract each common field in order: labeled span, then section heading, then cue sentence. Copy the span only if it is a substring of that paragraph.
5. Record units, metric, or dataset from the same paragraph when they are present.
6. Missing or explicitly unreported fields stay `unreported`. Rejected spans are not rewritten as facts.
7. Test comparability of task, metric, units, material, pollutant, and budget. Retain noncomparable and unreported conditions. Do not pool unlike datasets or dyes.
8. Write `result.json`.

`status` uses `success|partial|undetermined|refused`.
A single-paper summary is `undetermined`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Cue extraction copies a source sentence; it does not invent a normalized fact.
- Scanned PDFs without a text layer stay `partial` or `undetermined`. OCR is not invented.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
