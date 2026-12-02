# CHANGELOG

## v1.0.0-探针

新增一份能跑通的最小探针骨架，不加五个突破方向的检查。

- 一条命令 `python3 /skills/weekly-skill/scripts/run.py` 从本地 `/input/case.json`、`task.md` 和实际材料写出 `/app/output/result.json`。
- 管线只有五段职责：分类、有界机械修复、交付核验、契约预填、一条运行命令。
- `result.json` 预填 `case_id`、`output_contract` 以及题面的检索结果、证据记录、状态说明；不能确定的字段标明 draft，不留 FILL，不补造文献或质量等级。证据使用 file:line。
- 示例夹具为合成材料，仅说明接口，不是官方案例。
