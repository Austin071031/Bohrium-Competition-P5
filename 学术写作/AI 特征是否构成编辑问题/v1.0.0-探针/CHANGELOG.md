# v1.0.0-探针

父版本：无。

本版是一份能跑通的最小骨架，不加方向检查。

- 提供一条运行命令 `python3 /skills/weekly-skill/scripts/run.py`，读取 `/input/case.json`（或 `input.json`）与案例 Word，于 `/app/output` 落下带 `case_id`、`result`、`evidence`、`status`、`uncertainties` 和 `output_contract` 的 `result.json`。
- 管线收成五段：分类、有界机械修复、交付核验、契约预填、一条运行命令。
- 对清单或黄色高亮中的候选逐项写出编号、表达特征、仅二选一的判断、语境功能、可回查依据和处理方向。不改写原文，不扩大候选范围。形式触发不自动视为应修改。
- 有界修复仅 R01：在证据引文内压缩空白。本骨架不做语义裁断，一律记录“应保留”（draft），以保护定义、方法顺序、证据限定和结论边界。
- 证据定位为 `candidates.txt:行号`。不能确定的契约字段写实测事实并标 draft，不留 FILL。
- 本题 content 未写明 Harbor 挂载路径；本探针按开荒对写作题的约定使用 `/input` 与 `/app/output`。本地夹具 8 个候选上退出码为 0，主文件落盘。本骨架不声称已完成语境化应修改判定。
