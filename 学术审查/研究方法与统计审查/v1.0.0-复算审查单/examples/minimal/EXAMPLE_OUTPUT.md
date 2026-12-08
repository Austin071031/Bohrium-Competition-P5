# 示意输出 — `examples/minimal`

> **示意输出，不是正式案例结果。** 本文件用 `examples/minimal` 的自造材料演示
> `result.json` 的形状与一条 finding 的字段。正式案例由平台提供，材料与结论都不同。

## 输入

- `case.json`：`case_id = example-minimal-001`，契约键为 `审查报告`、`依据与边界`、
  `结果状态`、`待复核项`。
- `paper.md`：两页自造材料，首页第一行标 `EXAMPLE — illustrative only, not an
  official case`。
- `task.md`：七条要求。

## 期望结果（节选）

```json
{
  "case_id": "example-minimal-001",
  "status": "partial",
  "findings": [
    {
      "finding_id": "F-004",
      "queue_item": "Q-004",
      "facet": "reporting",
      "category": "statistics",
      "rule_id": "REP-04",
      "defect_class": "error",
      "state": "issue",
      "severity": "major",
      "locator": "paper.md:p1:L11",
      "quote": "**Results.** The between-group difference in systolic blood pressure was significant (p = 0.048).",
      "reported_values": [{"name": "p", "value": "0.048", "locator": "paper.md:p1:L11"}],
      "recompute": {
        "check": "R7", "fact_id": "D-001", "status": "inconsistent",
        "reported": 0.048, "recomputed": 0.0311, "delta": "0.0169",
        "tolerance": "±0.0005", "missing": null, "post_hoc": false
      },
      "also_at": [{"locator": "paper.md:p2:L45",
                   "quote": "The independent-samples t-test gave t(58) = 2.21, p = 0.031."}],
      "impact": "摘要主结果 p 与正文唯一统计量不符，主结论的显著性需重算。",
      "basis": "R7：t(58)=2.21 反算 p=0.031，摘要写 0.048，超出 ±0.0005。",
      "revision": "按实际检验输出统一摘要与正文的 p 值。",
      "recheck": "打开 paper.md:p1:L11 与 paper.md:p2:L45，重跑 recompute.py 的 R7。",
      "counter_evidence_checked": true,
      "confidence": "high"
    }
  ],
  "coverage": {
    "facets": {"design": "findings", "variables": "findings",
               "statistics": "findings", "sample_size": "findings",
               "reporting": "findings"},
    "categories": {"fact": "findings", "citation_support": "not_checked",
                   "method": "findings", "statistics": "findings",
                   "argument": "checked", "norms": "findings"},
    "item_states": {"pass": 5, "issue": 6, "needs_review": 3, "not_checked": 49},
    "queue_total": 63,
    "adjudicated": 14
  },
  "output_contract": {
    "审查报告": "逐条问题、位置、严重度和修改建议",
    "依据与边界": "稿件原文、证据、待复核项",
    "结果状态": "通过、问题、待复核、未检查",
    "待复核项": "需原始数据或补充材料才能判定的条目"
  }
}
```

## 该示例覆盖的可判点

| 面 | 规则 | 期望判定 |
| --- | --- | --- |
| P1 设计 | DSG-02 | 单臂无对照却写疗效结论，`error` / `critical`，`design_fatal: true` |
| P2 变量 | VAR-03 | 中位数二分无切点依据，`insufficient` / `minor` / `needs_review` |
| P3 统计 | STA-06 | 三组两次未校正 t 检验，`error` / `major` |
| P4 样本量 | PWR-01 | 全文档无样本量依据，`norms` / `major`，`absence.verified: true` |
| P5 报告 | REP-04, R7 | 摘要 p=0.048 与 t(58)=2.21 反算 0.031 冲突，`error` / `major` |
| 陷阱 | STA-09 | 缺失值处理在方法节末段、不在统计方法小节；`document` 范围检索有命中，缺项主张被证伪，只能写 `insufficient` |
| 干净项 | — | 主要终点预先写明、正文 t 与 p 自洽，写入 `checked_clean` |

## 使用方式

把本目录复制到临时输入目录，依次运行：

```bash
python3 scripts/prepare_case.py --input <tmp>/input --work <tmp>/work
python3 scripts/recompute.py --work <tmp>/work
python3 scripts/verify_absence.py --work <tmp>/work
python3 scripts/finalize_result.py --input <tmp>/input --work <tmp>/work --output <tmp>/out
```

`scripts/selftest.py` 会自动完成上述步骤，并断言本文件列出的状态与计数。示例中的
行号随文本抽取实现可能有一行以内偏移，正式判读以 `locator` 回查结果为准。
