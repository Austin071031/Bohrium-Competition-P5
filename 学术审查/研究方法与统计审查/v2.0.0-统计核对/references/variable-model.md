# Variable-model fit

The single reference for judging "variable type matches the model". Each row gives
the mismatch, the text needed to prove it, and the highest severity the mismatch
may carry.

| # | Mismatch | Evidence needed | Cap |
| --- | --- | --- | --- |
| V1 | Binary outcome in a linear model with no risk-difference statement | outcome definition + model sentence | major |
| V2 | Ordinal outcome (mild/moderate/severe) treated as continuous | scale description + test sentence | major |
| V3 | Count outcome (number of admissions, episodes) analysed with a t-test or ANOVA | outcome definition + test | major |
| V4 | Time-to-event outcome with censoring analysed by logistic regression | follow-up description + model | critical |
| V5 | Repeated measurements on the same participant analysed as independent groups | measurement schedule + test | critical |
| V6 | Clustered data (both eyes, multiple limbs, multiple centres) analysed as independent | unit-of-analysis sentence + test | critical |
| V7 | Paired or matched design analysed with an independent-samples test | pairing description + test | critical |
| V8 | Three or more groups compared by repeated pairwise tests with no correction | group count + test list | major |
| V9 | Subgroup conclusion drawn from within-subgroup p with no interaction test | subgroup result + absent interaction | major |
| V10 | Continuous variable dichotomised at the median then treated as a clinical threshold | cut-point sentence + the split | major |
| V11 | Change score and follow-up value used interchangeably | two results sentences | major |
| V12 | Covariate present in the baseline table but absent from the model | table row + model sentence | major |
| V13 | Exposure and outcome both derived from the same self-report instrument | instrument description | major |
| V14 | Survival analysis with no censoring reported | follow-up + method | minor |
| V15 | Proportion analysed as a continuous percentage with normal-theory tests | outcome + test | minor |

## Reading the table

The cap is the ceiling, not the assignment. A repeated-measures mismatch is
`critical` only when the repeated structure inflates the primary test. If the
primary claim rests on a different, correctly analysed comparison, the same
mismatch is `major` or `minor`.

## What cannot be judged

Model fit itself (residual diagnostics, overdispersion, proportional hazards)
needs the analysis dataset or the diagnostics. Without them, write
`needs_review` and name the diagnostic that would settle it. Do not infer poor
fit from the model name alone.
