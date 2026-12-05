# CHANGELOG — v1.2.0-结论核验

父版本：v1.0.0-探针（attempt 137577，62.3333）。代码底稿：v1.1.0-增益补齐（attempt 141287，64.3333）。

## 新增

- `scripts/entity.py`：号码形态规则表与全篇核心一致性（NUM-*）；记录→文献归并（ENTITY-DOC）；共享优先权简单族（FAM-PRIORITY-SHARED）、族内边（FAM-PRIORITY-EDGE）、正文互引（FAM-OBSERVED-LINK）、四类反例（FAM-NEAR-MISS）。
- `scripts/claims.py`：全标题集（含 The invention claimed is）、条目识别、version_id、双栏 layout_risk 与 -raw 重抽、OCR 边界引文完整性、claim_diff 词集差。
- `scripts/answer.py`：facts 计算、五面 coverage_matrix、A/B/C 结论分级、模板结论、cannot_support、next_checks、状态词/法律结论守卫。
- `scripts/recheck.py`：R1–R8 独立重算（号码、归并、族、期限算术、引文定位、覆盖/遗漏/效率/分级、候选对齐、契约与守卫），写 recheck.json。
- 顶层字段：`records`、`documents`、`families`、`answers`、`coverage_matrix`、`accounted`、`entity_model`、`claims`、`claim_diff`、`claim_extraction`、`number_conflicts`、`status_conflict`、`near_misses`、`observed_links`、`guards`、`efficiency`、`verification`。
- `docs/FIELDS.md`、`docs/RECHECK.md`、`docs/failure_notes.md`。

## 变更

- `scripts/gains.py`：保留 `apply_gains` 入口与 v1.1.0 字段名，判定逻辑按新规则重写；`legal_status` 只含专利并附 `term_estimate`；`review_queue` 改为动作级（action/what/where/covers）；`risk_flags` 按本案事实计算；`evidence_records.method.boundary` 三条对照各写机制差异。
- `scripts/run.py`：读入重构为 `load_inputs`（recheck 复用）；记录带 `record_id`/`record_kind`/`text_full`/日期字段；查询号码用 entity 规则；写盘后自动跑 recheck 并嵌入 `verification`；契约别名新增 结论/检索结论/answer→answers。读入、pdftotext、契约预填、case_id、退出码 0、gains_failed 回退均保留。
- `retrieval_results.queries[]` 增加 `hits[]`（doc_id/rank/score/features）与 `answer`；candidates 与 hits 按 doc_id 对齐；`expression[].terms` 过滤数字碎片与通用词，新增 `fields[]`。

## 修复（对照 v1.1.0 产物五处硬伤）

1. 首页摘录单独成候选 → 文献级去重，候选指向 doc_id。
2. 同一文献的号码被写成同族 → 族只认共享优先权，同号核心归并到文献层。
3. 同一号码类型前后不一致 → 形态判定 + 全篇核心单一类型。
4. 论文进 legal_status → 状态表只含专利。
5. 检索式 terms 含数字碎片、查询号码 unknown → terms 过滤 + 查询侧同规则定型。

## 本地验收

8 夹具退出码全 0；tests/assert_fixtures.py（本机，不进包）58 项断言全过；每夹具 recheck 全 PASS；两跑结论逐字一致；真实公开著录本机验证通过（不进包）。
