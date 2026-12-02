# v1.0.0-探针

父版本：无。

本版是一份能跑通的最小骨架，不加方向检查。

- 提供一条运行命令 `python3 /skills/weekly-skill/scripts/run.py`，读取 `/input/case.json`（或 `input.json`）与案例 Word，于 `/app/output` 落下带 `case_id`、`result`、`evidence`、`status`、`uncertainties` 和 `output_contract` 的 `result.json`。
- 管线收成五段：分类、有界机械修复、交付核验、契约预填、一条运行命令。
- 只处理编号目标 E01 起；未编号段落不改。编号规则：R01 压缩空白，R02 删除与前一句完全相同的句子，R03 原样保留已清楚的段落。不编造事实，不把计划写成已完成研究。
- 每个目标交付可粘贴替换稿和保真核对表。证据定位为 `passages.txt:行号`。不能确定的契约字段写实测事实并标 draft，不留 FILL。
- 本题 content 未写明 Harbor 挂载路径；本探针按开荒对写作题的约定使用 `/input` 与 `/app/output`。本地夹具 8 处编号加 2 段未编号正文上退出码为 0，主文件落盘。本骨架不声称已完成去 AI 味的充分改写。
