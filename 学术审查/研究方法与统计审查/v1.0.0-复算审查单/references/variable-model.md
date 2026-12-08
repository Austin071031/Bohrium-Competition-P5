# Variable type → model and test fit

This is the single source for "variable type matches the model". A mismatch is
judged from the variable definition, the stated model and the reported output;
it is never inferred from a variable name alone.

## Type-to-model table

| Variable type | Acceptable primary model | Acceptable effect measure | Not acceptable without an explicit justification |
| --- | --- | --- | --- |
| Continuous, approximately normal | linear regression, t-test, ANOVA | mean difference | rank test presented as a mean difference |
| Continuous, skewed | quantile regression, GLM with appropriate family, rank test | median difference, Hodges–Lehmann | mean ± SD with a rank-test p only |
| Binary outcome | logistic regression, risk-difference model, χ² | OR, RR, RD | linear regression on 0/1 without declaring a risk-difference model |
| Ordinal outcome | proportional-odds or adjacent-category model | OR per category | treating the score as continuous without justification |
| Count outcome | Poisson or negative-binomial regression | rate ratio, IRR | t-test or ANOVA on counts |
| Time-to-event with censoring | Cox, parametric survival, competing-risk model | HR, cause-specific HR | logistic regression on event yes/no while censoring is present |
| Repeated measures / clustered | mixed model, GEE, cluster-robust SE | within–between contrast | independent-samples test on all observations |
| Paired design | paired t, Wilcoxon signed-rank, paired model | mean/median paired difference | independent-samples test |
| Diagnostic accuracy | 2×2 sensitivity/specificity, ROC, AUROC | sensitivity, specificity, LR | correlation between test and reference |
| Dose–response | regression with dose as continuous or ordinal | slope, contrast | three unadjusted pairwise tests |

## Mismatch catalogue

| ID | Mismatch | Criterion | Evidence required | Cap |
| --- | --- | --- | --- | --- |
| VM-01 | Binary outcome analysed by linear regression | model statement says OLS on a 0/1 outcome and no risk-difference estimand is declared | outcome definition + model sentence | critical |
| VM-02 | Ordinal outcome treated as continuous | a Likert or stage score enters a mean/SD or OLS model with no justification | scale description + model | major |
| VM-03 | Count outcome analysed by t-test or ANOVA | outcome is a count (events, episodes) and the test is a mean comparison | outcome + test | major |
| VM-04 | Censored time-to-event analysed by logistic regression | follow-up is censored and the model is logistic on event status | follow-up + model | critical |
| VM-05 | Repeated measures or clustering treated as independent | multiple eyes, limbs, centres or visits enter an independent-samples test | unit of analysis + test | critical |
| VM-06 | Paired design analysed by an independent test | same subject measured twice, test labelled independent | design + test | major |
| VM-07 | Three or more groups analysed by pairwise t-tests without correction | ≥3 groups and ≥2 pairwise tests, no global test or adjustment | group count + tests | major |
| VM-08 | Subgroup claim from within-group p only | "significant in subgroup A, not in B" with no interaction term | subgroup results + interaction | major |
| VM-09 | Median split of a continuous variable compared as groups | continuous exposure dichotomised at the median and compared, no cut-point source | cut-point sentence | major |
| VM-10 | Change score and follow-up value mixed | the model uses change in one place and follow-up value in another for the same endpoint | two model/result locators | major |
| VM-11 | Covariate in the table but absent from the model | baseline table lists a confounder, model sentence omits it, no rationale | table header + model | major |
| VM-12 | Reference category or coding unstated | categorical predictor in a model with no reference category, so the direction is unreadable | model + table | major |
| VM-13 | Units differ between text and table | same quantity printed with different units or dimensions | two locators | minor |
| VM-14 | Derived variable algorithm missing | a ratio, index or change variable has no formula | definition sentence | minor |
| VM-15 | Same variable defined two ways | exposed/not exposed in methods differs from the table or model | three locators | major |
| VM-16 | Multi-centre data analysed without centre term | ≥2 centres and no centre effect or clustering term | setting + model | major |
| VM-17 | Time-varying exposure analysed as baseline-only | exposure changes over follow-up but is entered once | exposure description + model | major |

## Adjudication notes

- A mismatch is `error` only when a rule in the table is violated and the
  reported estimate cannot be interpreted as labelled. Otherwise use
  `insufficient` for a missing model detail.
- When the paper reports a pre-specified alternative model and the primary model
  is defensible, the alternative is a `suggestion`, not an error.
- A variable name is not evidence: quote the definition, the model sentence and
  the output that proves the mismatch. The model cites `VM-nn` in `basis`;
  `recompute.py` only supplies arithmetic.
