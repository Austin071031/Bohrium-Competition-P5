---
name: figure-source-ledger
description: >
  Parse one required scientific image and every original table into a
  verbatim source ledger. Keep headers and numbers unchanged, leave
  unlabeled units unlabeled, list captions without pixels as gaps, and
  write /app/output/result.json with case_id, status, result, claims,
  and uncertainties. Use when /input holds case.json plus figure and
  table materials. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# figure-source-ledger

Upstream data authenticity for scientific figure parsing. The skill reads
the actual image bytes and the actual table text. It does not rewrite
headers, invent missing units, or digitize a photo that has no axes.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract`, optional organizer scope |
| `/input/task.md` | Task wording |
| `/input/material.json` | Literal source tables and captions |
| `/input/organizer-supplied-scope.json` | Required image files and table ids |
| `/input/**` | Actual image and table files |
| `/app/work` | Scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/source_ledger.json` | Figures, tables, and gaps |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Load `case.json`, organizer scope, `material.json`, and files under `/input`.
2. Parse every required literal table. Headers and cell strings stay verbatim.
3. Inventory each required image: sha256, PNG size, optional Tesseract text.
4. If the image is a photo or schematic without axes, mark quantitative
   axes `not_applicable`. Do not invent ticks, units, or curve points.
5. Captions whose pixels are not in the required image list become gaps.
6. Write `result.json` early. Missing files become `partial` or
   `insufficient_evidence`. Missing `case.json` becomes `input_error`.

`status` uses `answered|partial|insufficient_evidence|input_error`.
Each claim carries `kind`, `evidence`, `source_id`, and `location`.
Unlabeled headers stay unlabeled. A missing unit is not treated as
dimensionless.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Chart digitization is out of scope for this skill. Unread ticks stay unread.
- OCR runs only when `tesseract` is already on PATH.
- No network. No prepared answers for official cases.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
