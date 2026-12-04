---
name: patent-tech-literature-search
description: Search a local patent and technical-literature corpus by normalized numbers and topic/IPC terms, split patent vs technical retrieval expressions, group families with an explicit scope, classify legal-status sources, locate claim text, degrade red/paywalled sources, and write a traceable result.json. Use when the task is patent or technology-literature retrieval from files under /input. Do not use for live remote register crawling, infringement opinions, FTO conclusions, or bypassing access limits.
---

# Patent and technical literature search

This skill reads the official case inputs, inventories local patent records, facsimiles, and scientific papers, normalizes patent numbers without mixing number types, matches number and topic queries, groups records only when they share a local family id or number core, and writes `/app/output/result.json` early. It does not call live patent-office or commercial databases, and it does not invent patents, papers, families, or official legal status.

On top of the probe pipeline it adds the second-round gains: patent/technical retrieval expressions, per-candidate literature class, explicit family scope, legal-status register classification, claim locators, red-source capability degrade, a human review queue, and a method boundary.

## When to use

Use this when the case asks to locate patents or related technical literature from materials already on disk (bibliographic JSON, USPTO facsimiles, scientific papers, and number or topic queries).

Do not use this for live official-register coverage claims, patent drafting, infringement or freedom-to-operate opinions, valuation, or paywall bypass.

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
4. **Gains enrichment** (`scripts/gains.py`, called before `result.json` is written): query `expression`, candidate `literature_class`, family `family_scope`/`observed_links`/`priority_links`, legal-status `register_class`, claim `locator`, red-source degrade, `review_queue`, and `evidence_records.method`. If `gains.py` raises, `run.py` still writes the parent-shaped result, keeps `status` `partial`, records `gains_failed` in `status_notes`, and exits 0.
5. **Delivery check**: write `/app/output/result.json` first, then confirm it parses and contains the required keys. A partial result names its limits.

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

Added by the gains pass:

- `retrieval_results.queries[].expression` — a patent and/or technical retrieval expression (`literature_class`, `numbers`, `terms`, `ipc_cpc`, `applicant`). A topic query may produce two expressions without splitting a hit.
- `retrieval_results.candidates[].literature_class` — `patent` or `technical`, rule `QUERY-CLASS`.
- `patent_families[].family_scope` / `exhaustive` / `equal_claim_scope` / `rule_id` / `observed_links`, plus top-level `priority_links`.
- `legal_status[].register_class` (`official_extract` / `reprint` / `absent`), `current_official_status`, `as_of`, `lag_note`, `events`.
- `evidence_records.claims[]` (`claim_no`, `locator`, verbatim excerpt, `equal_scope: false`), `evidence_records.field_map`, `evidence_records.method`.
- `review_queue[]` and `human_review_item_count`.
- `authorization[].degraded_capabilities` / `displayed_fields` for red sources.

Evidence locators use `file:line` when the source line can be found. `status` is `partial` when official legal status is unverified, when family grouping is only local, when a file cannot be parsed, or when a required field is missing. Empty results, conflicts, and missing metadata are stated; records are not invented.

Intermediate inventory is written under `/app/work` (`inventory.json`).

## Family rules

1. Same structured `family_id` → one family, `family_scope: "simple-local"`, `rule_id: "FAM-SIMPLE"`.
2. Structured publication / grant / application numbers with the same kind-stripped core → same document, `family_scope: "same-document"`, `rule_id: "FAM-SAME-DOC"`. Priority numbers do not participate.
3. Body / first-page / OCR numbers do not merge. A document's own patent number (first-page "Patent No." or a core matching a structured publication/grant number) still merges by rule 2; other numbers go to `observed_links[]` (`FAM-LINK-NOT-EXHAUSTIVE`). Two patents sharing only a priority number are recorded in `priority_links[]` (`FAM-PRIORITY-LINK-NOT-FAMILY`) and stay in their own families.

## Legal-status rules

- Source marked official register extract → `register_class: "official_extract"`, `current_official_status` copies only that extract.
- Reprint / blog / aggregator, or a source string without "official" → `register_class: "reprint"`, `current_official_status: null` (`STATUS-REPRINT`).
- No status field → `register_class: "absent"`, `current_official_status: null` (`STATUS-ABSENT`).
- `events` only keeps dated status sentences from the material; otherwise empty. A B kind code, a grant date, or a number match is never enough to claim "in force"/"pending"/"lapsed".

## Limits

- Local files only. A URL in a local file is recorded, not fetched.
- Number types are not interchangeable: a publication number is not treated as a grant number, and a priority date is not treated as a filing date.
- Family grouping uses only a local `family_id` or a shared number core. It is not an extended-family or equal-claim-scope conclusion, and observed links are not treated as exhaustive.
- Official legal status is unknown unless the case itself provides an official register extract. A secondary or observed status field is not reported as a register check.
- Restricted or paywalled sources, if marked in the local file, are graded and degraded; original restricted text is not displayed.

This skill does not implement live legal-status watching, commercial-database query syntax, or claim-scope comparison.

## Minimal example (EXAMPLE ONLY, not an official case)

Input: a `case.json` whose materials point at local USPTO bibliographic fields for `US 8,697,359 B1` and `US 4,683,202 A`, a first-page text excerpt for the former, and a public bibliographic record for `10.1126/science.1225829`, plus a number query (`US 8,697,359`) and a topic/IPC query on CRISPR-Cas gene-expression systems.

Call:

```bash
python3 /skills/weekly-skill/scripts/run.py --input /path/to/example/input --work /tmp/work --output /tmp/output
```

Illustrative output (EXAMPLE ONLY): `result.json` with `case_id` copied from the case, `status` `partial`, number-query hits on the CRISPR patent and its excerpt, topic hits on that patent, the excerpt, and the scientific paper, sources with `file:line` locators, family grouping only where local numbers overlap, and limits stating that official legal status and exhaustive families were not verified. The PCR patent in the same fixture is not a topic hit. All of the above is an interface illustration, not an official case answer.
