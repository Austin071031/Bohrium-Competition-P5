# Audit protocol — five facets, six categories

This file is the checklist the running agent walks. Rules are numbered so every
finding can cite one. `facet` records where the defect sits; `category` records
what kind of review claim it is. Both fields are required and are independent.

## Traversal order

1. Title, abstract, keywords: design label, main claim, headline numbers.
2. Methods: participants/setting, exposure and outcome definitions, covariates,
   statistical analysis, ethics and registration.
3. Results: flow, baseline table, primary analysis, secondary and subgroup
   analyses, sensitivity analyses.
4. Tables and figures: headers, units, footnotes, totals, cross-page continuations.
5. Discussion: claim strength, causal language, limitations, generalisation.
6. References and supplements: only when a methodological citation or a
   supplementary method changes the judgement; otherwise record `not_applicable`.

For each section, read the section anchor from `queue.json` first. Only quoted
line ranges are read again during adjudication.

## P1 Research design (category `method`; `argument` when a between-subject comparison carries the claim)

| Rule | Check | Evidence required | Cap |
| --- | --- | --- | --- |
| DSG-01 | Design type can answer the stated question; cross-sectional cannot establish incidence, single-arm pre-post cannot establish efficacy | design sentence + claim sentence | critical |
| DSG-02 | Control group exists and is concurrent; grouping is not defined by the outcome | group definition + main result | critical |
| DSG-03 | Randomisation sequence and allocation concealment reported when the design is an RCT | methods paragraph | critical |
| DSG-04 | Blinding of participants, assessors and analysts reported when relevant | methods paragraph | major |
| DSG-05 | Primary endpoint and hypothesis stated before results; no endpoint switching | protocol or methods statement | major |
| DSG-06 | Selection, measurement and confounding bias addressed at design level | sampling + measurement text | major |
| DSG-07 | Sample is representative of the population named in the claim | sampling frame + claim | minor |
| DSG-08 | Temporality is valid: exposure precedes outcome; outcome not measured at the same time as exposure | design timeline | critical |

## P2 Variable definitions (category `method`)

| Rule | Check | Evidence required | Cap |
| --- | --- | --- | --- |
| VAR-01 | Exposure, outcome and grouping variables are operationally defined | definition sentence | major |
| VAR-02 | Measurement instrument, assay or scale and its unit are stated | instrument + unit | major |
| VAR-03 | Categorical cut-points have a stated source; median split is not presented as a biological threshold | cut-point sentence | major |
| VAR-04 | Units and dimensions are consistent across text and tables | two locators with units | minor |
| VAR-05 | Coding, reference category and direction of effect are stated | coding sentence | major |
| VAR-06 | Variable type matches the model (binary/ordinal/count/time-to-event/paired) | variable type + model sentence | critical |
| VAR-07 | Derived variables have a reproducible algorithm | formula or algorithm | minor |
| VAR-08 | The same variable has one definition in tables, models and text | table header + model sentence | major |

## P3 Statistical methods (category `statistics`)

| Rule | Check | Evidence required | Cap |
| --- | --- | --- | --- |
| STA-01 | Test matches data structure: independent, paired, repeated measures, clustered | design + test sentence | critical |
| STA-02 | Distributional assumptions and small-sample behaviour are addressed | test + sample size | major |
| STA-03 | Variance homogeneity or a robust alternative is reported where required | methods sentence | minor |
| STA-04 | Multiplicity across endpoints, arms, subgroups or time points is controlled | analysis plan + number of tests | major |
| STA-05 | Subgroup claims are supported by an interaction test, not by within-group p values alone | subgroup result + interaction | major |
| STA-06 | Pairwise tests after a global test are corrected, or a global test is used | analysis sentence | major |
| STA-07 | Baseline comparison is not used to select covariates; regression to the mean is considered | baseline table + model | critical |
| STA-08 | Correlation is not used to infer agreement or prediction; regression is not used to infer causation | result sentence + claim | major |
| STA-09 | Missing-data mechanism and handling are stated; complete-case analysis is justified | methods paragraph | major |
| STA-10 | Sensitivity analysis is reported for the main assumption | results paragraph | minor |
| STA-11 | Model specification and covariate selection are reproducible | model sentence | major |
| STA-12 | Software, version and key options are reported | methods sentence | minor |

## P4 Sample size and power (category `statistics`; absence claims are `norms`)

| Rule | Check | Evidence required | Cap |
| --- | --- | --- | --- |
| PWR-01 | Sample-size calculation reports effect size, alpha, power, sidedness and attrition inflation | methods paragraph | major |
| PWR-02 | Effect-size source is cited and plausible for the target population | citation or pilot data | minor |
| PWR-03 | Alpha and power are stated, and one- versus two-sided is explicit | calculation sentence | minor |
| PWR-04 | Enrolment, exclusion, loss and analysed n reconcile | flow numbers | major |
| PWR-05 | Achieved sample is compared with the planned sample; shortfall is discussed | planned vs achieved | major |
| PWR-06 | Post-hoc power is labelled descriptive and never used alone to declare insufficiency | power sentence | suggestion |

## P5 Result reporting (category `fact` or `statistics`; absence claims are `norms`)

| Rule | Check | Evidence required | Cap |
| --- | --- | --- | --- |
| REP-01 | Effect size and confidence interval reported for the main comparison | results sentence/table | major |
| REP-02 | Exact p values reported; `p < 0.05` only where justified | results sentence | minor |
| REP-03 | Test statistic and degrees of freedom accompany p values | results sentence | minor |
| REP-04 | Abstract, text and table report the same estimate, p and n | three locators | major |
| REP-05 | Table rows and columns sum to the stated total | table cells | minor |
| REP-06 | Percentage base is stated and percentages sum consistently | table or sentence | minor |
| REP-07 | Units and significant digits are consistent; no over-precision | two locators | minor |
| REP-08 | Negative and non-significant results are not reframed as trends or equivalence | discussion sentence | major |
| REP-09 | Losses, exclusions and missing outcomes are accounted for in the results | flow + table | minor |
| REP-10 | Reporting follows the applicable guideline items (CONSORT/STROBE/ARRIVE/SAMPL) | methods + results | minor |

## Cross-facet checks

| Rule | Check | Category | Cap |
| --- | --- | --- | --- |
| CIT-01 | A methodological citation supports the specific method used, not a different method | citation_support | minor |
| CIT-02 | A secondary citation is not presented as primary evidence | citation_support | minor |
| CIT-03 | A cited guideline version is identifiable and appropriate for the design | citation_support | minor |
| ARG-01 | Conclusion strength does not exceed the design (association stated as association) | argument | major |
| ARG-02 | A causal verb is used only with a design that supports causation | argument | major |
| ARG-03 | Sample-to-population generalisation is bounded by the sampling frame | argument | minor |
| NRM-01 | Ethics approval and consent reported when human or animal data are used | norms | minor |
| NRM-02 | Trial or study registration reported when applicable | norms | minor |
| NRM-03 | Data and code availability reported | norms | minor |
| NRM-04 | Funding and competing interests reported | norms | minor |
| NRM-05 | Image reuse or duplication is checked; if it cannot be judged from text, use `needs_review` | norms | minor |

## Two-axis mapping

- P1 design → `method`; if the claim rests on a between-subject comparison, also record `argument`.
- P2 variables → `method`.
- P3 statistical methods → `statistics`.
- P4 sample size → `statistics`; an unreported calculation is `norms`.
- P5 reporting → `fact` for numbers/tables, `statistics` for inference.
- Citation support → `citation_support`; argument strength → `argument`; normative omission → `norms`.

## Clean-pass and counter-evidence

A queue item with no defect becomes `checked_clean` with a locator and one
sentence of basis; each facet needs at least one, otherwise the walk looks
incomplete. Before recording `major` or above, search the whole input (methods,
table notes, supplement, following sentence) for the missing step and set
`counter_evidence_checked: true`. If the step exists elsewhere, downgrade to a
location problem or withdraw the finding.
