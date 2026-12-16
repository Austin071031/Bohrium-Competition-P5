# Method

## Year bases (per source, page locators kept)

1. `venue_year` — a year on the same short header line (<= 90 chars, <= 14 words, first
   two pages) as a venue word. arXiv stamp lines (`arXiv:YYMM.NNNNN ... 28 Mar 2021`) are
   excluded: the YYMM is an identifier, the stamp date is the arXiv posting date. The year
   must sit within 40 characters of the venue word; long prose lines are ignored.
2. `metadata_year` — the `year` field of the record for the source (from `case.records` or
   a metadata JSON under the material tree; wrapped envelopes are unwrapped).
3. `arxiv_first_posting_year` — `YYMM` in an `arXiv:` id on pages 1–2 (>= 90 -> 19xx).

Resolved order: venue -> metadata -> arXiv (the order the task's own year basis names).
All available bases are stored; `counts_by_basis` holds one series per basis plus
`resolved`. A peak that depends on the basis sets `basis_changes_conclusion = true`.

## Turning point rule

Between consecutive years with counts: `delta = count(b) - count(a)`. It is a
`turning_point` when `|delta| >= 2` and the later year has at least 2 works; otherwise it
is a `single_year_fluctuation`. The rule is written next to each change.

## Quote gate (fail-closed)

`norm()` folds NFKC, ligatures, dashes, joins hyphenated line breaks and collapses
whitespace. A quote is accepted iff its normalised form is a substring of the cited page's
normalised text (length >= 8). If not on the cited page but uniquely on one other page of
the same source, the locator is repaired and `repaired: true` is stored. Otherwise the
claim is rejected and recorded. The same gate applies to themes, drift, representatives,
gaps, conflict sides and synthesis conclusions.

## Recomputation, not trust

Nothing numeric is read from the agent annotations: per-year counts, peaks, changes and
turning points are computed from the resolved source year keys; theme years are computed
from the years of the evidence sources of each accepted theme; stage coverage is computed
from the covered stage years. `quantitative_anchors` lists verbatim metric/value sentences
per source with their page so the agent can cite them.

## Representative selection

Citation counts are unavailable in the material. The rule is method-first: the source that
first proposed the stage's method in this local corpus, with the source's own contribution
sentence as the verbatim quote. The rule is stated in `representative_works.selection_rule`
and repeated on each stage row.

## Gap admissibility

A gap is admitted only with a verbatim unresolved statement + an explicit retrieval range
(the local corpus and size) + exclusion conditions (what is not counted as a gap,
e.g. mere "not found"). `repeatedly_raised` is set when the statement's `repeated_in`
lists at least one source present in the resolved corpus.
