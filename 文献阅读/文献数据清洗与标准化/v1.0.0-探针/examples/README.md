# 最小调用示例（示意，非正式案例）

输入：`/input/case.json`、`/input/task.md`，以及案例给出的抽取记录、单位规则、行身份文件。

调用：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

示意输出（字段会随案例 `output_contract` 变化，以下仅说明接口）：

- `/app/output/result.json`：含 `case_id`、`output_contract`、`outcome`、`sources`、`uncertainty`、`change_records`
- `/app/output/cleaned_table.csv`：统一字段后的可统计表，含原值与换算值
- `/app/output/change_log.json`：行级变更，带规则编号和 `file:line`
- `/app/output/pending_review.json`：缺值、未知单位、冲突等待确认项

本目录不携带完整夹具数据。本地夹具在开发工作目录中，不把示例结果当作正式答案提交。
