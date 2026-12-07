---
name: research-library-provenance
description: Turn a messy research library (Chinese/special filenames, renamed backups, administrative version notes, companion tables, archives, duplicates, versions) into a verifiable library: streaming sha256, per-field provenance ledger adjudicated by admin_note>companion_table>content>filename>agent_inference, file alias resolution, named-file admin notes, directory-template-driven placement, content-hash dedup, version chains, cited search, sha256-verified recovery. Triggers: an unstructured material directory must become a hash-and-provenance library; material may contain aliases and administrative notes; case.json or task.md may give a {field}/{field} directory template. Never fabricate: null plus reason.
---

# Research Library Provenance Pipeline (v1.1.0)

## 1. When to use

Use this skill when the task is to organize a messy research material directory under `/input` (Chinese or special-character filenames, renamed backups, administrative version notes, companion metadata tables, archives, deep directories, duplicate files, multiple versions of one document) into a structured, verifiable library, and to produce `result.json` per the `output_contract` in `/input/case.json`. The core asset is the **provenance ledger**: every metadata value must answer "where from, what evidence, how confident, with whom it conflicted". The material may contain file aliases ("old.txt renamed to new.txt") and administrative notes ("file: new.txt" then "title: ..."), and `case.json` or `task.md` may supply a one-line directory template such as `{project}/{year}/{doc_type}`.

## 2. Execution protocol (strict order)

**step0 — check input, write a partial result first:**
```bash
ls /input        # confirm case.json, task.md and the material files
mkdir -p /app/work /app/output
python3 /skills/weekly-skill/scripts/finalize.py --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json --partial
```
The partial result.json guarantees that even on timeout or interruption `/app/output/result.json` exists and honestly says `status=partial`.

**step1 — required fields into the dictionary:** the pipeline automatically merges `/input/case.json` `required_fields` (array or comma-separated string) into `/app/work/field_dictionary.json` (required=true). If the task specifies required fields some other way (e.g. in task.md), hand-edit `/app/work/field_dictionary.json` the same way before step2.

**step2 — run the pipeline (all deterministic work is scripted; do not spend model budget on it):**
```bash
python3 /skills/weekly-skill/scripts/provenance_pipeline.py --input /input --work /app/work --output /app/output
```
The pipeline runs: scan (streaming sha256, unreadable registration, empty-dir registration, stdlib zip/tar expansion) → filename parsing → content sniffing (first 64KB; PDF only when pdftotext exists) → admin-note parsing → companion-table join → adjudication → library + manifest + coverage report → finalize. Then, if `case.json` contains `searches`/`questions` it automatically runs `qa_cite.py` (cited search over library text), and if it contains `recovery`/`recover`/`recovery_requests` it automatically runs `recover.py` (restore to `library/recovered/` with sha256 verification) and rebuilds the manifest and search index.

**Inside the pipeline, without manual file moving (v1.1.0):**
- **File alias resolution** — `old.txt renamed to new.txt` facts (from admin notes) are written to `facts.jsonl`; recovery, companion joins and version-name resolution fall back to them only when a name has no direct file, and an alias side that maps to several files with different hashes is recorded as `ambiguous`, never guessed. Alias hits are written into the evidence (`recovery_log.jsonl` `matched_by: "alias"` with the source line; companion rows matched via alias stop appearing in `companion_unmatched.jsonl`).
- **Named-file admin notes** — when an admin note names a file first (e.g. `file: new.txt`) and then gives field lines, those fields attach to that file only; notes without a name still act as library-wide defaults (applied by adjudication only where a field has no candidate, confidence ×0.9).
- **Directory-template placement** — if `case.json` (keys `layout`, `directory_template`, `library_layout`) or exactly one whole line of `task.md` is a valid `{field}(/{field})*` template with 1–6 fields all present in the field dictionary, the library path uses it (`project` defaults to `未标注项目`, `year` to `未知年份`, other fields to `未标注<field>`). An invalid template or several template-looking lines falls back to the default `project/year` layout and records the reason in `uncertainty`.
The Agent must NOT manually move, rename or copy files; every placement is done by `build_manifest.py` which keeps original names and only appends `__N` on same-path collisions.

**step3 — Agent fills optional agent_inference fields (last resort, restrained):** only when the output_contract requires a field that still has a gap and script evidence is insufficient. Append JSONL lines to `/app/work/agent_candidates.jsonl`:
```json
{"file": "<relpath>", "field": "<field>", "value": "<value>", "evidence": "<what you actually saw>", "confidence": 0.5}
```
`source` is forced to `agent_inference` (always the lowest priority; any evidence source overrides it). Then re-run:
```bash
python3 /skills/weekly-skill/scripts/adjudicate.py  --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json
python3 /skills/weekly-skill/scripts/build_manifest.py --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json
```

**step4 — finalize:**
```bash
python3 /skills/weekly-skill/scripts/finalize.py --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json --final
```
Check `/app/output/result.json`: `case_id` correct, every output_contract key present (a key with no artifact is `null` and explained in `uncertainty`), and `status`/`sources`/`uncertainty`/`change_records` populated.

## 3. Inputs, outputs, field priority

**Inputs (read-only, never modified):** `/input/case.json` (case_id, required_fields, output_contract, optionally searches/questions/recovery/layout), `/input/task.md`, and the actual material files under `/input`. PDFs are read as real PDFs (no pre-extracted text layer); with no text layer or no `pdftotext` they are registered as `content_unreadable`, never fabricated.

**Field priority (adjudication):** `admin_note > companion_table > content > filename > agent_inference`; same-priority conflicts resolve by confidence then evidence string; losing candidates are kept in `conflicts`. Candidates with `file="*"` are library-wide defaults: applied only where a (file, field) has no candidate, confidence ×0.9. A field that cannot be extracted is `null` plus an uncertainty note — never guessed.

**Outputs under /app/output:** `result.json` (case_id + all output_contract fields + status/sources/uncertainty/change_records), `library/` (organized tree), `manifest.json` + `manifest.csv` (per-file fields with per-field `__source` provenance), `duplicates.json` (content-hash groups), `versions.json` (superseded_by chains + diff summaries), `provenance.jsonl` (per-field ledger), `field_coverage_report.md`, plus `search_results.json` and `recovery_log.json`/`recovery_log.jsonl` when the case asks for search/recovery.

## 4. Exceptions (never silent, never crash)

| Situation | Handling |
| --- | --- |
| Field conflict from multiple sources | adjudicated by priority; all losing evidence kept in `conflicts` |
| Unreadable / permission-denied file | registered `readable=false` + reason; counted in uncertainty |
| Bad zip/tar | registered in scan_summary.archives; single bad member does not abort the archive |
| Empty directory | registered in scan_summary.empty_dirs + uncertainty |
| PDF with no text layer / no pdftotext | registered `content_unreadable` (status=unreadable + reason), no fabricated content |
| Companion row matches nothing | registered in `companion_unmatched.jsonl` + uncertainty |
| Alias side maps to several different-hash files | recorded as `ambiguous` in the caller's output; never guessed |
| Copied file sha256 differs from source | `hash_mismatch` appended to the manifest entry's errors and visible in finalize's uncertainty channel |
| Missing field | `null` + uncertainty note; coverage report counts it; never guessed |
| Single file / single step failure | isolated by try/except, logged, pipeline continues; non-zero step → `status=partial` |

## 5. Out of scope

- No full-text semantic understanding or literature review.
- `/input` is read-only; files are copied into `library/`, never moved or renamed.
- No fabricated values to fill required fields; `agent_inference` requires visible evidence and stays lowest priority.
- Binary formats without a parser (docx/xlsx/images) are not content-guessed; only filename/companion/admin-note sources are trusted.