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

内部段：`decomposition`、`retrieval_plan`、`tool_calls`、`tool_call_summary`、`evidence_matrix`、`gate_report`、`rejected_evidence`、`conflicts`、`synthesis`、`research_verdict`、`screening_decisions`、`comparison_fields_declared`、`research_gaps`、`uncertainty`、`sources`、`quality_metrics`、`reproducibility`、`change_log`、`run_status`、`six_point_coverage`、`contract_map`。

选题评估四交付同时写在顶层键 `problem_definition`、`prior_work_comparison`、`novelty`、`feasibility`，并汇总在 `topic_assessment`（含 `deliverables_required` 与 `all_present`）。四交付只引用过闸门的 `evidence_id`；材料未写的前提记 `assumption_unverified`，无证据的交付记 `status=no_evidence`。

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
  "locator_veracity": true,
  "comparison_fields": {"dataset": "ETTm2", "horizon": "336", "metric": "MSE",
                        "reported_value": "12.5%", "baseline": "DLinear", "direction": "lower"},
  "comparison_fields_declared": ["dataset", "horizon", "metric", "reported_value", "baseline", "direction"],
  "comparison_fields_missing": [],
  "comparison_fields_status": "agent | derived | partial | none | not_declared",
  "exclusion_reason": null
}
```

`comparison_fields` 只在案例声明时出现。`comparison_fields_status`：
`agent`（全部由 Agent 给出）/ `derived`（全部由引文保守派生）/ `partial`（部分有值）/
`none`（声明了但全为空）/ `not_declared`（案例未声明）。空值不是失败，是材料事实。

`screening_decisions`：逐来源给 `{source_id, rel, decision: include|exclude, rule, reason, contributed_evidence}`。
`decision=exclude` 覆盖三类：不可读、元数据非可引、检索到但无引文过闸门。

`research_verdict`：`kind=overall_verdict` 的单条汇总判断；`synthesis` 里各子问题的计数行标为
`kind=sub_question_summary`，不冒充结论。

`uncertainty.undetermined_items`：`[{kind, item, reason}]`，`kind` ∈
`sub_question_without_evidence` / `source_unreadable` / `rejected_quote` /
`comparison_field_unavailable`。

`run_status.status_breakdown`：`{material_missing: [...], undetermined: [...], run_failure: [...]}`，
把「材料缺失 / 无法判断 / 运行失败」三类分开陈述。

## 选题评估四交付（`topic_assessment`）

顶层 `problem_definition` / `prior_work_comparison` / `novelty` / `feasibility` 与 `topic_assessment` 内同名块为同一份内容：

```json
{
  "problem_definition": {"problem_statement": "...", "object": "...", "key_variables": ["..."],
                         "comparison_baseline": "...", "expected_conclusion": "...",
                         "falsification_condition": "...", "statements": [{"statement": "...",
                         "quote": "...", "evidence_ids": ["E0001"]}], "status": "reported"},
  "prior_work": {"comparison_matrix": [{"source_id": "S02", "evidence_id": "E0007",
                 "task": "...", "method": "...", "metric": "MSE", "value": "12.5%",
                 "relation": "reported_comparison", "quote": "...", "page": 6, "line": 12}],
                 "status": "reported"},
  "novelty": {"increment_ledger": [{"increment": "...", "innovation_type": "method",
              "covered_by_prior_work": false,
              "coverage_basis": "no direct prior-work statement in the gated evidence",
              "evidence_ids": ["E0009"], "source_id": "S03"}], "status": "reported"},
  "feasibility": {"premises": [{"premise": "...", "quote": "...", "supported": true,
                  "basis": "material_stated", "evidence_ids": ["E0011"]},
                  {"premise": "compute budget", "quote": null, "supported": false,
                   "basis": "assumption_unverified", "evidence_ids": []}],
                  "risk_statements": [...],
                  "conditional_conclusion": {"verdict": "conditional", "statement": "..."},
                  "status": "reported"},
  "deliverables_required": ["problem_definition", "prior_work_comparison", "novelty", "feasibility"],
  "all_present": true
}
```

`innovation_type` ∈ `method` / `data` / `scenario` / `conclusion` / `unclassified`。
`basis` ∈ `material_stated`（有逐字引文，`supported=true`）/ `assumption_unverified`（材料未写，`supported=false`）。
`conditional_conclusion.verdict` ∈ `feasible`（全部前提有来源）/ `conditional`（存在未证实假设）/ `undetermined`（无可核验证据）。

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
