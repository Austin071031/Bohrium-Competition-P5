# 与已有方案的边界（BOUNDARY）

本表是**基于本量表条目数**的可复算估计，不是「比已有方案好 X 分」的声明。评审可按
`scripts/contrast.py` 与 `examples/` 复跑核对每行数字。三条既有方案指题面方向 4 提到的：
通用方案摘要、公开报告清单、期刊编辑初筛。

## 条目池口径

- `本量表条目数`：`appraise.SCALE` 中四族条目 + 类型检查点（15 种类型的检查点并集），
  对一篇给定的全文文献，规则层实际出多少行由 `study_type` 决定（固定条目 + 该类型检查点）。
  以 `examples/case_a` 的两篇全文为例：RCT 出 18 行、队列出 19 行，合计 37 行。
- 每条既有方案能「覆盖」的条目数 = 它在这 37 行上能给出**可复核判断**（有到句/表的证据锚点，
  或明确声明不适用）的行数。

## 表格（可复算数字）

| 方案 | 可判定条目数（case_a 两篇 37 行口径） | 需人工判定条目数 | 判定依据可信度 | 说明 |
| --- | --- | --- | --- | --- |
| 本量表 v1.3.0（full 策略） | 35（decisive/有引文 31；另 4 行为不足/未报告且带规则） | 2（进 review_queue，给 opens） | 引文到页/行/节/表，`rule_id`+`threshold` 可重放；`recheck.py` 独立复算 | 逐行有 locator 与重放规则；有 `overall.bounds` 区间 |
| 通用方案摘要（generic） | 2（仅摘要关键词级整体印象） | 35（未按条目给证据） | 无引文校验，整体印象不可重放 | `contrast.py` 同批输出，见 `docs/GAIN.md` |
| 公开报告清单（CHECKLIST） | 报告族条目可查「有无」（约 5/37 直接对应） | 偏倚族与设计族条目通常需人工读全文 | 勾选制，无到句/表定位 | 本量表把「原文自述未报告」与「找不到句子」分开，两者都可定位 |
| 期刊编辑初筛（EDITOR SCREEN） | 整体印象（约 1/37） | 36（需逐条人工确认） | 依赖编辑经验，无结构化重放 | 本量表总等级由 bias_risk 适用行按阈值机械汇总，可重算 |

## 可复算路径

- `python3 scripts/contrast.py --case examples/case_a --work work`：full vs generic 的逐指标表
  （见 `docs/GAIN.md`），覆盖脚本内 `run_full()` 与 `generic.generic_report()`。
- `python3 scripts/run.py --self-check`：跑包内 `tests/selftest.py`，对三个 examples 复核
  decisive_ratio、队列、bounds、adjudication、recheck 全 PASS。
- 条目计数源：`scripts/appraise.py` 的 `FIXED_ITEMS`、`TYPE_CHECKS`、`SKIP_FIXED_BIAS`；
  每行 `type_scope` 标记是否为类型检查点。

## 边界声明

- 不替代：同行评审、完整 CONSORT/PRISMA 清单、RoB 2 / ROBINS-I、临床或政策决策。
- 本表数字只在示例输入上成立，不推广为对所有文献的常数；评审以复跑命令为准。
- 「判定依据可信度」为机制描述（有定位 vs 无定位），不是分数差。