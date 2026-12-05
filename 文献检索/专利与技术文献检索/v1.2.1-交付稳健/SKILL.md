---
name: patent-tech-literature-search
description: Search a local patent and technical-literature corpus by normalized numbers and topic/IPC terms; resolve records into deduplicated documents and priority-based families; type every number core consistently; classify legal-status sources and compute term estimates; locate claim versions with OCR-boundary integrity; deliver graded per-query conclusions with a five-facet coverage matrix, an action-level review queue, and a recomputable recheck. Use when the task is patent or technology-literature retrieval from files under /input. One command: python3 /skills/weekly-skill/scripts/run.py. Do not use for live remote register crawling, infringement opinions, FTO conclusions, valuation, or bypassing access limits.
---

# Patent and technical literature search (v1.2.1-交付稳健)

This skill reads the official case inputs, inventories local patent records, facsimiles, and scientific papers, and delivers a **verifiable analysis conclusion per query**, not just a candidate list. It never calls live patent-office or commercial databases, and it never invents patents, papers, families, official legal status, or scores.

## When to use

Use this when the case asks to locate patents or related technical literature from materials already on disk (bibliographic JSON, USPTO/WIPO facsimiles or PDFs, scientific papers, and number or topic queries), and to answer the five facets: what the target patent protects, how it relates to family members, what its current legal status is, who else works on the same topic, and what access limits apply.

Do not use this for live official-register coverage claims, patent drafting, infringement or freedom-to-operate opinions, valuation, or paywall bypass.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Defaults are Harbor paths: `--input /input --work /app/work --output /app/output`. If the skill is installed elsewhere, pass `--input/--work/--output` explicitly; the same command runs against the local fixture in `examples/minimal`. Exit code is 0 even for partial results; limits are stated in the result.

## Entity model: record → document → family

Three distinct levels (`entity_model.model = "record->document->family"`, with counts):

- `records[]` — every physical input record: bibliographic entries, first-page/full-text excerpts, papers. Each keeps `record_id`, `record_kind` (`bibliographic` / `facsimile_text` / `paper`), and a `file:line` source.
- `documents[]` — one deduplicated literature item per `doc_id`. Records merge when any publication/grant/application number core matches (a pre-grant A1 text and the B1 grant text sharing `14/054,414` are ONE document with two claim versions). A first-page excerpt never becomes a standalone candidate.
- `families[]` — relations BETWEEN documents only. Numbers of the same document (publication/application/grant) are `documents[].numbers[]`, never family members.

`entity_model` gives `records` / `documents` / `families` counts so a reviewer can check merging against the input at a glance. Every record appears in `accounted[]` with `hit_query_ids` or an `excluded_reason` — no silent omissions.

## Number types (summary; full table in docs/FIELDS.md)

Each number carries `raw`, `normalized`, `country`, `serial`, `kind`, `number_type`, `document_role`, `type_basis`, `type_confidence`. Shape rules: US 7-digit + B → `grant`; US 7-digit without kind ≥ 7,000,000 → `grant_or_publication` (medium, queued for confirmation); US year/serial + A → `publication`; series 60/61/62 → `provisional`; 29 → `design_application`; 90 → `reexam`; `PCT/…` → `pct_application`; WO year/serial → `wo_publication`; EP + A/B → `ep_publication`/`ep_grant`. Pre-2001 US grants with kind A are typed `grant` by serial range.

Precedence: series-specific format > field label (for ambiguous shapes) > kind code > plain format; disagreements are logged in `number_conflicts[]`. **One number core has exactly one `number_type` across the whole result** (`NUM-CORE-CONSISTENCY`), including query-side numbers — `US 8,697,359` in a query resolves to the same type as `US 8,697,359 B1` in the corpus. `61/736,527` is `provisional` whether it sits in a `priority_number` field or a "Provisional application No." line; the position is recorded in `fields_seen_in[]`, not in the type.

## Family rules: two relations, four counterexamples

- `simple_family` (`FAM-PRIORITY-SHARED`, scope `simple_family_local`): two or more documents share a priority number. Each family has `priority_links[]` edges (`FAM-PRIORITY-EDGE`) with `file:line` evidence at both ends. `exhaustive: false`, `equal_claim_scope: false` always.
- `observed_link` (`FAM-OBSERVED-LINK`, scope `observed_link_local`): body/first-page/OCR cross-mentions without structured priority evidence go to `observed_links[]`, never into `families[]`.

NOT families (recorded in `near_misses[]` with reasons): shared applicant only, shared inventor only, shared IPC only, similar title only. Sharing an application number is not a family relation either — it is the same document, merged at the document level; if two documents share only an application core and were not merged, `recheck` reports FAIL.

## Legal status and term (patents only)

`legal_status[]` is generated only for `document_type == "patent"`; papers never enter it.

- `official_extract`: source explicitly an official register extract → `current_official_status` copies the extract verbatim.
- `reprint`: blog/aggregator/non-official source → `current_official_status: null` (`STATUS-REPRINT`).
- `absent`: no status field → null (`STATUS-ABSENT`).
- Conflicting sources → `status_conflict[]` with both quotes and dates; status stays null; a queue item is added.

A B kind code, a grant date, or a number match never implies "in force"/"pending"/"expired". `events[]` keeps only dated status sentences with `file:line`.

`term_estimate` is a computed value, not legal advice: filing before 1995-06-08 → `max(grant+17y, filing+20y)` (`TERM-PRE1995-TRANSITION`); otherwise `filing+20y+PTA` (`TERM-POST1995-20Y`). Missing filing or grant date → `computed: null` with the missing field named. `recheck` recomputes the arithmetic independently.

## Claims: versions, locators, integrity

Headers recognized include `What is claimed is`, `The invention claimed is`, `We claim`, `I claim`, `Claims`, `Claim N`, `权利要求`. Items match `^\s*(\d{1,3})[.)]\s+` or `Claim N`. Each claim keeps `version_id = doc_id:kind:date`, so an A1 publication text and a B1 grant text of the same document are never merged; `claim_diff[]` compares claim 1 token sets (`narrowed`/`broadened`/`unchanged`/`indeterminate`, text difference only, not a legal scope judgment).

Two-column PDFs: if >30% of non-empty lines have a ≥4-space inner gap, `layout_risk: two_column_suspected` is recorded, the PDF is re-extracted with `pdftotext -raw`, and the raw variant is chosen when the two differ (`extraction_variants`, `chosen: raw`). OCR boundary markers (e.g. `WO merged OCR boundary`) stay verbatim inside quotes (`quote_integrity: includes_boundary_marker`); quotes are never reordered or spliced across markers. Abstract sentences are never used as claims. No claim text → `claims: []` plus `claim_text_absent`/`claim_text_garbled` and a queue item.

## Conclusions per query

`answers[]` (mirrored into contract keys named 结论/检索结论/answer): `facts` computed from structured data, `conclusion_grade` (`A_可核对` / `B_线索级` / `C_不可用于决策`), a ≤3-sentence `conclusion` citing only facts numbers and doc_ids, `cannot_support[]` (current status, extended family, claim scope, infringement/FTO, value — each with why/missing), and `next_checks[]` sourced from the same `review_queue`. `coverage_matrix` reports the five facets (`target_patent`, `family`, `technical_literature`, `legal_status_and_scope`, `access_limits`) as covered/partial/not_covered with basis and gap, using the same counts as `facts`.

Guards run before writing: unnegated status words without an official extract, and legal conclusions (infringement/FTO/etc.) in conclusion fields, are removed and counted in `guards{}`. Quotes in evidence are untouched.

## Efficiency: action-level review queue

`review_queue[]` items are actions (`verify_status` / `obtain_claims` / `confirm_family` / `resolve_number_type` / `review_restricted` / `confirm_hit`), each with `what`, `where` (doc_id or file:line), and an explicit `covers[]` list of `doc_id:field` strings — no "etc.", no ranges. `efficiency` reports `record_field_checks` (patent record 6 checks, technical record 2), `actions`, `covered_checks`, and `consolidation = actions/record_field_checks` (item counts, not time claims). `human_review_item_count` equals the queue length.

## Self-check (recheck)

```bash
python3 /skills/weekly-skill/scripts/recheck.py --result /app/output/result.json --input /input
```

Re-reads the input, recomputes number types, document merging, families, term arithmetic, quote locators, coverage/accounted/efficiency/grades, and candidate↔hit alignment; writes `/app/output/recheck.json` with per-item PASS/FAIL and prints `recheck: N/M pass`. `run.py` runs it automatically and embeds the summary in `result.verification`; any FAIL is also recorded in `status_notes.self_check`. Exit code stays 0. See `docs/RECHECK.md` for the 8-step manual procedure.

## Exception handling

Six classes are identified and stated, never papered over: rate limit / auth (not applicable — local-only, recorded as `remote_not_used`), empty results (`empty_result`, grade C), status conflict (`status_conflict`, status null), missing fields (`field_missing`, draft contract fields), unreadable input (`unreadable`, accounted), insufficient authorization (red sources degraded to identity fields, `review_restricted` queued, original text not displayed). Missing `case.json` still produces a partial result with `missing_input` noted. If `gains.py` raises, the parent-shaped result is written with `gains_failed` and exit 0.

## Limits

- Local files only; a URL in a local file is recorded, not fetched. No HTTP, no model requests inside the scripts.
- Families are local-evidence simple families, never exhaustive extended families, never equal claim scope.
- Official status exists only when the case provides an official extract; otherwise null.
- Term estimates exclude PTE and undisclosed adjustments; they are not legal opinions.
- Restricted/paywalled sources are graded and degraded; no paywall bypass.

## Minimal example (EXAMPLE ONLY, not an official case)

`examples/minimal` contains a synthetic fixture: bibliographic fields for `US 8,697,359 B1` and `US 4,683,202 A`, a first-page text excerpt of the former, a paper record for `10.1126/science.1225829`, and two queries. Run:

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/work --output /tmp/output
```

Illustrative output: 4 records → 3 documents → 0 families; 3 candidates total (no title-less duplicates); legal status only for the two patents (both `absent`, status null); term estimates `2005-10-25` (pre-1995 transition) and `2033-10-15`; both queries graded `B_线索级`; recheck 18/18 pass. All numbers are fixture facts, not an official case answer.
