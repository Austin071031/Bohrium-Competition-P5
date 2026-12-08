# Statistical recomputation — R1 to R14

`recompute.py` performs arithmetic only. It reads `stat_facts.json`, checks each
quote against its locator, and writes `recompute.json`. It never writes a defect
class, a severity, or a sentence such as "the conclusion fails".

## Fact contract

Each fact has `fact_id`, `kind`, `values`, `reported_as`, `role`, `locator`,
`quote`, `table`, `duplicate_of`, `note`. Numbers are copied exactly as printed;
`reported_as` preserves the original formatting. Missing inputs stay `null` and
are never borrowed from a neighbouring paragraph.

`role` is `primary` only for the stated main comparison, `secondary` for other
prespecified analyses, `descriptive` for baseline and flow tables.

## Quote gate

Before any arithmetic, the quote must appear inside the locator range after
folding whitespace, NFKC-normalising punctuation and removing soft hyphens. A
fact that fails is listed in `quote_unverified` and excluded from recomputation;
the model fixes the locator, not the number.

## R-table

| ID | Recompute | Inputs | Tolerance | If input is missing |
| --- | --- | --- | --- | --- |
| R1 | n conservation: enrolled − excluded − lost − not analysed = analysed; multi-stage flows add segment by segment; table n equals abstract n | enrolled, excluded, lost, analysed | 0 | `indeterminate`, list the missing segment |
| R2 | percentage: 100 × k/n falls in the rounding interval of the reported %; component percentages sum to ≤ 100; the base is stated | k, n, percent | half a unit in the last printed digit | `indeterminate` |
| R3 | table sum: row totals, column totals, N column, stratum subtotals | cell values, reported total | 0 | `indeterminate` |
| R4 | interval centre: linear scale mean of bounds equals the estimate; ratio measures are centred on the log scale | estimate, CI low, CI high | half a unit in the last printed digit | `indeterminate` |
| R5 | CI to SE: SE = (U − L) / (2 × 1.959964); compare with reported SE or SD/√n | CI, n, SE or SD | half a unit and relative 1% | `indeterminate` |
| R6 | SD/SE: SE = SD/√n; an unlabelled error bar is `unspecified`, not an error | SD, n, SE | half a unit | `unspecified` |
| R7 | statistic to p: t, χ², F and z two-sided using df | statistic, df, p | half a unit in the last printed p digit and relative 5% | `indeterminate`, name the missing field |
| R8 | df rule: two-sample t n₁+n₂−2; paired t n−1; χ² (r−1)(c−1); one-way F (k−1, N−k); regression n−k−1 | test, group sizes or table shape | 0 | `indeterminate` |
| R9 | direction: CI excludes the null iff p < alpha; "significant" agrees with both | p, CI, estimate, alpha, null | 0 | `indeterminate`; assume alpha 0.05 but record it |
| R10 | 2×2 effect: OR, RR, RD, χ² uncorrected and Yates; Fisher advice when expected counts < 5 | a, b, c, d | half a unit | `indeterminate` |
| R11 | proportion and fraction: reported proportion equals k/n and keeps the same denominator across locations | k, n, proportion | half a unit | `indeterminate` |
| R12 | sample size: two means n = 2(z₁₋α/₂+z₁₋β)²σ²/δ²; two proportions with pooled proportion; compare with reported n; check attrition inflation | effect, σ or p₁/p₂, alpha, power, n | ≤ 10% | `indeterminate`, name what is missing |
| R13 | achieved power from observed effect and n; always `post_hoc: true`; descriptive only | effect, n, alpha | none | `indeterminate` |
| R14 | format: `p = 0.000`; p and statistic digit mismatch; CI and estimate digit mismatch; unit/dimension mixing | raw text | 0 | — |

## Status vocabulary

- `consistent`: the reported and recomputed values agree inside tolerance.
- `inconsistent`: they disagree outside tolerance; only this status may support
  `defect_class: error`.
- `indeterminate`: an input needed for the rule is absent. It supports
  `insufficient` plus `needs_review`, never `error`.
- `unspecified`: the quantity exists but its label is missing (for example an
  error bar that is neither SD nor SE). It supports `insufficient` or
  `suggestion`.

## Three prohibitions

1. Post-hoc power (R13) must never be used to declare the sample too small. It
   can support `insufficient` or `minor`, because the observed effect is biased.
2. Rounding differences, an unlabelled SD/SE bar, and inconsistent unit spelling
   are not errors. Use `consistent`/`unspecified` and, at most, a suggestion.
3. The script does not decide whether a conclusion stands. It prints numbers;
   the model assigns `defect_class`, `severity` and `impact`.

## Worked checks

- t(58) = 2.21 → two-sided p = 0.0311. A reported p = 0.048 differs by 0.0169,
  far outside ±0.0005, so R7 is `inconsistent`.
- Enrolled 120, excluded 10, lost 8, analysed 100 → expected 102, delta 2, R1
  `inconsistent`.
- Rows 12 + 18 + 20 = 50 against a printed total of 52 → R3 `inconsistent`.
- A t statistic with no df → R7 `indeterminate`, `missing: ["df"]`.
- OR with CI [1.10, 1.60] and estimate 1.33 → log-scale centre 1.327, consistent.

## Duplicate handling

The same number in abstract, text and table is three facts joined by
`duplicate_of`; consistency checks compare the duplicates rather than trusting
one location.

`recompute.json` keeps `case_id`, `facts_total`, `quote_unverified` and a sorted
`checks` array. `finalize_result.py` copies that array into
`evidence.recompute` without editing it.
