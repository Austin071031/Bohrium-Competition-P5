---
name: multi-doc-compare
description: >
  Compare multiple scientific papers on one shared field schema. Build a
  common-field comparison matrix with exact source_document_id and
  paragraph_id, test comparability of task, metric, units, material,
  pollutant and budget before any quantitative synthesis, and write
  result.json under /app/output. Use when the input is a comparison
  workorder plus a multi-document corpus.
---

# Multi-document comparison

Build a reviewable comparison of several papers on one research question. A single-paper summary is not enough.

## When to use

- Input contains `/input/comparison-workorder.json` and a corpus, or `/input/case.json` plus `task.md` and two or more documents.
- The task asks for a comparison matrix, method alignment, conflict notes, or a cross-document evidence table.

## One run command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Harbor paths (override only for a local fixture):

- Input: `/input` (`INPUT_DIR`)
- Work: `/app/work` (`WORK_DIR`)
- Output: `/app/output` (`OUTPUT_DIR`)

The script is the whole pipeline: classify inputs, apply bounded mechanical repairs, verify deliverables, prefill the output contract, and write files. After it exits, read `/app/output/result.json`. If any cell is marked `draft` or `unreported`, fill it from the source paragraph when the text actually supports a value. Never invent numbers, units, or conclusions. Keep `source_document_id` and `paragraph_id` on every cell you change, and append a change record.

## Inputs

Read, in this order if present:

1. `/input/comparison-workorder.json` and every supplied corpus document listed there (or discovered under `/input`).
2. `/input/case.json` and `/input/task.md`.
3. Actual files. PDFs are parsed as PDFs; do not assume source text from labels or filenames.

Workorder keys that the script understands: `case_id`, `task`, `documents` (each with `source_document_id` and `path`), `common_fields`, `comparability_axes`, `output_contract`. Unknown keys are kept and ignored, not treated as answers.

## Outputs

All final artifacts go under `/app/output`:

- `result.json` — required. Must include `case_id` and every field named in the input `output_contract`, plus an `output_contract` object. Also includes the comparison matrix, comparability tests, evidence locators (`file:line` or PDF page), status, sources, uncertainty, change records, and limits when the result is partial.
- `comparison_matrix.md` — the same matrix as a readable table (not a formal test answer).

Do not pool unlike datasets or dyes. Keep noncomparable and unreported conditions in the matrix. Do not start quantitative synthesis until the six axes (task, metric, units, material, pollutant, budget) are tested.

## Status and failures

- `success`: at least two documents compared, contract fields written, no blocking parse failure.
- `partial`: some fields unreported, a document only partly readable, or a draft cell remains. Say what is missing.
- `failed`: no usable corpus, or `result.json` cannot be written.

Name these situations separately: missing material, unreadable PDF or figure, unrelated papers, multiple versions of one paper, conflicting conclusions that cannot be attributed, and a run error. Unreported and uncertain values stay marked as such; they are not written as facts.

## Limits

This skeleton extracts explicitly labeled fields and records evidence locators. It does not replace reading the official papers. Labeled fixture output is only an example, never an official-case answer.
