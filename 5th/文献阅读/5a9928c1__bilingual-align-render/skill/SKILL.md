---
name: bilingual-align-render
description: >
  Split the actual source paper into paragraph ids, translate each slot,
  and render a bilingual Markdown/HTML table that keeps sentence
  boundaries and page locators. Use when /input holds case.json plus a
  PDF or text paper that must stay paragraph-aligned. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# bilingual-align-render

Downstream bilingual rendering for literature translation. The skill reads
the actual source file, assigns one `para_id` per paragraph, and writes a
coverage-checked bilingual table. It does not lock a term ledger.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract`, material paths |
| `/input/task.md` | Task wording |
| `/input/**` | Actual PDF or text paper |
| `/app/work` | Scratch bilingual draft |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/bilingual.md` | Paragraph-aligned bilingual table |
| `/app/output/bilingual.html` | Same table for inspection |
| `/app/output/alignment.json` | Coverage: missing, duplicate, empty, order |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Load `case.json` and the actual paper. PDF text comes from `pdftotext -layout`.
2. Split pages into paragraphs. Headings and figure captions stay separate slots.
3. Keep sentence boundaries inside each paragraph.
4. Translate each sentence into one slot. Protect numbers, citations, and formulas.
5. Render `bilingual.md` and `bilingual.html`.
6. Run a coverage check: no missing, extra, duplicated, empty, or reordered slots.
7. Write `result.json`. Incomplete coverage is honest `partial`.

`status` uses `success|partial|undetermined|refused`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Term consistency is not enforced here.
- Scanned PDFs without a text layer are `undetermined`. OCR is not invented.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
