---
name: unit-standardize-gate
description: >
  Standardize literature extraction units and number formats. Convert only
  known units, write the formula, factor, and precision, and keep the
  original value and unit. Unknown units and missing values go to pending.
  Rows are not merged. Write /app/output/result.json with case_id and every
  output_contract field. Use when /input holds case.json and extraction
  records. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# unit-standardize-gate

Downstream conversion engineering for literature extraction. The skill
reads the actual numbers and units. A conversion is kept only when the
unit is in the conversion table. Original numbers are never overwritten.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Extraction tables and optional unit rules |
| `/app/work` | Scratch conversion log |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/cleaned_table.csv` | Original and canonical values |
| `/app/output/conversion_log.json` | Formula, factor, precision |
| `/app/output/change_log.json` | Numbered conversion records |
| `/app/output/pending_review.json` | Unknown units, missing values |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Read extraction tables and the unit conversion table.
2. Normalize only superficial number format, including decimal comma (U03).
3. Convert known units with `canonical = original * factor` (U02). Keep prefixes and compound-unit aliases.
4. Convert both ends of a range. Write formula and precision.
5. Unknown units stay pending (U05). Missing values stay empty (U04).
6. Do not merge rows. Different sources or conditions stay separate.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Literal conversion does not decide scientific conflicts.
- Duplicate extraction is not merged by this skill.
- No network. Budget: 64 model requests, 900 seconds, 16384 tokens per response.
