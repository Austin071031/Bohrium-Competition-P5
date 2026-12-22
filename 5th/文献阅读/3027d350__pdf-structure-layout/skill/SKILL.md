---
name: pdf-structure-layout
description: >
  Recover section hierarchy, table cells, and numbered formulas from a
  research PDF and render Markdown plus HTML. Write /app/output/result.json
  with case_id, sections, tables, formulas, sources, and honest partial
  status. Use when /input holds case.json and a PDF. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# pdf-structure-layout

Downstream rendering for research PDF parsing. The skill reads layout text
and rebuilds sections, tables, and formulas as structures that can be
reused. It does not correct multi-column reading order.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, PDF path, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**/*.pdf` | Actual PDF |
| `/app/work` | Scratch, including `structure.md` |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## Method

1. Extract layout text with `pdftotext -layout`, then PyMuPDF if needed.
2. Detect numbered or named headings and keep section levels.
3. Collect consecutive table rows, including a header line above numeric
   rows. Emit cell grids, Markdown, and HTML.
4. Keep numbered formulas as extracted strings, including `^` and `_`.
5. Write `result.json`. Empty text layers become `partial` or
   `undetermined`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Multi-column order is out of scope.
- Merged cells are flattened to a rectangular grid.
- Formula strings are preserved, not compiled to MathML.
