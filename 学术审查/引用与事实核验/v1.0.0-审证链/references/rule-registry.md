# Rule registry

Each rule states what it can decide, what it cannot decide, and the manual step
it saves. This is the authoritative ID list for `rule_id` in `result.json`.

| Rule | Check | Evidence required | Severity | Can decide | Cannot decide | Manual step saved |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | Prose number traceable to table/figure/appendix | Two locators and both values | minor-critical | Whether the reported number exists at the cited artefact | Whether the measurement itself is valid | Locating the table cell and comparing digits |
| A2 | Sample size / denominator consistency | Two or more locators | major-critical | Whether stated n values conflict | Which n is the true analysed sample without a flow diagram | Re-reading abstract, methods and results for n |
| A3 | Percentage base and sum | Percentage, denominator, parts | minor-major | Whether percentages are internally arithmetically possible | Whether the underlying category coding was correct | Recomputing percentages |
| A4 | Object identifier consistency | Two occurrences | minor-major | Whether species/dose/site/version strings differ | Whether the difference is a typo or a different experiment | Searching repeated identifiers |
| A5 | Publication status | Status signal and locator | major-critical | Whether the input supports preprint/corrected/retracted | Whether an external registry has newer status | Checking the input for notices |
| A6 | First/only/best boundary | Claim plus search boundary | minor-major | Whether a boundary is stated | Whether the search was actually exhaustive | Finding the boundary sentence |
| B1 | Citation binding | Marker and reference entry | minor-major | Orphan, ambiguous and uncited entries | Whether an orphan is a typo for another entry | Counting and matching markers |
| B2 | Four-value support verdict | Claim quote, source quote, four dimensions | minor-critical | Whether the cited passage supports the sentence | Whether the source study is methodologically sound | Opening the cited passage and comparing meaning |
| B3 | Overreach type | Exact exceeding noun/verb/number | minor-critical | Which dimension exceeds the source | Whether the source is the best available evidence | Naming the overreach dimension |
| B4 | Clause-level citation | Clause split and per-clause source | minor-major | Whether one clause is unsupported while another is supported | Whether the author intended a combined citation | Splitting a multi-citation sentence |
| B5 | Review-to-original chain | Review passage and original claim | major-critical | That a review is being used as an original study | Whether the review accurately summarised the original | Tracing the citation chain |
| B6 | Quote drift | Source sentence and paraphrase | minor-major | Whether the paraphrase changes direction/scope/certainty | Whether the change was intentional | Word-level comparison of paraphrase and source |
| C1 | Design supports causal verb | Design sentence and claim sentence | major-critical | Whether control/assignment/temporality are present | Whether unmeasured confounding exists | Checking design against causal wording |
| C2 | Randomisation, blinding, assumptions | Methods locator | minor-major | Whether a required design element is reported | Whether it was done but unreported | Scanning methods for design elements |
| C3 | Reproducibility elements | Software, version, parameters, code | suggestion-minor | Whether the minimum reproduction record is present | Whether the code actually runs | Checking methods and availability statement |
| C4 | Method metric matches result metric | Definition and result locator | minor-major | Whether the reported outcome is the defined outcome | Whether the measurement instrument is valid | Comparing definition with result |
| D1 | p value / CI / direction consistency | Full statistical sentence | major-critical | Whether the interval and p value contradict each other or the text | Whether the test assumptions hold | Re-reading the estimate, interval and p value together |
| D2 | Multiplicity and subgroup declaration | Analysis plan or test count | minor-major | Whether multiple comparisons are disclosed | Whether an undisclosed test was actually run | Counting reported tests and subgroups |
| D3 | Precision and unit consistency | Two occurrences of a quantity | minor | Whether digits or units conflict | Which precision is correct | Unit and significant-digit comparison |
| D4 | Missing data and changing n | n at each stage plus missing-data sentence | major-critical | Whether attrition or missingness is unexplained | Whether missingness is informative | Tracing n through the pipeline |
| D5 | Effect size vs significance wording | Estimate, interval, wording | minor-major | Whether "no effect" is claimed from a non-significant result | Whether the study was powered for equivalence | Rewriting the inferential sentence |
| E1 | Conclusion jump | Result sentence and conclusion | major-critical | Whether the conclusion adds an unstated step | Whether the step is supported by another paper | Mapping result to conclusion |
| E2 | Circular reasoning | The premise | major-critical | Whether the conclusion is assumed in the premise | Whether the circle is rhetorical or logical | Restating the argument chain |
| E3 | Sample-to-population generalisation | Sample description and population claim | minor-major | Whether the population claim exceeds the sample | Whether the sample is representative in the field | Comparing sample frame with claim scope |
| E4 | Comparative inference without comparison | Design and inference | major-critical | Whether a comparison group exists | Whether a historical comparison is adequate | Locating the comparator |
| E5 | Ignored contrary evidence | Omitted result or source passage | major-critical | Whether contrary evidence in the input is unaddressed | Whether external contrary evidence exists | Searching results and cited text for contradictions |
| F1 | Authorship / contribution | Statement locator or absence | suggestion-minor | Whether the statement is present and non-contradictory | Whether authorship order is deserved | Checking the front matter |
| F2 | Duplicate publication / text reuse | Two overlapping locators | major-critical | Whether the input shows substantial reuse | Whether there was a legitimate secondary publication | Comparing overlapping passages |
| F3 | Data / code availability | Statement locator or absence | suggestion-minor | Whether an availability statement exists | Whether the shared data are usable | Finding the statement |
| F4 | Ethics / consent | Statement locator or absence | minor-major | Whether approval/consent is reported | Whether the ethics committee actually approved | Finding the ethics section |
| F5 | Conflict / funding | Statement locator or absence | suggestion-minor | Whether disclosures exist | Whether an undisclosed conflict exists | Finding the disclosure |
| F6 | Image reuse | Figure identifiers and visible comparison | minor-critical | Whether two in-input images look duplicated | Whether an external image was reused | Comparing figure panels |

## Boundary notes

- The registry is deliberately type-level, not domain-level. It does not contain
  a list of "true" facts about a field; it contains checks on internal
  consistency and on the relation between a sentence and its cited passage.
- Severity ranges are guidance. The finding's `severity` is set by the actual
  consequence for the conclusion, using `severity-rules.md`.
- `A5` and `source-status.md` decide only what the input signals. External
  registry status is outside the evidence boundary and must be listed in
  `limits`.
- `B2` cannot be applied when the source text is absent. In that case use
  `undetermined` with `source_not_in_input`; do not use `B2` to assert that the
  source is wrong.
- `F6` is `undetermined` unless both images are present in the input; a caption
  alone is not an image comparison.
