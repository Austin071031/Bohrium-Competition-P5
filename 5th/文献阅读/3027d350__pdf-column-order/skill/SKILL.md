---
name: pdf-column-order
description: >
  Restore multi-column reading order from a research PDF using word boxes.
  Keep tokens verbatim, isolate repeating headers and footers, and write
  /app/output/result.json with case_id, page blocks, sources, and honest
  partial status. Use when /input holds case.json and a PDF. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# pdf-column-order

Upstream text authenticity for research PDF parsing. The skill reads the
actual PDF, extracts word boxes, splits columns, and emits reading order.
It does not rebuild tables or formula trees.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, PDF path, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**/*.pdf` | Actual PDF, no pre-extracted answer layer |
| `/app/work` | Scratch, including naive layout dump |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Locate the PDF from `case.json` or by scanning `/input`.
2. Extract words with `pdftotext -bbox`, then PyMuPDF words if needed.
3. Isolate header/footer bands. Drop a band from body text when the same
   line repeats across pages.
4. Detect a vertical gap near the page midline. If two columns exist, emit
   spanning lines, then the left column top-to-bottom, then the right column.
5. Write `result.json` early. Missing text layer, encryption, or a missing
   PDF become `partial` or `undetermined`. Unreadable pages stay listed.

`result.json` always contains `case_id`, `status`, `status_reason`,
`document`, `pages`, `reading_order`, `sources`, `uncertainty`,
`change_records`, and any extra `output_contract` keys. Extra unknown keys
are explicit draft objects, never `FILL`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- No OCR in this skill. Image-only pages are marked unreadable.
- Table cells and formula structure belong to a different skill.
- Budget from the challenge: 64 model requests, 900 seconds, 16384 tokens
  per response. Write JSON first.
