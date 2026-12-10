# 论文逻辑与论证审查报告

- case_id: `AB3-DM-COHORT-001`
- status: `success`
- findings: 11

本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。

## 问题清单

| 编号 | 定位 | 原文摘录 | 类型 | 严重度与依据 | 修改建议 | 规则 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-003 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | fact_error | major: 主结论受影响=是：核心效应量在摘要(1.7，CI 1.2-2.2)与结果(0.9，CI 0.6-1.2)不一致且区间不重叠；可修正=改一句使摘要与结果一致；影响可复现=否，两处数字均已给出。 | 把摘要结果句中的“1.7 percentage points compared with usual care (95% CI 1.2 to 2.2”改为“an adjusted between-group difference of 0.9 percentage points (95% CI 0.6 to 1.2”，与 paper.md:L53 一致 | NUM-01 | confirmed |
| F-004 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | linkage_break | major: 主结论受影响=是：摘要以 confirm 级“proved…reverses insulin resistance”超出正文最强关联表述（L55）；可修正=改一句把摘要强度降为 suggest/associated；影响可复现=否，正文结果已报告。 | 把摘要“proved that structured counselling reverses insulin resistance”改为“was associated with a lower HbA1c” | SEC-01 | confirmed |
| F-001 | paper.md:L9 | **Conclusions.** Structured lifestyle counselling prevents diabetes complications and should be adopted as the standard of care in all clinics. | reasoning_gap | critical: 主结论受影响=是：核心结论（预防并发症+全部门诊推广）无法由12个月HbA1c队列推出；可修正=改一句表述，把结论降为与血糖控制的关联；影响可复现=否，正文数据已完整报告。 | 把“prevents diabetes complications and should be adopted as the standard of care in all clinics”改为“was associated with lower HbA1c; whether it prevents complications and should be adopted broadly requires trials with complication outcomes” | RSN-01 | confirmed |
| F-011 | paper.md:L13 | Poor glycemic control drives most diabetes complications in primary care. | reasoning_gap | minor: 主结论受影响=否：该背景句只铺垫动机，不改本次结论方向；可修正=改一句并补一条文献引用；影响可复现=否，属背景陈述。 | 把“Poor glycemic control drives most diabetes complications in primary care”改为“Poor glycemic control is a major risk factor for diabetes complications in primary care [cite]”，并补充相应文献引用 | RSN-02 | confirmed |
| F-009 | paper.md:L15 | We will test whether the benefit of lifestyle counselling is dose-dependent across attendance levels. | linkage_break | major: 主结论受影响=是：剂量依赖是引言声明的检验目标，结果只给两个出勤档的均值差、无剂量-反应检验，讨论(L59)却以“reductions grew with attendance”为因果前提；可修正=需补充分层剂量数据与趋势检验；影响可复现=是：缺该分析他人无法复现剂量结论。 | 补充分层剂量数据与剂量效应趋势检验（按 session 数分层并报告 trend test 的 β 与 p 值） | LNK-01 | confirmed |
| F-006 | paper.md:L25 | This was a prospective cohort study conducted in four urban primary-care clinics between January and December 2022. | method_design_gap | major: 主结论受影响=是：结论由观察性队列推得干预因果与推广建议；可修正=需补充随机对照或对健康依从者混杂的调整；影响可复现=是：缺少分配与混杂控制使他人无法复现因果结论。 | 补充随机对照设计，或补充对健康依从者混杂的调整分析与敏感性分析 | MET-01 | confirmed |
| F-012 | paper.md:L29 | The comparison group received usual care; the counselling group received the structured programme. | method_design_gap | major: 主结论受影响=是：结果(L51-L53)以高低出勤而非“干预 vs 常规”作对比，与摘要“compared with usual care”的对照不符；可修正=补充按干预/常规分组的对比结果；影响可复现=是：对照定义与结果分组不一致使他人的复现口径不明。 | 补充按干预组与常规组分组的 HbA1c 对比结果与分析，或在摘要明确对照为高/低出勤组 | MET-02 | confirmed |
| F-008 | paper.md:L39 | The study was approved by the regional ethics committee (approval 2022-88) and all participants gave written informed consent. | norms_issue | minor: 主结论受影响=否：伦理与知情同意齐全，仅缺数据可用性与利益冲突声明；可修正=改一句/加一段声明即可；影响可复现=是：无数据可用性声明使他人无法确认数据获取途径。 | 补充数据可用性声明与利益冲突声明（在方法末尾加一段：“Data availability: …; Conflicts of interest: none declared.”） | NRM-01 | confirmed |
| F-007 | paper.md:L55 | More frequent attendance was associated with a larger reduction in HbA1c. | evidence_gap | major: 主结论受影响=是：引言承诺的剂量依赖检验未见交付；可修正=需补充分层剂量数据与剂量效应趋势检验；影响可复现=是：缺少该分析使他人无法复现剂量结论。 | 补充分层剂量数据与剂量效应趋势检验（按 session 数分层的 trend test） | LNK-01 | confirmed |
| F-005 | paper.md:L59 | Because reductions grew with attendance, lifestyle counselling drives the observed improvement in glycemic control. | causality_confusion | major: 主结论受影响=是：讨论将关联升格为因果 drives，并支撑摘要结论；可修正=改一句把因果降为关联或补充随机设计；影响可复现=否，数据已报告。 | 把“lifestyle counselling drives the observed improvement in glycemic control”改为“lifestyle counselling is associated with the observed improvement in glycemic control” | RSN-04 | confirmed |
| F-002 | paper.md:L61 | These findings confirm that structured counselling reverses insulin resistance. | evidence_gap | major: 主结论受影响=是：该句是摘要“proved…reverses insulin resistance”的正文依据，方向性地放大结论；可修正=需补充胰岛素抵抗测量或改一句降为 suggest；影响可复现=是：缺少该结局的测量定义，他人无法复现此断言。 | 把“confirm that structured counselling reverses insulin resistance”改为“suggest that structured counselling may improve glycemic control” | RSN-01 | confirmed |

## 检查项四态

| 要求 | 状态 | 对应 finding 或判读项 | 理由 |
| --- | --- | --- | --- |
| REQ-01 Review the manuscript for logic and argumentation problems. | issue | F-001 | 已定位到问题条目 |
| REQ-02 whether every author claim is supported by the evidence in the input; | issue | F-002 | 已定位到问题条目 |
| REQ-03 whether numbers are consistent across the abstract, methods, results and tables; | issue | F-003 | 已定位到问题条目 |
| REQ-04 whether the study design supports the causal verbs used; | issue | F-005 | 已定位到问题条目 |
| REQ-05 whether promises made in the introduction are delivered in the results; | issue | F-007 | 已定位到问题条目 |
| REQ-06 whether the abstract strength matches the body evidence; | issue | F-004 | 已定位到问题条目 |
| REQ-07 whether the conclusion follows from the study design. | issue | F-006 | 已定位到问题条目 |

## 六类覆盖

| 类别 | 状态 |
| --- | --- |
| fact | findings |
| citation_support | findings |
| method | findings |
| statistics | checked |
| argument | findings |
| norms | findings |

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
