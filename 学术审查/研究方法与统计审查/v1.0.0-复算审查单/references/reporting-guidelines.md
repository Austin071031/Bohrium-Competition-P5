# Reporting-guideline crosswalk (own wording)

Guidelines are used as a checklist of what a reader needs, not as a source of
verbatim text. Each row maps a reporting need to an audit rule and to the element
id used by the absence prover. When a manuscript follows another guideline, the
same needs still apply.

## Design selection

| Design | Primary guideline | Secondary |
| --- | --- | --- |
| Randomised parallel trial | CONSORT | TIDieR for the intervention |
| Observational cohort, case-control, cross-sectional | STROBE | RECORD for routinely collected data |
| Animal experiment | ARRIVE | institutional welfare rules |
| Diagnostic accuracy | STARD | QUADAS-2 for risk of bias |
| Cell or in-vitro study | no single guideline; report replication, passage and batch | SAMPL for the statistical minimum |
| Systematic review | PRISMA | — |

## CONSORT needs

| Need | Audit rule | Absence element |
| --- | --- | --- |
| Design and setting stated in the title/abstract | DSG-01 | — |
| Eligibility criteria for participants | DSG-06 | — |
| Interventions described reproducibly | DSG-05 | — |
| Primary and secondary outcomes defined | DSG-05 | `primary_endpoint` |
| Sample-size calculation with effect, alpha, power | PWR-01 | `sample_size_justification` |
| Sequence generation | DSG-03 | `randomization` |
| Allocation concealment | DSG-03 | `allocation_concealment` |
| Blinding | DSG-04 | `blinding` |
| Participant flow with losses | PWR-04 | — |
| Baseline table by arm | REP-05 | — |
| Effect size and confidence interval | REP-01 | `effect_ci` |
| Multiplicity across outcomes | STA-04 | `multiplicity` |
| Harms reported | REP-09 | — |
| Registration and protocol access | NRM-02 | `trial_registration` |
| Funding and competing interests | NRM-04 | `conflicts_funding` |

## STROBE needs

| Need | Audit rule | Absence element |
| --- | --- | --- |
| Study design named early | DSG-01 | — |
| Setting, dates and follow-up | DSG-06 | — |
| Eligibility and selection method | DSG-06 | — |
| Variables: exposure, outcome, confounders, effect modifiers | VAR-01 | — |
| Measurement methods and units | VAR-02 | — |
| Bias sources addressed | DSG-06 | — |
| Sample-size rationale | PWR-01 | `sample_size_justification` |
| Quantitative variables and cut-points | VAR-03 | — |
| Statistical methods, including missing data | STA-09 | `missing_data` |
| Multiplicity | STA-04 | `multiplicity` |
| Flow of participants | PWR-04 | — |
| Descriptive data and missingness | REP-09 | — |
| Main estimates with precision | REP-01 | `effect_ci` |
| Other analyses and subgroups | STA-05 | — |
| Limitations | ARG-01 | — |
| Ethics and consent | NRM-01 | `ethics` |
| Data availability | NRM-03 | `data_availability` |

## ARRIVE needs

| Need | Audit rule | Absence element |
| --- | --- | --- |
| Species, strain, sex, age and weight | VAR-01 | — |
| Sample size and power | PWR-01 | `sample_size_justification` |
| Randomisation to groups | DSG-03 | `randomization` |
| Blinding of outcome assessment | DSG-04 | `blinding` |
| Housing and husbandry | VAR-02 | — |
| Humane endpoints and welfare | NRM-01 | `animal_ethics` |
| Exclusions and missing data | STA-09 | `missing_data` |
| Effect size and precision | REP-01 | `effect_ci` |

## SAMPL statistical minimum

| Need | Audit rule |
| --- | --- |
| Every analysed variable has a stated type | VAR-06 |
| The model matches the type and the unit of analysis | STA-01, VM table |
| Missing values and exclusions are counted | STA-09 |
| Multiplicity is controlled when several tests carry the claim | STA-04 |
| Effect sizes are reported with intervals, not only p | REP-01 |
| The analysis is reproducible from the reported specification | STA-11, STA-12 |

## Use in the audit

1. Select the guideline from the design type.
2. For each need, check whether the manuscript reports it. A reported need
   becomes `checked_clean`; a partially reported need becomes `insufficient`;
   an absent need goes through `verify_absence.py` first.
3. A guideline item is not a defect by itself; it matters only when it prevents
   judgement of the design, estimate or conclusion. Cite it in `basis` as
   context, the rule id as the operative reason, and the absence element as the
   search vocabulary.
