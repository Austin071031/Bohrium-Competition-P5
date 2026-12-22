---
name: figure-parse-audit
description: >
  Integrate a verbatim source ledger with a claim audit for scientific
  figure parsing. Inventory the required image, copy every original table
  unchanged, list captions without pixels, then keep only claims whose
  quotes and numbers exist in the source. Write /app/output/result.json
  with case_id, status, result, claims, and uncertainties. Use when
  /input holds case.json and figure materials. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# figure-parse-audit

Integrated parse. First build a source ledger from the actual image and
tables. Then audit every claim against that ledger and the source text.
A failed audit stays visible. Pixel bar heights are not invented.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/material.json` | Literal tables and captions |
| `/input/**` | Actual image files |
| `/app/work` | Scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/ledger.json` | Figures, tables, gaps |
| `/app/output/audit.json` | Accepted and rejected claims |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Inventory required images from bytes: sha256, PNG size, optional OCR.
2. Copy required tables verbatim. Unlabeled headers stay unlabeled.
3. Captions without pixels become gaps.
4. Build claims from table cells and the image inventory.
5. Audit each claim: evidence and numbers must already exist in the source.
6. Prose numbers that are not table cells stay uncertainties.
7. Write `result.json`, `ledger.json`, and `audit.json`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- No curve digitization. Unread pixels stay unread.
- OCR runs only when `tesseract` is present.
- Audit checks source membership, not laboratory truth.
