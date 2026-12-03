# output_contract 履约说明

`/input/case.json` 是输入契约的来源。常见结构（字段名以评测方实际为准）：

```json
{
  "case_id": "case-xxx",
  "output_contract": {
    "cleaned_table": "清洗表路径",
    "statistical_results": "统计结果路径",
    "figures": "图表路径",
    "analysis_report": "解读报告路径"
  },
  "data": { "columns": ["..."], "rows": [["...", "..."]] }
}
```

也支持 `output_contract` 为字段名数组，或 `data_path` / `db_path` 指向
`/input` 下的 CSV/JSON/SQLite 文件。

## result.json 的固定结构

1. `case_id` 必含。
2. `output_contract` 的**每个键都平铺到 result.json 顶层**，值要么是
   `/app/output` 下的相对产物路径，要么是 `null`（并在 `uncertainty`
   中写明「无对应产物可填，绝不猜测」）。
3. `status` 三态：`complete`（全流程退出码 0 且契约核验无缺口）、
   `partial`（有缺口，附 `status_reason`）、`failed`（未处理异常）。
4. `analysis`：描述统计 + 检验 + 效应量 + 置信区间 + 解读。
5. `cleaning`：缺失 / 重复 / 异常 / 类型转换 / 零方差，每项带规则。
6. `sources`：`/app/output` 下实际存在的产物清单。
7. `uncertainty`：无数据、契约字段无产物、零方差、假设不成立、单位不明等。
8. `change_records`：六要素记录（time/action/object/evidence/result/note）。

## 契约字段到产物的映射（reproduce.py 内 `_artifact_map`）

- 含 `clean`/`清洗`/`table`/`csv` → `cleaned_data.csv`
- 含 `stat`/`统计`/`result`/`结果`/`summary` → `stats_results.json`
- 含 `fig`/`图`/`plot`/`chart`/`png` → `figures/` 下产物
- 含 `report`/`报告`/`interpret`/`解释` → `analysis_report.md`
- 含 `log`/`日志`/`change`/`记录` → `run.log` / `change_records.jsonl`
- 含 `missing`/`缺失`/`outlier`/`异常`/`duplicate`/`重复` → `cleaning_report.json`
- 兜底：键名与产物文件名大小写不敏感的包含匹配；仍无则 `null` + 原因。

映射不到就用 `null`，绝不填占位符或编造路径。
