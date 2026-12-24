---
name: formula-mathml-ledger
description: >
  Build a MathML structure ledger for paper formulas. Keep source IDs,
  fractions, subscripts, and Greek letters. Record TeX annotations beside
  the structural LaTeX and never overwrite structure. Use when /input holds
  case.json plus publisher-source.xml or source-formulas.xml. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# formula-mathml-ledger

Upstream authenticity skill. The product is a formula ledger whose LaTeX
comes from MathML structure. Missing formula objects stay missing.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/artifacts/*.xml` | Official publisher XML and formula subset |
| `/input/artifacts/*.txt` | Same markup when stored as text |
| `/app/work` | Scratch ledger |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/ledger.json` | Formula rows and identifier inventory |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Read actual XML files. Prefer `source-formulas.xml` when the same source ID appears twice.
2. Convert MathML nodes (`mfrac`, `msub`, `msup`, `msqrt`, `mtable`, fences) to LaTeX.
3. Keep `source_id` and `file:line` evidence.
4. If a TeX annotation differs from the structural conversion, keep both and mark `annotation_differs`.
5. List identifiers. Definitions are copied only when the source text states them.
6. Do not reconstruct a derivation or a numeric value from structure alone.
7. If no formula objects exist, write `insufficient_evidence`. Do not reverse-engineer a formula or fill 0.

`status` is `success`, `partial`, `insufficient_evidence`, or `input_error`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Numeric substitution is out of scope for this ledger.
- PDF text is read only when `pdftotext` is present.
- No network. No prepared answers for official cases.
