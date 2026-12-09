# Cross-section linkage

Four comparisons are mandatory. Each has a detector in `prepare_case.py` and a
state in `coverage.linkage`. A clean comparison still needs a `checked_clean`
entry with a locator.

## LNK-01 — Promise to delivery

**Source:** abstract and introduction sentences that announce an aim, question,
analysis or hypothesis.

**Delivery search:** methods, results, supplementary material and table/figure
captions. The discussion alone is not delivery.

**States:** `delivered` (a located method or result answers the promise),
`partial` (some announced analyses delivered, others not), `not_delivered` (all
three locations searched, no delivery).

**Severity:** a missing core analysis named in the research question is
`critical`; a secondary announced analysis is `major`; a wording-level promise is
`minor`.

**Guard:** "the discussion does not mention it" is not proof of non-delivery.
Record the search span in `basis` and set `counter_evidence_checked: true` only
after methods, results and supplements were searched.

## SEC-01 — Abstract conclusion versus strongest body support

**Source:** the abstract's conclusion sentence and its strength level.

**Comparator:** the strongest body sentence that supports the same proposition,
plus its numeric result. Compare both strength (two ladder steps or more) and
direction.

**States:** `checked` when the abstract is at or below body strength; `issue` when
the abstract is stronger by two steps or the direction differs; `to_recheck` when
the body sentence or number is missing.

**Severity:** a direction reversal or a conclusion contradicted by the results is
`critical`; a two-step strength inflation is `major`; a one-step inflation is
`minor`; wording only is `suggestion`.

## SEC-02 — Methods metric versus results metric

**Source:** metric names declared in methods (primary endpoint, AUC, sensitivity,
odds ratio, mean difference, etc.).

**Comparator:** metric names actually reported in results and tables.

**Report when:** a declared primary metric is absent, or a different metric is
silently substituted for the conclusion.

**Guard:** a secondary metric may be reported as supportive; that is not a
substitution. Record both names and locators.

## FIG-01 — Text reference versus caption/cell

**Source:** a sentence that points to a figure or table ("Table 2 shows ...").

**Comparator:** the caption and the named cell. Check the direction, group label,
unit and count.

**Report when:** the text names a different group, direction, unit or number from
the caption/cell.

**Guard:** rounding is not a mismatch when the caption states the precision.
A cited table that is not in the input is `to_recheck`, not a fabricated error.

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
