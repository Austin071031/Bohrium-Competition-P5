# local-study-quality-v1 量表定义（version 1.3.0）

## 1. 量表定义

`local-study-quality-v1` 把一篇本地文献转成「维度—判断—证据—等级」评价表。
每一行是一个可复核单元：family、item_id、judgment、grade、locator
（file/page/line/section/table）、quote、rule_id、threshold。等级只能由
`rule_id` 对应的规则在定位到的原文句上重放得出，或者明确记为
证据不足 / 不可评价。沉默从不升级成让人安心的等级。

v1.3.0 在 v1.2.0 语义上只加层：检索闭环（检索结果五块 + 元数据核验）、
类型二次复核（`study_type_check`）、区间分级（`overall.bounds`）、
保护句规则族扩展、判级—引文极性自检（`grade_quote_conflicts`）、
裁决回流（`adjudication`）。四族枚举、证据优先顺序、弃权规则、总等级阶梯不变。

## 2. 四族维度含义

| family | 含义 | 等级枚举 |
| --- | --- | --- |
| study_design | 研究设计是否被命名、与问题相称、类型特征齐备 | 支持 / 部分支持 / 不支持 / 不可评价 |
| evidence_sufficiency | 样本量、精度与多重性是否支撑结论 | 充分 / 不足 / 不可评价 |
| bias_risk | 选择、实施、测量、失访、报告五类偏倚的具体表现 | 明确存在 / 可能存在 / 未见迹象 / 证据不足 / 不可评价 |
| reporting_completeness | 结局、危害、局限、资助与数据可得性是否报告 | 已报告 / 部分报告 / 未报告 / 不可评价 |

## 3. 固定条目（每篇必出）

- study_design：`design_statement`、`design_matches_question`、`design_features`
- evidence_sufficiency：`sample_size`、`sample_size_justification`、`effect_estimate_precision`、`multiplicity`
- bias_risk：`selection_bias`、`performance_bias`、`detection_bias`、`attrition_bias`、`reporting_bias`
- reporting_completeness：`primary_outcome`、`harms`、`limitations`、`funding_coi`、`data_availability`

适用性裁剪（`SKIP_FIXED_BIAS`，v1.3.0 扩展）：当类型检查点已承担某固定偏倚条目的
构念时，不重复出行；观察性/横断面/诊断/病例报告没有「治疗分配盲法」构念，
performance_bias（或连同 selection/detection/reporting）由设计类检查点承担。
cohort 的 selection/performance/detection/reporting 由 eligibility、
exposure_measurement、confounding_adjustment、follow_up_completeness、
immortal_time 承担；case_report 的偏倚领域不适用（单病例无对照、无分配、
无预设结局），由 diagnostic_basis、follow_up 承担。裁剪保证不把不适用领域
硬判成「证据不足」——那是对证据范围的错误声明。

## 4. 类型检查点（type_scope 标类型，识别到才出）

| study_type | 检查点（family） |
| --- | --- |
| rct_parallel / rct_crossover / cluster_rct | randomization_sequence、allocation_concealment、blinding_participants、blinding_outcome_assessor、protocol_registration(reporting)、selective_reporting |
| rct_crossover 追加 | washout、carryover、period_effect、paired_analysis(sufficiency) |
| cohort / quasi_experimental | eligibility(design)、exposure_measurement(design)、confounding_adjustment、follow_up_completeness、immortal_time |
| case_control | control_selection、matching(design)、recall_bias |
| cross_sectional | sampling_frame(design)、response_rate(sufficiency)、measurement_validity |
| systematic_review / meta_analysis | search_dates(reporting)、databases_listed(reporting)、eligibility_criteria(reporting)、dual_screening、rob_tool(reporting)、heterogeneity(sufficiency)、publication_bias、certainty_of_evidence(sufficiency) |
| diagnostic | reference_standard、spectrum_bias、indeterminate_handling(reporting) |
| animal_preclinical | animal_randomization、animal_allocation_concealment、animal_blinding、animal_sample_size(sufficiency)、inclusion_exclusion(reporting) |
| case_report | diagnostic_basis(reporting)、follow_up(reporting) |

**类型二次复核（v1.3.0）**：类型由两套独立模式各判一次——（A）方法/结果侧命名句
（primary），（B）标题/摘要侧命名句（secondary）。一致写
`study_type_check{primary, secondary, agree: true}`；不一致写 `agree: false`，
两段引文都留，取方法/结果侧的一套，并在 `状态说明.conflicts` 记 `type_conflict`。

## 5. 判级规则与阈值（每行 threshold 字段写明命中的一句）

1. 证据优先：methods、results > body > abstract。摘要不能给
   支持 / 明确存在 / 未见迹象；只有摘要出处时降级（bias→证据不足，
   design→部分支持），并写一条 `abstract_downgrade` scale_effect。
2. 「未实施 / 未采用 / 开放标签 / 由研究者分配」→ `明确存在`；
   「未描述 / 未报告 / 未说明」→ `证据不足`（absence=true，已定位）。
3. 报告族：原文自述「未报告不良事件」→ `未报告`（有引文）；自述
   「未收集」→ 同为 `未报告`，且 reporting_bias 判 `明确存在`；
   找不到句子 → reporting 族 `未报告`、bias 族 `证据不足`，进复核队列。
4. `不可评价` 只给「该文档无文本层」或类型 `unclear`；条目适用但无
   支持句也不是缺失句时写 `证据不足`，不写 `不可评价`。
5. 冲突：风险句与保护句同存时保留 `明确存在`，两段引文写进
   `状态说明.conflicts`；保护句与缺失句同存时保留缺失句，写
   `absence_not_risk` scale_effect（含前后等级与双引文）。
6. **保护句规则族（v1.3.0）**：随机化、分配隐藏、盲法、样本量计算、失访说明、
   预设结局、利益冲突、数据可得等「保护句」常见写法补齐为规则族
   （`EXTRA_PROTECT`/`EXTRA_PRESENT`，recheck 镜像同一份）。目标是找到原文
   已有的保护句，把该行的等级从无证据的 `证据不足` 抬到有保护的
   `未见迹象`/`已报告`——只找证据，不改判。
7. **判级—引文极性自检（v1.3.0）**：每行判级后回读自己的 quote，按极性词表核一次；
   引文含「未实施 / open-label / no washout」却判 `未见迹象`，或引文含
   「blinded / randomly assigned」却判 `明确存在`，都是自相矛盾，一律降为
   `证据不足` 并记入 `verification.grade_quote_conflicts` 与 conflicts。
   这一层只减少错判，不增加判级。
8. 总等级只由适用 bias_risk 行机械汇总：任一 `明确存在` → 高风险；
   否则任一 `可能存在` → 中等风险；否则任一 `证据不足` → 证据不足；
   否则适用行 ≥3 且全为 `未见迹象` → 低风险；无可判定行 → 不可评价。
   `overall.threshold` 写命中的那一句，`from_items` 列参与计算的行。
9. **区间分级（v1.3.0）**：`overall.bounds{optimistic, point, pessimistic,
   unresolved[]}`——把未决行（证据不足/可能存在/不可评价）分别按最好情形
   （未见迹象）与最坏情形（明确存在）代入同一条阶梯得到两个端点；
   `point` 仍用原阶梯；`unresolved[]` 列出参与的行。`decision_rule` 写明：
   点估计用于结论，区间只做敏感性说明，不改等级。
10. 复核队列 = 可能存在 / 证据不足 / 不可评价 / conflict 的行，每条给
    `why` 与唯一 `opens`（无引文条目指向方法节首页）。
    `human_review_item_count` 恒等于队列长度。

## 6. 算术核对（calc 行，evidence_sufficiency 族，v1.3.0 扩到 8 项）

`n_enrolled_vs_analyzed`、`group_sum`、`percent_denominator`、`ci_p_mismatch`、
`effect_from_means`、`events_exceed_n`、`baseline_imbalance`（组间基线差与
「均衡」声明矛盾）、`timepoint_missing`（声称随访到某时点但结果只给中间时点）。
每条给出两个数字各自的原文片段与 `{a, b, op, tolerance, verdict}`；任一侧
解析不唯一就不出判级行，只在 `self_check.ambiguous_calcs` 记「未核对」，不猜。

## 7. 适用文献类型与依赖

rct_parallel、rct_crossover、cluster_rct、quasi_experimental、cohort、
case_control、cross_sectional、diagnostic、systematic_review、
meta_analysis、case_report、animal_preclinical、in_vitro、qualitative、
unclear。依赖：`pdftotext`（poppler，PDF 抽取）；其余为 Python 3 标准库。
脚本以 `Path(__file__).parent` 定位，从任意工作目录可跑。

## 8. 限制与 boundary

- versus_generic_summary：泛化摘要复述结论；本量表每行可重放（有 locator/
  rule_id/threshold）。数字对照见 `docs/BOUNDARY.md` 与 `docs/GAIN.md`。
- versus_reporting_checklist：报告清单只查有无；本量表区分「原文自述
  未报告」（有引文）与「找不到句子」（进队列）。
- versus_editor_screen：编辑初筛给整体印象；本量表总等级由 bias_risk
  适用行按阈值机械汇总，可重算（含 bounds 区间）。
- 不替代：同行评审、完整 CONSORT/PRISMA 清单、RoB 2/ROBINS-I、临床或
  政策决策。
- 检索层只在本地语料上运行，不联网、不发明文献；无查询日志时明确降级
  为语料筛选（`queries[].source=local_synthetic`），`counts` 与
  `resolution_summary` 写明，不假装做过联网检索。