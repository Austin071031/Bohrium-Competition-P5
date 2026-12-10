# 论文逻辑与论证审查报告

- case_id: `AB3-DM-COHORT-001`
- status: `success`
- findings: 7

本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。

## 问题清单

| 编号 | 定位 | 原文摘录 | 类型 | 严重度与依据 | 修改建议 | 规则 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-001 | paper.md:L7 | intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) | fact_error | major: 主结论受影响=是：1.7 个百分点（95% CI 1.2–2.2）是摘要唯一的主效应量，正文同一口径只报告 0.9（0.6–1.2），主结论的数值与区间被改写；可修正=改一句，把摘要效应量与区间换成正文的 0.9（0.6–1.2）；影响复现=否，正文已给出估计值与区间，口径澄清后即可重复。 | 把摘要数值句改为“the adjusted between-group difference in HbA1c was 0.9 percentage points (95% CI 0.6 to 1.2)”，与 paper.md:L53 保持一致。 | NUM-01 | confirmed |
| F-005 | paper.md:L7 | **Results.** Among 1486 participants, intensive lifestyle counselling reduced HbA1c by 1.7 percentage points compared with usual care (95% CI 1.2 to 2.2; p < 0.001) and proved that structured counselling reverses insulin resistance. | linkage_break | major: 主结论受影响=是：摘要把结果提到 confirm 级的机制结论并宣称“compared with usual care”的对照，而正文只交付就诊分层的关联，强度与比较框架都超出正文支撑；可修正=改一句，按正文分层口径重写摘要并把 prove/reverse 降为关联；影响复现=否，正文血糖数值完整可复现。 | 把摘要结果句改为“Higher counselling attendance was associated with a larger HbA1c reduction (adjusted between-group difference 0.9 percentage points, 95% CI 0.6 to 1.2)”，删除未交付的 usual-care 对照与未被测量的机制结论。 | SEC-01 | confirmed |
| F-003 | paper.md:L9 | Structured lifestyle counselling prevents diabetes complications | causality_confusion | critical: 主结论受影响=是：摘要把“预防并发症”作为核心结论，因果动词 prevent 承载该主张，而研究非随机且完全未测量并发症结局，结论方向不被设计支持；可修正=改一句，因果动词降为关联并把结局限定在血糖控制；影响复现=否，暴露与结局的测量方式已在方法节写明。 | 把“Structured lifestyle counselling prevents diabetes complications”改为“Structured lifestyle counselling was associated with improved glycemic control in this cohort”，并说明并发症结局未被测量。 | RSN-04 | confirmed |
| F-004 | paper.md:L9 | should be adopted as the standard of care in all clinics | reasoning_gap | major: 主结论受影响=是：该句是研究结论的落点，把四家城市诊所一年观察的结果推广为所有诊所的标准照护；可修正=改一句，限定适用场景并把建议降为待验证；影响复现=否，机构数、时间窗与纳入条件均已报告。 | 把“should be adopted as the standard of care in all clinics”改为“warrants evaluation as a standard care component in similar urban primary-care settings”，并补充分层（机构类型、城乡）数据后再谈推广。 | RSN-05 | confirmed |
| F-007 | paper.md:L31 | A total of 1490 patients were enrolled. | evidence_gap | minor: 主结论受影响=否：4 例的差额不改变效应方向或显著性，只影响分析集口径；可修正=改一句，补一句排除例数与原因即可闭合；影响复现=是，缺排除说明时他人无法重建分析集，故不降为 suggestion。 | 在结果节首句后补一句“Of the 1490 enrolled patients, four were excluded because of [reason], leaving 1486 in the analysis”，或补充受试者流程图（enrolment–analysis）。 | FAC-01 | confirmed |
| F-006 | paper.md:L59 | Because reductions grew with attendance, lifestyle counselling drives the observed improvement in glycemic control. | causality_confusion | major: 主结论受影响=是：该句是讨论对主效应的因果解释，用 drive 把关联改写成因果，主结论的因果方向依赖它；可修正=改一句，把因果动词降为关联；影响复现=否，分层均值与调整差已在结果节完整报告。 | 把“lifestyle counselling drives the observed improvement in glycemic control”改为“lifestyle counselling is associated with the observed improvement in glycemic control”。 | RSN-04 | confirmed |
| F-002 | paper.md:L61 | These findings confirm that structured counselling reverses insulin resistance. | evidence_gap | major: 主结论受影响=是：该句用 confirm 级动词给出讨论最强结论，摘要同名主张亦由其支撑，结论的机制方向依赖未测终点；可修正=改一句强度并把机制主张移出结论，或补充胰岛素抵抗指标；影响复现=否，血糖指标与分层结果已在正文完整给出。 | 把“confirm that structured counselling reverses insulin resistance”改为“suggest that structured counselling improves glycemic control”，若要保留机制结论须补充胰岛素抵抗指标（如 HOMA-IR）的基线与 12 个月随访数据。 | RSN-01 | confirmed |

## 检查项四态

| 要求 | 状态 | 对应 finding 或判读项 | 理由 |
| --- | --- | --- | --- |
| REQ-01 Review the manuscript for logic and argumentation problems. | issue | F-006 | 已定位到问题条目 |
| REQ-02 whether every author claim is supported by the evidence in the input; | issue | F-002 | 已定位到问题条目 |
| REQ-03 whether numbers are consistent across the abstract, methods, results and tables; | issue | F-001 | 已定位到问题条目 |
| REQ-04 whether the study design supports the causal verbs used; | issue | F-003 | 已定位到问题条目 |
| REQ-05 whether promises made in the introduction are delivered in the results; | pass | Q-008 | 已判读且未发现问题 |
| REQ-06 whether the abstract strength matches the body evidence; | issue | F-005 | 已定位到问题条目 |
| REQ-07 whether the conclusion follows from the study design. | issue | F-004 | 已定位到问题条目 |

## 六类覆盖

| 类别 | 状态 |
| --- | --- |
| fact | findings |
| citation_support | findings |
| method | findings |
| statistics | checked |
| argument | findings |
| norms | checked |

## 跨节四组对照

| 对照 | 状态 |
| --- | --- |
| promise_delivery | pass |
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
