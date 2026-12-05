# CHANGELOG — v1.3.0-结果修正

代码底稿：v1.1.0-增益补齐（attempt 141287，64.3333，本题最高）。不以 v1.2.0（attempt 144698，0 分）为底稿。

## 内容修正（判定逻辑，全部在 `scripts/gains.py` 内；`run.py` 只加两个顶层字段的胶水行）

- 5.1 候选按文献去重：`documents[]`（document_id/title/numbers/record_ids/sources/merged_record_count）；候选与命中按 document_id 去重；首页摘录不再单独成候选、不再 title:null。
- 5.2 同族只在文献之间：共享结构化优先权 → `simple_family_local`（FAM-SIMPLE）+ `priority_links[]` 族内边（两端 document_id + file:line）；同一文献号码不生成族；互引仅 `observed_links[]`。
- 5.3 号码类型全篇一致：字段名>kind>形态；60/61/62→provisional 等形态规则；同 core 单类型（NUM-CORE-CONSISTENCY）写 `number_conflicts[]`；查询侧号码同规则、非 unknown。
- 5.4 `legal_status[]` 只含专利文档（论文不进）。
- 5.5 `expression.terms` 过滤数字碎片与通用词。
- 5.6 `review_queue[]` 动作级（action/what/where/covers[]/priority/rule_id），`human_review_item_count`=队列长度。
- 权项定位增强：识别 `The invention claimed is` 标题；按编号条目行（`^\s*\d+[.)]`）收集 claim 文本至下一条目，OCR 边界原样保留。
- 红标降级信息按 document_id 正确关联到 authorization（degraded_capabilities 非空）。

## 保留（v1.1.0 已得分部分，一个不丢）

一条命令与退出码 0；读入/号码规范化/主题打分/契约预填；gains_failed 兜底；`queries[].expression`、`literature_class`、`register_class` 三态、`evidence_records.claims[]`/field_map/method(boundary)、红标降级、`review_queue`、WO/OCR 边界原样。顶层新增字段仅 `documents`、`number_conflicts` 两个。

## 本地验收

- 8 夹具（F1 minimal、F2 两文本、F3 共享优先权、F4 只共享申请人/IPC、F5 状态三态、F6 权项与 OCR、F7 红标、F8 缺 case/无命中）父版本对照与本版全部退出 0；`tests/assert_fixtures.py`（本机，不进包）43 项断言全过。
- 两跑 documents/patent_families/candidates 逐字一致。
- 真实感语料（6 专利著录 + 3 USPTO 首页/全文摘录 + 2 论文 + 号码/主题查询）本机验证：8 文献、无重复候选、无 null 题名、1 简单族带优先权边、legal_status 6 件专利全 absent、号码类型一致、terms 无数字、队列 11 项动作级（该语料不进仓库不进包）。