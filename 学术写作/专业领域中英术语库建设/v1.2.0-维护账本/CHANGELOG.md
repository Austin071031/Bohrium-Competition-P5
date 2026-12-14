# CHANGELOG

## v1.2.0-维护账本（2026-12-15）

从 v1.0.0-探针 的"能跑通"升级为"下游版本可对账"。新方向，非增量补丁。

### 新增

- 四类处置 `retain` / `merge` / `revise` / `hold`，上一版每一行必须得到且只得到一个处置。
- `changes.json` 增加 `rows_in` 与 `rows_accounted`，`run-log.json` 增加 `disposition_coverage`，`result.json` 增加 `ledger_balanced`。账本不平衡时可选以非零码退出（`--fail-on-unbalanced`）。
- 合并记账补齐四要素：目标 ID、被并 ID、并入别名、合并依据，旧 ID 不再出现在正式表但可回溯。
- 稳定 ID 三条约束：旧 ID 不改写、修订不改 ID、新增用内容派生 ID 防分叉。
- 版本号自动取输入 `library_version` 的下一个 minor。
- 变更请求三态 `applied` / `partial` / `refused`，每条请求都有记录，拒绝必须给具体理由。
- 机械可判的概念冲突配对转 `hold` 而不是静默保留。
- `tools/selftest.py`：32 项断言，含幂等性、稀疏表、空表三个边角。

### 修复

- 证据文件只按 `evidence` 键解析，旧表条目带 `evidence_ids` 时全部判为无证据；现在 `rows_from` 同时识别 `evidence` / `sources` / `records` 及单条记录形态。
- 同一行被两条检查请求覆盖时，待补证表会重复登记；现在按 `(行 ID, 请求 ID)` 去重。

### 不做的

- 不做收录前的引文与定位符真实性判定（属方向 A）。
- 不联网检索。
- 不对术语做学术层面的对错裁决。
