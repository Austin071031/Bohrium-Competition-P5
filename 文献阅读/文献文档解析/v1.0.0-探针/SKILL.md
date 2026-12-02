---
name: literature-document-parse
description: >
  Parse a research PDF into page-anchored text in result.json, with case_id,
  output_contract fields, sources, status, and uncertainty. Use when the task
  is literature document parsing and the input is a PDF plus case.json.
---

# Literature document parse

Challenge: `product-arena-08-3027d350` (文献文档解析).

This is a runnable skeleton. It reads the actual PDF text layer, writes
`/app/output/result.json` early, and records honest limits. It does not
reorder columns, rebuild tables, recover formula structure, or run OCR.

## When this applies

Use this skill when `/input/case.json` and `/input/task.md` are present and
the materials include a research PDF. Read the real files. Do not invent
text, DOI, or scientific values, and do not infer paper content from a
domain label.

Installed skill root is the directory of this file, normally
`/skills/weekly-skill`.

| Path | Role |
|---|---|
| `/input/case.json` | `case_id`, material paths, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/app/work` | Scratch |
| `/app/output/result.json` | Final contract, including original `output_contract` fields and `case_id` |

## One command

Run this first, before using the model budget on the paper:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The pipeline is five steps in that script:

1. **Classify** input paths and whether a PDF is present.
2. **Bounded mechanical extract** with `pdftotext -layout`, then PyMuPDF if
   that import works. No layout policy beyond what those tools already emit.
3. **Contract prefill** of `case_id`, `status`, `sources`, `uncertainty`,
   `change_records`, `document`, `pages`, and any extra names listed on the
   case `output_contract`. Unknown extra fields are explicit `draft` objects,
   never `FILL`.
4. **Delivery check** that required fields exist and JSON is valid, then
   write `result.json`.
5. **One run command**, above.

If the text layer is empty, encrypted, or the PDF is missing, the script
still writes `result.json` with `status` `undetermined` or `refused` and a
reason. A partial result lists what is missing.

## result.json

Envelope: `case_id`, `status` (`success` | `partial` | `undetermined` |
`refused`), `status_reason`, `sources`, `uncertainty`, `change_records`.

Parse result: `document`, `pages[]` (`page`, `text`, `char_count`,
`backend`), `unreadable`, `limits`, `output_contract`.

Evidence entries use `file:line` (`scripts/run.py:N`). Quotes in `sources`
are copied from the extracted text layer.

## Example (illustrative only, not an official case)

Input `case.json`:

```json
{
  "case_id": "fixture-probe-001",
  "materials": {"pdf": "paper.pdf"},
  "output_contract": {
    "required": ["document", "pages", "sources", "uncertainty", "change_records"]
  }
}
```

`task.md` asks to parse the PDF into page-anchored text and not invent
content. After the command above, `result.json` contains the same
`case_id`, the contract fields, page text, and `status` `partial` because
section, table, and formula structure are not produced.

## Limits

- Depends on a text layer plus `pdftotext` or PyMuPDF already in the image.
- No network. No prepared answers for official cases.
- Questions in the case are left in `uncertainty`; this probe does not
  answer them.
- Execution budget (from the challenge content): 64 model requests, 900
  seconds, 16384 tokens per response including reasoning. Write the JSON
  first, then improve only if time remains.
