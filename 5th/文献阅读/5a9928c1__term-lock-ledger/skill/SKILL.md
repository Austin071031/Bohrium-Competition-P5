---
name: term-lock-ledger
description: >
  Extract a term table from the actual source paper, lock one Chinese
  rendering per term, and rewrite every later occurrence to that locked
  form. Use when /input holds case.json plus a PDF or text paper that
  must be translated without term drift. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# term-lock-ledger

Upstream term authenticity for literature translation. The skill reads the
actual source file. It does not invent terms from a domain label. A locked
glossary is executed on every paragraph, including title, abstract, body,
caption, and conclusion.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract`, material paths |
| `/input/task.md` | Task wording |
| `/input/**` | Actual PDF or text paper; optional `glossary.json` |
| `/app/work` | Scratch paragraphs and term ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/term_ledger.json` | Locked terms, counts, and paragraph ids |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Load `case.json` and the actual paper. PDF text comes from `pdftotext -layout`. Empty text layers stay empty.
2. Split pages into paragraphs and keep page locators.
3. Build a term ledger from `references/glossary.json` plus terms that actually occur in the source. Optional `/input/glossary.json` overrides the bundled table.
4. Protect numbers, units, citations, and formulas, then translate with the locked glossary.
5. Scan every paragraph again. If the source contains a locked term and the translation does not, rewrite or backfill the locked Chinese form.
6. Write `result.json` with bilingual paragraphs, `term_table`, evidence quotes, and honest `partial` when leftover Latin tokens remain.

`status` uses `success|partial|undetermined|refused`.
Each paragraph carries `para_id`, `locator`, source quote, translation, and basis.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Unknown tokens stay in source form and are listed in `uncertainty`.
- Scanned PDFs without a text layer are `undetermined` or `partial`. OCR is not invented.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
