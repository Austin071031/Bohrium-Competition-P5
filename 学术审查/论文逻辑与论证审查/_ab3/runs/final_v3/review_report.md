# 论文逻辑与论证审查报告

- case_id: `AB3-DM-COHORT-001`
- status: `success`
- findings: 8

本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。

## 问题清单

| 编号 | 定位 | 原文摘录 | 类型 | 严重度与依据 | 修改建议 | 规则 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-001 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | fact_error | major: 影响主结论：是——1.7（95% CI 1.2–2.2）是摘要主结果的效应量，结果节同一对比（12 个月 HbA1c 变化、百分点）只有 0.9（0.6–1.2），两区间不重叠，方向不变但效应约被放大一倍；可修正性：改一句即可，把摘要的效应量与区间换成结果节的 0.9（0.6–1.2）；复现性：是——读者无法用结果节的 1486 人数据复现 1.7 或 CI 1.2–2.2。 | 把摘要结果句改为 "The adjusted difference in 12-month HbA1c change was 0.9 percentage points (95% CI 0.6 to 1.2)"，删除 1.7 与 CI 1.2–2.2。 | NUM-01 | confirmed |
| F-007 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | linkage_break | major: 影响主结论：是——摘要把结论抬到 confirm 级（proved ... reverses insulin resistance），正文最强支撑只是结果节的关联句与单一调整差值，强度差两级以上，摘要强度决定读者对主结论的强度认知；可修正性：改一句，把 proved 降为 is consistent with，并声明未测机制；复现性：是——正文无胰岛素抵抗的任何测量，读者无法复现该机制结论。 | 把摘要结果句后半改为 "... was associated with a 0.9 percentage-point larger HbA1c reduction (95% CI 0.6 to 1.2); insulin resistance was not measured"，即 proved -> is consistent with。 | SEC-01 | confirmed |
| F-003 | paper.md:L9 | **Conclusions.** Structured lifestyle counselling prevents diabetes complications and should be adopted as the standard of care in all clinics. | causality_confusion | critical: 影响主结论：是——该句是全文的结论句（prevents diabetes complications），因果成分决定结论成立与否，而不只影响精度；可修正性：改一句，把 prevents 降为 was associated with a larger HbA1c reduction；复现性：是——研究未测任何并发症、非随机，他人无法在该设计下复现该因果结论。 | 改为 "In this four-clinic cohort, higher attendance at structured counselling was associated with a larger 12-month reduction in HbA1c; an effect on diabetes complications was not measured"。 | RSN-04 | confirmed |
| F-006 | paper.md:L9 | **Conclusions.** Structured lifestyle counselling prevents diabetes complications and should be adopted as the standard of care in all clinics. | reasoning_gap | major: 影响主结论：是——should be adopted as the standard of care in all clinics 是全文的政策主张，普适范围成分决定主张能否成立；可修正性：改一句，把 all clinics 限定为这四家城市初级保健诊所；复现性：是——样本仅来自四家城市诊所、自愿参与、应答率未记录，他人无法据此复现全诊所适用性。 | 把 "should be adopted as the standard of care in all clinics" 改为 "should be considered for wider evaluation in urban primary-care settings similar to the four studied"。 | RSN-05 | confirmed |
| F-008 | paper.md:L15 | We will test whether the benefit of lifestyle counselling is dose-dependent across attendance levels. | linkage_break | major: 影响主结论：是——剂量依赖是引言明示的研究目标（L15），也是讨论因果解释（L59）的前提，结果只给两档均值，梯度从未被检验；可修正性：需补以会话数为连续暴露的剂量—效应分析；复现性：是——承诺的分析从未报告，他人无法复现剂量依赖结论。 | 在结果节补以会话数为连续暴露的剂量—效应回归与趋势检验（系数、95% CI、趋势 p 值），并在表 1 至少分三档呈现；若不做该分析，则删去引言 “dose-dependent across attendance levels” 的承诺。 | LNK-01 | confirmed |
| F-002 | paper.md:L51 | The mean HbA1c reduction was 1.4 percentage points in the high-attendance group and 0.5 percentage points in the low-attendance group. | linkage_break | major: 影响主结论：是——剂量依赖是引言明示的检验目标（L15）与讨论因果解释（L59）的前提，结果只给两档均值，梯度从未被检验；可修正性：需补以会话数为连续暴露的剂量—效应分析；复现性：是——承诺的分析从未报告，他人无法复现剂量依赖结论。 | 在结果节补以会话数为连续暴露的剂量—效应回归与趋势检验（系数、95% CI、趋势 p 值），并在表 1 至少分三档呈现；若不做该分析，则删去引言 “dose-dependent” 承诺。 | LNK-01 | confirmed |
| F-004 | paper.md:L59 | Because reductions grew with attendance, lifestyle counselling drives the observed improvement in glycemic control. | causality_confusion | major: 影响主结论：是——该句是讨论对主结果的核心解释，把组间关联改写为驱动（drives），使结论从“相关”变为“因果”；可修正性：改一句，把 drives 降为 was associated with；复现性：是——方法节未报告任何调整变量，因果解释无法被他人复现。 | 改为 "Because the reduction was larger in the high-attendance group, higher attendance was associated with a larger improvement in glycemic control; the observational design cannot establish that counselling caused the difference"。 | RSN-04 | confirmed |
| F-005 | paper.md:L61 | These findings confirm that structured counselling reverses insulin resistance. | evidence_gap | major: 影响主结论：是——confirm ... reverses insulin resistance 是讨论层的机制主结论，全文未测量任何胰岛素抵抗指标，结论缺少必要中间环节；可修正性：改一句删除机制主张，或补 HOMA-IR／胰岛素钳夹数据；复现性：是——没有可复现的机制测量，读者无法验证该主张。 | 把 "confirm that structured counselling reverses insulin resistance" 改为 "are consistent with a benefit of structured counselling on glycemic control"；若要保留机制主张，需补 HOMA-IR、空腹胰岛素或胰岛素钳夹等胰岛素敏感性测量。 | RSN-01 | confirmed |

## 检查项四态

| 要求 | 状态 | 对应 finding 或判读项 | 理由 |
| --- | --- | --- | --- |
| REQ-01 Review the manuscript for logic and argumentation problems. | issue | F-003 | 已定位到问题条目 |
| REQ-02 whether every author claim is supported by the evidence in the input; | issue | F-005 | 已定位到问题条目 |
| REQ-03 whether numbers are consistent across the abstract, methods, results and tables; | issue | F-001 | 已定位到问题条目 |
| REQ-04 whether the study design supports the causal verbs used; | issue | F-004 | 已定位到问题条目 |
| REQ-05 whether promises made in the introduction are delivered in the results; | issue | F-002 | 已定位到问题条目 |
| REQ-06 whether the abstract strength matches the body evidence; | issue | F-007 | 已定位到问题条目 |
| REQ-07 whether the conclusion follows from the study design. | issue | F-006 | 已定位到问题条目 |

## 六类覆盖

| 类别 | 状态 |
| --- | --- |
| fact | findings |
| citation_support | checked |
| method | checked |
| statistics | checked |
| argument | findings |
| norms | checked |

## 跨节四组对照

| 对照 | 状态 |
| --- | --- |
| promise_delivery | issue |
| abstract_body | issue |
| figure_text | pass |
| cross_numbers | issue |

## 主张—证据对齐

- 设计：`cohort`（支持因果：True；有时序：True）

| claim_id | 定位 | 支撑 | 强度 | causal |
| --- | --- | --- | --- | --- |
| C-001 | paper.md:L3 | number | none |  |
| C-002 | paper.md:L5 | number | none |  |
| C-003 | paper.md:L7 | number | confirm |  |
| C-004 | paper.md:L9 | none | none |  |
| C-005 | paper.md:L13 | none | none | True |
| C-006 | paper.md:L15 | none | none |  |
| C-009 | paper.md:L21 | none | none |  |
| C-010 | paper.md:L25 | number | none |  |
| C-011 | paper.md:L27 | number | confirm |  |
| C-012 | paper.md:L29 | none | none |  |
| C-013 | paper.md:L31 | number | none |  |
| C-014 | paper.md:L33 | none | none |  |
| C-015 | paper.md:L35 | number | none |  |
| C-016 | paper.md:L37 | number | none |  |
| C-017 | paper.md:L39 | number | none |  |
| C-024 | paper.md:L59 | none | none | True |
| C-025 | paper.md:L61 | none | confirm |  |
| C-026 | paper.md:L63 | none | none |  |
| C-027 | paper.md:L65 | none | none |  |

## 限制

- 无记录的限制。
