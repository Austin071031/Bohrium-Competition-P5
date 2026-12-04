---
name: retrieval-coverage-audit
description: >
  Measure literature retrieval coverage against a frozen known reference set,
  classify each miss by the concrete query, field, or source that caused it,
  and run a local supplementary search that reports whether misses actually
  decreased. Use when the task is coverage, recall against a known set, missed
  papers, omission analysis, or supplementary retrieval. Do not use search
  results as the coverage denominator. Do not run live remote coverage searches.
  First tool call: resolve $SKILL (prefer /skills/weekly-skill, else the
  directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py".
---

# Retrieval coverage and miss analysis

A probe skeleton that finishes the coverage loop on organizer-local files and writes `/app/output/result.json` early.

## Do this first

```bash
SKILL=/skills/weekly-skill
if [ ! -d "$SKILL" ]; then
  SKILL="$(cd "$(dirname "$0")" && pwd)"
fi
# If this file was opened directly:
# SKILL="$(cd "$(dirname "<absolute path of this SKILL.md>")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

Runtime paths: input `/input/case.json` and `/input/task.md` (plus any material files they name); work `/app/work`; output `/app/output/result.json`. Budget: 64 requests, 900 seconds, 16384 tokens per response. This script uses no model requests.

The command above is enough for a honest partial or complete `result.json`. Do not invent papers, citation counts, or live database coverage.

## When to use / when not

Use: a research question plus a known / gold / frozen reference set, initial queries or results, and a request to compute coverage, list misses, attribute omissions, or run supplementary retrieval.

Do not use: as a substitute for database connectors, full-text reading, or a formal systematic-review inclusion pipeline. Do not call live Crossref, EuropePMC, or publisher APIs. Official cases ship organizer-local imports; if a record is not in those files, say so.

## Pipeline (five responsibilities, one command)

`scripts/run.py` always does all five:

1. **Classify** input files and likely lists (`reference_set`, `search_results`, `queries`, `local_records`, including Chinese aliases and paths under `materials`).
2. **Bounded mechanical repair**: normalize DOI/PMID/PMCID, title keys, and years; drop duplicate reference rows; record each change with a `file:line` locator. No silent deletions of retracted or unavailable items.
3. **Delivery verification**: hits + misses = eligible reference-set size; the denominator is never the search-result list; a reported drop in misses requires new hits.
4. **Contract prefill**: copy `case_id` and every field named in the case `output_contract`. Known values are filled from the audit. Unknown official fields are left empty and marked `draft` in `uncertainty`. No `FILL` placeholders.
5. **One run command**: `python3 "$SKILL/scripts/run.py"`. Optional `--input`, `--work`, and `--output` are only for a local fixture.

Matching order: identifier (DOI, PMID, PMCID, local id), then title plus author plus year. Unresolved pairs are left unmatched; they are not guessed.

Miss codes (pinned to a query, field, or source when the local files support it): `query_terms_missed_synonym`, `field_too_narrow`, `time_window_cutoff`, `source_not_indexed`, `identifier_anomaly`, `not_in_local_corpus`, `residual_unclassified`. Retracted, withdrawn, or full-text-unavailable references are classified `unavailable_record` with their availability reason — never attributed to a query, field, or source, and never recovered as a supplementary hit.

Supplementary search runs one directed local query per miss primary class, instead of one mixed query. Each pass owns only its own new hits (`new_hits[].query_id` matches the pass). Per class: `query_terms_missed_synonym` adds only the uncovered record tokens and searches title+abstract; `field_too_narrow` keeps the query terms and widens title to title+abstract; `time_window_cutoff` keeps the terms and widens the window to the record year; `source_not_indexed` keeps the terms and switches to the record's source. `identifier_anomaly`, `not_in_local_corpus`, `residual_unclassified`, and `unavailable_record` do not invent a query; their pass records why no directed query is run, and unavailable references never enter `new_hits`. A class whose pass adds zero hits is recorded and not widened further. `passes[]` records each pass (query_id, designed_from_code, query, fields, time_window, source, new_hit_ids, miss counts, marginal_hits, stopped_because). `same_reference_set_comparison` reports denominator_before == denominator_after plus numerator/miss counts and `explained_by_new_hits`. `misses_decreased` is true only when the miss count falls, new hits were added, and every new hit is attributable to a pass.

## Output

`/app/output/result.json` includes `case_id`, `output_contract`, `status`, `status_reason`, `sources`, `uncertainty`, `change_records`, `limits`, and the content-required groups:

| Group | Fields |
| --- | --- |
| Retrieval results | `retrieval_results` — candidates, metadata, locators, including supplementary hits |
| Evidence | `evidence_records` — queries, match mode, miss attribution with `file:line` |
| Status | `status_notes` — empty results, conflicts, unavailable/retracted items, missing inputs |

Coverage-loop fields (also written, and prefilled if the case names them): `reference_set`, `coverage`, `hit_matrix`, `miss_classifications`, `supplementary_search`, `residual_misses`.

`coverage.denominator_definition` states that the denominator is the eligible frozen reference set (out-of-scope items excluded). Retracted or full-text-unavailable items stay in the set with an annotation; they are reported in `residual_misses` and are never counted as recovered supplementary hits, so `coverage_rate_after_supplement` cannot reach 1.0 while such an item remains unrecoverable.

Statuses: `success` when every eligible item is matched and checks pass; `partial` when the loop ran but something is missing or residual; `undetermined` when no reference set can be found; `refused` when the input case itself is missing. A partial result lists what is absent.

## Limits and failures

- No live remote coverage, global novelty, or fabricated full-text / citation / status claims.
- If `case.json` or `task.md` is missing, write an honest `result.json` and stop.
- If the reference set is missing, do not invert the search results into a denominator.
- Permission, timeout, or interface errors are recorded in `status_notes`; records are not invented to fill the gap.
- Official cases may name additional `output_contract` keys; unknown keys are empty + `draft`.

## Example (illustrative only)

The files under `examples/minimal/` are a marked EXAMPLE fixture, not an official case and not a formal answer.

```bash
python3 "$SKILL/scripts/run.py" \
  --input "$SKILL/examples/minimal" \
  --work /tmp/coverage-work \
  --output /tmp/coverage-output
```

The example frozen set has seven items. Two are hit by a title-only PubMed query (2017–2024, "sulfide electrolyte"). The distractor result is not added to the denominator. Expected miss classes in this fixture: synonym (`argyrodite`), time window (2015), title-only field (relevant terms in the abstract), source (EuropePMC vs PubMed), plus a retracted item that stays annotated and is classified `unavailable_record`. The local supplementary pass should add four real hits and report a real drop in misses, leaving the retracted item as the sole residual. Inspect `/tmp/coverage-output/result.json`.
