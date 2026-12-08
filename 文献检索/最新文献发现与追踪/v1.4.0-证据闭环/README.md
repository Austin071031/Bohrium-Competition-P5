# latest-literature-tracking v1.4.0（证据闭环）

把「最新文献追踪」做成一条可执行、可复算的增量链路。一条命令、只用标准库、
不联网、不调用模型；每次运行同时写出主产物 `result.json` 与六个证据文件。

- 规则版本：`v3:union-find(doi,arxiv,relation,title+author+year)`
- 运行环境：Python ≥ 3.9，仅标准库，零第三方依赖
- 入口：`scripts/run.py`（唯一入口，默认完整流程，`--verify` 只读重算）

## 1. 用途与适用条件

适用于「主题订阅 + 定期检索 + 增量识别」：给定上一次快照和本期导入，找出本窗真
正新增/更新/补回的文献，压住重复与误报，并为每条判定留可回放的依据。不适用于
全文阅读、自动写综述、实时索引抓取。

## 2. 快速开始（3 步）

```bash
python3 /skills/weekly-skill/scripts/run.py
python3 /skills/weekly-skill/scripts/run.py --verify   # PASS / FAIL
cat /app/output/result.json
```

本地检查用 `INPUT_DIR` / `WORK_DIR` / `OUTPUT_DIR` 覆盖 `/input`、`/app/work`、
`/app/output`。跑完即停，不要手改 `result.json`。

## 3. 使用方法（订阅与窗口）

`case.json` 的订阅对象（字段可选，缺省取诚实缺省值）：

```json
{
  "subscription": {"query": "topic", "sources": ["crossref", "europepmc"],
                   "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z"}},
  "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}
}
```

- 窗口边界固定 `[start, end)`；来源顺序 `case.json` → `task.md` → 水位 → unknown。
- 跨窗衔接写成 `window.continuity = {prev_end, gap_seconds, status}`；`status` 取
  `first_window` / `seamless` / `gap_declared` / `overlap_declared` / `unknown`。
- 每条候选带 `window_slot.date_used/date_field/date_source`。日期分档见
  `resources/rules.md`：Crossref `published-print` > `published-online` > `issued` >
  `created`；EuropePMC `firstPublicationDate` > `electronicPublicationDate` >
  `pubYear`；`firstIndexDate` 只作入库证据，不是发表日期。

## 4. 输出与字段

- `result.json`：`case_id`、契约字段、`status`、`sources`、`uncertainty`、
  `追踪摘要`、`delivery_log`、`run_record`，以及 `检索结果`（订阅/窗口/增量/提醒/
  计数）、`证据记录`（查询、来源、去重、链、方法）、`状态说明`（完成、未完成、
  冲突、降级、复核队列、异常）。
- `evidence/run_manifest.json`：输入 sha256、代码 sha256、计数、`runtime_ms`、
  `http_requests=0`、`model_requests=0`、`records_scanned`、
  `items_needing_manual_review`、`runs[]`（每次运行的增量/提醒哈希）。
- `evidence/window_ledger.json`、`identity_graph.json`、`changes.json`、
  `delivery_log.json`、`replay.md`：窗口台账、身份图、逐条变更、投递、复算步骤。
- 每条 new 候选另带 `provenance`（title/authors/venue/date/doi/arxiv 各自的
  `source_file` + `source_field` + `raw_value`）与 `version_chain`。
- 恒等式：`new + updates + backfill + already_seen + excluded == current_identities`，
  以文本写在 `证据记录.counts_identity`。

## 5. 能力矩阵（capability_matrix）

下表第三列是本 README §6 `worked_example` 那次运行的实际计数（同名证据文件
`evidence/run_manifest.json` 与 `evidence/changes.json` 可核对）。

| 能力 | 基线做法 | 本作品做法 | 本次运行中的计数 |
| --- | --- | --- | --- |
| 水位 | 每次全量重扫 | 上次窗口 end 作为本窗 start，接不上写 gap | `window.source=case.json`，`continuity.status=first_window` |
| 窗口语义 | 文字描述窗口 | `[start, end)` + UTC + `continuity.gap_seconds` | `gap_seconds=0`，窗口 2024-02-01..2024-03-01 |
| 身份合并 | 标题逐条列出 | 并查集四类边，灰区不合并 | `merged_duplicates=2`，`identities=4` |
| 版本链 | 预印本与正式版各报一次 | 同一身份一条链，另报 venue update | `updates=1`（CHAIN-VENUE） |
| 通知回链 | 撤稿当新文献 | 首到通知进 excluded，已见发 retraction_notice | 该例 `excluded=0`、`retraction_notice` 0 条 |
| 提醒抑制 | 每源各发一条 | 每身份每 kind 一条，跨运行只标已投递 | `alerts=3`，`alerts_suppressed=0` |
| 回放 | 只给结论 | `--verify` + `evidence/replay.md` + `runs[]` 哈希 | `http_requests=0`、`model_requests=0`、`records_scanned=6` |

## 6. worked example（示例，非正式案例）

输入：`case.json` + `task.md` + `snapshot.json` + `current.json`（合成示例，明确
不是正式案例）。运行结果：

- 窗口：`2024-02-01..2024-03-01`，`source=case.json`，`continuity.status=first_window`
- 记录 6 条 → 身份 4 个，`merged_duplicates=2`
- `new=1`、`updates=1`、`backfill=1`、`already_seen=1`、`excluded=0`
- 提醒 3 条（new_find / venue_update / backfill），人工核对条数
  `items_needing_manual_review=2`
- 计数恒等式：`new(1)+updates(1)+backfill(1)+already_seen(1)+excluded(0)=4=current_identities`

同输入重复运行：`increments` 与 `alerts` 逐字节一致，`delivery_log` 全为
`already_delivered`，`repeat_of_run` 非空。

## 7. 限制、schema 与维护

- 只读本地材料；不做实时查询、不做全局新颖性声明；提醒是通知，不是科学结论。
- 失败处理：任一阶段抛错仍写出完整 `result.json`（`status=partial`）、退出码 0；
  单个来源解析失败进 `degraded_sources[]`，其余照常判定。
- 维护：规则改动必须同步 `run_record.rules_version` 与 `resources/rules.md`；
  入口只有 `scripts/run.py`，不引入第三方依赖。

### schema（字段名与类型）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `case_id` | string | 来自 `case.json` |
| `status` | `success` / `partial` / `failed` | 诚实运行状态 |
| `检索结果.window.start/end` | `YYYY-MM-DD` 或 null | `[start, end)` |
| `检索结果.window.continuity` | object | `prev_end`, `gap_seconds:int`, `status` |
| `检索结果.increments.{new,updates,backfill,already_seen,excluded}` | array | 每条四槽 + 依据 |
| `检索结果.alerts[]` | array | `kind`, `rule_id`, `suppressed_by` |
| `证据记录.queries[]` | array | 本次实际服务的订阅 |
| `证据记录.method.baseline_gaps[]` | array(6) | `gap`, `detected:bool`, `count:int` |
| `状态说明.exceptions[]` | array(6) | `class`, `detected_by`, `action`, `effect` |
