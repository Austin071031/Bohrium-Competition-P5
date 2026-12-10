# Absence elements

Fifteen elements are scanned by `prepare_case.py` and reported in
`absence_scan.json`. Each row gives the element id, what it covers, the search
terms used, and which design types it applies to. The term list is fixed: a
finding may cite a subset of the listed terms, never a term invented for the
occasion.

| Id | Element | Terms | Applies to |
| --- | --- | --- | --- |
| A1 | Sample-size justification | sample size, power analysis, power calculation, 样本量, 检验效能, 把握度, 功效 | rct, cohort, case_control, cross_sectional |
| A2 | Randomisation | randomi, randomly assigned, 随机 | rct |
| A3 | Allocation concealment | allocation conceal, sealed envelope, central randomi, 分配隐藏, 随机信封 | rct |
| A4 | Blinding | blinded, blinding, masked, double-blind, 单盲, 双盲, 盲法 | rct |
| A5 | Primary endpoint | primary outcome, primary endpoint, primary end point, 主要终点, 主要结局, 主要指标 | rct, cohort, case_control, cross_sectional |
| A6 | Missing data handling | missing data, missing value, imputation, complete case, 缺失值, 缺失数据, 插补 | all |
| A7 | Multiplicity | multiple comparison, multiplicity, bonferroni, holm, false discovery, 多重比较, 多重检验 | all |
| A8 | Effect size and CI | confidence interval, 95% ci, effect size, 置信区间, 效应量 | all |
| A9 | Exact p values | p value, p-value, p =, p=, p值, p 值 | all |
| A10 | Model covariates | adjusted for, covariate, multivariable, multivariate, mixed model, 协变量, 多因素, 校正 | all |
| A11 | Ethics approval | ethic, irb, institutional review, approved by, 伦理, 审查批件, 知情同意 | all |
| A12 | Trial registration | registered, registration, clinicaltrials.gov, chictr, 注册 | rct |
| A13 | Data availability | data availability, data are available, upon request, 数据可用, 数据获取 | all |
| A14 | Funding and conflicts | funding, conflict of interest, competing interest, 资助, 利益冲突 | all |
| A15 | Software and version | version, spss, r version, stata, sas, 软件, 版本 | all |

## The three states

- `absent`: applicable to this design and zero hits in the whole document. This is
  the only state that supports `defect_class: norms`.
- `reported`: at least one hit. Read it. If it settles the question, write
  `checked_clean`. If it names the element without the parameters needed to judge
  it, write `insufficient` and name the missing parameter.
- `not_applicable`: the element does not apply to this `design_type`. It may never
  become a finding. A cohort study with no randomisation has no defect.

## Why the applicability gate exists

The challenge names two failure modes explicitly: treating "not reported" as
"done wrong", and reporting an acceptable practice as a defect. The applicability
table is the second defence. A cohort study cannot be faulted for missing
randomisation, and a cross-sectional survey cannot be faulted for missing a
registration number. Reporting one of those is a false positive that costs
correctness marks.

## Severity for a genuine absence

| Element | Typical severity | Why |
| --- | --- | --- |
| A1 sample size | major | a reader cannot judge precision |
| A5 primary endpoint | major | outcome switching cannot be excluded |
| A6 missing data | major when losses are material | complete-case analysis can bias the estimate |
| A7 multiplicity | major when the main claim rests on one of several comparisons | the corrected p may not survive |
| A2, A3, A4 | major (rct only) | bias cannot be assessed |
| A11 ethics | minor | does not change the result |
| A12 registration | minor | does not change the result |
| A13 data availability | minor | affects reuse, not the estimate |
| A14 funding | minor | affects interpretation at the margin |
| A15 software | minor | affects reproducibility, not the estimate |

The severity still follows the three questions in `severity-rules.md`. The table
gives the usual answer, not an automatic one.
