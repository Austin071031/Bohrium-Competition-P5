# 示意输出

> 本文件是示意输出，不是平台评测结果，也不是自评分。数据来自本包自造的
> `examples/minimal` 夹具（首页标 EXAMPLE），仅用于说明字段形状与判读口径。

## 第一步输出（`prepare_case.py`）

```text
prepare: case_id=EXAMPLE-MSA-001 docs=1 chars=4228 sections=6 design=cohort truncated=False
stat_checks: total=10 inconsistent=5 indeterminate=0
absence: absent=7 reported=4 not_applicable=4
conflicts: total=0  inferences: total=2  n_distinct=8
queue: total=68 tier1=40 batches=5
NEXT ACTION: adjudicate 40 tier-1 item(s) in 5 batch(es) of 8
```

`inconsistent=5` 是脚本算出来的，不是模型看出来的：

| 检查 | 定位 | 报告 | 复算 | 说明 |
| --- | --- | --- | --- | --- |
| S4 | `paper.md:L39` | p=0.048 | p=0.0124 | t(48)=2.60 对应的 p 不是 0.048 |
| S2 | `paper.md:L39` | 3.2 个百分点 | 2.8 个百分点 | 区间 0.4–5.2 的中心是 2.8 |
| S1 | `paper.md:L41` | 58% (34/62) | 54.8% | 34/62 不等于 58% |
| S10 | `paper.md:L41` | p=0.000 | `<0.001` | 精确 p 不应印成 0.000 |
| S8 | `paper.md:Table 2:r5` | 23 | 21 | 9+12 不等于 23 |

`absent=7` 也是脚本扫出来的（A1、A7、A10、A11、A13、A14、A15），且 A2/A3/A4/A12 因
设计为队列研究而判 `not_applicable`，不会混进缺项。

`inferences=2` 与 `n_distinct=8` 是本版新增：`inference_checks.json` 在这份夹具上报出
C4（枚举出的两两 t 检验未校正）与 C5（中位数二分当归组切点）；`n_reconciliation` 列出
8 个不同的分析人数取值供跨节对账。`numeric_conflicts.json` 为空，因为夹具里没有同一量
在不同章节取不同值；若把摘要里的 58% 与表内的 54.8% 都写成“the proportion”，它就会配对
出一条 `X-001`。

## 第二步输出（一条 finding 的形状）

```json
{
  "finding_id": "F-01",
  "queue_id": "Q-006",
  "facet": "reporting",
  "category": "statistics",
  "rule_id": "REP-03",
  "defect_class": "error",
  "state": "issue",
  "severity": "major",
  "confidence": "high",
  "locator": "paper.md:L39",
  "quote": "Relapse fell by 3.2 percentage points (95% CI 0.4 to 5.2; t(48) = 2.60, p = 0.048)",
  "impact": "报告的 p 与统计量、自由度不相容，读者无法判断该结果是否显著。",
  "basis": "t(48)=2.60 的双尾 p 为 0.0124，报告值 0.048 与复算值相差一个数量级。",
  "severity_basis": "摘要层面的显著性判断错误，削弱主要结论。",
  "revision": "将“p = 0.048”改为“p = 0.012”。",
  "recheck": "用同一 t 与自由度重算 p，核对与报告值一致。",
  "counter_evidence_checked": true,
  "recompute": {
    "status": "inconsistent",
    "rule": "S4",
    "reported": 0.048,
    "recomputed": 0.0124,
    "tolerance": 0.0005,
    "missing": null
  }
}
```

要点：`quote` 必须是定位范围内能逐字找到的字符串；`recompute` 块从
`stat_checks.json` 原样搬，不重新措辞；`defect_class=error` 与
`recompute.status=inconsistent` 必须同时成立，否则闸门拒绝。

## 第三步输出（`result.json` 的骨架）

```json
{
  "case_id": "EXAMPLE-MSA-001",
  "status": "success",
  "requirements": [{"id": "REQ-01", "state": "issue", "addressed_by": ["F-01"]}],
  "findings": ["…见上…"],
  "evidence": {"recompute": ["10 条"], "absence": ["15 条"],
               "conflicts": ["0 条"], "inference_checks": ["C1–C5"],
               "n_reconciliation": {"values": [10, 12, 16, 17, 22, 23, 39, 72]},
               "checked_clean": ["…"]},
  "coverage": {"facets": {"design": "checked", "variables": "checked",
                          "statistics": "findings", "sample_size": "findings",
                          "reporting": "findings"},
               "categories": {"fact": "findings", "citation_support": "checked",
                              "method": "findings", "statistics": "findings",
                              "argument": "findings", "norms": "findings"}},
  "changes": [{"batch": "batch_01", "adjudicated": 8, "findings": 3, "clean": 5}],
  "limits": [],
  "output_contract": {}
}
```

`audit_report.md` 是同一份数据的表格渲染，行数等于 `findings` 条数。两者由同一次
`finalize_result.py` 写出，重复运行逐字节相同。

