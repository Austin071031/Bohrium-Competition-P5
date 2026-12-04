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
2. `output_contract` 的**每个键都平铺到 result.json 顶层**。值的优先级：
   ① 键名匹配到计算统计量（p_value、effect_size、cohens_d、hedges_g、
   rank_biserial_r、eta_squared、epsilon_squared、ci95、r_squared、slope、
   mean_diff、significant、conclusion、verdict 等）→ 填实测值；② 匹配到产物
   → 填 `/app/output` 下的相对路径；③ 都没有 → 填 `null` 并在 `uncertainty`
   写明「无计算值且无产物可填，绝不猜测」。
3. `status` 三态：`complete`（全流程退出码 0 且契约核验无缺口）、
   `partial`（有缺口，附 `status_reason`）、`failed`（未处理异常）。
4. `conclusion`：结构化结论——verdict、primary_test、p_value、effect_size
   （name/value/label）、ci95、practical_significance、caveats、
   needs_human_review。
5. `data_dictionary`：每个字段的 kind / role（group/target/predictor/measure/
   id）/ unit / unit_stated。
6. `analysis`：描述统计 + 检验 + 效应量 + 置信区间 + 解读；含
   `multiple_regression`（多预测变量时）、`chart_choice`（图选择）。
7. `chart_choice`：组间 `boxplot` / 多重回归 `residual_plot` / 单预测变量
   `scatter_with_fit`，含 `measure` 与 `not_this`。
8. `data_provenance`：数据来源与读入行/列数；SQLite 时含选中的表名。
9. `sqlite_tables_skipped`：SQLite 多表时未选中的表名（单表无此字段）。
10. `cleaning`：缺失 / 重复 / 异常 / 类型转换 / 零方差，每项带规则。
11. `sources`：`/app/output` 下实际存在的产物清单。
12. `uncertainty`：无数据、契约字段无产物、零方差、假设不成立、`unit_unbound` 等。
13. `change_records`：六要素记录（time/action/object/evidence/result/note）。

## 契约字段到产物的映射（reproduce.py 内 `_artifact_map`）

- 含 `clean`/`清洗`/`table`/`csv` → `cleaned_data.csv`
- 含 `stat`/`统计`/`result`/`结果`/`summary` → `stats_results.json`
- 含 `fig`/`图`/`plot`/`chart`/`png` → `figures/` 下产物
- 含 `report`/`报告`/`interpret`/`解释` → `analysis_report.md`
- 含 `log`/`日志`/`change`/`记录` → `run.log` / `change_records.jsonl`
- 含 `missing`/`缺失`/`outlier`/`异常`/`duplicate`/`重复` → `cleaning_report.json`
- 兜底：键名与产物文件名大小写不敏感的包含匹配；仍无则 `null` + 原因。

映射不到就用 `null`，绝不填占位符或编造路径。
