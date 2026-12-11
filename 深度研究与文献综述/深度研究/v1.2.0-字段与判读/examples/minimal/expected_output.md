# 示意输出（示例，不是正式案例结果）

本文件是 `examples/minimal` 输入在本机运行后的**节选**，用来展示接口形状。
它**不是**平台正式案例结果，也不代表任何真实论文的结论。

## 调用方式

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/ex_w --output /tmp/ex_o
# 默认路径：--input /input --work /app/work --output /app/output
```

## 输出文件

- `/tmp/ex_o/result.json` —— 主产物，含本题 `output_contract` 的全部键 + `case_id`
- `/tmp/ex_o/evidence_matrix.csv` —— 证据矩阵的表格视图
- `/tmp/ex_o/run_report.md` —— 运行报告（状态、限制、失败原因）

## `result.json` 节选（真实输出，字段名以本机运行为准）

```json
{
  "case_id": "example-minimal",
  "research_verdict": {
    "kind": "overall_verdict",
    "statement": "总体判断：证据方向不一致，结论依赖设置与基准选择。来自 1 个来源的 30 条可核验证据（支持 10 / 反对 11 / 限定 9 / 定量 0），覆盖 10/10 个子问题；最强引文：“The transformer architecture achieves state-of-the-art accuracy on the long-horizon benchmark and outperforms the linear baseline by 12.5 percent.”；10 组冲突两侧均有逐字证据",
    "confidence": "low"
  },
  "evidence_matrix_example_row": {
    "evidence_id": "E0001",
    "sub_question_id": "SQ1",
    "source_id": "S01",
    "locator": {
      "page": 1,
      "line": 4,
      "source_id": "S01",
      "quote": "However, a simple linear model outperforms the transformer in the same benchmark and the transformer fails on long horizons."
    },
    "quote": "However, a simple linear model outperforms the transformer in the same benchmark and the transformer fails on long horizons.",
    "stance": "challenges",
    "inclusion_reason": "admitted: verbatim quote in S01 p1; sub-question SQ1 (object); kind=prose; source=auto",
    "comparison_fields": {}
  },
  "evidence_rows": 30,
  "uncertainty_keys": [
    "undetermined_items",
    "conflicts",
    "bias",
    "gaps",
    "undetermined",
    "material_limits",
    "scope_statement"
  ],
  "run_status": {
    "status": "success",
    "status_breakdown": {
      "material_missing": [],
      "undetermined": [],
      "run_failure": []
    }
  },
  "six_point_coverage": {
    "问题拆解": true,
    "检索覆盖": true,
    "证据回链": true,
    "冲突证据": true,
    "综合结论": true,
    "研究空白": true
  },
  "quality_metrics": {
    "evidence_accepted": 30,
    "quote_veracity": 1.0,
    "locator_veracity": 1.0,
    "back_link_rate": 1.0
  }
}
```

## 读法

- `case_id` 是输入标识，降级运行也一定写出。
- `research_verdict` 是**一条**汇总判断；各子问题的计数行在 `synthesis` 里标为
  `sub_question_summary`，不冒充结论。
- `evidence_matrix` 每行给出文献来源、`locator`（页/行）、逐字引文、`inclusion_reason`
  （为什么被纳入）与 `comparison_fields`（案例声明时才出现；本示例的案例未声明，故为 `{}`）。
- `uncertainty` 的 `undetermined_items` 单列无法判断项；`run_status.status_breakdown`
  把材料缺失 / 无法判断 / 运行失败分开陈述。
- 本示例材料是一段合成短文本，六类要点与质量指标的数值只说明**管线跑通**，
  不说明任何学术结论。
