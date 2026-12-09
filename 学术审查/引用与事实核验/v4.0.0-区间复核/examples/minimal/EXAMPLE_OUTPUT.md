# EXAMPLE OUTPUT — 示意输出，不是正式案例结果

本文件用 `examples/minimal/paper.md` 演示 `result.json` 的字段与 finding 的形状。它只用于说明接口，不冒充平台固定案例，也不作为预生成答案提交给评测。

## 示意 findings（5 条）

| 编号 | 定位 | 原文摘录 | 类型 | 严重度依据 | 修改建议 | 规则 |
| --- | --- | --- | --- | --- | --- | --- |
| F-001 | `paper.md:L11` | `Smith et al. [3] reported that the intervention reduces relapse in adults.` | `citation_overreach` | 主结论受影响=是；可修正=改一句或换来源；影响可复现=否 | 把 “reduces relapse” 改为 “reports no significant change in children” | `CIT-02` |
| F-002 | `paper.md:L13` | `Prior work has linked adherence to the effect [7][8].` | `orphan_citation` | 主结论受影响=否；可修正=改一处标记；影响可复现=否 | 把 “[7][8]” 改为参考文献表里实际存在的编号 | `CIT-03` |
| F-003 | `paper.md:L15` | `A later analysis of one cited trial was retracted for data errors.` | `source_status` | 主结论受影响=是，被引来源已撤稿；可修正=补替代来源或删句；影响可复现=否 | 将该句改为“该分析已撤稿，不再作为依据”，并补一条未撤稿的替代来源 | `SRC-01` |
| F-004 | `paper.md:L49` | `Because relapse fell in the intervention group, the intervention drives the observed difference.` | `causality_confusion` | 主结论受影响=是，因果句是讨论主张；可修正=改一句为关联；影响可复现=否 | 把 “drives” 改为 “is associated with” | `RSN-04` |
| F-005 | `paper.md:L17` | `We will test whether the effect increases with dose.` | `linkage_break` | 主结论受影响=是，剂量检验是研究问题承诺；可修正=补充剂量分析；影响可复现=是 | 补充分层剂量数据与剂量效应检验 | `LNK-01` |

## 示意 JSON 片段（引用支持类含 citation 对象）

```json
{
  "case_id": "EXAMPLE-CASE-001",
  "status": "partial",
  "findings": [
    {
      "finding_id": "F-001",
      "queue_id": "Q-003",
      "issue_type": "citation_overreach",
      "category": "citation_support",
      "rule_id": "CIT-02",
      "claim_id": "C-004",
      "stance": "cited_view",
      "locator": "paper.md:L11",
      "quote": "Smith et al. [3] reported that the intervention reduces relapse in adults.",
      "counter_locator": null,
      "counter_quote": null,
      "counter_stance": null,
      "evidence_status": "contradictory",
      "severity": "major",
      "severity_basis": "主结论受影响=是，引用句把“降低复发”当作支持；可修正=改一句或换来源；影响可复现=否",
      "revision": "把 “reduces relapse” 改为 “reports no significant change in children”",
      "basis": "The in-input source abstract reports no significant change, while the citing sentence states a reduction.",
      "counter_evidence_checked": true,
      "status": "confirmed",
      "confidence": "high",
      "recheck": "打开 paper.md:L11 与 paper.md:L63，对照引用句与来源摘要",
      "citation": {
        "verdict": "partially_supported",
        "support_gap": "来源报告无显著变化，引用句写成降低",
        "source": {
          "work": "ref[3] Smith J. Example trial of relapse.",
          "access": "in_input",
          "locator": "paper.md:L63",
          "quote": "Reported no significant change in relapse among children (source abstract)."
        }
      }
    }
  ],
  "coverage": {
    "categories": {
      "fact": "checked",
      "citation_support": "findings",
      "method": "checked",
      "statistics": "checked",
      "argument": "findings",
      "norms": "checked"
    },
    "linkage": {
      "citation_support": "issue",
      "citation_binding": "issue",
      "promise_delivery": "issue",
      "cross_numbers": "issue"
    }
  },
  "limits": [
    "示意输出；未判读队列按 budget 留在 coverage.not_checked"
  ]
}
```

## 三个误报陷阱在这个示例中的处理

- `paper.md:L27` 的 “The control group received vehicle only and was handled identically.” 是 `control_design`。不报“与干预组矛盾”。
- `paper.md:L19` 的 “We hypothesized that the intervention would reduce relapse compared with control.” 是 `hypothesis`。不报“与结果矛盾”。
- `paper.md:L11` 的 “Smith et al. [3] reported that the intervention reduces relapse in adults.” 是 `cited_view`。判据是来源选段（`paper.md:L63`），不是“作者主张无证据”；来源不在输入时只能 `to_recheck` + `undetermined`。

示意输出中的 `status` 为 `partial`，因为示例只判读了第一档队列；这不表示正式案例的结论。正式案例由平台提供，不能用本文件替代运行。
