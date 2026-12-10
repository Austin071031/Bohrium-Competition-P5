# 论文逻辑与论证审查报告

- case_id: `AB3-DM-COHORT-001`
- status: `partial`
- findings: 6

本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。

## 问题清单

| 编号 | 定位 | 原文摘录 | 类型 | 严重度与依据 | 修改建议 | 规则 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-004 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | linkage_break | major: 主结论受影响=是（摘要效应量 1.7 与正文 0.9 不一致，改变主要结果的数值）；可修正=把摘要数字改为与正文一致的 0.9（95% CI 0.6-1.2）；复现受影响=否（正文数据完整）。 | 把摘要中的“reduced HbA1c by 1.7 percentage points”改为与结果节一致的“the adjusted between-group difference was 0.9 percentage points (95% CI 0.6 to 1.2)”。 | SEC-01 | confirmed |
| F-005 | paper.md:L9 | **Conclusions.** Structured lifestyle counselling prevents diabetes complications and should be adopted as the standard of care in all clinics. | reasoning_gap | major: 主结论受影响=是（"prevents diabetes complications"与"standard of care in all clinics"是摘要结论的核心声明）；可修正=降为关联表述，或补充并发症结局与代表性证据；复现受影响=否（设计已报告，但结论超出可测范围）。 | 把“prevents diabetes complications and should be adopted as the standard of care in all clinics”降为“was associated with improved glycemic control in the four participating clinics”，或补充并发症结局与多中心代表性证据后再作推广。 | RSN-01 | confirmed |
| F-006 | paper.md:L15 | We will test whether the benefit of lifestyle counselling is dose-dependent across attendance levels. | linkage_break | major: 主结论受影响=是（剂量依赖性检验是引言声明的核心分析目标）；可修正=补充分层剂量数据与剂量效应趋势检验，或改写承诺句；复现受影响=是（承诺的检验缺失，他人无法复现该分析）。 | 补充分层剂量（连续 sessions 数）数据与剂量效应趋势检验，或把 L15 的承诺改为仅比较高低出勤两组。 | LNK-01 | confirmed |
| F-002 | paper.md:L31 | A total of 1490 patients were enrolled. | fact_error | major: 主结论受影响=是（样本口径不一致动摇主要结果可信度）；可修正=补充入组与排除流程图及人数说明；复现受影响=是（缺排除说明无法重建分析样本）。 | 补充入组与排除的受试者流程图及人数数据，或在结果节将“1486”改为与入组人数一致的“1490”并说明排除标准。 | NUM-01 | confirmed |
| F-003 | paper.md:L59 | Because reductions grew with attendance, lifestyle counselling drives the observed improvement in glycemic control. | causality_confusion | major: 主结论受影响=是（"drives"是讨论主结论的因果动词）；可修正=把“drives”改为“is associated with”并补充混杂敏感性分析；复现受影响=否（数据已报告）。 | 把“drives”改为“is associated with”，并补充对基线 HbA1c、用药与就诊频次的敏感性分析。 | RSN-04 | confirmed |
| F-001 | paper.md:L61 | These findings confirm that structured counselling reverses insulin resistance. | evidence_gap | major: 主结论受影响=是（"reverses insulin resistance"是摘要结果与讨论的强声明）；可修正=改一句表述，或补充胰岛素抵抗测量；复现受影响=否（已报告的数据不变）。 | 将“reverses insulin resistance”改为“is associated with a lower HbA1c”，或补充胰岛素抵抗（HOMA-IR）测量数据后再下该结论。 | RSN-01 | confirmed |

## 检查项四态

| 要求 | 状态 | 对应 finding 或判读项 | 理由 |
| --- | --- | --- | --- |
| REQ-01 Review the manuscript for logic and argumentation problems. | pass | Q-004 | 已判读且未发现问题 |
| REQ-02 whether every author claim is supported by the evidence in the input; | issue | F-001 | 已定位到问题条目 |
| REQ-03 whether numbers are consistent across the abstract, methods, results and tables; | issue | F-002 | 已定位到问题条目 |
| REQ-04 whether the study design supports the causal verbs used; | issue | F-003 | 已定位到问题条目 |
| REQ-05 whether promises made in the introduction are delivered in the results; | pass | Q-008 | 已判读且未发现问题 |
| REQ-06 whether the abstract strength matches the body evidence; | issue | F-004 | 已定位到问题条目 |
| REQ-07 whether the conclusion follows from the study design. | issue | F-005 | 已定位到问题条目 |

## 六类覆盖

| 类别 | 状态 |
| --- | --- |
| fact | findings |
| citation_support | findings |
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

- 未判读队列条目 12 条
