# Rule registry

Every `rule_id` used in a finding must appear in this table. The severity cap is
the highest severity the rule may carry; `check_evidence.py` rejects a finding
above the cap. "Can judge" and "Cannot judge" describe the boundary of the rule,
not a claim about a particular manuscript.

| Rule | Check | Evidence required | Severity cap | Can judge | Cannot judge |
| --- | --- | --- | --- | --- | --- |
| DSG-01 | Design type fits the question | design sentence + claim sentence | critical | cross-sectional data used for an incidence claim; single-arm used for efficacy | what design the authors intended when unstated |
| DSG-02 | Concurrent control and clean grouping | group definition + main result | critical | no comparison group; grouping by outcome; arms that overlap | whether an external historical control is adequate without its data |
| DSG-03 | Randomisation and allocation concealment | methods paragraph | critical | arms described but no sequence or concealment | whether allocation was concealed in the field |
| DSG-04 | Blinding of participants, assessors, analysts | methods paragraph | major | subjective outcome with no blinding statement | whether blinding actually held |
| DSG-05 | Primary endpoint and hypothesis prespecified | methods or protocol statement | major | endpoint switched; several outcomes with no designated primary | protocol content that is not in the input |
| DSG-06 | Selection, measurement and confounding control | sampling + measurement text | major | obvious selection or measurement bias; confounder measured but unadjusted | magnitude of residual confounding without data |
| DSG-07 | Sample represents the claimed population | sampling frame + claim | minor | single-centre convenience sample generalised to all patients | the target distribution without a frame |
| DSG-08 | Temporality: exposure precedes outcome | design timeline | critical | exposure and outcome measured at the same visit | actual measurement dates when unreported |
| VAR-01 | Exposure, outcome, group variables defined | definition sentence | major | circular or undefined outcome definition | whether a definition is clinically ideal |
| VAR-02 | Instrument, assay or scale and unit stated | instrument + unit | major | outcome measured with no instrument or unit | measurement validity without a validation study |
| VAR-03 | Cut-point has a stated source | cut-point sentence | major | median split reported as a clinical threshold; data-driven cut-point | the optimal cut-point without raw data |
| VAR-04 | Units and dimensions consistent | two locators with units | minor | mg/dL mixed with mmol/L; cm with m | which unit is clinically preferred |
| VAR-05 | Coding, reference category and direction stated | coding sentence | major | unreadable direction; missing reference group | the software default when unstated |
| VAR-06 | Variable type matches the model | variable type + model sentence | critical | binary, ordinal, count, censored or paired outcome in the wrong model | model fit without the analysis dataset |
| VAR-07 | Derived variable algorithm reproducible | formula or algorithm | minor | ratio or change variable with no formula | whether the derivation is meaningful |
| VAR-08 | Same variable defined once across text, tables and models | table header + model sentence | major | different denominators or definitions for one variable | which definition the authors intended |
| VAR-09 | Dichotomised threshold has a stated source | cut-point sentence | minor | a "clinical" threshold with no guideline, citation or rationale | whether the threshold is population-specific and defensible |
| STA-01 | Test matches data structure | design + test sentence | critical | paired, clustered or repeated measures tested as independent | intra-cluster correlation without data |
| STA-02 | Distributional assumptions addressed | test + sample size | major | normal-theory test on a small skewed sample with no alternative | whether a robust method would change the estimate |
| STA-03 | Variance homogeneity or robust alternative | methods sentence | minor | unequal-variance t-test with no correction | variance ratio without group SDs |
| STA-04 | Multiplicity controlled | analysis plan + number of tests | major | many endpoints or subgroups with no adjustment | exact family size when the plan is absent |
| STA-05 | Subgroup claim supported by interaction | subgroup result + interaction test | major | within-group p used as between-group evidence | subgroup power without subgroup n |
| STA-06 | Pairwise tests corrected after a global test | analysis sentence | major | three or more groups compared by repeated t-tests | the intended family when one comparison is prespecified |
| STA-07 | Baseline testing and regression to the mean handled | baseline table + model | critical | covariate chosen by baseline p; extreme group compared with itself | true baseline when unobserved |
| STA-08 | Correlation not reported as agreement or causation | result sentence + claim | major | r reported as agreement; regression read as causal | calibration without a Bland-Altman analysis |
| STA-09 | Missing-data mechanism and handling stated | methods paragraph | major | complete-case analysis with no missing count | whether data are MAR without auxiliary data |
| STA-10 | Sensitivity analysis for the main assumption | results paragraph | minor | no sensitivity analysis for the main assumption | robustness without re-analysis |
| STA-11 | Model specification and covariate selection reproducible | model sentence | major | unlisted covariates; stepwise selection with no rule | final model when only a table is given |
| STA-12 | Software, version and options reported | methods sentence | minor | no software or version | bit-level reproducibility |
| STA-13 | CI direction agrees with the reported p | result sentence + CI | major | CI excludes the null while p>=0.05, or includes the null while p<0.05 | the exact alpha when the manuscript states a non-standard level |
| STA-14 | Significance wording matches the reported p | result sentence + p | major | the sentence says significant while p>=0.05, or the reverse | whether a stated level other than 0.05 was intended |
| STA-15 | Events per variable adequate for the fitted model | event count + covariate list | major | fewer than 10 events per variable in a logistic or Cox model | whether the model was penalised or validated without the analysis output |
| PWR-01 | Sample-size calculation complete | methods paragraph | major | no calculation; missing effect, alpha, power or attrition | whether the assumed effect is realistic |
| PWR-02 | Effect-size source cited and plausible | citation or pilot data | minor | effect source absent | true effect in the target population |
| PWR-03 | Alpha, power and sidedness stated | calculation sentence | minor | one-sided test not declared | the authors' intended direction |
| PWR-04 | Enrolment, exclusion, loss and analysed n reconcile | flow numbers | major | flow does not add up; table n differs from abstract n | loss timing without a flow diagram |
| PWR-05 | Achieved versus planned sample discussed | planned vs achieved | major | large shortfall with no discussion | whether the study stopped for benefit or futility |
| PWR-06 | Post-hoc power labelled descriptive | power sentence | suggestion | post-hoc power used alone to claim insufficiency | true power without the design effect |
| REP-01 | Effect size and CI for the main comparison | results sentence or table | major | p only, no interval | the interval when only p and n are given under a nonlinear model |
| REP-02 | Exact p values reported | results sentence | minor | `p<0.05` with no exact value | the exact p when only a threshold is printed |
| REP-03 | Statistic and df accompany p | results sentence | minor | p with no test statistic or df | the test used when the method section is silent |
| REP-04 | Abstract, text and table agree | three locators | major | different p, estimate or n across locations | which location is correct without the analysis output |
| REP-05 | Table rows and columns sum to totals | table cells | minor | row or column total mismatch | the correct total without the source table |
| REP-06 | Percentage base stated and sums consistent | table or sentence | minor | percentages over 100; unstated denominator | the intended base when two are plausible |
| REP-07 | Units and significant digits consistent | two locators | minor | over-precision; unit drift | the intended precision |
| REP-08 | Negative results not reframed | discussion sentence | major | trend language for p>0.05; equivalence claimed from a non-significant test | whether the study was powered for equivalence |
| REP-09 | Losses and missing outcomes accounted for | flow + table | minor | unexplained exclusions | reasons for individual losses |
| REP-10 | Applicable reporting-guideline items followed | methods + results | minor | several core items absent | whether a journal-specific checklist was used |
| REP-11 | Same quantity agrees across abstract, text and tables | two locators with the quantity | major | the same named proportion, estimate or p has two different values | which of the two is correct without the analysis output |
| REP-12 | Analysed n reconciles across flow, abstract and tables | n statements + table n | major | the analysed denominator differs across locations with no flow explanation | the intended denominator when a subgroup is plausible |
| CIT-01 | Methodological citation supports the method used | citation_support | minor | citation for a different method or model | the cited paper's content when it is not in the input |
| CIT-02 | Secondary citation not presented as primary | citation_support | minor | review cited as if it were the original trial | the original source without a full text |
| CIT-03 | Guideline version identifiable | guideline sentence | minor | undated or mismatched guideline | the applicable version when the year is absent |
| CIT-04 | In-text citation resolves to a reference entry | citation marker + reference list | minor | `[7]` cited but only 5 reference entries | the intended source when the list is truncated |
| CIT-05 | Numbered reference list is cited in the text | text markers + reference list | minor | a numbered list the text never cites | whether an author-year style is in use |
| ARG-01 | Conclusion strength within design | argument | major | association stated as causation; single arm stated as efficacy | the counterfactual without a control group |
| ARG-02 | Causal verb only with a causal design | argument | major | "reduces" from a cross-sectional or single-arm study | effect size under intervention |
| ARG-03 | Generalisation bounded by sampling | argument | minor | single-centre sample generalised to all adults | the target population distribution |
| NRM-01 | Ethics approval and consent | norms | minor | missing approval or consent statement | the approval number when the statement exists |
| NRM-02 | Registration reported when applicable | norms | minor | no registration for a trial | whether registration happened but was omitted |
| NRM-03 | Data and code availability | norms | minor | no availability statement | whether data can actually be shared |
| NRM-04 | Funding and competing interests | norms | minor | no funding or conflict statement | the amount or role of the funder |
| NRM-05 | Image reuse or duplication | norms | minor | text-only input cannot prove duplication | image integrity without the original files |

## Arithmetic rules (computed by `prepare_case.py`)

These produce `recompute` blocks, not findings. The model reads them and decides
the defect class and severity.

| Rule | Check | Inputs | Tolerance | Insufficient input |
| --- | --- | --- | --- | --- |
| S1 | Percentage against k/n | reported %, k, n | 0.5 percentage points | `indeterminate`, `missing: k or n` |
| S2 | CI centred on the point estimate | point estimate, CI | half a unit in the last digit, linear; 5% relative on the log scale for OR/RR/HR | `indeterminate`, `missing: point estimate` |
| S3 | CI width against SE | CI, reported SE | 1% relative | `indeterminate` |
| S4 | Statistic and df reproduce p | t, F, chi-square or z with df | half a unit in the reported p's last digit and 5% relative | `indeterminate`, `missing: df` |
| S5 | df rule for the design | groups, n | exact | `indeterminate` |
| S6 | SD or SE from mean ± spread | spread, n | label check only | `unspecified`, `missing: error-bar label` |
| S7 | CI direction agrees with p | p, CI, null value | alpha assumed 0.05, recorded | `indeterminate` |
| S8 | Table rows sum to totals | row cells | 0.5 in the last digit | skipped when the row is a mean or median |
| S9 | n reconciles across flow and tables | enrolment, exclusions, analysed n | exact | `indeterminate` |
| S10 | p printed as `0.000` or over-precise | p string | format only | never `indeterminate` |
| C1 | Significance word matches reported p | p, significance word | alpha assumed 0.05, recorded | `indeterminate` |
| C2 | CI direction matches reported p | p, CI, null value | alpha assumed 0.05, recorded | `indeterminate` |
| C3 | Causal verb needs a causal design | claim sentence, `design_type` | none (design gate) | `indeterminate` when design is unknown |
| C4 | Multiple pairwise tests corrected | count of test sentences, correction term | none | `indeterminate` |
| C6 | Subgroup effect supported by an interaction test | subgroup sentences + interaction term | none (design gate) | `indeterminate` when the subgroups are prespecified |

## Reading the cap

`critical` can support a conclusion-changing finding when the critical gate is
also met. `major` weakens the claim but does not overturn it alone. `minor`
covers local reporting defects. `suggestion` covers optional improvements. A cap
may be used at a lower severity, never at a higher one.
