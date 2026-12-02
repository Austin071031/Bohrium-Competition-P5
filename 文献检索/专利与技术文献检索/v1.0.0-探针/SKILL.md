---
name: patent-tech-literature-search
description: Search a local patent and technical-literature corpus by normalized numbers and topic/IPC terms, then write a traceable result.json. Use when the task is patent or technology-literature retrieval from files under /input. Do not use for live remote register crawling, infringement opinions, FTO conclusions, or bypassing access limits.
---

# Patent and technical literature search

This skill reads the official case inputs, inventories local patent records, facsimiles, and scientific papers, normalizes patent numbers without mixing number types, matches number and topic queries, groups records only when they share a local family id or number core, and writes `/app/output/result.json` early. It does not call live patent-office or commercial databases, and it does not invent patents, papers, families, or official legal status.

## When to use

Use this when the case asks to locate patents or related technical literature from materials already on disk (bibliographic JSON, USPTO facsimiles, scientific papers, and number or topic queries).

Do not use this for live official-register coverage claims, patent drafting, infringement or freedom-to-operate opinions, valuation, or paying-wall bypass.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Defaults are Harbor paths: `--input /input --work /app/work --output /app/output`.

If the skill is not installed at `/skills/weekly-skill`:

```bash
python3 scripts/run.py --input /input --work /app/work --output /app/output
```

The same command works against a local fixture by pointing `--input`, `--work`, and `--output` at fixture directories.

## Pipeline (all five jobs, one process)

1. **Classify** inputs: `case.json`, `task.md`, and local source files (patent records, facsimiles/PDFs, papers, query files).
2. **Bounded mechanical repair**: UTF-8 loading; patent-number and IPC normalization; publication, application, grant, and priority numbers kept as distinct types; unreadable files skipped; facsimile or OCR text kept as observed (including a merged WO/OCR boundary).
3. **Contract prefill**: copy every `output_contract` field into `result.json`, plus `case_id`, `status`, `sources`, `uncertainty`, and `change_records`. Unknown contract fields are filled with measured facts and marked `draft`. No `FILL` placeholders.
4. **Delivery check**: write `/app/output/result.json` first, then confirm it parses and contains the required keys. A partial result names its limits.
5. **One run command**: the command above.

## Inputs and paths

- Runtime input: `/input/case.json` and `/input/task.md`. Read the actual files. Materials follow the case; PDFs have no pre-extracted answer layer.
- Work directory: `/app/work`.
- Output directory: `/app/output`.
- Submission landing (authoring): `/app/submission/SKILL.md`.

Local source files may sit next to `case.json` or under a path named in `materials`. This skill never makes outbound HTTP requests. If a PDF is present, it tries `pdftotext` or a local Python PDF library; if neither works, it records the gap and continues.

## Outputs

`/app/output/result.json` always includes:

- `case_id`
- every field named in the case `output_contract`
- `status`, `sources`, `uncertainty`, `change_records`
- retrieval results, evidence, and status notes when those concepts are required or not otherwise named

Evidence locators use `file:line` when the source line can be found. `status` is `partial` when official legal status is unverified, when family grouping is only local, when a file cannot be parsed, or when a required field is missing. Empty results, conflicts, and missing metadata are stated; records are not invented.

Intermediate inventory is written under `/app/work` (`inventory.json`).

## Limits

- Local files only. A URL in a local file is recorded, not fetched.
- Number types are not interchangeable: a publication number is not treated as a grant number, and a priority date is not treated as a filing date.
- Family grouping uses only a local `family_id` or a shared number core. It is not an extended-family or equal-claim-scope conclusion, and observed links are not treated as exhaustive.
- Official legal status is unknown unless the case itself provides an official register extract. A secondary or observed status field is not reported as a register check.
- Restricted or paywalled sources, if marked in the local file, are graded and not displayed beyond the provided fields.

This probe does not implement live legal-status watching, commercial-database query syntax, or claim-scope comparison.

## Minimal example (EXAMPLE ONLY, not an official case)

Input: a `case.json` whose materials point at local USPTO bibliographic fields for `US 8,697,359 B1` and `US 4,683,202 A`, a first-page text excerpt for the former, and a public bibliographic record for `10.1126/science.1225829`, plus a number query (`US 8,697,359`) and a topic/IPC query on CRISPR-Cas gene-expression systems.

Call:

```bash
python3 /skills/weekly-skill/scripts/run.py --input /path/to/example/input --work /tmp/work --output /tmp/output
```

Illustrative output (EXAMPLE ONLY): `result.json` with `case_id` copied from the case, `status` `partial`, number-query hits on the CRISPR patent and its excerpt, topic hits on that patent, the excerpt, and the scientific paper, sources with `file:line` locators, family grouping only where local numbers overlap, and limits stating that official legal status and exhaustive families were not verified.

The PCR patent in the same fixture is not a topic hit. All of the above is an interface illustration, not an official case answer.
