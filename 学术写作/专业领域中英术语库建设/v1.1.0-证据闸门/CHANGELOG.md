# CHANGELOG

## v1.1.0-证据闸门（2026-12-15）

从 v1.0.0-探针 的"能跑通"升级为"上游证据可判定"。探针方向为新版本，非增量补丁。

### 新增

- 五道证据闸门 `pair_complete` / `quote_verified` / `locator_present` / `scope_recorded` / `concept_match`，按序判定并把失败项写入 `pending.json`。
- 引文从磁盘重读后做字面子串比对，改写的引文被拒。
- 定位符校验升级为"该行必须包含引文"，而不只是格式合法。
- 来源声明为 `access_failed` / `missing` / `unread` 时，即使文件可读也不授权任何条目。
- 内容派生的稳定 ID（`sha1(zh|en)` 前八位），跨运行、跨案例、跨合并保持不变。
- 同一 `literature_id` 的多入口在 `sources.json` 归组，不重复计为独立文献。
- 闸门拦截计数写进 `run-log.json`，用来解释"为什么没有达到数量目标"。
- `tools/selftest.py`：30 项断言，含四个变异夹具（改写引文、删来源、错行号、错误概念对应）。

### 变更

- 产物 JSON 增加 `schema` 字段，便于下游判断版本。
- `result.json` 增加 `quantity_gap`，把"差多少条"从文字变成数字。
- `status` 为 `complete` 的条件收紧：八件产物齐备、全部证据 `verified`、且无未读来源。

### 修复

- 来源文件可读但被声明为 `access_failed` 时，旧逻辑会用文件可读覆盖声明状态，导致未取得全文的条目混入正式表。
- 变更主题已在待补证表里时，不再重复追加一条同名 `requested_addition`。

### 不做的

- 不联网检索，不声称检索能力。
- 不做语义级概念判定，机械表外的错配交人工复核。
