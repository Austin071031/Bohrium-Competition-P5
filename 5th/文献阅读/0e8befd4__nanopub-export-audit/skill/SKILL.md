---
name: nanopub-export-audit
description: >
  Integrate clause splitting, quote binding, a fail-closed gate, and
  machine-readable Nanopublication export. Accepted assertions become
  JSON-LD and TriG. Rejected clauses stay listed and stay out of the graph.
  Write /app/output/result.json with case_id and every output_contract field.
  Run python3 /skills/weekly-skill/scripts/run.py first.
---

# nanopub-export-audit

Integrated Nanopublication path. First split and bind source clauses. Then
gate quote, locator, relation, provenance, and duplicates. Then export only
accepted assertions.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper PDF, Markdown, or text |
| `/app/work` | Scratch extract |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/nanopubs.jsonld` | JSON-LD graph of accepted assertions |
| `/app/output/nanopubs.trig` | TriG-like text graph |
| `/app/output/export_audit.json` | Accepted ids and rejected clauses |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Extract the actual paper text.
2. Split compound Results/Conclusions clauses when both sides have a verb.
3. Bind each clause to a verbatim quote and original locator.
4. Gate quote-in-source, locator, subject, mapped relation, provenance, and duplicates.
5. Export accepted rows to JSON-LD and TriG. Rejected rows stay in `rejected_spans`.
6. Write `result.json` early. Honest `partial` is required when any clause is rejected.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Export uses a compact Nanopublication shape, not a full Trusty URI stack.
- Duplicate detection is exact clause text after whitespace fold.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
