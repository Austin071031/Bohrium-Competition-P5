# Method: how a trend claim becomes a checkable field

Every claim in `result.json` is produced by one of four derivations, and each
derivation writes the evidence it used into the same row. Nothing is asserted
from a summary or a label.

## 1. Year basis (feeds `time_trend`, `year_basis`)

Three bases are detected independently. Each candidate carries `page`, `line` and
the verbatim line that states it.

| Basis | Where read | Why there |
| --- | --- | --- |
| `venue_year` | front matter only (page <= 2) | `Published as a conference paper at ICLR 2020` is the paper's own year; a year on page 9 belongs to a cited work |
| `arxiv_first_posting_year` | front matter only (page <= 2) | the `YYMM` in `arXiv:2012.07436` is the first posting; the header date is the **version** date and a v3 re-posted in 2022 is still a 2021 posting |
| `metadata_year` | `materials/records.json`, matched by **file name** | provenance only; the record's own `source_id` numbering does not follow this run's extraction order |

Resolution: `venue_year` -> `arxiv_first_posting_year` -> `metadata_year`. The
basis actually used is written per source (`resolved_basis`), so no source is
dropped for lacking one global basis. The single-basis series are still computed
for the sensitivity table. If the peak year moves with the basis,
`basis_changes_conclusion` is `true` and the overall verdict repeats it.

Guards proven by fixtures: a bibliography line `arXiv:1904.10509` is not a
first-posting year; a `35th Conference ... (NeurIPS 2021)` line inside a paragraph
is not a venue line (the regex is anchored to line start).

## 2. Output change (`time_trend.changes`)

```
turning_point              |delta| >= 2 and at least 2 sources in the year
single_year_fluctuation    |delta| == 1
flat                       otherwise
```

The rule is repeated in every row. One paper cannot establish a shift in a
literature, so a one-source year is never a turning point.

## 3. Theme evolution (`theme_evolution`)

`references/theme_lexicon.json` supplies, per theme, a `core` term list and
`subs` (named sub-theme term lists). A theme is reported for a year only when a
passage of a source dated to that year contains a core or sub term.

Status is computed from the year span and the theme's evidence years:

| Status | Meaning |
| --- | --- |
| `appearing` | first evidenced in the last two years of the span |
| `growing` | evidenced in the late years, started later |
| `continuous` | evidenced from the first year and in at least `span - 1` years |
| `intermittent` | evidenced in the late years but with gaps, or started early and dropped years |
| `faded` | started before the last two years and has no evidence in them |
| `not_evidenced_in_material` | no passage anywhere contains a term for it (a coverage result, not a claim about the literature) |
| `present_but_undatable` | a term occurs only in a source with no datable year |

`term_drift` pairs a term with two meaning descriptions and two cue lists. When
both cue lists hit real passages, `same_name_different_meaning` is `true` and both
sides are quoted with locators.

## 4. Representative works (`representative_works`)

Stages are the resolved-year buckets. Within a stage, each source scores:

```
rule_score = 2 * (themes whose first corpus-wide appearance is in this source)
           + 1 * (themes present in this source within the stage)
```

The top `min(2, stage size)` sources are the representatives. Citation counts are
not available in the material and are not used; `selection_rule` says so in
words. The rule deliberately promotes long-tail first-movers over frequently
cited followers.

## 5. Research gaps (`research_gaps`)

Admission requires all three:

1. a verbatim quote containing a strong unresolved cue (`remains open`,
   `an open question`, `yet to be`, `unexplored`, `remains challenging`, ...);
   a weak cue (`future work`, `remains`) is admitted only together with a
   commitment phrase (`should`, `we leave`, `call for`, ...);
2. a named retrieval range (sources searched, years covered, source count);
3. named exclusion conditions (sources without a reported result, unreadable
   sources).

Never a gap: a caption, a table row, front matter, `we did not find`, a metric
note. Absence of a finding is recorded as `coverage_gaps`, never as a research
gap. A question is `repeatedly_raised` only when two sources share the strong cue
and at least three content words.

## 6. Gate

`scripts/gate.py` re-checks every collected item twice, fail closed:

- the quote, after NFKC/hyphen/whitespace normalisation, is a substring of the
  named source's text;
- it sits on the recorded page. A miss that is recoverable on exactly one page is
  repaired and logged (`locator_repaired`); otherwise the item is rejected with a
  reason and never supports a conclusion.

Because every product item is turned into a gate-able evidence row before the
products are written, a product can only cite an `evidence_id` the gate accepted.
`selftest.py` asserts `synthesis` evidence ids are a subset of the accepted
matrix.

## 7. Determinism

No wall-clock value, no random seed, no dict-ordering dependence, no network. Two
runs on the same input produce byte-identical `result.json`; the selftest asserts
it.
