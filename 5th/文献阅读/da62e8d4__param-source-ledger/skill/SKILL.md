---
name: param-source-ledger
description: >
  Build a source ledger for paper numerical-method verification. Record
  paper claims, code defaults, and missing original materials with
  locators. Keep paper_explicit and inferred_from_code values side by
  side. Treat measured package outputs as observations, not paper facts.
  Write /app/output/result.json with case_id and every output_contract
  field. Use when /input holds case.json, a paper, and candidate methods.
  Run python3 /skills/weekly-skill/scripts/run.py first.
---

# param-source-ledger

Upstream data authenticity for paper reproduction. The skill reads the
actual paper and candidate scripts. A claim is kept only with a locator.
A code default is never rewritten as a paper value. Missing original
repositories stay registered.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper, candidate methods, data |
| `/app/work` | Scratch ledger and method observations |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/source_ledger.json` | Claims, parameters, missing items, observations |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Inventory every input file with sha256.
2. Extract paper claims (`value, tolerance`) and named parameters with `file:line`.
3. Parse candidate scripts for module-level defaults. Basis is `inferred_from_code`.
4. If paper and code disagree, keep both and record a conflict.
5. Register missing original repositories or datasets from the paper text.
6. Run up to two candidate methods and store outputs as `package_observation`.
7. Compare an observation only when the matching claim has a locator.
8. Write `result.json` early. Missing `case.json` becomes `input_error`. Honest gaps stay `partial`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Organizer-synthetic methods are not original-author code or a full PMLB reproduction.
- No network. Missing original data is not downloaded.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
