---
name: trend-frontier-dossier
description: Evidence-gated research-frontier and trend dossier. Deterministic scripts resolve sources, extract page-level provenance and recompute all statistics; the calling agent supplies the semantic judgment (themes, term drift, representatives, gaps, conflicts) as typed claims that are rejected unless each quote is verbatim on the cited page. Works on PDF or text material with zero model calls in the scripts.
---

# Trend Frontier Dossier

Produce the four trend products asked by a *research frontier & trend analysis* task —
`time_trend`, `theme_evolution`, `representative_works`, `research_gaps` — plus an
evidence matrix, conflicts, synthesis, uncertainty and honest run status — as one
`result.json` that obeys the case `output_contract`.

**Split of labour (the whole point of this skill):**

- **Scripts do the hard, verifiable part** — resolve sources, extract per-page text,
  date every source from three bases with page locators, recompute all counts, validate
  every quote verbatim against the page it cites, reject unproven claims, and write the
  result. Zero model calls, no network.
- **The agent does the judgment part** — read the compact digest (`work/digest.json`,
  ~9k tokens for 9 papers) and write `work/annotations.json`: themes, term drift,
  representative works, gaps, conflicts, synthesis. Each claim carries a verbatim quote,
  a source and a page. The gate then accepts or rejects it.

A rejected claim is never silently dropped: it is listed in `uncertainty.rejected_claims`
with its reason. If no annotation file exists, the pipeline still writes a complete,
honest result from verbatim-provable claims only (`auto_fallback`, whose limits are
stated in `run_status`). A partial result is normal and is labelled.

## Run contract (Harbor / sandbox)

- Skill is installed under `/skills/weekly-skill` (fallbacks: `/app/submission`, the
  script directory). Input is `/input/case.json` + `/input/task.md` + material under
  `/input/**`. Work under `/app/work`; outputs under `/app/output`.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response. No network, no live
  databases, no pre-extracted answer layer. PDF text is read from the actual PDF.
- Output files: `/app/output/result.json` (all `output_contract` keys + `case_id`),
  `dossier.md`, `evidence_matrix.csv`. Full dossier also in `result.json`.
- Packaging limits: ≤50 UTF-8 text files, ≤500 KB each, ≤2 MB total, no symlinks.

## Usage

One command, two modes:

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }

# 1) prepare: resolve sources, extract page text, write the compact digest
python3 "$SKILL/scripts/run.py" --prep

# 2) agent step: read /app/work/digest.json (and anchors.json), write
#    /app/work/annotations.json using ONLY verbatim quotes copied from the digest
#    or from the source pages. See references/ANNOTATION_SCHEMA.md.

# 3) finalize: validate quotes, recompute all stats, write /app/output/result.json
python3 "$SKILL/scripts/run.py"
```

Paths can be overridden with `--input DIR --work DIR --output DIR`. Without step 2 the
pipeline still runs and writes a complete `auto_fallback` result.

## What the agent writes (`work/annotations.json`)

Every evidence object is `{"source": "<source_id or file>", "page": <int>, "quote": "<verbatim>"}`.
A quote is admitted only if it is a verbatim substring (whitespace/ligature-normalised) of
the cited page of the cited source; a quote that is only on another page has its locator
repaired *and the repair is recorded* (`repaired: true`); a quote that is not in the source
at all is rejected.

| Key | Required content |
| --- | --- |
| `themes[]` | `name`, `definition`, `status`, `evidence[]` (at least one valid quote) |
| `term_drift[]` | `term`, `sense_a` and `sense_b` each with `meaning` + source/page/quote |
| `representative_works[]` | `source`, `page`, `quote`, `stage`, `rule` (method-first, not citation order) |
| `research_gaps[]` | `statement`, `source`, `page`, `quote`, `retrieval_range`, `exclusion`, optional `repeated_in` |
| `conflicts[]` | `topic`, `status`, `strength`, `scope`, `side_a` and `side_b` each with claim + source/page/quote |
| `synthesis[]` | `conclusion` + `evidence[]` (at least one valid quote) |
| `time_trend.year_basis` | `resolved` (default) or one basis name to prefer |

Rules the gate enforces:

- A gap **must** state `retrieval_range` and `exclusion`; "not found" is not a gap.
- A term drift needs two verbatim senses; same-name-different-meaning is flagged when
  both senses cite the same source.
- An annotation whose evidence is rejected is itself rejected and recorded.
- Statistics are **never** taken from annotations: per-year counts, peaks and turning
  points are recomputed from the resolved sources' year keys. `counts_by_basis` shows all
  bases side by side; if the peak changes with the basis, `basis_changes_conclusion` is
  true and a conflict note is added.
- Years per source: venue year (pages 1–2 header), else metadata year, else arXiv
  first-posting YYMM (page 1). All three are stored per source with page locators.

## Output map

`result.json` keys (contract keys are always present even when null):

- `time_trend` — `year_basis`, `counts`, `counts_by_basis`, `peaks_by_basis`,
  `basis_changes_conclusion`, `changes[]` (delta + turning-point classification:
  `|delta| >= 2` and later year `>= 2`), `turning_points`, `fluctuations`, `source_years`.
- `theme_evolution` — `themes[]`, `terms_per_year`, `term_drift[]`.
- `representative_works` — `stages[]` with rule + quote, `stage_coverage`, `coverage_ratio`.
- `research_gaps` — `quoted_gaps[]` with range + exclusion.
- `evidence_matrix[]` — `evidence_id`, `supports`, `sid`, `file`, `page`, `quote`,
  `repaired`, `comparison_fields`, `inclusion_reason`.
- `conflicts[]`, `synthesis[]`, `sources[]`, `quantitative_anchors`.
- `uncertainty` — `conflicts`, `rejected_claims`, `undetermined`, `annotation_mode`,
  `scope_statement`, `bias_notes`.
- `run_status` — `status` (`success` | `partial`), `limits[]`, `status_breakdown`
  (separates `material_missing`, `undetermined`, `run_failure`), `partial_supports`.
- `change_records[]` — what each stage did (resolve / digest / annotate / gate counts).

## Failure handling

- **Missing material** → listed in `run_status.status_breakdown.material_missing` and
  `limits`; the rest of the corpus is still analysed.
- **Unreadable PDF** (no text layer, no tool) → the file is listed, never guessed;
  `pdftotext` reading order → `pdftotext -layout` → optional `pypdf` → reported unreadable.
- **Broken or missing `case.json`** → does not crash; envelope note recorded in
  `status_breakdown.run_failure`, defaults used, result still written.
- **No annotations / unreadable annotations** → `auto_fallback`: only verbatim claims from
  the paper text (claims, gap candidates, generic term hits), limits stated. The fallback
  does not fabricate term drift or a curated synthesis.
- **Ambiguous year / conflicting bases** → all bases kept, conflict note written, peak
  change flagged, no silent pick.
- **Rejected claims** → `uncertainty.rejected_claims` with reason; accepted claims stand
  and `run_status.partial_supports` states exactly what a partial result still supports.

## References & self-check

- `references/ANNOTATION_SCHEMA.md` — full annotation schema with a working example.
- `references/FAILURE_MODES.md` — each failure, its detection and the recorded field.
- `references/METHOD.md` — year bases, turning-point rule, quote gate, recomputation.
- `scripts/selfcheck.py` — 38 assert-based checks (quote gate, locator repair, year traps,
  empty/broken input, determinism, auto fallback, synthetic end-to-end).

```bash
python3 "$SKILL/scripts/selfcheck.py"   # prints SELFCHECK PASS N/N
```

## Synthetic example

`examples/synthetic/` is a **synthetic** 3-paper corpus with `case.json`, `materials/`
and an `annotations.json` showing every annotation kind. It is marked synthetic and is not
a formal case result. Run:

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/tfd-w --output /tmp/tfd-o
```
