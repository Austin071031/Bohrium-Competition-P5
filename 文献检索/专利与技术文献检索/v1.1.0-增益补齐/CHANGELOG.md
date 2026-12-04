# CHANGELOG

## v1.1.0-增益补齐

父版本：v1.0.0-探针（attempt 137577，终分 62.3333）。

本版本只补使用增益与创新增益，沿用父版本的实际效果、可靠体验、生态贡献与一条命令。

- 检索式与文献类型：查询加 `expression`，候选加 `literature_class`（`QUERY-CLASS`）。
- 同族口径：`family_scope`、`exhaustive: false`、`equal_claim_scope: false`、`rule_id`、`observed_links`、`priority_links`。
- 法律状态：`register_class`（official_extract / reprint / absent）、`current_official_status`、`as_of`、`lag_note`、`events`。
- 权利要求：`evidence_records.claims[]` 定位 `claim_no` 与 `file:line`，无标题记 `claim_text_absent`。
- 授权降级：红标候选降级，`degraded_capabilities` / `displayed_fields`（`AUTH-RED-DEGRADE`）。
- 复核队列与方法边界：`review_queue`、`human_review_item_count`、`field_map`、`method`（`local-patent-tech-v1`）。

未做：官方登记簿法律状态核验、扩展族或权利要求范围等同判断、在线检索式编排。

## v1.0.0-探针

父版本：无。

本版本只提交一份能跑通的骨架：

- 一条命令 `scripts/run.py` 完成分类、有界机械修复、契约预填和交付核验。
- 只读取本地输入，不访问远程专利局或商业库；缺字段就标未知，不编造专利、论文或官方法律状态。
- 规范化公开号、申请号、授权号和优先权号并保持类型区分；仅在本地出现相同族标识或号码核心时归并，并保留来源路径与 `file:line`。
- `result.json` 预填 `case_id`、题面要求的状态/来源/不确定性/变更记录，以及案例 `output_contract` 中的全部字段。

未做：官方登记簿法律状态核验、扩展族或权利要求范围等同判断、在线检索式编排。这些不在本探针范围内。
