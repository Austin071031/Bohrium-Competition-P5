# CHANGELOG

## v2.0.0 (2026-12-15) — 防御审计

- 新增：改稿后的**四不变量审计**（D1 无据疑虑 / D2 先立后否 / D3 空泛退让 / D4 边界丢失），
  逐句判定并就地修复 D1–D3。
- 新增：`references/audit-invariants.md`——症状、记录判据、修复动作与 D4 的处置。
- 新增：`--audit PATH` 单稿复核模式，退出码 0 干净 / 1 有违规 / 2 缺输入。
- 新增：`/app/output/audit_report.json`——每条 finding 带 `invariant`、`locator`、`basis`、修复动作与 `passed`。
- 交付核验：`discussion.md` 与 `result.json` 必须存在且可解析；修复后正文是原稿子序列。
- 契约预填：复制 `output_contract` 全字段，缺字段标 `draft`，不留占位符。
- 自检：`scripts/selfcheck.py` 21 条断言，退出码 0。
- 合成示例 `examples/example-c02/`，附 `output.sample/`。

## v1.0.0 (2026-12-03) — 探针

- 能跑通的最小骨架：规范化空白并预填完整讨论与 result.json，不加方向检查。
