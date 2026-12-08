# Verdict rules

## The four values

| Verdict | Definition | Required evidence |
| --- | --- | --- |
| `supported` | The source explicitly reports the claim's object, direction, magnitude and conditions, and the claim stays inside all four. | Claim quote and source quote at a resolvable locator. |
| `partially_supported` | The direction matches, but at least one of object, scope, magnitude or condition exceeds the source. | `support_gap` names the exceeded dimension. |
| `unsupported` | The source reports the opposite result, or does not address the claim at all while its full text is available. | Source passage showing contradiction or irrelevance. |
| `undetermined` | The source is not in the input, cannot be parsed, has a version conflict, or the citation is ambiguous. | `support_gap` names the missing evidence class. |

`undetermined` is not a clean bill of health and is not a finding of error. It
is an explicit limit. A citation entry alone can never produce `supported`:
the reviewer must reach the cited passage itself.

## Decision sequence for one cited sentence

1. Split the sentence at semicolons and contrastive conjunctions. Each clause
   gets its own object, direction, magnitude and condition.
2. Bind every marker to a reference entry. If binding is orphaned, ambiguous
   or the entry is uncited, record B1 before judging support.
3. Locate the cited source inside the input. If it is absent, stop at
   `undetermined` with `source_not_in_input`.
4. Quote the smallest source passage that contains the relevant result.
5. Compare all four dimensions. Any excess is `partially_supported`; a
   contradiction or total irrelevance is `unsupported`.
6. If the sentence cites a review for an original-study claim, use B5
   (`citation_chain`) even when the review's summary agrees.
7. If the paraphrase changes the direction, population, number or certainty,
   also record B6 (`quote_drift`).

## Overreach types

| Type | Discriminating question | Example |
| --- | --- | --- |
| Population extrapolation | Does the source study the same population, species, age or setting? | Mouse tumour shrinkage is written as a human treatment effect. |
| Causal escalation | Does the source identify a cause, or only an association? | "Remote work increased output" from a cross-sectional correlation. |
| Magnitude inflation | Does the source report the same effect size and unit? | "23% higher" when the source reports an 8% difference. |
| Certainty upgrade | Does the source say "associated" while the claim says "proven" or "established"? | "The findings establish" from one observational sample. |
| Condition stripping | Does the claim drop a dose, duration, subgroup or boundary condition? | A effect seen only at 40 mg is stated for the drug generally. |
| Version drift | Is the cited version a preprint, correction or retraction whose conclusion changed? | A preprint's positive result is cited after the published version reversed it. |

Two related types are not overreach but belong in the same family:

- `citation_chain`: a review is cited as if it were the original experiment.
- `quote_drift`: the paraphrase changes the source sentence's meaning even
  though the topic and direction look similar.

## Calibration lines

1. **Abstract-level source supports only abstract-level claims.** An abstract
   that says "associated with" cannot support a specific subgroup hazard ratio.
2. **Animal, in-vitro and single-case evidence does not support population
   claims.** State the mismatch in `support_gap` rather than calling the source
   false.
3. **Correlation does not support causation.** Direction and significance do
   not turn an observational design into an experiment.
4. **A preprint does not support "established" or "confirmed".** Use
   `partially_supported` for the empirical direction if the result is otherwise
   inside the source, and `support_gap: version_status`; use `undetermined`
   when the version cannot be resolved from the input.

## Worked examples

- Claim: "Treatment reduced mortality by 30% [4]." Source: "Mortality was 8%
  lower in the treatment arm (95% CI 2% to 14%)." Verdict:
  `partially_supported`; gap `magnitude`; severity `major`.
- Claim: "The intervention causes lasting improvement [5]." Source: "At 12
  weeks, the intervention group had a higher mean score; the study was not
  randomised." Verdict: `partially_supported`; gap `causal`; severity `major`.
- Claim: "The result matches every prior study [6]." Only the reference entry
  is present. Verdict: `undetermined`; gap `source_not_in_input`; severity
  `minor` if the sentence is peripheral, `major` if it carries the conclusion.
- Claim: "The sample was 120 [1]." Results table reports 96 analysed. This is
  not a citation-support problem; use A2 `number_inconsistency`.
