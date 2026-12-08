# Absence proof — the A-table

"Not reported" is a claim about the whole document, so it is proved by search,
not by memory. The element table below is the only licensed vocabulary.
`verify_absence.py` rejects any term that is not in the element's row.

## Workflow

1. Name the element and the design type.
2. Choose `scope: document` for "the manuscript never reports X"; choose
   `scope: section` only for "the statistical-analysis subsection omits X", and
   then say where it does appear.
3. List terms as a subset of the row. Search is case-insensitive, folds
   full-width characters, joins hyphenated line breaks and collapses whitespace.
4. Keep the claim only if `verified: true` (zero hits). Otherwise withdraw it or
   convert it to `insufficient` with `reported_where`.
5. Put the verified claim into the finding's `absence` block and cite the
   element id.

## Element table

| Element | Licensed terms | Applies to | Guideline | Default severity |
| --- | --- | --- | --- | --- |
| `sample_size_justification` | sample size, sample-size, power calculation, power analysis, statistical power, 样本量, 样本含量, 检验效能, 把握度, 功效 | all empirical designs | STROBE 10 / CONSORT 7a | major |
| `randomization` | randomization, randomisation, randomly assigned, random sequence, 随机化, 随机分组, 随机分配, 随机序列 | RCT only | CONSORT 8a | major |
| `allocation_concealment` | allocation concealment, sealed envelope, central allocation, 分配隐藏, 密封信封 | RCT only | CONSORT 9 | major |
| `blinding` | blinding, blinded, masking, double-blind, single-blind, 盲法, 双盲, 单盲, 设盲 | RCT only | CONSORT 11a | major |
| `primary_endpoint` | primary endpoint, primary outcome, primary end point, main outcome, 主要终点, 主要结局, 主要指标 | all empirical designs | CONSORT 6a / STROBE 5 | major |
| `missing_data` | missing data, missing value, missing values, missingness, complete case, multiple imputation, imputation, 缺失值, 缺失数据, 缺失情况, 完整病例, 多重插补, 填补 | all empirical designs | STROBE 12c / CONSORT 16 | major |
| `multiplicity` | multiple comparison, multiple comparisons, multiplicity, bonferroni, holm, false discovery, family-wise, 多重比较, 多重检验, 多重校正, 校正 | all empirical designs | STROBE 12b / CONSORT 18 | major |
| `effect_ci` | confidence interval, 95% ci, effect size, confidence intervals, 置信区间, 效应量, 可信区间 | all empirical designs | STROBE 16a / CONSORT 17a | major |
| `exact_p` | exact p, p value, p-value, p =, p<, p <, 精确 p, p值, p 值 | all empirical designs | STROBE 16b | minor |
| `model_covariates` | covariate, covariates, adjusted for, confounder, regression model, 协变量, 校正因素, 混杂因素, 回归模型 | all empirical designs | STROBE 16a | major |
| `ethics` | ethics committee, ethical approval, institutional review board, informed consent, 伦理委员会, 伦理审批, 知情同意 | human or animal data | STROBE 22 / CONSORT 25 | minor |
| `data_availability` | data availability, data are available, data available, upon reasonable request, 数据可用性, 数据可获取, 数据共享 | all empirical designs | journal policy | minor |
| `conflicts_funding` | conflict of interest, conflicts of interest, competing interests, funding, grant, 利益冲突, 资助, 基金 | all empirical designs | ICMJE | minor |
| `trial_registration` | trial registration, registered at, clinicaltrials.gov, chictr, isrctn, 试验注册, 注册号 | RCT only | CONSORT 23 | minor |
| `animal_ethics` | animal ethics, institutional animal care, iacuc, animal welfare, 动物伦理, 实验动物 | animal studies | ARRIVE 10 | minor |

## Applicability gate

The design type is estimated by `prepare_case.py` from explicit wording
(randomised, cohort, case-control, cross-sectional, diagnostic accuracy, animal,
cell, secondary analysis) and confirmed by the model in the first batch. An
element whose `applies_to` does not include the confirmed design is
`not_applicable`; a finding built on it is rejected as `element_not_applicable`.
This is the main guard against calling an acceptable non-randomised design a
hard defect.

## Scope semantics

- `document`: every extracted page, table note and supplementary text in the
  input. Zero hits means the element is genuinely absent.
- `section`: the named section only. Use it for placement problems ("the
  statistical-analysis subsection omits the missing-data method") and record the
  location where it does appear. This cannot be written as "not reported".
- `locator`: a page or line range, for a claim about one paragraph.

A miss in `section` is never enough to say "not reported" if the same element
appears elsewhere: the document-scope claim would fail. Location problems are
`minor` and use `defect_class: insufficient` or `norms` with the hit recorded in
`reported_where`.

## False-positive controls

Terms include abbreviations and Chinese variants, so a translated heading does
not create a false absence. A hit in a table note or supplement counts because
`scope: document` searches them. No absence claim is written from memory: if the
element table has no row for the concern, write `insufficient` about the missing
parameter instead of "not reported".
