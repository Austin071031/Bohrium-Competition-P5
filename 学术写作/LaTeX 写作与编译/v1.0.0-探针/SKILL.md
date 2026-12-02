---
name: latex-write-compile
description: >
  Inventory a LaTeX project, copy editable sources to /app/output, attempt a
  bounded compile if a TeX engine is present, and prefill result.json with
  case_id, output_contract fields, fact-to-source maps, status, and limits.
  Use when the task is LaTeX writing or compilation and the input is
  case.json, task.md, and .tex or related project files.
---

# LaTeX writing and compilation

Challenge: `product-arena-07-865de7e4` (LaTeX 写作与编译).

This is a runnable skeleton. It reads the real project files, writes an
editable `.tex` tree under `/app/output`, prefills `/app/output/result.json`,
and records honest limits. It does not choose a journal template, repair
formula typography, rebuild tables, normalize bibliographies, or classify
compile-error directions.

## When this applies

Use this skill when `/input/case.json` and `/input/task.md` are present and
the materials include LaTeX sources or a related project tree. Read the real
files. Do not invent wording, numbers, citations, or scientific values, and
do not infer content from a domain label.

Installed skill root is the directory of this file, normally
`/skills/weekly-skill`.

| Path | Role |
|---|---|
| `/input/case.json` | `case_id`, material paths, optional `output_contract` |
| `/input/task.md` | Task wording, including any template or compile constraint |
| `/app/work` | Scratch, including a compile working copy |
| `/app/output/result.json` | Final contract, including original `output_contract` fields and `case_id` |
| `/app/output/artifacts/` | Editable sources and, when a compile succeeds, a PDF preview |

## One command

Run this first, before using the model budget on writing or repair:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The command exits 0 once `result.json` is on disk. If sources were copied but
a compile was not verified, the result is an honest `partial`, and `limits`
lists what is missing.

## Method

1. Classify: resolve material paths in `case.json`; if none, scan the input
   directory for `.tex`, then `.bib` / `.cls` / `.sty` / `.bst` (not
   `task.md` or `case.json`). Pick the main file that has `\\documentclass`,
   or the first `.tex`.
2. Bounded mechanical repair: copy the project into `/app/work` and
   `/app/output/artifacts`. If the main file is missing `\\end{document}`,
   append that one line. Do not add packages, rewrite formulas, or migrate
   templates. If `latexmk`, `pdflatex`, `xelatex`, or `lualatex` is on PATH,
   run a bounded compile and keep the log; otherwise record that the engine
   is absent.
3. Contract prefill: write `case_id`, `target_artifact`, `fact_source_map`,
   `version_boundary`, `evidence`, `sources`, `status`, `uncertainty`,
   `change_records`, and `output_contract`. Extra `output_contract` fields
   are marked `draft`.
4. Delivery check: required fields and JSON, then write the file.
5. One command: the `run.py` invocation above.

## Limits and failures

- No TeX engine is bundled. A missing engine, a failed compile, or a missing
  class/style file is recorded; a PDF is not fabricated.
- Scientific numbers, citation keys, and labels are taken only from the
  provided files, with `file:line` locators. Missing or conflicting items
  stay in `uncertainty` or `limits`.
- Template adaptation, formula typography, table layout, and bibliography
  style are out of scope for this skeleton.
- Example output in the README is illustrative only, not an official case
  result.

## Status values

`success`, `partial`, `undetermined`, or `refused`, with `status_reason`.
