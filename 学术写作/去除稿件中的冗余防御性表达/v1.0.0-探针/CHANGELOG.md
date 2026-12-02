# v1.0.0-探针

父版本：无。

本版是一份能跑通的最小骨架，不加方向检查。

- 提供一条运行命令 `python3 /skills/weekly-skill/scripts/run.py`，读取 `/input/case.json`（或 `input.json`）与 `/input/materials/`，于 `/app/output` 落下完整讨论正文和带 `case_id`、`result.text`、`evidence`、`status`、`uncertainties`、`output_contract` 的 `result.json`。
- 管线收成五段：分类、有界机械修复、交付核验、契约预填、一条运行命令。
- 有界机械修复只做空白规范化，不删除防御性表达，也不编造事实或把未报告因素写成具体缺陷。
- 证据定位为 `source_discussion.txt:行号`。不能确定的契约字段写实测事实并标 draft，不留 FILL。
- 官方 output-contract.md 所在 Wenyon 数据集因本机无 Vouch 会话未能下载；字段以本题 content 为准。本地合成夹具上退出码为 0，主文件落盘。本骨架不声称已完成冗余防御性表达清理。
