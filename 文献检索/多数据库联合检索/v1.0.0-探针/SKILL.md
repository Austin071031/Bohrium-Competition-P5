---
name: multi-db-joint-search
description: Build a source-traced joint literature set from local multi-database responses (Crossref, EuropePMC, publisher). Use when the task is multi-database literature search with local files under /input. Do not use for live remote crawling, single-database full-text reading, or bypassing access limits.
---

# Multi-database joint search

This skill reads the official case inputs, inventories local source files, extracts bibliographic records, groups exact DOI matches, and writes `/app/output/result.json` early. It does not call live remote APIs and does not invent papers or identifiers.

## When to use

Use this when the case asks for a joint search across more than one scholarly database and the materials are already on disk (Crossref / EuropePMC / publisher responses, or other local import files).

Do not use this for live web coverage claims, global novelty claims, or full-text reading of a single database.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Defaults are Harbor paths: `--input /input --work /app/work --output /app/output`.

If the skill is not installed at `/skills/weekly-skill`:

```bash
SKILL_DIR=$(dirname "$(dirname "$(readlink -f "$0" 2>/dev/null || echo /skills/weekly-skill/scripts/run.py)")")
# or, from the skill root:
python3 scripts/run.py --input /input --work /app/work --output /app/output
```

The same command also works against a local fixture by pointing `--input`, `--work`, and `--output` at fixture directories.

## Pipeline (all five jobs, one process)

1. **Classify** inputs: `case.json`, `task.md`, and local source files (Crossref / EuropePMC / publisher / other).
2. **Bounded mechanical repair**: UTF-8 loading, DOI URL stripping, list-valued titles, skip unreadable files. Do not fabricate missing fields.
3. **Contract prefill**: copy every `output_contract` field into `result.json`, plus `case_id`, `status`, `sources`, `uncertainty`, and `change_records`. Unknown contract fields are filled with measured facts and marked `draft`. No `FILL` placeholders.
4. **Delivery check**: write `/app/output/result.json` first, then confirm it parses and contains the required keys. A partial result names its limits.
5. **One run command**: the command above.

## Inputs and paths

- Runtime input: `/input/case.json` and `/input/task.md`. Read the actual files. Materials follow the case; PDFs have no pre-extracted answer layer.
- Work directory: `/app/work`.
- Output directory: `/app/output`.
- Submission landing (authoring): `/app/submission/SKILL.md`.

Local source files may sit next to `case.json` or under a path named in `materials`. This skill never makes outbound HTTP requests.

## Outputs

`/app/output/result.json` always includes:

- `case_id`
- every field named in the case `output_contract`
- `status`, `sources`, `uncertainty`, `change_records`
- search results, evidence, and limits when those concepts are required or not otherwise named

Evidence locators use `file:line` when the source line can be found. `status` is `partial` when grouping is only exact-DOI, when a database or field is missing, or when a file cannot be parsed. Empty results, conflicts, and missing metadata are stated; records are not invented.

Intermediate inventory is written under `/app/work` (`inventory.json`).

## Limits

- Exact DOI grouping only. Title/author/year near-duplicates are not merged; they stay as separate records and are listed under uncertainty.
- No live remote coverage. A URL in a local file is recorded, not fetched.
- Missing PMID/PMCID or other identifiers are left unknown.
- This probe does not implement per-database query syntax, fuzzy dedup, conflict-resolution policy, or coverage estimation beyond listing which local files were present.

## Minimal example (EXAMPLE ONLY, not an official case)

Input: a `case.json` whose `materials.sources_dir` points at local Crossref, EuropePMC, and publisher JSON for `10.1126/science.1225829` (present in all three files) and `10.1126/science.1231143` (Crossref only), plus a short `task.md`.

Call:

```bash
python3 /skills/weekly-skill/scripts/run.py --input /path/to/example/input --work /tmp/work --output /tmp/output
```

Illustrative output (EXAMPLE ONLY): `result.json` with `case_id` copied from the case, `status` `partial`, two joint records, sources pointing at the local JSON files with `file:line` locators, and a limit that exact-DOI grouping does not merge near-duplicates and that no live API was used.
