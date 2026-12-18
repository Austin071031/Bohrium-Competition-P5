# 合成示例输出（不是正式测试案例）

本目录是 `examples/generate/` 经 `scripts/admit.py` 跑出的示意输出，用于说明接口与产物结构；不是平台固定案例结果，也不代表平台分数。

- 输入：`examples/generate/`（`case.json`、`task.md`、`materials/`）
- 命令：`python3 scripts/admit.py --input examples/generate --work <work> --output <out>`
- 状态：`success`，8/8 必需章节，`verify_report.json` PASS
- 产物：`manuscript.md`、`result.json`、`admission_ledger.json`、`fact_source_map.json`、`evidence_map.json`、`citation_map.json`、`completeness.json`、`consistency_report.json`、`verify_report.json`

示例中的数值、文献与笔记均为合成 fixture，不是真实实验数据。
