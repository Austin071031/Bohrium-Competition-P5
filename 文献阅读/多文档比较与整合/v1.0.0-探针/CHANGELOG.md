# 变更记录

## v1.0.0-探针

- 新增可运行骨架：一条命令读取 `/input/comparison-workorder.json`、`/input/case.json`、`task.md` 和语料，按统一字段抽取比较矩阵，格子带 `source_document_id` 与 `paragraph_id`。
- 在定量综合前对 task、metric、units、material、pollutant、budget 做可比性判定；不可比与未报告条件保留，不合并不同数据集或染料。
- `/app/output/result.json` 预填输入里的 `output_contract` 字段和 `case_id`；不能确定的值写实测事实并标 draft，不留占位符。
