---
name: formula-check-gate
description: >
  Gate formula explanations and numeric checks against the source. Admit a
  variable definition only when the source quote exists. Recompute a closed
  form only when the source writes the numbers. Use when /input holds
  case.json and paper formula materials. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# formula-check-gate

Process quality control. The product is a gated variable table, quoted
derivation steps, and a numeric check that can fail. Unknown values are
never filled with 0.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/artifacts/*.xml` | Official formula XML and publisher text |
| `/input/artifacts/*.txt` | Same markup when stored as text |
| `/app/work` | Scratch audit |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/audit.json` | Rejected definitions and check record |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Read formula objects and source text from the actual files.
2. Admit a symbol definition only when the quote is in the source.
3. Keep derivation sentences that can be located in the source.
4. Recompute only a closed form whose numbers are written in the source.
5. If formula objects are missing, list explicit metrics and report `insufficient_evidence`.
6. Write `result.json` and `audit.json`.

`status` is `success`, `partial`, `insufficient_evidence`, or `input_error`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Common-knowledge definitions are held as `not_found`.
- A failed numeric check stays visible.
- No network. No prepared official answers.
