# EXAMPLE OUTPUT — 示意输出，不是正式案例结果

本文件用 `examples/minimal/paper.md` 演示 `result.json` 的字段与一条 finding 的形状。它只用于说明接口，不冒充平台固定案例，也不作为预生成答案提交给评测。

## 示意 findings（3 条）

| 编号 | 定位 | 原文摘录 | 类型 | 严重度依据 | 修改建议 | 规则 |
| --- | --- | --- | --- | --- | --- | --- |
| F-001 | `paper.md:L9` | `**Results.** We proved that the intervention causes a 32% reduction in relapse (n = 128).` | `linkage_break` | 主结论受影响=是；可修正=改一句表述；影响可复现=否 | 把摘要“We proved”改为“The data suggest” | `SEC-01` |
| F-002 | `paper.md:L59` | `Because relapse fell in the intervention group, the intervention drives the observed difference.` | `causality_confusion` | 主结论受影响=是；可修正=改一句表述；影响可复现=否 | 把“drives”改为“is associated with” | `RSN-04` |
| F-003 | `paper.md:L17` | `We will test whether the effect increases with dose.` | `linkage_break` | 主结论受影响=是；可修正=改一句表述；影响可复现=否 | 补充分层剂量数据与剂量效应检验 | `LNK-01` |

## 示意 JSON 片段

```json
{
  "case_id": "EXAMPLE-CASE-001",
  "status": "partial",
  "findings": [
    {
      "finding_id": "F-002",
      "queue_id": "Q-027",
      "issue_type": "causality_confusion",
      "category": "argument",
      "rule_id": "RSN-04",
      "claim_id": "C-024",
      "stance": "author_claim",
      "locator": "paper.md:L59",
      "quote": "Because relapse fell in the intervention group, the intervention drives the observed difference.",
      "counter_locator": null,
      "counter_quote": null,
      "counter_stance": null,
      "evidence_status": "present_insufficient",
      "severity": "major",
      "severity_basis": "主结论受影响=是；可修正=改一句表述；影响可复现=否",
      "revision": "把“drives”改为“is associated with”",
      "basis": "The design is a cross-sectional survey; a causal drive is not supported by this design.",
      "counter_evidence_checked": true,
      "status": "confirmed",
      "confidence": "high",
      "recheck": "打开 paper.md:L59 与 L27，核对设计与因果动词"
    }
  ],
  "coverage": {
    "categories": {
      "fact": "checked",
      "citation_support": "checked",
      "method": "checked",
      "statistics": "checked",
      "argument": "findings",
      "norms": "checked"
    },
    "linkage": {
      "promise_delivery": "issue",
      "abstract_body": "issue",
      "figure_text": "pass",
      "cross_numbers": "issue"
    }
  },
  "limits": [
    "示意输出；未判读队列按 budget 留在 coverage.not_checked"
  ]
}
```

## 三个误报陷阱在这个示例中的处理

- `paper.md:L29` 的“The control group received vehicle only and was handled identically.” 是 `control_design`。不报“与干预组矛盾”。
- `paper.md:L19` 的“We hypothesized that the intervention would reduce relapse compared with control.” 是 `hypothesis`。不报“与结果矛盾”；结果节已检验该假设，不报“承诺未交付”。
- `paper.md:L21` 的“Smith et al. [3] reported that the intervention reduces relapse in adults.” 是 `cited_view`。不报“作者主张无证据”；被引文献不在输入内时，引用支持只能 `to_recheck`。

示意输出中的 `status` 为 `partial`，因为示例只判读了第一档队列；这不表示正式案例的结论。正式案例由平台提供，不能用本文件替代运行。
