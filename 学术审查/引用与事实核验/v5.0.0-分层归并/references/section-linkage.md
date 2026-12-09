# Citation binding and cross-section linkage

Four comparisons are mandatory. Each has a detector in `prepare_case.py` and a
state in `coverage.linkage`. A clean comparison still needs a `checked_clean`
entry with a locator.

## CIT-01 / CIT-02 — Citation support and overreach

**Source:** a sentence that cites another work, plus the cited passage when it is
in the input.

**Comparator:** the strength and direction of the citing sentence against the
strength and direction of the source passage.

**States:** `supported` when the source states at least the citing sentence;
`partially_supported` when the source is weaker or narrower; `unsupported` when
the source states the opposite; `undetermined` when the source is not in the
input.

**Severity:** a direction reversal on the main result is `critical`; a
two-step strength inflation is `major`; a one-step inflation is `minor`.

**Guard:** if the cited source is not in the input, do not call the citation
unsupported. Write `to_recheck` with `access: not_in_input`, empty quote and
`support_gap` containing `source_not_in_input`.

## CIT-03 / CIT-04 / CIT-05 — Citation binding

**Source:** every citation marker in the text and every entry in the reference
list.

**Detector:** `bind_citations` in `prepare_case.py`. It binds `[n]` and
`Author et al. (year)` markers to reference entries.

**Report when:** a marker has no matching entry (`CIT-03`, orphan); an entry is
never cited (`CIT-04`, uncited); a marker matches two entries with the same author
and year (`CIT-05`, ambiguous).

**Guard:** an orphan marker is bound to a location, not to a claimed source.
A binding-only finding needs no citation object; its `quote` is the citing
sentence when the marker sits inside one.

## LNK-01 — Promise to delivery

**Source:** abstract and introduction sentences that announce an aim, question,
analysis or hypothesis.

**Delivery search:** methods, results, supplementary material and table/figure
captions. The discussion alone is not delivery.

**States:** `delivered` (a located method or result answers the promise),
`partial` (some announced analyses delivered, others not), `not_delivered` (all
locations searched, no delivery).

**Severity:** a missing core analysis named in the research question is
`critical`; a secondary announced analysis is `major`; a wording-level promise is
`minor`.

**Guard:** "the discussion does not mention it" is not proof of non-delivery.
Record the search span in `basis` and set `counter_evidence_checked: true` only
after methods, results and supplements were searched.

## NUM-01 — Same quantity across sections

**Source:** the same value with the same unit, or the same named quantity
(sample size, percentage, p value, CI, dose) in two sections.

**Comparator:** denominator, subgroup, time point and rounding rule. Only after
the口径 (denominator/time point) is confirmed equal can a difference be called a
contradiction.

**States:** equal -> `checked`; different under the same口径 -> `issue`; different
under different口径 -> `to_recheck` with the missing口径 named; one value only ->
`not_applicable`.

**Severity:** a same-口径 inconsistency in a number that supports the main result
is `major`; a secondary descriptive number is `minor`; a different denominator or
time point is not a finding.
