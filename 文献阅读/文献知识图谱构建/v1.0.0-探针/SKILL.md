---
name: literature-knowledge-graph
description: >
  Build an evidence-bound knowledge graph from two independent papers into
  result.json, with case_id, output_contract fields, nodes and edges tied to
  source_id and JATS paragraph_id quotes, at least three executed queries,
  and a record of cross-paper terms that must not be merged. Use when the
  task is literature knowledge-graph construction and the input is case.json,
  task.md, and the two paper material files.
---

# Literature knowledge graph

Challenge: `product-arena-10-760d1a0b` (文献知识图谱构建).

This is a runnable skeleton. It loads two independent papers, writes
`/app/output/result.json` early, binds every substantial node and edge to a
paper `source_id`, a JATS `paragraph_id`, and a short exact quote, runs at
least three queries, and records cross-paper surface-form coincidences as
kept apart. It does not run a full named-entity model, does not invent PDF
page numbers, and does not combine numeric results across papers.

## When this applies

Use this skill when `/input/case.json` and `/input/task.md` are present and
the materials include two papers (typically `corpus-manifest.json`,
`primary-material.json`, `secondary-material.json`, and an optional
`material.json` index). Read the real files. Root DOI, title, and authors
belong to the first paper only. The same general method or material term
does not mean both papers used the same physical sample, instrument,
dataset, or experimental conditions. Locations are organizer JATS paragraph
IDs; this package has no PDF page numbers.

Installed skill root is the directory of this file, normally
`/skills/weekly-skill`.

| Path | Role |
|---|---|
| `/input/case.json` | `case_id`, material paths, queries, optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/corpus-manifest.json` | Per-paper DOI, authors, source hash, license |
| `/input/primary-material.json` | First paper, with its own metadata and paragraphs |
| `/input/secondary-material.json` | Second paper, with its own metadata and paragraphs |
| `/input/material.json` | Optional aggregate paragraph index, not a third paper |
| `/input/secondary-publisher.xml` | Optional check file for the second paper, not a third paper |
| `/app/work` | Scratch |
| `/app/output/result.json` | Final contract, including original `output_contract` fields and `case_id` |
| `/app/output/graph.json` | Readable graph export |

## One command

Run this first, before using the model budget on free-form reading:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The pipeline is five steps in that script:

1. **Classify** the two paper files, the aggregate index, and the optional
   publisher XML. Deduplicate paragraphs by `source_id` + `paragraph_id`.
   Root DOI/title/authors are attached only to the first paper.
2. **Bounded mechanical extract**: paper and author nodes from each paper's
   own metadata; abbreviation definitions in the same paragraph; technical
   surface forms; numeric sentences kept inside their paper. Same surface
   forms across papers are recorded as `kept_apart`, not merged.
3. **Contract prefill** of `case_id`, `status`, `papers`, `entities`,
   `relations`, `alignment`, `queries`, `sources`, `uncertainty`,
   `change_records`, `limits`, `artifacts`, and any extra names listed on
   the case `output_contract`. Unknown extra fields are explicit `draft`
   objects, never `FILL`.
4. **Delivery check** that required fields exist, at least three queries
   were executed, and JSON is valid, then write `result.json` and
   `graph.json`.
5. **One run command**, above.

If a paper file is missing, the script still writes `result.json` with
`status` `undetermined` or `refused` and a reason. A partial result lists
what was not extracted.

## result.json

Envelope: `case_id`, `status` (`success` | `partial` | `undetermined` |
`refused`), `status_reason`, `sources`, `uncertainty`, `change_records`.

Graph result: `papers`, `entities[]`, `relations[]`, `alignment`,
`queries[]` (at least 3), `limits`, `artifacts`, `output_contract`.

Evidence uses `source_id`, JATS `paragraph_id`, a short exact quote, and
`scripts/run.py:N`. Quotes are copied from the cited paragraph or from that
paper's own metadata.

## Example (illustrative only, not an official case)

Input `case.json`:

```json
{
  "case_id": "example-min-litkg",
  "materials": {
    "manifest": "corpus-manifest.json",
    "material": "material.json",
    "primary": "primary-material.json",
    "secondary": "secondary-material.json",
    "secondary_publisher_xml": "secondary-publisher.xml"
  },
  "queries": [
    "两篇论文各自的标题、DOI 与作者是什么？",
    "两篇论文中哪些术语看起来相同，但不应合并？",
    "各篇报告了哪些效率数值，分别对应什么条件？"
  ],
  "output_contract": {
    "required": ["papers", "entities", "relations", "alignment", "queries", "sources", "uncertainty", "change_records"]
  }
}
```

`task.md` asks to keep both papers in one graph, bind evidence to JATS
paragraph IDs, run at least three queries, and record terms that must not
be merged. After the command above, `result.json` contains the same
`case_id`, the contract fields, paper-scoped nodes, at least three query
rows, a `kept_apart` record for a shared term such as XRD, and
`status` `partial` because typing and relation coverage stay mechanical.

## Limits

- Depends on the paper JSON already in `/input`. No network.
- Does not invent PDF pages, image pixels, supplements, or unreported
  experimental values.
- Does not force every alias to merge, and does not combine conditions or
  numeric results across papers.
- No prepared answers for official cases.
- Execution budget (from the challenge content): 64 model requests, 900
  seconds, 16384 tokens per response including reasoning. Write the JSON
  first, then improve only if time remains.
