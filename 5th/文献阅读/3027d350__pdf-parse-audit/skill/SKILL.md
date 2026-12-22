---
name: pdf-parse-audit
description: >
  Integrate multi-column reading order, section/table/formula structure, and
  a quote audit for research PDF parsing. Write /app/output/result.json with
  case_id, reading_order, sections, tables, formulas, audit, sources, and
  honest partial status. Use when /input holds case.json and a PDF. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# pdf-parse-audit

Integrated parse with process quality control. Column order and structure
are both produced, then every emitted line, table cell, and formula is
checked against the page word stream. A failed check stays visible and
lowers status to `partial`.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, PDF path, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**/*.pdf` | Actual PDF |
| `/app/work` | Scratch |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/audit.json` | Quote-audit ledger |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Extract word boxes from the real PDF.
2. Isolate header/footer bands and restore two-column reading order.
3. Recover sections, tables, and numbered formulas from the ordered lines.
4. Audit each emitted quote against the page vocabulary. Do not invent
   replacement text.
5. Write `result.json` and `audit.json`. Missing PDF or empty text layer
   becomes `undetermined` or `partial`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- No OCR. Image-only pages stay unreadable.
- Audit is token membership, not a human proof of scientific meaning.
- Merged table cells are flattened.
