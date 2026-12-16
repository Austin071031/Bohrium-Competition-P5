# CHANGELOG

## v2.1.0 (2026-12-16) — 证据锚点子句改稿

基于 `v2.0.0-证据账本`（attempt 162896，66.08）的同一上游方向继续迭代：

- 处置粒度从整句推进到**子句**：混合句只删防御性子句，保留带数字、CI、阴性结果、限制与建议的子句。
- 括号与数字原子化：`(Δ = +0.4, 95% CI -2.1 to +2.9)` 内部的分隔符与连词不触发切分。
- 从属连词剥离：删掉一侧子句后剥掉 `although / because / 虽然 / 由于 / 鉴于`，避免残句。
- 边界保护：防御措辞与数字或材料内限制同处一个不可分子句时，整句原样保留，状态记 `partial` 并写入 `uncertainties`。
- 中英文双语触发词与结构模式（`scripts/patterns.py`）；`unfounded_doubt` 覆盖「未测量…可能」「可能…未记录」两个方向。
- `changes` 改为准确的原句 → 改后句（`before` / `after` / `reason` / `material_id`），`evidence` 指向 `case.json` 声明的材料编号。
- 拆分 `scripts/revision.py`、`scripts/patterns.py`、`scripts/run.py`；`scripts/selfcheck.py` 52 条断言。
- 合成示例更新为 `examples/synthetic/`，附 `output.sample/`（正文、`result.json`、`ledger.json`）。

## v2.0.0 (2026-12-15) — 证据账本

- 改稿前先建成稿的**材料证据账本**，每句一个处置与依据。
- `references/defensive-taxonomy.md`——七类处置、触发词表与 ground test 判据。
- 处置：set_up_then_deny / unfounded_doubt / empty_caveat 删除；fact / necessary_limit /
  negative_result / recommendation 逐字保留；unclassified 保守保留。
- 交付核验：`discussion.md` 与 `result.json` 必须存在且可解析。
- 契约预填：复制 `output_contract` 全字段。
- 自检：`scripts/selfcheck.py` 29 条断言，退出码 0。
- 合成示例 `examples/example-c01/`，附 `output.sample/`。

## v1.0.0 (2026-12-03) — 探针

- 能跑通的最小骨架：规范化空白并预填完整讨论与 result.json，不加方向检查。
