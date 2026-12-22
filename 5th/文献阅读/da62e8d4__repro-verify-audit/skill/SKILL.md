---
name: repro-verify-audit
description: >
  Integrate a source ledger, actual method runs, and a fail-closed
  verification gate for paper numerical methods. Keep within_tolerance
  only when the claim has a locator, the number came from a real run, and
  the delta is recomputed. Write /app/output/result.json with case_id and
  every output_contract field. Use when /input holds case.json, a paper,
  and candidate methods. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# repro-verify-audit

Integrated process quality control. First build a source ledger. Then run
the package methods. Then audit every comparison. A failed gate stays
visible. Missing original materials stay registered.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper, candidate methods, data |
| `/app/work` | Scratch ledger and run outputs |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/source_ledger.json` | Claims, missing items, parameter conflicts |
| `/app/output/audit.json` | Accepted and rejected comparisons |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Inventory files and extract paper claims with locators.
2. Record paper parameters and code defaults. Conflicts keep both values.
3. Register missing original repositories or datasets.
4. Snapshot the environment and run up to two candidate methods.
5. Gate each comparison: locator required, measured number from an actual run, delta recomputed against the pre-declared tolerance.
6. Attribute remaining gaps to missing material, parameter conflict, or implementation difference.
7. Grade `reproducible` only when every gate passes and no reserved gap remains. Otherwise `partially_reproducible` or `not_reproducible`.
8. Write `result.json` early. Honest partial is required when a gate fails.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- The gate checks recorded evidence, not unpublished author runs.
- Package methods are organizer-synthetic, not a full PMLB reproduction.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
