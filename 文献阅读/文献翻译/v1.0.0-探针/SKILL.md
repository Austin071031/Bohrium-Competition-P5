---
name: literature-translation
description: >
  Segment a research paper into paragraph-aligned bilingual slots in
  result.json, with case_id, output_contract fields, sources, status, and
  uncertainty. Use when the task is literature translation and the input is
  a PDF or text plus case.json.
---

# Literature translation

Challenge: `product-arena-01-5a9928c1` (文献翻译).

This is a runnable skeleton. It reads the actual source text, splits it into
page-anchored paragraphs, writes `/app/output/result.json` early, and records
honest limits. It does not translate the text, lock a term table, check
numbers or citations, or repair cross-column order.

## When this applies

Use this skill when `/input/case.json` and `/input/task.md` are present and
the materials include a research PDF or plain-text source. Read the real
files. Do not invent wording, numbers, or scientific values, and do not infer
paper content from a domain label.

Installed skill root is the directory of this file, normally
`/skills/weekly-skill`.

| Path | Role |
|---|---|
| `/input/case.json` | `case_id`, material paths, optional `output_contract` |
| `/input/task.md` | Task wording, including any source/target language |
| `/app/work` | Scratch |
| `/app/output/result.json` | Final contract, including original `output_contract` fields and `case_id` |

## One command

Run this first, before using the model budget on a translation:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The command exits 0 once `result.json` is on disk. Paragraphs without a
translation are an honest `partial`: `translation.state` is `untranslated`,
and `limits` lists what is missing. A later pass may fill `translation.text`
without changing `para_id` or locators.

## Method

1. Classify: resolve material paths in `case.json`; if none, scan the input
   directory for `.pdf`, then `.txt` / `.md` (not `task.md` or `case.json`).
2. Bounded extract: `pdftotext -layout` for PDFs, then PyMuPDF if present;
   plain text is read as UTF-8. Split pages on form feed and paragraphs on
   blank lines. Do not invent text.
3. Contract prefill: write `case_id`, `reading_result` (paragraph-aligned
   bilingual slots), `evidence`, `sources`, `status`, `uncertainty`, and
   `change_records`. Extra `output_contract` fields are marked `draft`.
4. Delivery check: required fields and JSON, then write the file.
5. One command: the `run.py` invocation above.

## Limits and failures

- Only a text layer is used. Scanned, encrypted, or empty-text PDFs are
  `undetermined` or `refused`; glyphs are not guessed and OCR is not run.
- Translations are not generated. Untranslated slots stay
  `state=untranslated` and must not be filled with a paraphrase or summary.
- Figure images, tabular structure, and formula layout are not rebuilt;
  their text layer, if any, is kept as a paragraph.
- Missing materials, unreadable files, and conflicts are listed in
  `uncertainty` or `limits`, not written as facts.
- Example output in the README is illustrative only, not an official case
  result.

## Status values

`success`, `partial`, `undetermined`, or `refused`, with `status_reason`.
