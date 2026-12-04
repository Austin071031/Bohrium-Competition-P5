# 专利与技术文献检索（v1.1.0 增益补齐）

第五期「文献检索 / 专利与技术文献检索」第二份。父版本是 `v1.0.0-探针`（attempt 137577，终分 62.3333）。技能目录名与 frontmatter `name` 均为 `patent-tech-literature-search`。

## 相对父版本新增什么

实际效果、可靠体验、生态贡献沿用父版本的契约预填、一条命令、号码规范化和诚实的 `partial`。本份只补使用增益与创新增益：

- **检索式分流**：`retrieval_results.queries[].expression`（专利式用号码/IPC/名称/权利要求，技术文献式用题名/摘要/DOI），候选加 `literature_class`。
- **同族口径**：`family_scope`、`exhaustive: false`、`equal_claim_scope: false`、`rule_id`、`observed_links[]`、`priority_links[]`。
- **法律状态分级**：`register_class`（official_extract / reprint / absent）、`current_official_status`、`as_of`、`lag_note`、`events`。
- **权利要求定位**：`evidence_records.claims[]` 的 `claim_no`、`locator`、原文短句；无标题记 `claim_text_absent`。
- **授权降级**：红标候选只留 `title`/`numbers`/`source`/`document_type`/`literature_class`/`rank`/`query_id`，`degraded_capabilities`/`displayed_fields`。
- **复核队列与方法边界**：`review_queue[]`、`human_review_item_count`、`evidence_records.field_map`、`evidence_records.method`（`local-patent-tech-v1` 与 `boundary`）。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。`run.py` 在写 `result.json` 前调用 `scripts/gains.py`；`gains.py` 抛错时仍写父版本形状、`status` 保持 `partial`、退出码 0，并在 `status_notes` 记 `gains_failed`。

## 限制

只读本地文件，不做官方登记簿核验，不做扩展族或权利要求范围等同判断。结果通常是 `partial`，并写明缺什么。`examples/minimal` 是示例，不是正式案例答案。

## 适用与不适用

- 适用：本地已有专利或技术文献材料，需要可追溯的候选集、同族口径、法律状态分级和授权降级。
- 不适用：实时远程检索、侵权或自由实施结论、绕过访问限制。
