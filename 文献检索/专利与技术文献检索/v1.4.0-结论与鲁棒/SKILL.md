---
name: patent-tech-literature-search
description: Search a local patent and technical-literature corpus with schema-agnostic input digestion (container/key aliases, camelCase, any nesting); deduplicate candidates to document level (documents[]); keep one number_type per number core (number_conflicts[]); group families only between documents via shared structured priority; classify legal-status sources (patents only); locate claim text in every text source including scanned USPTO PDFs; and deliver per-query conclusions (answers[]) with a five-facet coverage_matrix, action-level review_queue and guards. Use when the task is patent or technology-literature retrieval from files under /input. Do not use for live remote register crawling, infringement opinions, FTO conclusions, or bypassing access limits.
---

# Patent and technical literature search

This skill reads the official case inputs, inventories local patent records, facsimiles, and scientific papers, normalizes patent numbers without mixing number types, and merges records into documents when any publication / grant / application number core matches (`documents[]`, `merged_record_count`). Candidates and hits point at `document_id`, so one document appears once per query and a first-page excerpt never becomes a standalone candidate. It matches number and topic queries, groups families only between distinct documents that share a structured priority number, and writes `/app/output/result.json` early. It does not call live patent-office or commercial databases, and it does not invent patents, papers, families, or official legal status.

On top of the probe pipeline it keeps the v1.1.0 gains: patent/technical retrieval expressions, per-candidate literature class, explicit family scope, legal-status register classification, claim locators, red-source capability degrade, a method boundary — plus the v1.3.0 judgement fixes: document-level dedup (5.1), families only between documents (5.2), one `number_type` per number core with `number_conflicts[]` (5.3), patents-only `legal_status` (5.4), clean expression `terms` (5.5), and an action-level `review_queue` with `action`/`what`/`where`/`covers[]` (5.6).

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

- `retrieval_results.queries[].expression` — a patent and/or technical retrieval expression (`literature_class`, `numbers`, `terms`, `ipc_cpc`, `applicant`). A topic query may produce two expressions without splitting a hit; `terms` excludes digit fragments and generic words (system/method/device/apparatus/use/composition).
- `retrieval_results.candidates[]` — one candidate per `document_id` per query (`literature_class` by `QUERY-CLASS`); candidates carry `document_id` and `merged_record_count`.
- `documents[]` — v1.3.0 dedup result: `document_id`, `title` (first non-empty), `numbers[]`, `record_ids[]`, `sources[]`, `merged_record_count`, `document_type`. The ONLY new top-level fields besides this are `number_conflicts[]`.
- `number_conflicts[]` — one `number_type` per number core across the whole result (`NUM-CORE-CONSISTENCY`); re-typed query numbers are never `unknown`.
- `patent_families[].family_scope` / `exhaustive` / `equal_claim_scope` / `rule_id` / `observed_links`, plus top-level `priority_links`: `simple_family_local` when distinct documents share a structured priority number, `singleton` otherwise; records of the same document never form a family.
- `legal_status[].register_class` (`official_extract` / `reprint` / `absent`), `current_official_status`, `as_of`, `lag_note`, `events` — generated for patent documents only.
- `evidence_records.claims[]` (`claim_no`, `locator`, verbatim excerpt, `equal_scope: false`), `evidence_records.field_map`, `evidence_records.method`.
- `review_queue[]` — action-level items: `action` (`verify_status` / `obtain_claims` / `confirm_family` / `resolve_number_type` / `review_restricted`), `what`, `where` (`document_id` or `file:line`), `covers[]` (explicit `document_id:field` strings), `priority`, `rule_id`; `human_review_item_count` equals the queue length.
- `authorization[].degraded_capabilities` / `displayed_fields` for red sources.
- `answers[]` (v1.4.0) — one per query: `query_id`, `question`, `facts` (all script-computed), `conclusion_grade` (`A_可核对` / `B_线索级` / `C_不可用于决策`), a ≤3-sentence `conclusion` citing only facts numbers and doc_ids, `cannot_support[]` (`claim`/`why`/`missing`) and `next_checks[]` generated from the same review queue.
- `coverage_matrix[]` (v1.4.0) — one per query with five facets (`target_patent`, `family`, `technical_literature`, `legal_status_and_scope`, `access_limits`), each with `status` (`covered`/`partial`/`not_covered`), `basis[]` and `gap`.

Input digestion is schema-agnostic: query containers (`queries`, `query`, `search_requests`, `requests`, `searchQueries`, `tasks`, …), patent containers (`patents`, `records`, `documents`, `bibliographic`, `corpus`, …) and paper containers (`papers`, `references`, `articles`, …) are all recognised, record/query keys are matched case- and underscore-insensitively (incl. camelCase like `patentNumber`), and `materials` may be a dict, a list, or a list of `{"path","role"}` objects. If no explicit query is present, `research_question`/topic and then `task.md` (number first, then an explicit topic line) are used, and the absence of an explicit query is recorded in `status_notes.query_not_found`.

Claim location (v1.4.0) runs over every text-bearing source, including text extracted from scanned-original PDFs: headers `What is claimed is`, `What is claimed`, `The invention claimed is`, `We claim`, `I claim`, whole-line `Claims`, `Claim N`, `权利要求`; items `^\s*(\d{1,3})[.)]\s+` continuing across lines; each claim carries `doc_id`, `claim_no`, `version_id` (`doc_id:kind:date`), a `file:line`-style `locator`, a verbatim ≤240-char `quote`, `quote_integrity` and `equal_scope: false`. Two-column pages (>30% wide-gap lines) record `layout_risk` and are re-extracted with `pdftotext -raw`; OCR boundary markers stay verbatim; extraction failure records `claim_text_absent` with the tried sources and queues `obtain_claims`.

Guards run before the result is written: unsupported status words (有效/在审/失效/in force/active/pending/expired) without an official extract, and legal conclusions (侵权/自由实施/FTO/infringement), are removed from conclusion fields only and counted in `evidence_records.method.guards` and `status_notes`. Quotes are never modified.

The v1.4.0 claim scanner and conclusion layer are independently guarded: if either raises, the result falls back to the exact v1.3.0 field set (no `answers`/`coverage_matrix`), `status` stays `partial`, exit code stays 0, and `status_notes` records `robust_failed` or `conclusion_failed`.

Evidence locators use `file:line` when the source line can be found. `status` is `partial` when official legal status is unverified, when family grouping is only local, when a file cannot be parsed, or when a required field is missing. Empty results, conflicts, and missing metadata are stated; records are not invented.

Intermediate inventory is written under `/app/work` (`inventory.json`).

## Family rules

1. Records whose publication / grant / application number cores match are first merged into one `document` (5.1); families describe relations BETWEEN documents only.
2. Distinct documents that share a structured priority number → one family, `family_scope: "simple_family_local"`, `rule_id: "FAM-SIMPLE"`, with `priority_links[]` edges carrying both `document_id`s and the priority number's `file:line`.
3. A document's own publication/application/grant numbers are its `documents[].numbers[]`, never family members (5.2). Body / first-page / OCR cross-mentions of OTHER documents go to `observed_links[]` (`FAM-LINK-NOT-EXHAUSTIVE`).
4. Documents with no shared priority → `singleton` families; sharing only an applicant, inventor, IPC, or title never forms a family.

## Legal-status rules

- Source marked official register extract → `register_class: "official_extract"`, `current_official_status` copies only that extract.
- Reprint / blog / aggregator, or a source string without "official" → `register_class: "reprint"`, `current_official_status: null` (`STATUS-REPRINT`).
- No status field → `register_class: "absent"`, `current_official_status: null` (`STATUS-ABSENT`).
- `legal_status[]` is generated for patent documents only; papers and query files never enter it (5.4).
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

Illustrative output (EXAMPLE ONLY): `result.json` with `case_id` copied from the case, `status` `partial`, 4 records merged into 3 `documents[]`; the number query hits `DOC-US8697359B1` once (the first-page excerpt is merged into it, never a separate candidate), the topic query hits that document and the paper, `legal_status` covers the two patent documents only, `priority_links` empty (no shared priority), an action-level `review_queue`, and limits stating that official legal status and exhaustive families were not verified. The PCR patent in the same fixture is not a topic hit. All of the above is an interface illustration, not an official case answer.
