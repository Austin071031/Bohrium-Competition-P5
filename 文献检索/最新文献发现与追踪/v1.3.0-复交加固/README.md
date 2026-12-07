# latest-literature-tracking v1.3.0（机制冻结 + 三处只读落点）

把「最新文献追踪」做成一条可执行、可复算的增量链路。一条命令、只用标准库、
不联网、不调用模型；包内规则文件是判定的唯一说明来源。

v1.3.0 与 v1.2.0 的判定逻辑逐字节相同（并查集身份图、窗口解析、来源日期、
版本链、提醒分类、投递登记一行未改），只在产物里增加三处**只读复述**：
`检索结果.window.coverage`、`increments.new[].novelty_basis`、
`证据记录.method.boundary.differences`。详见第 6 节。

- 规则版本：`v3:union-find(doi,arxiv,relation,title+author+year)`
- 状态版本：`2`（状态文件只影响投递，不影响增量）
- 运行环境：Python 3.8+，无第三方依赖

## 1. 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

- 输入：`/input/case.json`、`/input/task.md`，以及 case 指到的本地材料
  （上一次快照、本期导入、Crossref / EuropePMC / 出版方响应）。
- 产物：`/app/output/result.json`，单次原子写（临时文件 + `os.replace`），
  不做「先写 partial 再原地升级」。
- 状态：`/app/work/tracker_state_<case_id>.json`。
- 本地检查可用 `INPUT_DIR` / `WORK_DIR` / `OUTPUT_DIR` 覆盖三个目录。

跑完即停。**不要**再手工改 `result.json`；需要复核就运行 `--verify`。

## 2. 订阅配置

`case.json` 里的订阅对象（全部字段可选，缺省取诚实缺省值）：

```json
{
  "subscription": {
    "query": "topic string",
    "sources": ["crossref-response.json", "europepmc-response.json"],
    "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"}
  },
  "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}
}
```

调度建议：固定周期（周/月）在固定本地时刻运行一次；每次把上一次的水位
`window.end` 作为下一次的 `window.start`。若某次漏跑，本窗 `start` 与水位
不等时产物写 `window.continuity=gap` 并给出区间，不静默跳过。

## 3. 窗口与日期

- 边界固定 `[start, end)`；恰好等于 `end` 的条目归下一窗（`WINDOW-AFTER`）。
- 窗口来源顺序：`case.json` → `task.md` 正文 → 状态水位 → unknown，来源写进
  `window.source`；解析不到就是 `unknown` 并降级为 `status=partial`，不假装有窗。
- 带时区偏移的时间先转 UTC；date-only 按 UTC 全天；年/月粒度标未知精度进
  `uncertainty`。
- 每条候选带 `window_slot.date_used` / `date_field` / `date_source`。
  **`created`、`firstIndexDate`、`dateModified` 是入库/变更时间，不是发表日期**，
  只在没有发表日期字段时才降级使用并标 `date_degraded`。字段表见
  `resources/source_fields.md`。

## 4. 身份与提醒策略

身份 = 并查集连通分量，边为 `EDGE-DOI` / `EDGE-ARXIV` / `EDGE-RELATION` /
`EDGE-TITLE-AUTHOR-YEAR`；灰区不合并、进 `review_queue`。规则号与判定顺序见
`resources/dedup_rules.md`。

| 情形 | class | rule_id | 提醒 kind |
| --- | --- | --- | --- |
| 快照外、在本窗、未撤稿 | new | CHAIN-NEW | new_find |
| 首到即撤稿通知 / 撤稿 | excluded | CHAIN-EXCLUDE | 无（带 reason） |
| 预印本→正式版 | updates | CHAIN-VENUE | venue_update |
| 版本前进 | updates | CHAIN-VERSION | version_update |
| 已见条目被撤稿 | updates | CHAIN-RETRACT | retraction_notice |
| 已见条目被更正 | updates | CHAIN-CORRECT | correction_notice |
| 延迟入库 | backfill | WINDOW-BACKFILL | backfill |
| 已见无迁移 | already_seen | CHAIN-SEEN | 无 |
| 落在窗口 end 或之后 | excluded | WINDOW-AFTER | 无 |

- 同一身份同一 kind 只出一条；多源成员合并进该条并附全部定位。
- `alerts[]` 只由输入决定，同一输入重跑逐字节一致。
- `delivery_log[]` 只由状态决定：`deliver` 或 `already_delivered`（带首次
  `run_id` 与窗口）。重跑时 `alerts` 不会被清空，只把动作改成已投递。

## 5. 回放（复核）

```bash
INPUT_DIR=/input WORK_DIR=/app/work OUTPUT_DIR=/app/output \
  python3 /skills/weekly-skill/scripts/run.py --verify
```

`--verify` 只读 `result.json` 与原始输入，独立重算：窗口、五个桶的 key 集合、
提醒的 (key, kind) 集合、`计数恒等式` 与全部 `追踪摘要` 计数；一致打印
`PASS`，否则打印 `FAIL` 与逐条差异。它不写任何文件。

恒等式（产物里以文本形式写在 `证据记录.counts_identity`）：

```
new + updates + backfill + already_seen + excluded == current_identities
```

## 6. 三处只读落点（v1.3.0 新增，不改判定）

全部来自本次运行已有的计数，不新开判定分支，不改变任何 `class` / `rule_id` /
`alert_kind`：

| 落点 | 内容 | 来源 |
| --- | --- | --- |
| `检索结果.window.coverage` | `{"sources_seen": [...], "sources_missing": [...], "records": N, "identities": M}` | `sources_seen` 为实际解析到的来源种类；`sources_missing` = `case.json` 声明的来源 − 实际解析到的来源（没声明就是 `[]`）；`records` = `追踪摘要.candidates_scanned`；`identities` = `counts.current_identities` |
| `increments.new[].novelty_basis` | 三行固定句式 `window` / `snapshot` / `identity` | 逐条复述本条已有的 `window_slot`（`date_used` 取自 `date_field`，`date_source`）、`prior_slot.matched=false` 与被检索过的快照侧身份键数量、`key_rule` 与并成一条身份的本地记录数 |
| `证据记录.method.boundary.differences` | 三个对照对象各一条计数事实 `{"object", "difference", "count"}` | `already_seen`（一次性主题检索没有基线可比）、`excluded`（订阅提醒服务不做窗口与通知剔除）、`merged_duplicates`（文献管理器不会跨标识符合并） |

`coverage` 只挂在 `检索结果.window` 上；`run_record.window` 与运行 id 仍用不含
`coverage` 的原窗口对象，因此 `run_id` 与 v1.2.0 完全一致。

## 7. 限制

- 只读本地材料，不做实时索引查询，不做全局新颖性/最新发表声明；提醒是追踪
  通知，不是科学结论。
- 身份合并只依据显式标识符与关系字段；标题相似不单独构成关系边。
- 不解析 PDF 取代论文记录，不写综述，不做未授权抓取。
- 运行失败仍写出完整 `result.json`（`status=partial`）并退出码 0。
