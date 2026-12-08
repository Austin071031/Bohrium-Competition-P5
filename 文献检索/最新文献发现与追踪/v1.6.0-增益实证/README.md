# latest-literature-tracking v1.5.0（源形对齐）

把「最新文献追踪」做成一条可执行、可复算的增量链路。一条命令、只用标准库、不联网、
不调用模型；每次运行同时写出主产物 `result.json` 与六个证据文件。

- 规则版本：`v3:union-find(doi,arxiv,relation,title+author+year)`
- 运行环境：**仅标准库**，**Python ≥ 3.9**，零第三方依赖
- 入口：`scripts/run.py`（唯一入口，默认完整流程，`--verify` 只读重算）

## 1. 用途与适用条件

适用于「主题订阅 + 定期检索 + 增量识别」：给定上一次快照和本期导入，找出本窗真正
新增/更新/补回的文献，压住重复与误报，并为每条判定留可回放的依据。也适用于题面
给的四种真实输入形态：Crossref 响应、EuropePMC 响应、publisher 页面（HTML/XML/
JSON-LD）、以及带参考图与组织方本地增量导入状态的记录。不适用于全文阅读、自动写
综述、实时远端抓取。

## 2. 快速开始

```bash
python3 /skills/weekly-skill/scripts/run.py
python3 /skills/weekly-skill/scripts/run.py --verify   # PASS / FAIL
cat /app/output/result.json
```

第 3 步读产物即可；脚本会打印一行 `OK case_id=… new=… updates=… status=…`。本地
检查用 `INPUT_DIR` / `WORK_DIR` / `OUTPUT_DIR` 覆盖 `/input`、`/app/work`、
`/app/output`。跑完即停，不要手改 `result.json`。

## 3. 使用方法（订阅、窗口与四种输入形态）

`case.json` 的订阅对象（字段可选，缺省取诚实缺省值）：

```json
{
  "subscription": {"query": "topic", "sources": ["crossref", "europepmc", "publisher"],
                   "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z"}},
  "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref.json", "publisher.html"]}
}
```

- 窗口边界固定 `[start, end)`；来源顺序 `case.json` → `task.md` → 水位 → unknown。
- 跨窗衔接写成 `window.continuity = {prev_end, gap_seconds, status}`；`status` 取
  `first_window` / `seamless` / `gap_declared` / `overlap_declared` / `unknown`。

| 输入形态 | 识别 | 必解析 | 缺失时 |
| --- | --- | --- | --- |
| Crossref 响应 | `message.items[]` | `DOI`、`title`、`author[]`、`container-title`、`published-print`/`published-online`/`issued`/`created`、`type`、`update-to[]`、`relation`、`reference[]` | `degraded_sources` 记一条，其余字段照常判定 |
| EuropePMC 响应 | `resultList.result[]` 或 `hitCount` | `doi`、`title`、`authorString`、`journalTitle`、`firstPublicationDate`/`electronicPublicationDate`/`pubYear`/`firstIndexDate`、`pubTypeList`、`commentCorrectionList` | 同上；`firstIndexDate` 只作入库日 |
| publisher 响应 | HTML `<meta>` / XML JATS / JSON-LD | 标题、作者、刊名、卷期页、`citation_publication_date`/`dc.date`/`datePublished`、DOI | `degraded_sources` + `uncertainty` 各记一条，不猜 |
| 参考图 + 导入状态 | `reference[]`/`references`/`cited-by`，`import_state`/`indexed_at` 等 | 谁引谁、导入状态与时间 | 参考图缺失不阻断；导入状态缺失标 `IMPORT-STATE-UNKNOWN` |

字段名不统一（`DOI`/`doi`、`published-print`/`published_print`、嵌套 `date-parts`
与字符串日期并存），适配层用别名表 + 类型归一，不做字符串前缀硬匹配。

### 三种工作流

- **检索式**：只从输入读（`queries` / `subscription.query` / `task.md` 的 `检索式:`），
  `queries[]` 记 `query_text`、`source`、`hits`（本地材料实际条数）、`used_in_window`。
- **迭代补检**：来源命中为 0 或解析失败时对同一文件做别名容忍扫描，上限 2 轮，
  `iterations[]` 记轮次、触发、动作、效果；不访问网络。
- **质量核查**：每条 new/updates 检查元数据、日期、类型、通知回链四项，
  缺什么记进 `flags`（`MISSING_DOI` / `DATE_MISMATCH` / `TYPE_UNKNOWN` / `NOTICE_UNLINKED`）。

## 4. 输出与字段

- `result.json`：`case_id`、契约字段、`status`、`sources`、`uncertainty`、`scope`、
  `追踪摘要`、`delivery_log`、`run_record`，以及 `检索结果`、`证据记录`、`状态说明`。
- `scope`：`offline_snapshot=true`、`sources[]`、`declared_sources[]`、`input_shapes[]`、
  `no_global_novelty_claim=true`、`reference_graph_edges`、`import_state`。
- `evidence/run_manifest.json`：输入/代码 sha256、计数、`runtime_ms`、
  `http_requests=0`、`model_requests=0`、`records_scanned`、
  `items_needing_manual_review`、`runs[]`。
- `evidence/window_ledger.json`、`identity_graph.json`、`changes.json`、
  `delivery_log.json`、`replay.md`：窗口台账、身份图、逐条变更、投递、复算步骤。
- 每条候选带 `window_slot.date_basis`（`published`/`indexed`）、`degraded`、
  `indexed`，`decision_slot.imported_in_snapshot` 与 `import_state`；new 另带
  `provenance`（六字段各 `source_file`+`source_field`+`raw_value`）与 `version_chain`。
- 恒等式：`new + updates + backfill + already_seen + excluded == current_identities`，
  以文本写在 `证据记录.counts_identity`。

## 5. 能力矩阵（capability_matrix）

第三列是 §6 `worked_example` 那次运行的实际计数，可在 `evidence/run_manifest.json`
与 `evidence/changes.json` 中核对。

| 能力 | 基线做法 | 本作品做法 | 本次运行中的计数 |
| --- | --- | --- | --- |
| 水位 | 每次全量重扫 | 上次窗口 end 作为本窗 start，接不上写 gap | `window.source=case.json`，`continuity.status=first_window` |
| 窗口语义 | 文字描述窗口 | `[start, end)` + UTC + `continuity.gap_seconds` | `gap_seconds=0`，窗口 2025-01-06..2025-01-13 |
| 身份合并 | 标题逐条列出 | 并查集四类边，灰区不合并 | merged_duplicates=6，identities=8 |
| 版本链 | 预印本与正式版各报一次 | 同一身份一条链，另报 venue update | updates=1（CHAIN-VENUE） |
| 通知回链 | 撤稿当新文献 | 首到通知进 excluded，已见发 retraction_notice | excluded=0，该例无 retraction_notice |
| 提醒抑制 | 每源各发一条 | 每身份每 kind 一条，跨运行只标已投递 | alerts=7，alerts_suppressed=4 |
| 回放 | 只给结论 | `--verify` + `evidence/replay.md` + `runs[]` 哈希 | records_scanned=14，http_requests=0、model_requests=0 |

### 内部消融口径

默认模式在同一进程内再跑一次朴素基线（仅 DOI 去重、仅 `issued`/`pubYear` 判窗、
无版本链、无通知回链、无抑制），差异写进 `evidence/boundary_ablation.json`：
五项指标 `baseline/full/delta` 与最多 20 条 `differing_items`，`note` 明写
「internal ablation … not the platform whiteboard」。`run.py --baseline` 可独立复现
基线产物。这是自测对照，**不是**平台白板，也不是与基础 Agent 的官方比较。

## 6. worked_example（示例，非正式案例）

输入：`fixtures/four-shapes/`（合成示例，明确不是正式案例）：Crossref 响应 +
EuropePMC 响应 + publisher HTML + publisher XML + 导入状态。运行结果：

- 窗口：`2025-01-06..2025-01-13`，`source=case.json`，`continuity.status=first_window`
- 记录 14 条 → 身份 8 个，`merged_duplicates=6`
- `new=5`、`updates=1`、`backfill=1`、`already_seen=1`、`excluded=0`
- 提醒 7 条，人工核对条数 `items_needing_manual_review=7`
- `identities=8`；计数恒等式
  `new(5)+updates(1)+backfill(1)+already_seen(1)+excluded(0)=8=current_identities`
- 参考图：`reference_graph_edges=2`，只作佐证，不单独决定 class

同输入重复运行：`increments` 与 `alerts` 逐字节一致，`delivery_log` 全为
`already_delivered`，`repeat_of_run` 非空。

## 7. 限制、schema 与维护

- 只读本地材料；不做实时远端覆盖、不做全球最新发表声明；提醒是通知，不是科学结论。
- 不补造全文、被引次数、期刊影响因子；产物中没有这些字段。
- 失败处理：任一阶段抛错仍写出完整 `result.json`（`status=partial`）、退出码 0；
  单个来源解析失败进 `degraded_sources[]`，其余照常判定。
- 维护：规则改动必须同步 `run_record.rules_version` 与 `resources/rules.md`；入口只有
  `scripts/run.py`，不引入第三方依赖。

### schema（字段名与类型）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `case_id` | string | 来自 `case.json` |
| `status` | `success` / `partial` / `failed` | 诚实运行状态 |
| `检索结果.window.start/end` | `YYYY-MM-DD` 或 null | `[start, end)` |
| `检索结果.window.continuity` | object | `prev_end`, `gap_seconds:int`, `status` |
| `检索结果.increments.{new,updates,backfill,already_seen,excluded}` | array | 四槽 + 依据 |
| `检索结果.alerts[]` | array | `kind`, `rule_id`, `suppressed_by` |
| `window_slot.date_basis` | `published` / `indexed` | 三个时间轴分开 |
| `decision_slot.imported_in_snapshot` | bool 或 null | 本次是否新导入 |
| `证据记录.method.baseline_gaps[]` | array(6) | `gap`, `detected:bool`, `count:int` |
| `状态说明.exceptions[]` | array(6) | `class`, `detected_by`, `action`, `effect` |
