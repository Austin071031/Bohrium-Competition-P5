# local-study-quality-v1 量表定义（version 1.2.0）

## 1. 量表定义

`local-study-quality-v1` 把一篇本地文献转成「维度—判断—证据—等级」评价表。
每一行是一个可复核单元：family、item_id、judgment、grade、locator
（file/page/line/section/table）、quote、rule_id、threshold。等级只能由
`rule_id` 对应的规则在定位到的原文句上重放得出，或者明确记为
证据不足 / 不可评价。沉默从不升级成让人安心的等级。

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

当类型检查点已经覆盖某个固定偏倚条目的构念时，不重复出行（RCT 的
selection/performance/detection/reporting 由 randomization_sequence、
blinding_participants、blinding_outcome_assessor、selective_reporting
承担；动物临床前的 selection/performance/detection 由 animal_* 承担；
诊断研究的 selection/detection 由 spectrum_bias、reference_standard 承担）。

## 4. 类型检查点（type_scope 标类型，识别到才出）

| study_type | 检查点（family） |
| --- | --- |
| rct_parallel / rct_crossover / cluster_rct | randomization_sequence、allocation_concealment、blinding_participants、blinding_outcome_assessor、protocol_registration(reporting)、selective_reporting |
| rct_crossover 追加 | washout、carryover、period_effect、paired_analysis(sufficiency) |
| cohort / quasi_experimental | eligibility(design)、exposure_measurement(design)、confounding_adjustment、follow_up_completeness、immortal_time（准实验为前三项之一子集） |
| case_control | control_selection、matching(design)、recall_bias |
| cross_sectional | sampling_frame(design)、response_rate(sufficiency)、measurement_validity |
| systematic_review / meta_analysis | search_dates(reporting)、databases_listed(reporting)、eligibility_criteria(reporting)、dual_screening、rob_tool(reporting)、heterogeneity(sufficiency)、publication_bias、certainty_of_evidence(sufficiency) |
| diagnostic | reference_standard、spectrum_bias、indeterminate_handling(reporting) |
| animal_preclinical | animal_randomization、animal_allocation_concealment、animal_blinding、animal_sample_size(sufficiency)、inclusion_exclusion(reporting) |
| case_report | diagnostic_basis(reporting)、follow_up(reporting) |

类型识别只取方法/结果/正文的命名句（摘要做最后 fallback），记
`study_type_quote` 与定位。识别不到写 `unclear`，只出固定条目，不借用
任何类型清单。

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
6. 总等级只由适用 bias_risk 行机械汇总：任一 `明确存在` → 高风险；
   否则任一 `可能存在` → 中等风险；否则任一 `证据不足` → 证据不足；
   否则适用行 ≥3 且全为 `未见迹象` → 低风险；无可判定行 → 不可评价。
   `overall.threshold` 写命中的那一句，`from_items` 列参与计算的行。
7. 复核队列 = 可能存在 / 证据不足 / 不可评价 / conflict 的行，每条给
   `why` 与唯一 `opens`（无引文条目指向方法节首页）。
   `human_review_item_count` 恒等于队列长度。

## 6. 算术核对（calc 行，evidence_sufficiency 族）

`n_enrolled_vs_analyzed`、`group_sum`、`percent_denominator`、
`ci_p_mismatch`、`effect_from_means`、`events_exceed_n`。每条给出两个
数字各自的原文片段与 `{a, b, op, tolerance, verdict}`；任一侧解析不唯一
就不出判级行，只在 `self_check.ambiguous_calcs` 记「未核对」，不猜。

## 7. 适用文献类型与依赖

rct_parallel、rct_crossover、cluster_rct、quasi_experimental、cohort、
case_control、cross_sectional、diagnostic、systematic_review、
meta_analysis、case_report、animal_preclinical、in_vitro、qualitative、
unclear。依赖：`pdftotext`（poppler，PDF 抽取），可选 `tesseract`（本版
未启用 OCR）；其余为 Python 3 标准库。脚本以 `Path(__file__).parent`
定位，从任意工作目录可跑。

## 8. 限制与 boundary

- versus_generic_summary：泛化摘要复述结论；本量表每行可重放。
- versus_reporting_checklist：报告清单只查有无；本量表区分「原文自述
  未报告」（有引文）与「找不到句子」（进队列）。
- versus_editor_screen：编辑初筛给整体印象；本量表总等级由 bias_risk
  适用行按阈值机械汇总，可重算。
- 不替代：同行评审、完整 CONSORT/PRISMA 清单、RoB 2/ROBINS-I、临床或
  政策决策。


## 9. v1.4.0 判准增量（五段，语义与阈值）

本节是 v1.2.0 量表之上的增量定义；未列出的条目、阈值与整体级规则不变。
增量只改变「证据定位与不适用裁剪」，不改变「判级语义」：证据优先级、
抽象摘要降级、明确存在/证据不足的判级句条件、overall 阈值规则全部照旧。

1. **保护句规则族** EXTRA_PROTECT/EXTRA_PRESENT（appraise.py，recheck.py
   镜像同一份）。为以下条目扩展 protect/present/strong 匹配模式，使原文
   中真实存在的保护句被定位而不是滞留 证据不足：
   - randomization_sequence / allocation_concealment / blinding_participants /
     blinding_outcome_assessor / attrition_bias / reporting_bias /
     dual_screening / animal_randomization / animal_allocation_concealment /
     animal_blinding（protect 侧）
   - funding_coi / data_availability / primary_outcome /
     sample_size_justification（present 侧，并入 REPORT/SUFF 的 strong）
   每条扩展模式带与原模式相同的判级语义：命中 protect → 未见迹象（methods/
   results），命中 present → 已报告/充分，仅摘要命中 → 降 证据不足/部分。
   否定执行保护句：保护模式命中后紧跟 60 字符内出现执行否定词
   （could not be performed / was not possible / failed to / unable to /
   were unable / 无法(进行|执行) / 未能(实行|执行)）→ 视为风险信号判
   明确存在（例如 "Blinded outcome assessment could not be performed"）。
   检测只查模式命中点之后，避免同行较早的 "not blinded" 反转后续保护句
   （如 "The trial is registered (NCT...)"）。
2. **适用性裁剪** SKIP_FIXED_BIAS 扩展：quasi_experimental、cohort、
   case_control、cross_sectional 加入 (selection, performance, detection,
   reporting)；diagnostic 加入 performance；新增 case_report
   (selection, performance, detection, reporting)。被裁构念由类型检查点
   承担，不重复出行；不适用领域不硬判 证据不足。
3. **判级—引文极性自检** _polarity_selfcheck：对 bias_risk 决定性行，
   「未见迹象 且 引文含风险模式但无保护模式」或「明确存在 且 引文含保护
   模式但无风险模式」→ 降为 证据不足、置 conflict、记 kind=
   grade_quote_conflict。只减错判，绝不上调等级。recheck 独立重放。
4. **算术核对扩至 8 项**：新增 baseline_imbalance（基线均衡声明 + 任一侧
   相对差 >10% 的数值基线差异 → mismatch）与 timepoint_missing（声称随访
   时长 vs 结果仅报告更早时点，报告值 < 声称值一半 → mismatch）；解析不
   唯一仍只记 ambiguous_calcs，不猜。
5. **类型二次读数** study_type_check：detect_type（methods/results 优先）
   与 detect_type_secondary（仅 title/abstract）各判一次；agree=false 且
   两侧都非 unclear 时写 kind=type_conflict 保留双引文，取 methods 侧读数；
   secondary=unclear 视为 agree。appraisal 增加 study_type_check 与
   grade_quote_conflicts 两个证据字段，不加任何 v1.3.0 字段（bounds、
   adjudication、metadata_check、not_appraised 等一律不引入）。

效果证据（本机 4 篇真实材料 + 3 个增量夹具，详见 docs/failure_notes.md 第 4 节）：
Cureus 病例报告 19→15 行、队列 5→1、decisive_ratio 0.93 且 recheck 全 PASS；
F8 保护句夹具六偏倚行全部带真实引文判 未见迹象；F9 极性矛盾夹具把
"Blinded outcome assessment could not be performed" 降为 证据不足 且
recheck 重放 PASS；F10 类型冲突夹具 agree=false 且双引文进入 conflicts。
