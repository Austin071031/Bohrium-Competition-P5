---
name: formula-parse-audit
description: >
  Integrate a MathML structure ledger with source gates for definitions,
  derivation quotes, and numeric checks. Keep source IDs and locators.
  Use when /input holds case.json plus publisher formula XML. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# formula-parse-audit

Integrated parse. First write a MathML structure ledger. Then admit only
definitions, derivation sentences, and numeric checks that survive a
source audit. Missing formula objects stay missing.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/artifacts/*.xml` | Publisher XML and formula subset |
| `/app/work` | Scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/ledger.json` | Structure ledger |
| `/app/output/audit.json` | Gate record |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Convert MathML structure to LaTeX and keep source IDs.
2. Record TeX annotations beside structure; do not overwrite structure.
3. Admit definitions only when the source quote exists.
4. Keep derivation sentences that can be located.
5. Recompute a closed form only with source numbers.
6. If formula objects are missing, report `insufficient_evidence`.

`status` is `success`, `partial`, `insufficient_evidence`, or `input_error`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- No reverse-engineered formulas and no zero fill.
- No network. No prepared official answers.
