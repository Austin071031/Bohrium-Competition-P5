---
name: kg-source-ledger
description: >
  Upstream data authenticity: every node and edge is an attested paper-local mention with source_id, JATS paragraph_id, and a short quote. Cross-paper merge is out of scope. Write /app/output/result.json with case_id and every
  output_contract field. Use when /input holds case.json, task.md, and two
  independent papers. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# kg-source-ledger

Upstream data authenticity: every node and edge is an attested paper-local mention with source_id, JATS paragraph_id, and a short quote. Cross-paper merge is out of scope.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, material paths, queries, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/corpus-manifest.json` | Per-paper DOI, authors, license |
| `/input/primary-material.json` | First paper |
| `/input/secondary-material.json` | Second paper |
| `/input/material.json` | Aggregate paragraph index, not a third paper |
| `/input/secondary-publisher.xml` | Check file for the second paper |
| `/app/work` | Scratch |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Read the actual files. Do not copy root DOI, title, or authors onto the second paper.
2. Keep `material.json` as an index and `secondary-publisher.xml` as a check file.
3. Bind every substantial node and edge to `source_id`, JATS `paragraph_id`, and a short quote.
4. Keep numeric results inside the paper that reported them.
5. Run at least three queries and return evidence or an honest undetermined status.
6. Write `result.json` with honest `success`, `partial`, `undetermined`, or `refused`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Mechanical extraction is incomplete relative to a full named-entity model.
- No PDF page numbers are invented.
- No network. Budget: 64 model requests, 900 seconds, 16384 tokens per response.
