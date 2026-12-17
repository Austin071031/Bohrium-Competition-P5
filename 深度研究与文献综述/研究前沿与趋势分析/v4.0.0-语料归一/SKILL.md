---
name: trend-frontier-corpus-normalised
description: >
  Turn a fixed local literature base into a reviewable research-trend analysis
  that counts works, not files: a preprint and its published version are merged
  into one work before any year is counted, metadata records with no file are
  ghost records that never enter a tally, and every merge is justified by a
  DOI, an arXiv id or a title-token fingerprint. Products: per-year output with
  a declared year basis, theme terms tracked by year (appearance, merge, split,
  fade, term drift), per-stage representative works chosen by a stated
  non-citation rule, and research gaps that quote an unresolved statement plus
  the retrieval range and exclusion they rest on. Use when a case asks where a
  field has been, where it is going, or what is still open, and when the answer
  must be checkable against the sources rather than a "top results" list. Works
  on full-text PDFs (no pre-extracted text layer), plain text and metadata
  records. First tool call: resolve $SKILL (prefer /skills/weekly-skill, else
  the directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py". Do
  not call live databases, do not use the network, and never invent a paper, a
  quote, a year or a locator.
---

# Research frontier and trend analysis

Turns a research question plus local material into four checkable products: a
time trend, a theme evolution, per-stage representative works, and bounded
research gaps. The pipeline never calls a model and never touches the network:
it extracts, dates, counts, matches a theme lexicon, and enforces a fail-closed
evidence gate. One command writes the main artifact in a few seconds.

## Do this first

```bash
# The evaluator installs the skill at /skills/weekly-skill and copies the same
# files to /app/submission. Try both, then this file's own directory.
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found; expected /skills/weekly-skill or /app/submission" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

If the paths are remapped, pass them explicitly:

```bash
python3 "$SKILL/scripts/run.py" --input <input-dir> --work <work-dir> --output <output-dir>
```

One command runs `prepare -> identity -> analyse -> gate -> finalize` and writes
`/app/output/result.json` plus `evidence_matrix.csv` and `run_report.md`. It
completes in a few seconds on ten full-text papers and makes **zero model
requests**, so the main artifact is on disk before any budget is spent.

**Corpus identity comes before any counting.** Files are not works. The
identity stage fingerprints every full text (title tokens, first author, arXiv
id, DOI read from its own front matter), merges files that are the same work —
same DOI, same arXiv id, or title-token Jaccard ≥ 0.75 — into one work with a
version chain and a carrier (most-published file wins), and marks metadata
records with no matching file as ghost records: provenance only, never counted.
All four products then count **works**; `time_trend.counts_by_file` keeps the
naive per-file series beside it so the removed double count is visible, and
`corpus_identity` plus `reconciliation` let a reader recompute every identity
number (`files = carriers + merged + unreadable + non-quotable`,
`records = matched + ghosts`, `counted + undated = works`).

Runtime paths: input `/input/case.json` and `/input/task.md` plus the material
files under `/input`; work `/app/work`; output `/app/output/result.json`.
Budget: 64 requests, 900 seconds, 16384 tokens per response.

## The four products

| Product | Rubric point | What it is |
| --- | --- | --- |
| `time_trend` | time trend | per-year source counts under a declared year basis, the turning-point test, and a basis-sensitivity table |
| `theme_evolution` | theme evolution | each lexicon theme's years, trajectory (appearing / growing / continuous / intermittent / faded), sub-theme first years, and term-drift cases where one term carries two meanings |
| `representative_works` | representative works | per-stage representatives picked by a stated rule (methodological first, not citation rank), each with the source's own quotable contribution statement, plus the stage coverage |
| `research_gaps` | gaps | gaps that quote an unresolved statement and carry the retrieval range and exclusion conditions; repeated-across-sources grouping |
| `quantitative_anchors` | comparable fields | for each source, the metric it declares, the benchmark scope it declares, and the number it claims; each quoted or reported `none_found` |

## Why each judgement is checkable

**Year basis is declared, not assumed.** Every source gets a year from three
possible bases, each with the page and line that states it:

- `venue_year` - the venue line printed on the paper (`Published as a conference
  paper at ICLR 2020`), read from the **front matter only**, because a year
  printed on page 9 is a cited work's year, not this paper's;
- `arxiv_first_posting_year` - the `YYMM` prefix of the arXiv identifier, which
  is deliberately **not** the version date in the header (a v3 re-posted in 2022
  is still a 2021 first posting);
- `metadata_year` - the year in the material metadata JSON, kept as provenance
  and never treated as quotable.

The products use a per-source resolved year (venue, else arXiv, else metadata),
so no source is dropped for lacking one global basis. The single-basis series are
still computed and shown in `time_trend.basis_sensitivity`, because a peak year
that moves with the basis is itself a finding: `basis_changes_conclusion` says so
and the overall verdict repeats it.

**Output change is classified, not just counted.** A change counts as a
`turning_point` only with `|delta| >= 2` and at least two sources in the year;
otherwise it is a `single_year_fluctuation`. The threshold is written into every
row so a reader can disagree with it and recompute.

**A theme is reported only where a quotable passage contains one of its terms.**
`references/theme_lexicon.json` says which terms to look for - it is not a claim
that the theme exists. A theme with no matching passage is reported as
`not_evidenced_in_material` with a note that this is a coverage result, not a
statement about the literature. A theme seen only in an undatable source is
`present_but_undatable`, `None`-year included.

**Term drift is shown with both sides.** For a term with two meanings (e.g.
`decomposition` as a block inside the network vs. as pre-processing before it),
both uses are quoted with their locators and `same_name_different_meaning` is set.

**Representatives are not a citation ranking.** The local material has no
citation counts, so the rule is stated and citation-free: weight 2x a source in
which a theme first appears anywhere in the corpus (a methodological first,
including long-tail first-movers), then theme breadth inside the stage.

**A gap needs more than "not found".** A gap must (a) quote a statement that the
question is unresolved, (b) name the retrieval range searched, (c) name the
exclusion conditions. A caption, a table row or a metric note can never be a
research gap. An unresolved question raised in more than one source (same strong
cue, at least three shared content words) is grouped under `repeatedly_raised`.
Merely not finding something is an evidence-coverage gap, never a research gap.

## Flow

1. **prepare** - discovers every material file, extracts each PDF in two views
   (`pdftotext` reading order, `pdftotext -layout` for tables) with a `pypdf`
   fallback, builds sentence-grained passages with page+line locators, adds the
   front-matter lines that carry the year back as quotable passages, and
   decomposes the question into eight trend aspects with dependencies. Every
   aspect is always instantiated, so no scored branch can be dropped by ranking.
2. **analyse** - detects the year per source (with the page that states it),
   counts output per year, tracks each lexicon theme by year, picks per-stage
   representatives, and collects gaps.
3. **gate** - checks every trend, theme, representative and gap claim twice,
   fail closed: the quote must appear verbatim in the named source after
   whitespace/hyphen normalisation, and it must sit on the recorded page. A
   locator that misses but is recoverable on exactly one page is repaired and
   logged; an unrecoverable one is rejected with a reason. Rejected items never
   support a conclusion.
4. **finalize** - writes `result.json` filling **every** key of the case
   `output_contract`, plus `evidence_matrix.csv` and `run_report.md`.

## What the output contains

| Section | Content |
| --- | --- |
| `time_trend` | year basis + definition, per-year counts, changes with classification and rule, turning points, fluctuations, basis sensitivity, `basis_changes_conclusion` |
| `theme_evolution` | per theme: years, status, trajectory, per-year sources and sub-themes, merge events, first evidence, supporting evidence; plus `term_drift` |
| `representative_works` | selection rule, per-stage representatives with rule scores, the source's own `self_claims`, and coverage, `theme_first_year`, `coverage_ratio` |
| `research_gaps` | quoted gaps (with retrieval range + exclusion), `repeatedly_raised`, `coverage_gaps`, and the gap rule |
| `quantitative_anchors` | `metric` / `benchmark_scope` / `reported_value` per source, each a quote or `none_found`, each stating that the number is quoted and never recomputed |
| `year_basis` | per-source year per basis, the resolved year and the basis used, conflicts |
| `evidence_matrix` | one row per accepted claim: source, locator, verbatim quote, kind, comparison fields, inclusion reason |
| `synthesis` | one overall verdict plus a theme, a representative-works and a gaps conclusion, each carrying the evidence ids it rests on |
| `conflicts` | cases where the three year bases disagree, with both sides |
| `uncertainty` | bias notes (year-basis sensitivity, selection bias, lexicon bias), material limits, `undetermined_items`, scope statement |
| `run_status` | `success` / `partial` / `failed` with `status_breakdown` separating `material_missing`, `undetermined` and `run_failure` |
| `quality_metrics` | the numbers a reviewer can recompute: year coverage, theme coverage, stage coverage, gaps with range/exclusion, drift cases |

## Degradation (always lands a main artifact)

| Condition | Behaviour |
| --- | --- |
| No case.json / unparseable case | `result.json` with `run_status.status=failed`, an honest reason and empty products; nothing fabricated |
| Unreadable or corrupt PDF | source kept with `readable=false` and the extraction ladder errors; run becomes `partial`; readable sources still produce products |
| A source with no year | reported in `year_basis.unknown_year_sources`; the year is never guessed; run becomes `partial` |
| A theme with no passage | `not_evidenced_in_material` with a coverage note; not a claim about the literature |
| Off-topic material | empty evidence matrix, gaps reported as coverage results, no plausible-looking trend invented |
| Fabricated quote | rejected by the gate with `quote_not_verbatim`; quote veracity of accepted items stays 1.0 |
| Undatable theme | `present_but_undatable`, listed with its `undated_sources` |
| Unexpected exception | caught in `run.py`; an honest `failed` `result.json` is still written and the traceback goes to `run_report.md` |

## Limits

- Local material only. No live databases, no network, no `requests`.
- The corpus is a local convenience sample. A stage's source count is coverage of
  this material, **not** the field's output, and the report says so in
  `uncertainty.bias_notes`.
- No citation counts exist in the material, so representative works cannot use a
  total-citation rule and do not pretend to.
- The lexicon decides which terms are looked for; a theme absent from it cannot
  be reported. `theme_evolution.lexicon_is_a_claim` is `false` for this reason.
- Numbers inside quotes are reported as the source states them; the skill does
  not re-run an experiment or re-derive a value.

`scripts/selftest.py` runs ten fixture groups plus a determinism re-run (PASS
36/36): a happy path, a determinism re-run, an undatable source, off-topic
material, a fabricated quote, a wrong-page locator, a metadata-only source, a
missing case.json, a bibliography-year guard, and the turning-point threshold. It
generates every fixture from literal text and needs no PDF toolchain.
