# CHANGELOG — v1.4.0-结论与鲁棒

代码底稿：v1.3.0-结果修正（attempt 145522，64.6667，本题最高）。只做三类改动（E1/E2/E3），其余未改。

## E1 schema 无关输入消化（`scripts/run.py`）

- 容器别名表：查询 `queries`/`query`/`search_requests`/`requests`/`searchQueries`/`query_list`/`tasks`/`asks`；专利 `patents`/`patent_records`/`records`/`documents`/`bibliographic`/`corpus`；论文 `papers`/`journal_articles`/`articles`/`literature`/`references`。
- 记录键别名表（大小写/下划线无关，含 camelCase 与缩写）：号码（`patentNumber`/`publicationNumber`/`grantNumber`/`doc_number`…、`applicationNumber`/`serial`…、`priorityNumber`/`prio`…）、查询值（`query`/`value`/`keyword`/`expression`/`number`/`text`…）、类型（`by_number`/`by_topic`/`kind`/`mode`…）、题名/分类/申请人/发明人/作者/摘要/权项/许可/状态/族/日期。
- 分类改为**内容形状优先**（专利号正则、doi、查询键），再看容器名，再看文件名；任何 JSON 都深度 walk；`materials` 支持 dict、list、`[{"path","role"}]`。
- 查询回退链：显式查询容器 → `research_question`/topic 字段 → `task.md`（先号码正则、再显式「主题/Topic/查询:」行、最后首个实义行）；解析不到记 `status_notes.query_not_found`；重复请求按（类型+号码核心/规范化文本）去重并重编号。
- 修复：`retrieval_scope.topic` 之类案例级字段不再被当成显式查询（避免凭空多一条主题查询）。

## E2 扫描件权利要求定位（`scripts/gains.py`）

- 权项识别覆盖**所有**文本型来源：JSON 文本、txt、`patent_text`/`facsimile`、以及 PDF 抽取文本（缺失时按 `text_full` → 文件回读 → PDF 重新抽取的顺序取全文）。
- 标题集新增 `The invention claimed is`/`We claim`/`I claim`/整行 `Claims`；条目 `^\s*(\d{1,3})[.)]\s+` 或 `Claim N`，跨行续接到下一条目。
- 每条：`doc_id`、`claim_no`、`version_id`（`doc_id:kind:date`）、`document_kind`、`locator`（PDF 用抽取行号）、`quote`（≤240 字符，同时保留 `excerpt` 别名）、`quote_integrity`、`equal_scope: false`、`rule_id: CLAIM-LOCATE`。
- 双栏：宽间距行比例 >30% → `layout_risk: two_column_suspected`；PDF 用 `pdftotext -raw` 重抽，记 `extraction_variants` 与 `chosen`。OCR 粘连标记原样保留。
- 识别失败：`claims=[]` + `claim_text_absent`（列出尝试过的来源）+ `obtain_claims` 队列项。
- 回退：本模块抛错时使用 `legacy_build_claims`（v1.3.0 原逻辑），记 `robust_failed`。

## E3 交付结论对象（`scripts/gains.py` + `run.py` 两行胶水）

- `answers[]`：`query_id`/`question`/`facts{}`（records_considered、documents_matched、patent_hits、technical_hits、excluded、families、official_status_available、claims_available、restricted_sources，全部脚本计算）/`conclusion_grade`/`conclusion`（≤3 句，只引用 facts 数字与 doc_id）/`cannot_support[]`/`next_checks[]`（与 review_queue 同源）。
- 分级：`A_可核对`（目标命中、号码无冲突、有官方摘录、权项可定位、五面全覆盖）/`B_线索级`/`C_不可用于决策`。
- `coverage_matrix[]`：五面 `target_patent`、`family`、`technical_literature`、`legal_status_and_scope`、`access_limits`，每面 `status`/`basis[]`/`gap`；与 `facts` 同一份计数。
- 守卫：结论与 `cannot_support[].why` 中无官方摘录支撑的状态词、以及侵权/FTO 类法律结论被删除并计数，写在 `evidence_records.method.guards`（`blocked`/`blocked_status_claims`/`blocked_legal_conclusions`）与 `status_notes.conclusion_guard`；引文不改。
- 顶层新增键**恰两个**：`answers`、`coverage_matrix`；回退时（`conclusion_failed`）两个键都不出现，输出逐字段等于 v1.3.0。

## 本地验收

- F1–F8 沿用 v1.3.0 八件全部仍过；新增 F9 camelCase（`search_requests` + `patentNumber`）、F10 容器别名（`requests`/`records`/`references`）、F11 扫描件 PDF 权项（`claims≥1`、`claim_no=1`、`locator` file:line、`version_id` 含 grant）、F12 `materials` list。
- 追加断言：五面覆盖齐全、`answers` 与查询一一对应、`cannot_support` 字段完整、结论无未支撑状态词、顶层新键恰为两个、v1.3.0 增益字段全在、回退等价（强制结论层抛错 → 与 v1.3.0 逐字段一致）、两跑逐字一致。断言脚本 50 项全过。
- 真实感语料（6 专利著录 + 3 份 USPTO 原件 PDF + 2 论文 + 号码/主题查询）本机抽查 10 个字段正确，两跑一致（不进仓库不进包）。
