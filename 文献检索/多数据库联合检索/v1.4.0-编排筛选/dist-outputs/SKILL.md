---
name: multi-db-joint-search
description: Merge local multi-database literature responses (Crossref, EuropePMC, publisher) into one de-duplicated, source-traced record set. Maps each database's raw keys to canonical fields through a field map, deduplicates by DOI, PMID/PMCID and title/author/year with an explicit arbitration queue for grey zones, resolves field conflicts by a declared priority, reports per-database coverage gaps, estimates cross-database overlap, keeps a file:line provenance chain with raw excerpts per record, plans per-database query expressions while replaying local responses, screens and ranks records against criteria taken from the case text, flags retraction and correction notices found in local fields, and records a reproducibility manifest. Use when the task is a joint search over more than one scholarly database and the responses are already on disk. Do not use for live remote crawling, single-database full-text reading, or bypassing access limits.
---

# Multi-database joint search

Reads the official case inputs, inventories the local response files, maps every
database's raw keys onto one canonical field set, merges the same paper from
different databases into a single record, and writes `/app/output/result.json`.
It never calls a remote API and never invents a paper, identifier or coverage
claim.

## When to use

Use this when the case asks for a joint search across more than one scholarly
database and the materials are already on disk (Crossref / EuropePMC / publisher
responses, or other local import files).

Do not use this for live web coverage claims, global novelty claims, or
full-text reading of a single database.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Defaults are Harbor paths: `--input /input --work /app/work --output /app/output`.
The same command works against a local fixture by pointing `--input`, `--work`
and `--output` at fixture directories.

Self-check (builds its own throwaway fixture, no official case needed):

```bash
python3 /skills/weekly-skill/scripts/selftest.py
```

## Pipeline (one process, no model calls)

1. **Classify** inputs: `case.json`, `task.md`, and local source files
   (Crossref / EuropePMC / publisher / other), by path and payload shape.
2. **Bounded mechanical repair**: UTF-8 loading, DOI URL stripping, list-valued
   titles, HTML entity cleanup; unreadable files are recorded and skipped.
3. **Map**: `resources/field_map.json` maps each database's raw keys to the
   canonical fields (`title`, `authors`, `year`, `journal`, `type`, `volume`,
   `issue`, `page`, `doi`, `pmid`, `pmcid`), declares each key's semantics
   (Crossref `published-print` > `issued` > `published-online`; EuropePMC
   `pubYear` is the journal year; publisher `coverDate` is the cover date), and
   separates *absent* (the key does not exist) from *unknown* (the key exists but
   cannot be parsed). Authors are normalised to `Family, Initials`.
4. **Deduplicate** with a written rule per judgement, all of them recorded in
   `dedup_decisions[]` with `rule_id`, member `file:line` and the raw comparison
   values:
   - `DEDUP-DOI` — normalised DOIs are equal.
   - `DEDUP-EXACT-ID` — PMID or PMCID is equal.
   - `DEDUP-TITLE-AUTHOR-YEAR` — normalised titles equal, first-author family
     equal, years within one.
   - `DEDUP-ARBITRATE` — grey zone: same title but different author or year,
     same title with two different non-empty DOIs, or a shared DOI with clearly
     different titles. Nothing is merged silently and nothing is dropped
     silently; the pair goes to `dedup_review[]` and `review_queue[]`.
5. **Merge** with the priority declared in the field map (bibliographic fields
   `crossref > publisher > europepmc`; `pmid`/`pmcid` only from EuropePMC). Every
   overridden value is written to `conflicts[]` with `rule_id`
   `CONFLICT-PRIORITY`, the kept and dropped values and both `file:line`
   locations; a conflict no rule covers is marked `unresolved` and routed to the
   review queue. A year conflict within one year across different semantics
   carries a `year_semantics` note.
6. **Coverage**: `coverage.per_db` (files, parsed records, failures, reasons),
   `coverage.work_db_membership`, `coverage.single_db_only`,
   `coverage.missing_fields_by_db` (fields every record of that database lacks)
   and `coverage.expected_missing` (databases the case named without local
   files).
7. **Provenance**: every record carries `provenance` with its member records
   (`file:line`), per-field sources, the dedup decision ids, the merge rules
   applied and a `trace_chain` that walks *database → file → raw record → field
   map → dedup → merge*.
8. **Contract prefill** and **delivery check**: write `/app/output/result.json`,
   then confirm it parses, keeps `case_id`, and contains every
   `output_contract` field plus `status`, `sources`, `uncertainty` and
   `change_records`. No `FILL` placeholders; an undetermined contract field is
   marked `draft`.

`scripts/merge.py` does steps 3–7. If it raises for any reason, `run.py` catches
the error, records `merge_failed` in `notes`, still writes the earlier version's
result shape and still exits 0.

### Orchestration and screening layer (`scripts/run.py`, v1.4.0 section)

Six independent modules run after the merge. Every one of them only *adds* keys;
none rewrites a key produced by steps 1–8. Each runs in its own `try/except`: a
module that raises leaves its key absent and appends `module_failed:<letter>` to
`notes`, while the rest of the product and the exit code stay unchanged.

| Module | Key | What it adds |
| --- | --- | --- |
| A | `query_plan` | one entry per database and file: the per-database query expression (translated from the query text actually stated in `case.json`/`task.md`), the fields that database supports, a translation rule and note, pagination evidence, a quota note, and `execution.executed_live` (always `false`) with the `file:line` it replayed. When the case states no query the expression is `null` and the reason is written in `notes`. |
| B | `screening`, `ranking` | criteria taken only from `case.json`/`task.md` with a `source` per criterion; an `include`/`exclude`/`uncertain` decision per record with `file:line` evidence; then a deterministic ranking of the included records from `resources/ranking.json` weights. |
| C | `coverage.estimate` | Chapman capture-recapture overlap between database pairs over the *local responses*, with an explicit `not_estimable` branch and reasons when the counts are too small. |
| D | `raw_excerpt` | for every member record inside `provenance.members[]`: up to 300 characters of the original response line, a truncation flag and the request parameters visible for that database. |
| E | `reproducibility` | sha256 of every input file and of the shipped scripts, the effective parameters, the Python version and determinism flags. No timestamp is written into `result.json`. |
| F | `record_flags` | retraction, correction and expression-of-concern notices found in local fields only (EuropePMC `pubType`, Crossref `update-to`/`updated-by`/`relation`, publisher `retracted`/`RETRACTED:`). Flagged records are **not** removed and **not** down-weighted (`handling: flagged_not_removed`). |

`counters` records objective counts only (records read, pairwise comparisons,
merges, conflicts, flags); it carries no elapsed-time or cost estimate.

## Inputs and paths

- `/input/case.json` and `/input/task.md`; materials follow the case.
- Work directory `/app/work` (intermediate `inventory.json`).
- Output directory `/app/output` (`result.json`).
- Field map `resources/field_map.json`; ranking weights `resources/ranking.json`;
  screening/ranking contract `resources/screening_schema.md`.
- Scripts `scripts/run.py` (pipeline + the six v1.4.0 modules),
  `scripts/merge.py`, `scripts/selftest.py`.

No outbound HTTP request is made. A URL found in a local file is recorded, not
fetched.

## Outputs

`/app/output/result.json` always includes `case_id`, every field named in the
case `output_contract`, and `status`, `sources`, `uncertainty`,
`change_records`. When the merge runs it also carries `search_results.records[]`
(`rule_ids`, `dedup_comparisons`, `field_states`, `provenance`), `coverage`,
`dedup_decisions`, `dedup_review`, `conflicts`, `review_queue`,
`human_review_item_count`, `degraded_sources` and `evidence_records`
(`records`, `field_map`, `method`).

Added by the v1.4.0 layer: `query_plan`, `screening`, `ranking`,
`coverage.estimate`, `record_flags`, `reproducibility`, `counters`, and a
`raw_excerpt` object inside each `provenance.members[]` entry.

`search_results.record_count` is the number of distinct works;
`raw_record_count` and `merged_away_count` sit next to it. `status` is `partial`
whenever a database or field is missing, a file cannot be parsed, or a judgement
still needs a human; empty results, conflicts and missing metadata are stated
rather than hidden.

## Failure handling

Every failure below is reported in `result.json`; none of them stops the run or
invents data.

| Failure | Where it lands | What the run does |
| --- | --- | --- |
| A file is unreadable, is not valid JSON, or needed an encoding fallback | `degraded_sources[]` (path + reason) and `coverage.per_db[].parse_failure_count` | keeps going with the remaining files, exits 0, `status` stays `partial` |
| Two records share a title but disagree on the first author or the year, share a title with two different DOIs, or share a DOI with clearly different titles | `dedup_review[]` and `review_queue[]` under `DEDUP-ARBITRATE` | does **not** merge them; both records stay in `records[]` |
| A field conflict has no priority rule covering it (two records from the same database) | `conflicts[]` with `resolution: "unresolved"`, plus `dedup_review[]` and `review_queue[]` | keeps the first value in stable file order and queues the conflict for a human |
| The case names a database with no local files | `coverage.expected_missing[]` and `uncertainty` | reports the gap instead of guessing |
| A database never supplied a canonical field | `coverage.missing_fields_by_db` (that field is `absent`, not `unknown`) | reports the systematic gap; a key that exists but cannot be parsed is `unknown` instead |
| `scripts/merge.py` raises | `notes` gets `merge_failed` | `run.py` writes the earlier exact-DOI result shape, keeps `status` `partial` and still exits 0 |
| One v1.4.0 module raises | `notes` gets `module_failed:<A..F>` | that module's key is absent, every other key and the exit code stay unchanged |
| A record carries a retraction/correction notice in a local field | `record_flags[]` with `flagged_not_removed`; the record is also surfaced in `review_queue[]` | the record is kept and not down-weighted |
| A criterion the case states cannot be judged from the record (for example a year window with a record that has no year) | `screening.decisions[].unknown_criteria`, decision `uncertain` | the record is neither included nor excluded on a guess |
| Too few overlapping records to estimate coverage | `coverage.estimate.pairs[].method: "not_estimable"` plus `not_estimable_reasons` | no estimate is invented; the observed counts are still reported |

`review_queue[]` collects what still needs a human and
`human_review_item_count` equals its length. A judgement that was surfaced in
`dedup_review[]` is never silently merged and never silently dropped.

## Limits

- Local files only. A database's true global coverage is never inferred.
- Grey-zone pairs are routed to human arbitration and are not auto-merged.
- Year semantics follow the priority declared in `resources/field_map.json`.
- The skill is not an online search service, not a reference manager, does not do
  full-text reading, and makes no global novelty or latest-publication claim.

## Reusing and extending the field map

`resources/field_map.json` is a standalone UTF-8 resource that `merge.py` reads at
run time, and `evidence_records.field_map` lists the mappings this run actually
used (database, canonical field, raw key, semantics, usage count). To add a
database or a key, see the "字段映射表怎么复用与扩充" section of `README.md`; no
code change is needed.

## Minimal example (EXAMPLE ONLY, not an official case)

Input: a `case.json` whose `materials.sources_dir` points at local Crossref,
EuropePMC and publisher JSON for `10.1126/science.1225829` (present in all three
files) and `10.1126/science.1231143` (Crossref only), plus a short `task.md`.

```bash
python3 /skills/weekly-skill/scripts/run.py --input /path/to/example/input --work /tmp/work --output /tmp/output
```

Illustrative output (EXAMPLE ONLY): `result.json` with `case_id`, `status`
`partial`, two merged works (one with three source databases, one Crossref-only),
a `DEDUP-DOI` decision with the member `file:line` list, a `coverage` object that
marks `10.1126/science.1231143` as `single_db_only` and `pmid`/`pmcid` as
systematically absent from Crossref, and a `provenance.trace_chain` per record.
