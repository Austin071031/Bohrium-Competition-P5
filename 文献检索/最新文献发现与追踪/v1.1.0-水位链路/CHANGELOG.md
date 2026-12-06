# 变更记录

## v1.1.0-水位链路

以 `v1.0.0-探针`（attempt 137632，68 分）为唯一父版本，父版本目录只读。本版只写本版相对父版本的这一组变化。

保留不改：`run.py` 的分类、抽取、归一化、`merge_identity`、`in_window`、契约字段名与别名逻辑、frontmatter `name`、一条运行命令、退出码 0。

新增模块与资源：

- `scripts/tracking.py`：追踪状态、窗口引擎、版本链、提醒合并抑制、投递登记、运行记录与回放字段。由 `run.py` 在 `decide()` 之后、契约预填之前调用。
- `scripts/recheck.py`：独立回放工具。读 `result.json` 与原始输入，用自己的解析器与算法重算每条身份的判定与计数，逐项断言，另验证计数恒等式与投递登记。输出 `PASS`/`FAIL`，退出码对应。
- `scripts/selftest.py`：无网络自检。临时目录内造 10 组合成夹具并逐组跑通 `run.py` 与 `recheck.py`，另测缺 `case.json` 与回退路径；全过打印 `PASS n/n`。
- `resources/subscription.template.json`：订阅配置模板（query、来源、窗口长度、时区、调度、提醒策略开关）。
- `resources/dedup_rules.md`：去重键、窗口规则、版本链迁移、提醒抑制与计数恒等式的规则定义，供他人直接复用。

`run.py` 的行为变化（仅此几处）：

1. 启动时先落一份 `status=partial` 的完整契约 `result.json`（父版本快照差分产物），追踪成功后就地升级；进程随时被杀，产物都完整。
2. `decide()` 内部多带一个 `snapshot_record` 字段供追踪层读取，不进入产物；`normalize_record` 多留一个 `raw_date` 供时区归一与粒度判定，不进入产物。
3. `load_json`、`load_tabular` 支持 UTF-8 BOM 与编码回退；`case.json` 读不了时记入 `missing` 并继续跑，不再中断。
4. `main` 外层加最后兜底：任何阶段抛错都仍写出一份形状完整的 `result.json` 并退出 0。
5. 缺 `case.json` 时状态仍为 `failed`（与父版本一致），但退出码改为 0，符合「产物诚实、进程不失败」的约定。

产物字段变化：全部落在 `检索结果`、`证据记录`、`状态说明` 三个对象内部，另有顶层 `run_record`、`delivery_log` 两个新键。

- `检索结果` 新增/更新：`subscription`（显式订阅载体）、`window`（UTC 归一后的窗口与来源）、`window_rule`、`increments.backfill`、`increments.exclusions`、`alerts_by_kind`、`suppressed_duplicate_delivery`、`alerts_suppressed_count`、`exclusions`、`review_queue`、`human_review_item_count`、`counts.backfill`/`counts.exclusions`/`counts.alerts_suppressed`、`delivery_log`、`run_record`。
- `证据记录` 新增：`chains[]`（状态链、迁移、`rule_id`、双方 `file:line`）、`method`（`name` 固定 `local-increment-tracker-v2` 与 `boundary`）、`dedup_key_version`。
- `状态说明` 新增：`degraded_sources[]`、`window_continuity`、`tracking_state`、`delivery_registry_size`；`empty_window` 口径不变。
- `uncertainty` 追加带 `rule_id` 的新条目（`WINDOW-UNKNOWN`、`WINDOW-GAP`、`WINDOW-OVERLAP`、`DATE-PRECISION`），父版本原有条目一字不改。
- `counts` 口径调整：`new` 不再包含 backfill，`updates`/`already_seen` 与父版本一致；满足
  `new + updates + backfill + already_seen + exclusions == current_identities`。

行为变化：

- 窗口边界写死 `[start, end)`，恰好等于 `end` 的条目归入下一窗。
- 延迟入库条目单列 `backfill` 并单独计数，不再混入本窗 `new`。
- 首到即撤稿的条目进 `exclusions[]`（`CHAIN-EXCLUDE`），不作为新发现推送。
- 撤稿通知记录不再当作新文献；能链接的链接到被撤身份并出 `retraction_notice`，不能链接的进 `review_queue[]`。
- 预印本→正式版、版本修订、撤稿、更正各出独立类别的提醒，不再混在 `new_find` 里。
- 跨运行投递登记使重跑幂等：第二次 `increments` 逐字节一致，`alerts` 为空，全部进 `suppressed_duplicate_delivery`。

## v1.0.0-探针

首份可运行骨架，父版本无。

- 用一条 `python3 scripts/run.py` 跑通分类、有界机械修复、交付核验、契约预填。
- 只对本地快照与当前导入做增量比对和去重（DOI / arXiv / 归一化标题+第一作者），写出带 `output_contract` 字段和 `case_id` 的 `/app/output/result.json`。
- 证据尽量带 `file:line`；结果不全时写诚实的 `partial`，不留 `FILL`，不访问在线索引，不加题面六个方向的额外检查。
