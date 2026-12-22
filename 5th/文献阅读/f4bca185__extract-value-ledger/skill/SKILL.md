---
name: extract-value-ledger
description: >
  Build a source-value ledger from literature extraction tables. Keep every
  original field, value, unit, source id, and file:line locator. Record
  synonym field names as aliases. Never overwrite original cells or impute
  missing values. Write /app/output/result.json with case_id and every
  output_contract field. Use when /input holds case.json and extraction
  records. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# extract-value-ledger

Upstream data authenticity for literature extraction cleaning. The skill
reads the actual extraction table. A cleaned row is a projection of the
ledger. Original values stay in `original_value` and `original_unit`.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Extraction tables, identities, papers |
| `/app/work` | Scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/source_ledger.json` | Original cells with locators |
| `/app/output/cleaned_table.csv` | Ledger projection; originals retained |
| `/app/output/change_log.json` | Alias and missing-value records |
| `/app/output/pending_review.json` | Missing and unmapped fields |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Inventory extraction tables under `/input`.
2. Copy original field, value, unit, source, condition, and locator into the ledger.
3. Map known synonym field names (L01). Unmapped names stay pending.
4. Keep missing values empty (L04). Never impute.
5. Write `result.json` early. Missing tables become honest `partial`.

This skill does not convert units and does not merge rows.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Unit conversion is out of scope for this skill.
- Duplicate extraction is recorded by identity and is not merged here.
- No network. Budget: 64 model requests, 900 seconds, 16384 tokens per response.
