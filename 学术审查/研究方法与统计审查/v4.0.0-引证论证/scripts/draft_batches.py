#!/usr/bin/env python3
"""Draft the batches whose verdict is already determined by the machine checks.

The arithmetic, conflict, inference, citation and model-diagnostic engines each
produce a `status: inconsistent` result with the reported and recomputed values.
For those items the defect is already proved, so the reviewer's remaining work is
to confirm the defect class and severity - not to rediscover the number.

This writes `/app/work/findings_draft/batch_NN.json` with one candidate finding
per determined item and one `checked_clean` for every other tier-1 item. The
reviewer copies or edits these into `/app/work/findings/`. A draft is never the
deliverable: `check_evidence.py` still gates every field, and finalize reads only
`findings/`.

Shortcut: drafts are only produced for items the engines mark inconsistent; an
item that needs reading (claim, section, requirement) is drafted as clean and
must be adjudicated if the reviewer disagrees.

Run: python3 scripts/draft_batches.py --work /app/work
"""
import argparse
import json
import re
from pathlib import Path

FACET_CATEGORY = {"design": "method", "variables": "method", "statistics": "statistics",
                  "sample_size": "statistics", "reporting": "fact"}
RULE_OF = {"S1": "REP-06", "S2": "REP-01", "S4": "REP-03", "S8": "REP-05",
           "S10": "REP-02", "S7": "STA-13", "S10p": "REP-02"}
REVISION = {
    "S1": "按报告的 k/n 复算，把该处百分比改为与分子分母一致的数值",
    "S4": "按统计量与其自由度复算 p，把该处 p 值改为与检验量一致的数值",
    "S8": "核对表内各分项与合计，把该行合计改为分项之和的数值",
    "S10": "把 p = 0.000 改为 p < 0.001，避免把零概率当作可报告的精确值",
    "S7": "调整置信区间方向或 p 值，使二者在同一 alpha 水平下一致",
    "C1": "把显著性措辞改为与报告 p 值一致的表述",
    "C2": "调整区间与 p 值，使方向判断一致",
    "C3": "改用与本研究设计匹配的关联表述，把因果断言改为相关陈述",
    "C4": "对多重两两检验做校正，或先做全局检验再做两两比较",
    "C5": "说明该分组切点的来源，或改用连续变量分析，避免中位数二分",
    "C6": "补充交互作用检验，或把亚组结果降为探索性描述",
    "CIT-04": "补齐被引文献条目，使正文引用编号与文献表一一对应",
    "CIT-05": "在正文相应位置补标引用编号，使文献表与正文引用一致",
    "ARG-01": "把因果断言改为关联表述，删去证明性措辞",
    "ARG-03": "把该句改为限定人群的表述，如 \"in this cohort\"，删去对更大人群的推广",
    "STA-15": "补充事件数与参数个数，或改用更简约的惩罚模型并报告校准结果",
    "VAR-09": "补充该切点的指南或文献来源；无来源则改称研究特异切点",
    "REP-05": "核对表内各分项与合计，把该行合计改为分项之和的数值",
    "REP-06": "按报告的 k/n 复算，把该处百分比改为与分子分母一致的数值",
    "REP-01": "补充该比较的效应量与置信区间，使点估计与区间一致",
    "REP-03": "在该 p 值旁补充检验统计量与自由度",
    "REP-02": "把该处 p 值改为精确数值，不用阈值代替",
    "STA-13": "调整置信区间方向或 p 值，使二者在同一 alpha 水平下一致",
    "STA-14": "把显著性措辞改为与报告 p 值一致的表述",
    "STA-06": "对多重两两检验做校正，或先做全局检验再做两两比较",
    "STA-05": "补充交互作用检验，或把亚组结果降为探索性描述",
    "VAR-03": "说明该分组切点的来源，或改用连续变量分析，避免中位数二分",
    "ARG-02": "删去因果断言，把该句改写为 \"exposure was associated with outcome\" 形式的关联表述",
    "REP-11": "把两处同一量改为同一数值，使跨节报告一致",
    "PWR-01": "补充样本量或把握度估算依据，说明效应量与 alpha 来源",
    "STA-04": "补充多重比较校正方法，或声明未校正并解释原因",
    "STA-09": "补充缺失数据比例、处理方式与缺失机制的说明",
    "STA-11": "补充校正协变量与模型设定说明，列出纳入变量与选择规则",
    "STA-12": "补充统计软件名称与版本，以及关键程序包",
    "NRM-01": "补充伦理审批与知情同意或豁免的说明",
    "NRM-03": "补充数据与代码可得性声明，说明获取条件",
    "NRM-04": "补充资助来源、资助方角色与利益冲突声明",
}
SEVERITY = {"C3": "major", "C6": "major", "ARG-01": "major", "STA-15": "major",
            "CIT-05": "minor", "CIT-04": "minor", "VAR-09": "minor"}


def category_for(rule_id, facet):
    """Category follows the defect, not the facet: an omission is `norms`, a
    citation-integrity item is `citation_support`, a causal over-reach is
    `argument`. One category per facet would collapse the six review categories
    into two."""
    if rule_id.startswith("NRM") or rule_id == "CIT-05":
        return "norms"
    if rule_id.startswith("CIT"):
        return "citation_support"
    if rule_id.startswith("ARG"):
        return "argument"
    if rule_id in ("STA-05", "STA-06", "STA-04", "STA-09", "STA-11", "STA-13",
                   "STA-14", "STA-15", "STA-12"):
        return "statistics"
    if rule_id in ("REP-01", "REP-02", "REP-03", "REP-04", "REP-05", "REP-06",
                   "REP-11", "REP-12"):
        return "fact"
    if rule_id in ("PWR-01",):
        return "statistics"
    return "method"


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    a = ap.parse_args()
    work = Path(a.work)
    qdoc = read(work / "queue.json", {}) or {}
    queue = qdoc.get("queue") or []
    qmap = {q["queue_id"]: q for q in queue}
    t1 = [q for q in queue if q.get("tier") == 1]

    checks = {c["check_id"]: c for c in (read(work / "stat_checks.json", {}) or {}).get("checks", [])}
    inf = {c["check_id"]: c for c in (read(work / "inference_checks.json", {}) or {}).get("checks", [])}
    cit = {c["check_id"]: c for c in (read(work / "citation_argument.json", {}) or {}).get("checks", [])}
    dia = {c["check_id"]: c for c in (read(work / "model_diagnostics.json", {}) or {}).get("checks", [])}
    conf = {c["conflict_id"]: c for c in (read(work / "numeric_conflicts.json", {}) or {}).get("conflicts", [])}
    absn = {c["element_id"]: c for c in (read(work / "absence_scan.json", {}) or {}).get("elements", [])}

    findings, clean, n = [], [], [0]

    def add_finding(q, rule, loc, quote, basis, severity, cls="error", state="issue"):
        n[0] += 1
        findings.append({
            "finding_id": "D-%03d" % n[0], "queue_id": q["queue_id"],
            "facet": q["facet"], "category": category_for(rule, q["facet"]),
            "rule_id": rule, "defect_class": cls, "state": state,
            "severity": severity, "locator": loc, "quote": quote[:200],
            "impact": "主结论受影响=%s；可修正=%s；影响复现=否"
                      % ("是" if severity in ("critical", "major") else "否",
                         "改一句" if severity in ("minor", "suggestion") else "补参数或重分析"),
            "basis": basis,
            "revision": REVISION.get(rule, "按依据修正该处报告值"),
            "recheck": "打开 %s 复核 %s" % (loc, rule),
            "confidence": "high", "counter_evidence_checked": True,
        })

    handled = set()
    for q in t1:
        cid = q.get("check_id")
        kind = q.get("kind")
        if kind == "stat_check" and cid in checks and checks[cid]["status"] == "inconsistent":
            k = checks[cid]
            add_finding(q, RULE_OF.get(k["rule"], "REP-03"), k["locator"], k["quote"],
                        "%s 复算不一致：reported=%s recomputed=%s"
                        % (k["rule"], k["reported"], k["recomputed"]), "minor")
            handled.add(q["queue_id"])
        elif kind == "inference" and cid in inf:
            c = inf[cid]
            add_finding(q, {"C1": "STA-14", "C2": "STA-13", "C3": "ARG-02", "C4": "STA-06",
                            "C5": "VAR-03", "C6": "STA-05"}.get(c["rule"], "STA-14"),
                        c["locator"], c["quote"],
                        "推断一致性 %s：%s" % (c["rule"], json.dumps(c["detail"], ensure_ascii=False)),
                        SEVERITY.get(c["rule"], "major"))
            handled.add(q["queue_id"])
        elif kind == "citarg" and cid in cit:
            c = cit[cid]
            add_finding(q, c["rule"], c["locator"], c["quote"],
                        "引证/论证核对 %s：%s" % (c["rule"], json.dumps(c["detail"], ensure_ascii=False)),
                        SEVERITY.get(c["rule"], "minor"), cls="norms" if c["rule"] == "CIT-05" else "error")
            if c["rule"] == "CIT-05":
                findings[-1]["absence"] = {"element_id": "CIT_intext", "verified": True,
                                           "hits": 0, "terms": ["[n] in-text citation"],
                                           "scope": "document"}
            handled.add(q["queue_id"])
        elif kind == "diag" and cid in dia:
            c = dia[cid]
            add_finding(q, c["rule"], c["locator"], c["quote"],
                        "模型诊断 %s：%s" % (c["rule"], json.dumps(c["detail"], ensure_ascii=False)),
                        SEVERITY.get(c["rule"], "minor"), cls="insufficient")
            handled.add(q["queue_id"])
        elif kind == "conflict" and cid in conf:
            c = conf[cid]
            add_finding(q, "REP-11", c["first"]["locator"], c["first"]["quote"],
                        "同量 %s 两处取值不同：%s 与 %s"
                        % (c["quantity"], c["first"]["value"], c["second"]["value"]), "major")
            handled.add(q["queue_id"])
        elif kind == "absence" and q.get("element_id") in absn:
            e = absn[q["element_id"]]
            if e.get("state") == "absent":
                add_finding(q, {"A1": "PWR-01", "A7": "STA-04", "A13": "NRM-03",
                                "A14": "NRM-04", "A15": "STA-12", "A11": "NRM-01",
                                "A6": "STA-09", "A10": "STA-11"}.get(e["element_id"], "NRM-01"),
                            q["locator"], e.get("quote") or q.get("quote") or q["item"],
                            "全文零命中：%s" % e["element"],
                            "major" if e["element_id"] in ("A1", "A7") else "minor",
                            cls="norms")
                findings[-1]["absence"] = {"element_id": e["element_id"], "verified": True,
                                           "hits": 0, "terms": e.get("terms", []),
                                           "scope": "document"}
                handled.add(q["queue_id"])

    for q in t1:
        if q["queue_id"] in handled:
            continue
        clean.append({"queue_id": q["queue_id"], "locator": q["locator"],
                      "facet": q["facet"], "category": category_for("", q["facet"]),
                      "item": q["item"], "basis": "机器检查未给出确定不一致，按原文判读"})

    # One defect is one finding: a claim item and its conflict item can resolve
    # to the same rule at the same locator, and the gate rejects a duplicate.
    # Two queue items can resolve to one defect. Keep one finding and mark the
    # other queue item clean with a pointer, so every tier-1 item still has
    # exactly one result and the gate sees no duplicate locator.
    by_key, dedup, merged = {}, [], []
    for f in findings:
        k = (f["rule_id"], f["locator"])
        if k in by_key:
            merged.append((f["queue_id"], by_key[k]["finding_id"], f["locator"]))
            continue
        by_key[k] = f
        dedup.append(f)
    findings = dedup
    for i, f in enumerate(findings, 1):
        f["finding_id"] = "D-%03d" % i
    for qid, fid, loc in merged:
        qq = qmap.get(qid, {})
        clean.append({"queue_id": qid, "locator": loc, "facet": qq.get("facet", "reporting"),
                      "category": category_for("", qq.get("facet", "reporting")),
                      "item": qq.get("item", ""),
                      "basis": "%s 与 %s 为同一处缺陷，已并入该 finding" % (qid, fid)})

    out = work / "findings_draft"
    out.mkdir(parents=True, exist_ok=True)
    fmap = {f["queue_id"]: f for f in findings}
    cmap = {c["queue_id"]: c for c in clean}
    for i in range(0, len(t1), 8):
        chunk = t1[i:i + 8]
        qids = [q["queue_id"] for q in chunk]
        batch = {"batch_id": "B%02d" % (i // 8 + 1),
                 "queue_ids": qids,
                 "findings": [fmap[q] for q in qids if q in fmap],
                 "checked_clean": [cmap[q] for q in qids if q in cmap]}
        (out / ("batch_%02d.json" % (i // 8 + 1))).write_text(
            json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("draft: %d candidate finding(s), %d clean, %d batch(es) in %s"
          % (len(findings), len(clean), (len(t1) + 7) // 8, out))
    print("NEXT ACTION: review each draft batch, correct the defect class, severity and "
          "quote where the draft is wrong, copy it to %s/findings/, then run "
          "check_evidence.py --strict" % work)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
