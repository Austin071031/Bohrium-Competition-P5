# CHANGELOG

## v1.1.0-归并溯源

父版本：v1.0.0-探针（attempt 137450，终分 67.6667）。

本版本整份沿用父版本的分类、抽取、DOI 归组、契约预填、别名逻辑与退出码 0，在其后新增归并一步（`scripts/run.py` 在写出 `result.json` 之前调用 `scripts/merge.py`）：

- **字段映射表** `resources/field_map.json`：三库（Crossref / EuropePMC / publisher）乃至 `other` 的来源键到规范字段映射，含每键字段语义、同库多键优先级、跨库取值优先级、作者两种形状的规范化目标（`姓, 名首字母`）、年份语义标签，以及「缺失（`absent`）与未知（`unknown`）」的定义。`run.py` 的分类名就是映射表的键，扩充映射表不需要改代码。
- **可解释去重**：`DEDUP-DOI`（父版本行为保留）→ `DEDUP-EXACT-ID`（PMID/PMCID）→ `DEDUP-TITLE-AUTHOR-YEAR`（标题规范化 + 第一作者姓 + 年份相差 ≤1）依次应用；每条判定进 `dedup_decisions[]`，带 `rule_id`、成员 `file:line`、比较字段原值。父版本留在 `ungrouped` 的无 DOI 记录全部进入这套规则。
- **人工仲裁入口**：标题相同但作者或年份对不上、标题相同而 DOI 不同（`IDENTITY-CONFLICT`）、同一 DOI 而标题规范化明显不同，一律不合并，写入 `dedup_review[]`（规则号 `DEDUP-ARBITRATE`）与 `review_queue[]`，不静默合并也不静默丢弃。
- **冲突消解**：`conflicts[]` 按映射表优先级取值，带 `rule_id` = `CONFLICT-PRIORITY`、保留值、被覆盖值、双方 `file:line`；年份冲突相差不超过 1 且语义不同时标注 `year_semantics`；没有规则覆盖的冲突（同库内冲突）仍按稳定顺序取值，`resolution` 写 `unresolved` 并进入两个审阅对象。不再有 first-non-empty-wins 而不留痕。
- **覆盖分析** `coverage`：`per_db`（文件数、解析成功记录数、解析失败数、失败原因）、`work_db_membership`、`single_db_only`、`missing_fields_by_db`（该库全部记录都 `absent` 的规范字段）、`expected_missing`（案例点名而本地没有的库，父版本 `missing_database` 逻辑搬到这里并保留原 uncertainty 条目）。
- **全链路溯源**：每条记录带 `provenance`，沿「库—文件—原始记录—字段映射—去重判定—合并规则」逐环可回查（`trace_chain` + `field_sources` + `dedup_decision_ids` + `merge_rule_ids` + 原始记录关键标识符）。
- **失败降级**：不可读、JSON 非法、编码回退的文件进 `degraded_sources[]`，其余记录照常归并，退出码仍为 0、`status` 仍为 `partial`；仍需人工的条目统一汇总进 `review_queue[]`，`human_review_item_count` 等于队列长度。
- **方法边界** `evidence_records.method`：`name` 固定 `local-multidb-merge-v1`，`boundary.not` / `boundary.comparison_objects` / `boundary.limits` 三段写清方法说明（对照对象固定为手工多库检索、单库 Agent、文献管理工具三类），不写分数。
- **归并失败保底**：`merge.py` 抛错时 `run.py` 捕获，记 `merge_failed` 到 `notes`，写出父版本形状的 `result.json`，`status` 保持 `partial`，退出码 0。

未做（仍然是本技能的边界）：各库检索语法编排与在线检索、全文阅读、全球新颖性或最新发表断言、对某库真实全量覆盖的推断。
