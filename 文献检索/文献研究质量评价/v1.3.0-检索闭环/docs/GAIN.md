# 增益对照表（GAIN）

> **本地自建对照，用于说明规则差异，不是平台固定的基础 Agent 白板，也不代表评审结论。**

同批输入（`examples/case_a`）、同一量表口径下，两种策略的可复算差异：
`full` = 本版 v1.3.0 策略（检索层 + 量表 + 引文校验 + 区间 + 裁决）；`generic` = 刻意朴素的
「泛化摘要」基线（只用摘要、只给整体等级、引文不做存在性校验、不识别类型检查点）。

| metric | full (本版策略) | generic (泛化摘要) |
| --- | --- | --- |
| rows_total | 37 | 2 |
| rows_with_verified_quote | 31 | 0 |
| decisive_ratio | 0.946 | 0.5 |
| type_checkpoints_covered | 11 | 0 |
| calc_findings | 0 | 0 |
| queue_total | 2 | 0 |
| label_traced_to_threshold | 37 | 0 |

复跑命令：

```bash
python3 scripts/contrast.py --case examples/case_a --work work
# 覆盖表格：contrast 打印同一张表并写 work/contrast.json
```

逐行口径（与 result.json / summary 布尔一致）：

- `rows_total`：产物行总数（full 的 appraisal.rows 合计；generic 每篇仅 1 行整体印象）。
- `rows_with_verified_quote`：带引文且能回到原文定位的行数（generic 不做引文校验，恒 0）。
- `decisive_ratio`：非 `证据不足/不可评价` 的行占比（与 `summary.decisive_ratio` 同一算法；
  full 在 `evidence_sufficiency` 等族也有 `不足`/`未报告` 行，故 ratio 低于 1 是诚实的）。
- `type_checkpoints_covered`：`type_scope != fixed` 的类型检查点行数（generic 恒 0）。
- `calc_findings`：算术核对 `calc` 判级行数。
- `queue_total`：`human_review_item_count` 合计（generic 不产生复核队列，恒 0）。
- `label_traced_to_threshold`：带 `rule_id` 且带 `threshold` 的可重放行数。

结论边界：本表只说明「同一输入下两种机制在可复核字段上的差异」，不换算成任何评分，
不代表平台白板，不写进 result.json，不进 summary。