---
name: clean-standardize-audit
description: >
  Integrate a source ledger, unit conversion, and an identity merge gate
  for literature extraction cleaning. Keep original values, write conversion
  formulas, flag duplicate extractions, keep conflicts, and never merge
  different sources or conditions. Write /app/output/result.json with
  case_id and every output_contract field. Use when /input holds case.json
  and extraction records. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# clean-standardize-audit

Integrated process quality control. First keep every original cell. Then
convert known units. Then gate identity groups. A failed audit stays
visible. Missing values and unknown units stay pending.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Extraction tables, identities, unit rules |
| `/app/work` | Scratch audit |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/cleaned_table.csv` | Original and canonical values with disposition |
| `/app/output/source_ledger.json` | Original cells |
| `/app/output/identity_report.json` | Duplicate, conflict, unique |
| `/app/output/audit.json` | Rule-id and locator checks |
| `/app/output/change_log.json` | Numbered changes |
| `/app/output/pending_review.json` | Missing, unknown unit, duplicate, conflict |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Build a source ledger with original field, value, unit, and locator (A01/A04).
2. Convert known units and write the formula (A02/A03). Unknown units stay pending (A05).
3. Group rows by organizer identity, or by source + condition + material + field.
4. Same identity and same converted value: flag duplicate extraction (A06). Do not silently drop.
5. Same identity and different values: keep both and mark conflict (A07).
6. Different sources or conditions stay separate.
7. Audit every change for a rule id and a `file:line` locator.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Literal conversion does not replace scientific conflict adjudication.
- Duplicate flags are suggestions for review, not silent deletions.
- No network. Budget: 64 model requests, 900 seconds, 16384 tokens per response.
