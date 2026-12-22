---
name: comparability-gate
description: >
  Test task, metric, units, material, pollutant, and budget before any
  quantitative synthesis. Keep noncomparable and unreported pairs, do not
  pool unlike dyes or datasets, and attribute conflicts to the axes that
  differ. Use when /input holds comparison-workorder.json and several
  papers. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# comparability-gate

Process quality control for multi-document comparison. Extraction only
feeds a gate. Two papers may be synthesized only after all six axes match.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/comparison-workorder.json` | Document list and axes |
| `/input/**` | Actual PDF or text papers |
| `/app/work` | Scratch gate report |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/gate_report.json` | Pair verdicts, blocked synthesis, conflicts |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Read the workorder and the actual corpus. PDFs go through `pdftotext -layout`.
2. Extract the six axes and the main conclusion from labeled lines.
3. Compare every pair. Differing axes make the pair noncomparable. Missing axes stay unreported.
4. Keep every noncomparable and unreported condition. Do not pool unlike dyes or datasets.
5. Run quantitative synthesis only when every pair is comparable.
6. Attribute conflicts to the axes that differ or are missing.
7. Write `result.json` with honest `partial` when the full set cannot be synthesized.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- The gate checks reported axis equality, not laboratory truth.
- Unlabeled axes stay unreported.
- No network. No prepared official answers.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
