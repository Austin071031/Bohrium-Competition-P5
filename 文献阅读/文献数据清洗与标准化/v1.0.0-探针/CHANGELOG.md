# v1.0.0-探针

父版本：无。

本版是一份能跑通的最小骨架，不加方向检查。

- 提供一条运行命令 `python3 /skills/weekly-skill/scripts/run.py`，在 Harbor 默认路径下读取 `/input/case.json` 与抽取表，于 `/app/output` 落下带 `output_contract` 和 `case_id` 的 `result.json`。
- 管线收成五段：分类、有界机械修复、交付核验、契约预填、一条运行命令。
- 编号规则 R01–R07：同义字段映射、已知单位换算（保留原值与公式）、浅层数字格式归一、缺值保持空缺、未知单位进入待确认、同一身份键的等价重复与数值冲突分别标记且不裁决。不同来源或条件不合并。
- 证据定位为 `file:line`。不能确定的契约字段写实测事实并标 draft，不留 FILL。
- 同时写出 `cleaned_table.csv`、`change_log.json`、`pending_review.json`。本地夹具 9 行抽取记录上退出码为 0，主文件落盘。
