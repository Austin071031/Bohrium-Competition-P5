# CHANGELOG

## v2.0.0 (2026-12-15) — 证据账本

- 新增：改稿前先建成稿的**材料证据账本**（`scripts/run.py` `build_ledger`），每句一个处置与依据。
- 新增：`references/defensive-taxonomy.md`——七类处置、触发词表与 ground test 判据。
- 处置：set_up_then_deny / unfounded_doubt / empty_caveat 删除；fact / necessary_limit /
  negative_result / recommendation 逐字保留；unclassified 保守保留。
- 新增：结构模式（universal claim + denial 同句；`did not record/report … might`）不依赖单一措辞。
- 交付核验：`discussion.md` 与 `result.json` 必须存在且可解析，`evidence` 定位为 `source_discussion.txt:line`。
- 契约预填：复制 `output_contract` 全字段，缺字段标 `draft`，不留占位符。
- 自检：`scripts/selfcheck.py` 29 条断言，退出码 0。
- 合成示例 `examples/example-c01/`，附 `output.sample/`。

## v1.0.0 (2026-12-03) — 探针

- 能跑通的最小骨架：规范化空白并预填完整讨论与 result.json，不加方向检查。
