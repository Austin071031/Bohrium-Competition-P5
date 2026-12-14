---
name: academic-manuscript
description: >
  Assemble an editable, source-traceable academic manuscript from given research
  materials and write /app/output/result.json with case_id, all output_contract
  fields, a fact-to-source map, a claim-to-citation binding map, a completeness
  report, a consistency report, status, and uncertainty. Use when Harbor mounts
  this package at /skills/weekly-skill and /input/case.json plus task.md require a
  methods, results, or other paper draft. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent facts, numbers,
  units, sample sizes, captions, or citations that are not in the materials.
---

# academic-manuscript

Assemble a manuscript that answers the challenge's four graded questions: **fact
fidelity** (写得实), **citation binding** (引得对), **completeness** (全得起来), and
**editability** (改得动).

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` plus `manuscript.md`,
`fact_source_map.json`, `citation_map.json`, `completeness.json`, and
`consistency_report.json`. Stop only after `result.json` exists. Local tests may
override the three directories. Stdlib only (Python 3.8+), plus `pdftotext` when a
PDF is present.

## Two modes

**Assemble** (default): the script writes a fully traceable draft. Every sentence is
material wording, tagged with a `file:line` locator; nothing is invented.

**Verify** (`--verify PATH`): audit a manuscript the agent wrote itself. The draft is
kept — the script only checks it and reports:

```bash
python3 /skills/weekly-skill/scripts/run.py --verify /app/work/manuscript.md
```

Exit code `0` means every required section is present, every number traces to a material
value or an exactly-recomputed statistic, every in-text citation resolves to a
bibliography entry, and source locators exist. `1` means at least one check failed;
`2` means the draft was not found. Findings go to `/app/output/verify_report.json` and
`/app/output/consistency_report.json`.

Use **verify** when producing publication prose — the agent writes, the skill proves.
Use **assemble** when you need a guaranteed-traceable baseline fast.

## What it does

Six-step pipeline in `scripts/run.py`:

1. **Classify** the case: task type (generate / revise / format / structure),
   required sections, audience, genre, citation style, and which material files exist.
2. **Read and segment** the real files into source paragraphs and table rows, each with a
   `file:line` (or `file:page:line`) locator. PDF text via `pdftotext -layout`; DOCX via
   the OOXML text layer; CSV/TSV with delimiter sniffing.
3. **Place every block**: recognized headings route paragraphs into required sections;
   table rows stay in the tables section, never as body prose; a heading the template does
   not name (e.g. `Limitations`) is kept verbatim in a notes section instead of being
   swallowed or dropped.
4. **Fill every required section honestly**: a section a material paragraph covers is
   copied verbatim; a section the template names but the materials do not cover is built
   **extractively** — material sentences reused verbatim, each tagged with its source —
   or marked `[MISSING]` when nothing supports it. No sentence is ever invented.
5. **Audit** in one run: bind every in-text citation to a bibliography entry and flag
   dangling citations and orphan references; reconcile every result number against a table
   cell or a stated statistic; detect figure/table references with no caption; list
   abbreviations used without an expansion.
6. **Contract prefill** copies every `output_contract` field from `case.json` into
   `result.json` together with `case_id`. Unknown fields are marked `draft` with the
   observed fact. Do not leave dummy placeholders.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `output_contract` fields, status, sources, uncertainty, change records, and the three reports below |
| `/app/output/manuscript.md` | Editable draft: required sections, stable figure/table numbers, a rendered reference list, and a claim-citation table |
| `/app/output/fact_source_map.json` | Claim-to-locator table (numeric / caption / reference) |
| `/app/output/citation_map.json` | One row per in-text citation: the sentence, its locator, the bibliography entry it resolves to, and that entry's journal and DOI |
| `/app/output/completeness.json` | Required vs present sections, per-section mode, figure/table inventory, cited-vs-total references, declarations present/missing |
| `/app/output/consistency_report.json` | Numeric traceability, value conflicts, citation issues, figure/table issues, incomplete bibliography entries, abbreviations without expansion |

## Rules

- Read `case.json`, `task.md`, and the actual material files. Do not assume content from a
  domain label, and do not use a pre-extracted PDF sidecar.
- Copy source wording; do not paraphrase new facts or turn a correlation into a cause.
- Do not adjudicate value conflicts; list them for human confirmation.
- `[MISSING]` marks a required section with no material support. It is never filled with a
  guess.
- `outcome=success` is written only when every required section is filled from the
  materials; otherwise `partial` or `failed`, with the reason and limits recorded.

## Limits and failures

- Missing sections, unread PDFs, unparsed images, dangling citations, and value conflicts
  are listed under `version_boundary`, `limits`, and `uncertainty`, not filled in.
- Slow or degenerate material: bounded mechanical repair only; the script never blocks on
  OCR or network.
- Example files under `examples/` illustrate the interface; their sample output is not a
  formal case result.

Execution budget (from the challenge content): 64 model requests, 900 seconds, 16384
tokens per response including reasoning. Write the outputs first, then improve only if
time remains.
