# 契约与字段

## 案例信封（`/input/case.json`）如何被读取

`plan.load_case` 广度优先（深度 ≤3）查找下列键名的第一个命中，键名比较忽略大小写，也接受 camelCase：

| 语义 | 接受的键名 |
| --- | --- |
| 案例 ID | `case_id` `caseId` `id` `case` `name` `case_name` |
| 研究问题 | `research_question` `researchQuestion` `question` `research_problem` `problem` `topic` `title` `objective` `aim` `goal` `query` |
| 输出契约 | `output_contract` `outputContract` `contract` `expected_outputs` `expectedOutputs` `submission_contract` `required_fields` `outputs` |
| 材料清单 | `materials` `records` `sources` `documents` `files` `papers` `pdfs` `inputs` `corpus` `evidence_files` `material` |
| 约束 | `constraints` `scope` `inclusion` `inclusion_criteria` `exclusion` `exclusion_criteria` `time_range` `years` `population` `domain` |

信封缺失或无法解析不算崩溃，算可报告事实：`case.parse_error` 记录原因，主产物仍写出。

材料不只按清单读取：`/input` 下除 `case.json`/`task.md` 外的每个文件都会被登记；清单只用来交叉校验，文件名不当作内容依据。

## `output_contract` 的形状与透传

契约可以是任一形状，都会被归一化成 `{键: 人类可读说明}`：

- 字典 `{"evidence_matrix": "list of ..."}`；
- 字典套字典 `{"conflicts": {"description": "...", "required": true}}`；
- 字符串数组 `["evidence_matrix", "synthesis"]`；
- 对象数组 `[{"name": "synthesis", "description": "..."}]`。

`finalize.CONTRACT_ALIASES` 把契约键名（去掉非字母数字后小写）映射到内部字段。映射成功的键直接取该字段值；映射不到的键写成：

```json
{ "draft": true, "status": "unavailable",
  "reason": "本次运行无字段映射到该契约键；不编造值", "declared": "<契约原文说明>" }
```

`contract_map` 逐个记录：`filled_by`（内部字段名或 null）、`status`（`mapped` / `unavailable`）、`declared`。

## `result.json` 顶层字段

固定：`case_id`、`research_question`，以及 `output_contract` 的每个键。

内部段：`decomposition`、`retrieval_plan`、`tool_calls`、`tool_call_summary`、`evidence_matrix`、`gate_report`、`rejected_evidence`、`conflicts`、`synthesis`、`research_gaps`、`uncertainty`、`sources`、`quality_metrics`、`reproducibility`、`change_log`、`run_status`、`six_point_coverage`、`contract_map`。

## 证据条目

```json
{
  "evidence_id": "E0001",
  "sub_question_id": "SQ3",
  "aspect": "method",
  "source_id": "S02",
  "source_rel": "materials/dlinear_zeng.pdf",
  "locator": {"page": 6, "line": 12, "source_id": "S02", "quote": "<逐字引文>"},
  "quote": "<逐字引文>",
  "claim": "<该引文支持或反驳的一句话>",
  "stance": "supports | challenges | qualifies | quantitative | neutral",
  "kind": "prose | caption | table | reference",
  "has_numeric": true,
  "inclusion_reason": "引文逐字可核验且定位命中",
  "confidence": "high | medium | low",
  "scope": "<在什么条件下成立>",
  "origin": "agent | auto",
  "quote_veracity": true,
  "locator_veracity": true
}
```

## 来源条目

```json
{
  "source_id": "S02", "rel": "materials/x.pdf", "sha256": "<文件哈希>", "bytes": 1584902,
  "readable": true, "extraction_method": "pdftotext+layout", "pages": 15,
  "passages": 864, "errors": [], "kind": "pdf", "searchable": true
}
```

`kind`：`pdf` / `text` / `office` / `metadata` / `image`。`searchable=false` 的来源（元数据、图片、不可读文件）出现在 `sources` 与检索覆盖统计里，但不进入候选、不作为可引用证据。

## 判读文件（`/app/work/judgments/<SQn>.json`）

见 `templates/judgment_template.json`。顶层可为一个对象或对象数组。`quote` 必填；缺 `quote` 的条目记为 problem 并跳过。`stance` 不在枚举内时按 `neutral` 处理，不改写其他字段。

## 状态枚举

`run_status.status`：`success`（六类要点齐全、无不可读来源、无无证据子问题）/ `partial`（有任一未完成项）/ `failed`（未形成可用结果）。

`tool_calls[].status`：`ok` / `partial` / `empty` / `failed` / `skipped`。
`tool_calls[].error_class`：`missing_input` / `permission_denied` / `tool_timeout` / `parse_failure` / `rate_limited` / `network_denied` / `empty_result` / `tool_unavailable` / `tool_error`。
