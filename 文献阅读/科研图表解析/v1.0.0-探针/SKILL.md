---
name: scientific-figure-parse
description: >
  Inventory the given scientific figure and parse original tables into
  result.json, with case_id, output_contract fields, sources, gaps,
  status, and uncertainty. Use when the task is scientific figure parsing
  and the input is case.json plus one original image and table files.
---

# Scientific figure parse

Challenge: `challenge-f35e4ca5` (科研图表解析).

This is a runnable skeleton. It inventories the one given original image,
parses every original table file, writes `/app/output/result.json` early,
and records honest limits. It does not digitize curves from pixels,
classify axis type, or construct figures that were not given as pixels.

## When this applies

Use this skill when `/input/case.json` and `/input/task.md` are present and
the materials include a scientific figure and/or original tables. Read the
real files. Do not invent values, units, or axis types, and do not invent
pixels for captions that have no image file.

Installed skill root is the directory of this file, normally
`/skills/weekly-skill`.

| Path | Role |
|---|---|
| `/input/case.json` | `case_id`, material paths, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/app/work` | Scratch |
| `/app/output/result.json` | Final contract, including original `output_contract` fields and `case_id` |

## One command

Run this first, before using the model budget on visual interpretation:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The pipeline is five steps in that script:

1. **Classify** the given raster image, original table files, and figure
   captions that have no pixels (gaps).
2. **Bounded mechanical extract**: image size/mode/format with PIL, optional
   Tesseract text if the binary is already in the image, and CSV/TSV/XLSX
   rows. No curve digitization or axis-type policy.
3. **Contract prefill** of `case_id`, `status`, `sources`, `uncertainty`,
   `change_records`, `figure`, `tables`, `gaps`, `reading_result`, and any
   extra names listed on the case `output_contract`. Unknown extra fields
   are explicit `draft` objects, never `FILL`.
4. **Delivery check** that required fields exist and JSON is valid, then
   write `result.json`.
5. **One run command**, above.

If the image or a listed table is missing, the script still writes
`result.json` with `status` `undetermined` or `refused` and a reason. A
partial result lists what is missing.

## result.json

Envelope: `case_id`, `status` (`success` | `partial` | `undetermined` |
`refused`), `status_reason`, `sources`, `uncertainty`, `change_records`.

Parse result: `figure`, `tables[]`, `gaps[]`, `reading_result`, `limits`,
`output_contract`.

Evidence entries use `file:line` (`scripts/run.py:N` or `table.csv:N`).
Quotes in `sources` are copied from image metadata, OCR text, or table
headers.

## Example (illustrative only, not an official case)

Input `case.json`:

```json
{
  "case_id": "fixture-probe-001",
  "materials": {"image": "figure1.png", "tables": ["table1.csv"]},
  "mentioned_figures": [
    {"id": "Figure 1", "path": "figure1.png"},
    {"id": "Figure 2", "note": "caption only, no pixels provided"}
  ],
  "output_contract": {
    "required": ["figure", "tables", "gaps", "sources", "uncertainty", "change_records"]
  }
}
```

`task.md` asks to parse the given original image and all original tables,
and to list captions that have no pixels as gaps. After the command above,
`result.json` contains the same `case_id`, the contract fields, image
inventory, table rows, a gap for Figure 2, and `status` `partial` because
axis type and curve points are not read from pixels.

## Limits

- Depends on a raster image and/or table files already in `/input`.
- Tesseract and openpyxl are used only if already present. No network.
- No prepared answers for official cases.
- Questions in the case are left in `uncertainty`; this probe does not
  answer them.
- Execution budget (from the challenge content): 64 model requests, 900
  seconds, 16384 tokens per response including reasoning. Write the JSON
  first, then improve only if time remains.
