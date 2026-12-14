# 示意输出（示例，不是正式案例结果）

本文件是 `examples/minimal` 输入在本机运行后的**真实节选**，用来展示接口形状。
它**不是**平台正式案例结果，也不代表任何真实论文的结论。合成材料里 `object` /
`comparison_baseline` / `expected_conclusion` / `falsification_condition` 没有可引用句子，
就如实留 `null`，不补占位——这正是「材料没说」的可观察表现。

## 调用方式

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/topic-ex-w --output /tmp/topic-ex-o
# 默认路径：--input /input --work /app/work --output /app/output
```

## 输出文件

- `/tmp/topic-ex-o/result.json` —— 主产物，含本题 `output_contract` 的全部键 + `case_id`
- `/tmp/topic-ex-o/evidence_matrix.csv` —— 证据矩阵的表格视图
- `/tmp/topic-ex-o/run_report.md` —— 运行报告（状态、限制、失败原因）

## `result.json` 节选（真实输出，字段名以本机运行为准）

```json
{
  "case_id": "example-minimal",
  "research_question": "Assess a proposal to add frequency-enhancement blocks to channel-mixing forecast models: is it testable, what prior work…",
  "problem_definition": {
    "problem_statement": "Our objective is to test whether the added blocks reduce MSE against a channel-mixing baseline at horizon 336.",
    "object": null,
    "key_variables": [],
    "comparison_baseline": null,
    "expected_conclusion": null,
    "falsification_condition": null,
    "status": "reported"
  },
  "prior_work_comparison_sample_row": {
    "source_id": "S02",
    "evidence_id": "E0017",
    "task": null,
    "method": null,
    "metric": null,
    "value": null,
    "relation": "prior_work_reference",
    "quote": "Prior work already proposes channel mixing on the same ETT benchmark, and that earlier work reports a 12.5% MSE reduction over the linear baseline.",
    "page": 1,
    "line": 6
  },
  "novelty_sample_row": {
    "increment": "However, that prior work does not test frequency-enhancement blocks, so unlike prior work we differ in the method and not in the dataset.",
    "innovation_type": "method",
    "covered_by_prior_work": true,
    "coverage_basis": "material states prior work already does this",
    "evidence_ids": ["E0009"],
    "source_id": "S02"
  },
  "feasibility": {
    "premise_count": 4,
    "conditional_conclusion": {
      "statement": "带条件的可行性结论：材料支持 1 项前提，另有 3 项前提无来源，须先证实这些假设（compute budget, time window, personnel）才能推进。",
      "verdict": "conditional",
      "evidence_ids": ["E0034"]
    }
  },
  "topic_assessment.all_present": true,
  "evidence_matrix_sample_row": {
    "evidence_id": "E0001",
    "sub_question_id": "SQ1",
    "source_id": "S02",
    "quote": "We propose to add frequency-enhancement blocks to channel-mixing forecast models to improve long-horizon accuracy.",
    "stance": "supports",
    "quote_veracity": true,
    "locator_veracity": true
  },
  "run_status": "success",
  "quality_metrics": {
    "sub_question_coverage": 1.0,
    "source_coverage": 0.5,
    "back_link_rate": 1.0,
    "quote_veracity": 1.0,
    "locator_veracity": 1.0
  }
}
```

`prior_work_comparison_sample_row` 里的 `task`/`method`/`metric`/`value` 为 `null`，是因为合成材料没在
该句里给出这些字段；`relation` 仍据句子内容判定为 `prior_work_reference`。`novelty` 的
`covered_by_prior_work` 也据材料自述判定。这是「宁可留空也不猜」的可观察结果。
