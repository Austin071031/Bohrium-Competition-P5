---
name: compare-align-audit
description: >
  Integrate a source field ledger, a six-axis comparability gate, and
  audited evidence cards. Synthesize only inside a comparable subset and
  keep unlike papers unpooled. Use when /input holds
  comparison-workorder.json and several papers. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# compare-align-audit

Integrated multi-document comparison. The skill first copies labeled
fields with quotes, then gates synthesis on task, metric, units, material,
pollutant, and budget, then audits every evidence card against the source.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/comparison-workorder.json` | Document list |
| `/input/**` | Actual PDF or text papers |
| `/app/work` | Scratch groups |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/evidence_cards.json` | Accepted and rejected cards |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Read the workorder and actual files. PDFs use `pdftotext -layout`.
2. Extract the common fields. Keep `source_document_id`, `paragraph_id`, and a verbatim quote.
3. Reject a card if the quote is missing from the source or the value is missing from the quote.
4. Group papers by the six axes. Unreported axes keep a paper out of a comparable subset.
5. Synthesize only inside a comparable subset. Do not pool unlike dyes or datasets.
6. Explain remaining pairs by the axes that differ or are unreported.
7. Write `result.json` with honest `partial` when a subset cannot be synthesized.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Unlabeled fields stay unreported.
- Empty PDF text layers stay `partial` or `undetermined`.
- No network. No prepared official answers.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
