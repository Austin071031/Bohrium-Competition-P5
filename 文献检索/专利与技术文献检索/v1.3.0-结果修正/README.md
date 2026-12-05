# 专利与技术文献检索（v1.3.0-结果修正）

第五期「文献检索 / 专利与技术文献检索」第四份。**代码底稿唯一：`v1.1.0-增益补齐`（attempt 141287，终分 64.3333，本题最高）**；不以 v1.2.0（attempt 144698，0 分，提交身份失真）为底稿。技能目录名与 frontmatter `name` 均为 `patent-tech-literature-search`。

## 本版改什么

在 v1.1.0 单文件 `gains.py` 内做五处内容修正（判定逻辑），顶层只新增两个字段（`documents`、`number_conflicts`），v1.1.0 的字段与行为全量保留：

- **5.1 候选按文献去重**：公开/授权/申请号核心任一相同的记录合并为一个 `documents[]` 成员（`document_id`、`merged_record_count`、`sources[]`）；候选与命中指向 `document_id`，一篇文献在一次查询里最多一条，首页摘录不再单独占名次、不再 `title: null`。
- **5.2 同族只在文献之间**：`patent_families` 只装不同 `document_id` 的关系——共享结构化优先权号 → `simple_family_local`（`FAM-SIMPLE`）+ `priority_links[]` 族内边（两端 document_id + file:line）；同一文献的多个号码是 `documents[].numbers[]`，不生成族条目；正文互引仍只进 `observed_links[]`。
- **5.3 号码类型全篇一致**：字段名 > kind code > 形态判定；60/61/62 → provisional、PCT → pct_application、WO → wo_publication、US 年/序号 → publication、US 7 位+B → grant、US 7 位无 kind ≥7,000,000 → grant_or_publication；同一号码核心全篇一个 `number_type`，冲突记 `number_conflicts[]`；查询侧号码同规则，`US 8,697,359` 不再是 `unknown`。
- **5.4 法律状态表只含专利**：`legal_status[]` 按专利文档生成，论文与查询文件一律不进；无官方摘录一律 null。
- **5.5 检索式干净**：`expression.terms` 过滤纯数字、长度 <3 与 `system/method/device/apparatus/use/composition` 通用词；号码只走 `numbers[]`。
- **5.6 复核队列动作级**：`review_queue[]` 每项 `action/what/where/covers[]/priority/rule_id`，`covers` 逐条 `document_id:field`；`human_review_item_count` = 队列长度。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。`run.py` 的读入、号码规范化、主题打分、契约预填、`case_id`、退出码 0 与 `gains.py` 调用位置全部保留；`gains.py` 抛错时仍写父版本形状、`status` 保持 `partial`、退出 0、`status_notes` 记 `gains_failed`。不发起 HTTP，不新增模型请求。

## 保留清单（第 6 节逐项）

- 一条命令、退出码 0、契约预填、无 FILL 占位；只读本地文件、缺记录写 partial
- `queries[].expression`、`candidates[].literature_class`（QUERY-CLASS）
- `family_scope`/`observed_links`/`priority_links`、`exhaustive: false`/`equal_claim_scope: false`
- `register_class`/`current_official_status`/`as_of`/`lag_note`/`events`
- `evidence_records.claims[]`（claim_no/locator/原文短句、claim_text_absent 兜底）、`field_map`、`method`（boundary 三条对照）
- 红标降级（`degraded_capabilities`/`displayed_fields`，AUTH-RED-DEGRADE）
- `review_queue`/`human_review_item_count`；WO/OCR 粘连边界引文原样保留
- `status` 无官方法律状态时保持 `partial`；`official_legal_status_verified: false`

允许新增的顶层字段仅 `documents[]` 与 `number_conflicts[]` 两个。

## 限制

只读本地文件；同族是本地证据简单族，非穷尽扩展族；无官方摘录时现势状态为 null；不做侵权/自由实施/价值结论；红标来源降级不展示原文。`examples/minimal` 是示例，不是正式案例答案。

## 适用与不适用

- 适用：本地已有专利或技术文献材料，需要可核对、不重复、口径一致的检索结论。
- 不适用：实时远程检索、侵权或自由实施结论、专利价值评估、绕过访问限制。