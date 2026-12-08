# Severity rules

Severity asks one question: **would the conclusion or the evidential basis
change if this were fixed?** It is not a measure of how serious the prose
sounds, and it is not a count of how many sentences are affected.

| Severity | Trigger | Typical examples | Counterexample (do not use this level) |
| --- | --- | --- | --- |
| `critical` | The conclusion cannot stand, or the evidence source is invalid. | Retracted source carrying the main result; reported effect opposite to the source; main figure contradicts the text; fabricated or nonexistent source. | A missing data-availability statement. |
| `major` | A key claim exceeds the cited source, a key number has no source, sample size changes affect inference, or a statistical misuse changes the conclusion. | Observational source used for a causal main claim; 120 in abstract vs 96 analysed; p = 0.04 with a CI that includes zero. | A single imprecise attribution in a peripheral sentence. |
| `minor` | Attribution is imprecise, a locator is missing, or wording is stronger than the evidence but the conclusion survives. | "Significantly" for a descriptive difference; a secondary citation lacks a page. | A wholly unsupported central claim. |
| `suggestion` | Norm, format or readability issue that does not change the scientific conclusion. | Missing code-availability link; inconsistent reference punctuation; an undefined abbreviation. | A number that does not match its table; a retracted source. |

## Trigger table

| Condition | Minimum severity | Maximum severity |
| --- | --- | --- |
| Source is retracted, nonexistent or contradicts the main result | critical | critical |
| Main conclusion depends on a source not in the input | major | critical |
| Main causal claim from a non-causal design | major | critical |
| Sample size or denominator contradicts the main analysis | major | critical |
| p value and interval are incompatible, changing the inference | major | critical |
| Secondary claim is stronger than its source | minor | major |
| Citation exists but does not support a peripheral clause | minor | major |
| Missing data/code statement | suggestion | minor |
| Reference formatting or duplicate punctuation | suggestion | suggestion |

## Combination constraints

- `suggestion` is forbidden for `fact_mismatch`, `number_inconsistency`,
  `source_status`, `citation_overreach`, `citation_chain`, `p_ci_mismatch` and
  `statistical_inconsistency`.
- `critical` is reserved for the types in the trigger table's first row and for
  statistical or argument errors that reverse the conclusion. A missing
  control group is normally `major`, not automatically `critical`.
- Severity follows the specific sentence. The same type can be `major` in the
  abstract and `minor` in a limitation paragraph.
- If the source text is not in the input, severity describes the consequence of
  leaving the claim unverified, not the (unknown) source itself.
- Every `major` or `critical` finding must have
  `counter_evidence_checked: true`. If no counter-evidence search was done, the
  finding must be downgraded and the confidence set to `low`.

## Calibration examples

1. Abstract: "Remote work causally improves productivity by 23% [1]." Input
   contains an excerpt from [1] saying the design is observational and the
   study does not estimate a causal 23% increase. Severity `critical`: the main
   claim is opposite to the cited source.
2. Discussion: "The result is consistent with every prior study [2]." Only the
   reference entry is present. Severity `major` if it supports the paper's
   generality; `minor` if it is a closing courtesy sentence.
3. Results: "p = 0.04, 95% CI −0.02 to 0.31." The interval includes zero and
   the text calls the result significant. Severity `major` because the
   inferential statement changes.
4. No data-availability statement anywhere. Severity `suggestion` for a
   standard research article; `major` only if the task explicitly makes
   reproducibility the primary claim.
