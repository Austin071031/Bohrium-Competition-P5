# 最小调用示例（示意，不冒充正式案例结果）

本目录是一组**示例输入**，用于说明接口与完整使用流程，不是题目的正式案例。

- `case.json`：示例输入契约（`case_id`、`output_contract`、内嵌数据）。
- `task.md`：示例任务说明（两组比较 + 描述统计 + 效应量 + 置信区间 + 解读）。

## 调用方式

```bash
python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output
```

## 示意输出（节选，标为示例）

`/tmp/output/result.json` 会包含：

```json
{
  "case_id": "example-two-group",
  "status": "complete",
  "cleaned_table": "cleaned_data.csv",
  "statistical_results": "stats_results.json",
  "figures": ["figures/biomarker_by_group_boxplot.png"],
  "analysis_report": "analysis_report.md",
  "analysis": { "...": "描述统计、检验、效应量、置信区间、解读（示意）" }
}
```

示意输出不代表题目正式案例的答案或得分。
