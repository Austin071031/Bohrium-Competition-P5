# 示意输出（EXAMPLE）

本文件是 `examples/minimal` 的示意输出，不是正式案例结果，也不冒充评分答案。
它展示 `result.json` 中 `findings[]` 的字段如何落位；实际运行时以脚本和闸门
写出的 `/app/output/result.json` 为准。

## 示意 findings

| ID | 定位 | 原文摘录 | 判定 | 严重度 | 修改建议 | 规则号 |
| --- | --- | --- | --- | --- | --- | --- |
| F-001 | `paper.md:L8-L8` | We conclude that remote work causally improves team productivity by 23% [1]. | unsupported | critical | 把主结论改为关联表述，删去 23% 因果增幅，或补充能识别因果效应的研究。 | B2/B3 |
| F-002 | `paper.md:L7-L7` | We examined whether remote work increased team productivity in 120 knowledge workers. | unsupported | major | 将摘要样本量改为实际分析的 96，或说明 120 到 96 的排除过程。 | A2 |
| F-003 | `paper.md:L17-L17` | No control group was assigned, and the analysis compared remote and office workers. | partially_supported | major | 把因果动词改为“相关/关联”，并说明未随机分配带来的混杂。 | C1 |
| F-004 | `paper.md:L28-L28` | The remote group reported 23% higher productivity than the office group (95% CI −0.02 to 0.31, p = 0.04). | partially_supported | major | 报告区间跨 0 与 p 值的不一致，避免把该结果写成确定的正效应。 | D1 |
| F-005 | `paper.md:L33-L33` | Because remote workers reported higher productivity, remote work causes higher productivity. | partially_supported | major | 由“报告更高”改为“与更高自评产出相关”，并补对照/纵向证据。 | E1 |
| F-006 | `paper.md:L31-L31` | ## Discussion | undetermined | suggestion | 增加数据与代码可用性声明；若确实无法共享，写明限制与申请方式。 | F3 |

## 示意 checked_clean

| Claim | 定位 | 依据 |
| --- | --- | --- |
| C-005 | `paper.md:L15-L15` | 方法节样本量与摘要的 120 一致；冲突发生在结果节的分析样本 96，需另报 A2。 |

## 示意覆盖

- 六类：事实核验 `findings`、引用支持 `findings`、方法设计 `findings`、
  统计报告 `findings`、论证链 `findings`、学术规范 `findings`。
- 章节：摘要、方法、结果、讨论均有条目；参考文献条目存在但 [2] 全文不在
  输入内，相关句子保留为 `undetermined` 并写入 `uncertainties`。
- 状态：由于存在 `undetermined`，正式运行应写 `partial`，不能为了好看改成
  `success`。
