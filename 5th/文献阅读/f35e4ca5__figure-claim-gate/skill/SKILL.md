---
name: figure-claim-gate
description: >
  Parse the required scientific image and tables, then emit only claims
  whose evidence quote and numbers already exist in the source corpus.
  Conflicting caption numbers stay in uncertainties. Write
  /app/output/result.json with case_id, status, result, claims, and
  uncertainties, plus audit.json. Use when /input holds case.json and
  figure materials. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# figure-claim-gate

Process quality control for scientific figure parsing. Extraction is only
the input to a gate. A claim is kept when its evidence quote is present in
the source files and every number in the claim text already appears in
that corpus. A caption number that is not a table cell is recorded as a
conflict, not as a measurement.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/material.json` | Literal tables and captions |
| `/input/**` | Actual image files |
| `/app/work` | Scratch audit |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/audit.json` | Accepted and rejected claims |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Collect a source corpus from task text, material tables, and optional OCR.
2. Build candidate claims from table headers, table cells, and the required image.
3. Gate each candidate: evidence must be a source substring; numbers must
   already exist in the corpus.
4. Keep accepted claims. Failed gates become uncertainties.
5. Free-text numbers that are not table cells stay conflicts.
6. Write `result.json` and `audit.json`. Missing `case.json` is `input_error`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- The gate checks source membership, not scientific truth.
- OCR runs only when `tesseract` is already installed.
- Captions without pixels are gaps. Their numbers are not digitized.
