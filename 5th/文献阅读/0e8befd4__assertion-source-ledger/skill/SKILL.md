---
name: assertion-source-ledger
description: >
  Build an upstream assertion-source ledger from a paper. Split compound
  conclusions into independently testable clauses, bind each clause to a
  verbatim source quote and original file:line locator, and copy provenance
  from case metadata only. Write /app/output/result.json with case_id and
  every output_contract field. Use when /input holds case.json and a paper.
  Run python3 /skills/weekly-skill/scripts/run.py first.
---

# assertion-source-ledger

Upstream data authenticity for Nanopublication. The skill reads the actual
paper text. Each assertion is a ledger row. Quotes stay source substrings.
Provenance is copied, never invented.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper PDF, Markdown, or text |
| `/app/work` | Scratch extract |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/source_ledger.json` | Verbatim quote, locator, split flag |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Inventory `case.json`, `task.md`, and the declared paper.
2. Extract a PDF text layer with `pdf-text-tool` or `pdftotext`. No pre-extracted answer layer is assumed.
3. Prefer Results/Conclusions sentences. Split `;` / `and` / `but` / `while` only when both sides contain a verb.
4. Bind each clause to a verbatim quote and original `file:line`.
5. Copy title, authors, year, version, identifiers from case metadata. Missing values stay null.
6. Write `result.json` early. Missing source is `refused`. No text layer is `undetermined`. Incomplete provenance is honest `partial`.

This skill does not reject over-wide leftovers and does not export a nanopublication graph.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Quality rejection and graph export are out of scope.
- Compound split is mechanical and may miss nested clauses.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
