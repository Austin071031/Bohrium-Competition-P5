# Rule registry

Every `rule_id` in a finding must appear in this table. The severity cap is the
highest severity the rule may carry; a finding above the cap is rejected by
`check_evidence.py`. "Can judge" and "Cannot judge" state the boundary of the
rule, not a claim about a particular manuscript.

The registry is also the index used by `audit-protocol.md`, `severity-rules.md`,
`variable-model.md` and `reporting-guidelines.md`.

| Rule | Check | Evidence required | Severity cap | Can judge | Cannot judge |
| --- | --- | --- | --- | --- | --- |
| DSG-01 | Design type fits the question | design sentence + claim sentence | critical | cross-sectional vs incidence; single-arm vs efficacy | whether an unstated design was intended |
| DSG-02 | Concurrent control and clean grouping | group definition + main result | critical | no control; grouping by outcome; contaminated arms | whether an external historical control is adequate without its data |
| DSG-03 | Randomisation and allocation concealment | methods paragraph | critical | missing or contradictory sequence/concealment | whether allocation was actually concealed in the field |
| DSG-04 | Blinding of participants/assessors/analysts | methods paragraph | major | missing or partial blinding for a subjective outcome | whether blinding succeeded without an audit |
| DSG-05 | Primary endpoint and hypothesis prespecified | protocol or methods statement | major | endpoint switching; unstated primary outcome | the protocol content when it is not in the input |
| DSG-06 | Selection, measurement and confounding control | sampling + measurement text | major | obvious selection or measurement bias | residual confounding magnitude without data |
| DSG-07 | Sample represents the claimed population | sampling frame + claim | minor | convenience sample generalised to all adults | the exact target population without a frame |
| DSG-08 | Temporality: exposure precedes outcome | design timeline | critical | outcome and exposure measured together | the actual measurement dates when unreported |
| VAR-01 | Exposure/outcome/group variables defined | definition sentence | major | undefined or circular definitions | whether the definition is clinically ideal |
| VAR-02 | Instrument, assay or scale and unit stated | instrument + unit | major | missing instrument or unit | measurement validity without a validation study |
| VAR-03 | Cut-point has a stated source | cut-point sentence | major | median split presented as a threshold; data-driven cut-point | the optimal cut-point without the raw data |
| VAR-04 | Units and dimensions consistent | two locators with units | minor | mg/dL vs mmol/L; cm vs m | which unit is clinically preferred |
| VAR-05 | Coding, reference category and direction stated | coding sentence | major | unreadable direction; missing reference group | the software default when not stated |
| VAR-06 | Variable type matches the model | variable type + model sentence | critical | binary/ordinal/count/censored/paired mismatch | model fit without the analysis dataset |
| VAR-07 | Derived variable algorithm reproducible | formula or algorithm | minor | ratio or change variable with no formula | whether the derivation is clinically meaningful |
| VAR-08 | Same variable defined once across text/tables/models | table header + model sentence | major | different denominators or definitions | which definition the authors intended |
| STA-01 | Test matches data structure | design + test sentence | critical | paired/clustered/repeated data tested as independent | the intra-cluster correlation without data |
| STA-02 | Distributional assumptions addressed | test + sample size | major | normal-theory test on a small skewed sample | whether a robust method would change the estimate |
| STA-03 | Variance homogeneity or robust alternative | methods sentence | minor | unequal-variance t-test without a correction | the variance ratio without group SDs |
| STA-04 | Multiplicity controlled | analysis plan + number of tests | major | many endpoints/subgroups with no adjustment | the exact family size when the analysis plan is absent |
| STA-05 | Subgroup claim supported by interaction | subgroup result + interaction | major | within-group p used as between-group evidence | subgroup power without the subgroup n |
| STA-06 | Pairwise tests corrected after a global test | analysis sentence | major | three groups, two or more uncorrected t-tests | the intended family when only one comparison is prespecified |
| STA-07 | Baseline testing and regression to the mean handled | baseline table + model | critical | covariate chosen by baseline p; extreme-group comparison | the unobserved true baseline |
| STA-08 | Correlation not used for agreement or causation | result sentence + claim | major | r reported as agreement; regression read as causal | calibration without a Bland-Altman analysis |
| STA-09 | Missing-data mechanism and handling stated | methods paragraph | major | complete-case analysis with no missingness count | whether data are MAR without auxiliary data |
| STA-10 | Sensitivity analysis for the main assumption | results paragraph | minor | no sensitivity analysis | whether the result is robust without re-analysis |
| STA-11 | Model specification and covariate selection reproducible | model sentence | major | unlisted covariates; stepwise selection with no rule | the exact model when only the final table is given |
| STA-12 | Software, version and options reported | methods sentence | minor | no software or version | bit-level reproducibility |
| PWR-01 | Sample-size calculation complete | methods paragraph | major | no calculation; missing effect/alpha/power/attrition | whether the assumed effect is realistic |
| PWR-02 | Effect-size source cited and plausible | citation or pilot data | minor | effect source absent | the true effect in the target population |
| PWR-03 | Alpha, power and sidedness stated | calculation sentence | minor | one-sided test not declared | the authors' intended direction |
| PWR-04 | Enrolment/exclusion/loss/analysis n reconcile | flow numbers | major | flow does not add up; table n differs | the exact loss timing without a flow diagram |
| PWR-05 | Achieved vs planned sample discussed | planned vs achieved | major | large shortfall with no discussion | whether the study was stopped for benefit or futility |
| PWR-06 | Post-hoc power labelled descriptive | power sentence | suggestion | post-hoc power used alone to claim insufficiency | true power without the design effect |
| REP-01 | Effect size and CI for the main comparison | results sentence/table | major | p only; no interval | the interval when only p and n are given and the model is nonlinear |
| REP-02 | Exact p values reported | results sentence | minor | p<0.05 with no exact value | the exact p when only a threshold is printed |
| REP-03 | Statistic and df accompany p | results sentence | minor | p with no test statistic or df | the test used when the method section is silent |
| REP-04 | Abstract/text/table agree | three locators | major | different p, estimate or n across locations | which location is correct without the analysis output |
| REP-05 | Table rows/columns sum to totals | table cells | minor | row or column total mismatch | the correct total without the source table |
| REP-06 | Percentage base stated and sums consistent | table or sentence | minor | percentages over 100; unstated denominator | the intended base when two are plausible |
| REP-07 | Units and significant digits consistent | two locators | minor | over-precision; unit drift | the intended precision |
| REP-08 | Negative results not reframed | discussion sentence | major | trend language for p>0.05; equivalence from a non-significant test | whether the study was powered for equivalence |
| REP-09 | Losses and missing outcomes accounted for | flow + table | minor | unexplained exclusions | the reasons for individual losses |
| REP-10 | Applicable guideline items followed | methods + results | minor | several core items absent | whether a journal-specific checklist was used |
| CIT-01 | Methodological citation supports the method used | citation_support | minor | citation for a different method or model | the cited paper's content when it is not in the input |
| CIT-02 | Secondary citation not presented as primary | citation_support | minor | review cited as if it were the original trial | the original source without a full text |
| CIT-03 | Guideline version identifiable | citation_support | minor | undated or mismatched guideline | the applicable version when the year is absent |
| ARG-01 | Conclusion strength within design | argument | major | association stated as causation; single arm stated as efficacy | the counterfactual without a control group |
| ARG-02 | Causal verb only with causal design | argument | major | "reduces" from a cross-sectional study | effect size under intervention |
| ARG-03 | Generalisation bounded by sampling | argument | minor | single-centre sample generalised nationally | the target population distribution |
| NRM-01 | Ethics approval and consent | norms | minor | missing approval or consent statement | the approval number when the statement exists |
| NRM-02 | Registration reported when applicable | norms | minor | no registration for a trial | whether registration happened but was omitted |
| NRM-03 | Data and code availability | norms | minor | no availability statement | whether data can actually be shared |
| NRM-04 | Funding and competing interests | norms | minor | no funding or conflict statement | the amount or role of the funder |
| NRM-05 | Image reuse or duplication | norms | minor | text-only input cannot prove image duplication | image integrity without the original files |

## Reading the cap

`critical` can support a conclusion-changing finding when the critical gate is
also met. `major` can weaken the claim but not overturn it alone. `minor` covers
local reporting defects. `suggestion` covers optional improvements. A cap may be
used at a lower severity, never at a higher one.
