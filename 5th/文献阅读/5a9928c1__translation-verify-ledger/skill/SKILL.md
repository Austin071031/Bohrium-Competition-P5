---
name: translation-verify-ledger
description: >
  Translate a research paper with locked terms and paragraph alignment,
  then verify numbers, units, citations, formulas, and negation against
  the source. Use when /input holds case.json plus a PDF or text paper
  that must stay fact-checkable after translation. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# translation-verify-ledger

Integrated literature translation with process quality control. The skill
locks terms, aligns paragraphs, and then checks that numbers, citations,
formulas, and negation survived. Failed checks are repaired from the
source span or queued for human review.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract`, material paths |
| `/input/task.md` | Task wording |
| `/input/**` | Actual PDF or text paper; optional `glossary.tsv` |
| `/app/work` | Scratch draft and ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/bilingual.md` | Verified bilingual table |
| `/app/output/review_queue.json` | Remaining fact-check failures |
| `/app/output/term_ledger.json` | Locked terms |
| `/app/output/alignment.json` | Paragraph coverage |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Read the actual paper and split paragraphs with page locators.
2. Lock glossary terms and translate each paragraph.
3. Align one translation slot to each source paragraph.
4. Verify numbers, units, citations, formulas, and negation.
5. Restore a missing source span when it is still available. Remaining failures enter `review_queue`.
6. Write `result.json`. Unresolved checks become honest `partial`.

`status` uses `success|partial|undetermined|refused`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Fluency is not scored. A checked draft may still need human editing.
- Scanned PDFs without a text layer are `undetermined`. OCR is not invented.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
