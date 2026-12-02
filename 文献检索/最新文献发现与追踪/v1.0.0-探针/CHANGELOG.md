# 变更记录

## v1.0.0-探针

首份可运行骨架，父版本无。

- 用一条 `python3 scripts/run.py` 跑通分类、有界机械修复、交付核验、契约预填。
- 只对本地快照与当前导入做增量比对和去重（DOI / arXiv / 归一化标题+第一作者），写出带 `output_contract` 字段和 `case_id` 的 `/app/output/result.json`。
- 证据尽量带 `file:line`；结果不全时写诚实的 `partial`，不留 `FILL`，不访问在线索引，不加题面六个方向的额外检查。
