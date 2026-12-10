#!/usr/bin/env python3
"""Merge adjudicated batches into result.json and render audit_report.md.

The renderer reads only result.json. Sort orders are fixed so repeated runs on
the same work directory are byte-identical. No score, no comparison with another
agent and no new judgement is written here.

The command always writes a complete result.json, even when no batch exists: a
review that adjudicated nothing still reports the queue, the arithmetic checks
that were computed, the absence scan and an honest status.
"""
import argparse
import json
import re
import sys
from pathlib import Path

FACETS = ["design", "variables", "statistics", "sample_size", "reporting"]
CATEGORIES = ["fact", "citation_support", "method", "statistics", "argument", "norms"]
SECTIONS = ["abstract", "introduction", "methods", "results", "discussion", "references"]
CORE = {"case_id", "status", "requirements", "findings", "evidence", "coverage",
        "changes", "limits", "output_contract"}


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")


def line_of(loc):
    if not isinstance(loc, str):
        return None
    m = re.search(r":L(\d+)", loc)
    if m:
        return int(m.group(1))
    m = re.search(r":p(\d+)", loc)
    return int(m.group(1)) * 100000 if m else None


def in_section(line, rng):
    if line is None or rng is None:
        return False
    if line > 100000:
        return rng.get("start_page") is not None
    return rng.get("start_line", 0) <= line <= rng.get("end_line", 0)


def contract_map(contract):
    keys = list(contract.keys()) if isinstance(contract, dict) else (
        [str(k) for k in contract] if isinstance(contract, list) else [])
    out, unknown = {}, []
    for k in keys:
        kk = str(k)
        if kk in CORE:
            out[kk] = kk
            continue
        low = re.sub(r"[\s_-]+", "", kk.lower())
        if any(x in low for x in ("finding", "reviewreport", "issues", "审查报告", "问题")):
            out[kk] = "findings"
        elif any(x in low for x in ("evidence", "basis", "依据", "证据")):
            out[kk] = "evidence"
        elif any(x in low for x in ("status", "状态")):
            out[kk] = "status"
        elif any(x in low for x in ("coverage", "覆盖")):
            out[kk] = "coverage"
        elif any(x in low for x in ("requirement", "检查项", "要求")):
            out[kk] = "requirements"
        elif any(x in low for x in ("change", "变更")):
            out[kk] = "changes"
        elif any(x in low for x in ("limit", "uncertain", "边界", "不确定")):
            out[kk] = "limits"
        elif any(x in low for x in ("reportmd", "reportmarkdown", "报告路径")):
            out[kk] = "audit_report.md"
        else:
            out[kk] = None
            unknown.append(kk)
    return out, unknown


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render(result):
    L = ["# 研究方法与统计审查报告", "",
         "- case_id: `%s`" % result.get("case_id"),
         "- status: `%s`" % result.get("status"),
         "- findings: %d" % len(result.get("findings") or []), "",
         "本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。", "",
         "## 问题清单", "",
         "| 编号 | 检查面 | 定位 | 原文摘录 | 缺陷类 | 状态 | 严重度 | 依据 | 修改建议 | 规则 |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for f in result.get("findings") or []:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            esc(f.get("finding_id")), esc(f.get("facet")), esc(f.get("locator")),
            esc(f.get("quote")), esc(f.get("defect_class")), esc(f.get("state")),
            esc(f.get("severity")), esc(f.get("basis")), esc(f.get("revision")),
            esc(f.get("rule_id"))))
    if not result.get("findings"):
        L += ["", "本次没有报出问题；已判读条目见 `evidence.checked_clean`。"]
    L += ["", "## 算术核对", "",
          "| 规则 | 状态 | 定位 | 报告值 | 复算值 | 容差 |", "| --- | --- | --- | --- | --- | --- |"]
    for k in (result.get("evidence") or {}).get("recompute") or []:
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            esc(k.get("check")), esc(k.get("status")), esc(k.get("locator")),
            esc(json.dumps(k.get("reported"), ensure_ascii=False)),
            esc(k.get("recomputed")), esc(k.get("tolerance"))))
    L += ["", "## 缺项举证", "", "| 要素 | 状态 | 命中 | 词表 |", "| --- | --- | --- | --- |"]
    for a in (result.get("evidence") or {}).get("absence") or []:
        L.append("| %s %s | %s | %s | %s |" % (
            esc(a.get("element_id")), esc(a.get("element")), esc(a.get("state")),
            esc(a.get("hits")), esc(", ".join(a.get("terms") or [])[:80])))
    L += ["", "## 同量跨节冲突", "", "| 编号 | 量 | 共享词 | 一处 | 另一处 | 差值 |",
          "| --- | --- | --- | --- | --- | --- |"]
    for x in (result.get("evidence") or {}).get("conflicts") or []:
        L.append("| %s | %s | %s | %s=%s | %s=%s | %s |" % (
            esc(x.get("conflict_id")), esc(x.get("quantity")),
            esc(", ".join(x.get("shared_terms") or [])),
            esc((x.get("first") or {}).get("locator")),
            esc((x.get("first") or {}).get("value")),
            esc((x.get("second") or {}).get("locator")),
            esc((x.get("second") or {}).get("value")), esc(x.get("delta"))))
    if not (result.get("evidence") or {}).get("conflicts"):
        L += ["", "未发现同量跨节冲突。"]
    L += ["", "## 推断一致性", "", "| 编号 | 规则 | 状态 | 定位 | 说明 |",
          "| --- | --- | --- | --- | --- |"]
    for c in (result.get("evidence") or {}).get("inference_checks") or []:
        L.append("| %s | %s | %s | %s | %s |" % (
            esc(c.get("check_id")), esc(c.get("rule")), esc(c.get("status")),
            esc(c.get("locator")),
            esc(json.dumps(c.get("detail"), ensure_ascii=False))[:120]))
    if not (result.get("evidence") or {}).get("inference_checks"):
        L += ["", "推断一致性未发现冲突。"]
    nr = (result.get("evidence") or {}).get("n_reconciliation") or {}
    L += ["", "## n 对账", "",
          "- 出现的分析样本量取值：%s" % esc(nr.get("values")),
          "- 取值个数：%s" % esc(nr.get("n")),
          "- 候选冲突：%s" % esc(nr.get("candidate_conflict"))]
    L += ["", "## 检查项四态", "", "| 要求 | 状态 | 对应条目 | 理由 |", "| --- | --- | --- | --- |"]
    for r in result.get("requirements") or []:
        L.append("| %s %s | %s | %s | %s |" % (
            esc(r.get("id")), esc(r.get("text")), esc(r.get("state")),
            esc(", ".join(r.get("addressed_by") or [])), esc(r.get("reason"))))
    L += ["", "## 五面覆盖", "", "| 检查面 | 状态 |", "| --- | --- |"]
    for f in FACETS:
        L.append("| %s | %s |" % (f, esc((result.get("coverage") or {})
                                         .get("facets", {}).get(f))))
    L += ["", "## 六类覆盖", "", "| 类别 | 状态 |", "| --- | --- |"]
    for c in CATEGORIES:
        L.append("| %s | %s |" % (c, esc((result.get("coverage") or {})
                                         .get("categories", {}).get(c))))
    L += ["", "## 限制", ""]
    for x in result.get("limits") or []:
        L.append("- " + esc(x))
    if not result.get("limits"):
        L.append("- 无记录的限制。")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    work, out = Path(args.work), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    case = read_json(Path(args.input) / "case.json", {}) or {}
    inventory = read_json(work / "input_inventory.json", {}) or {}
    queue = (read_json(work / "queue.json", {}) or {}).get("queue", [])
    qmap = {q["queue_id"]: q for q in queue}
    reqs = (read_json(work / "requirements.json", {}) or {}).get("requirements", [])
    claims = (read_json(work / "claims.json", {}) or {}).get("claims", [])
    checks = (read_json(work / "stat_checks.json", {}) or {}).get("checks", [])
    absence = (read_json(work / "absence_scan.json", {}) or {}).get("elements", [])
    conflicts = (read_json(work / "numeric_conflicts.json", {}) or {}).get("conflicts", [])
    idoc = read_json(work / "inference_checks.json", {}) or {}
    inferences = idoc.get("checks", [])
    n_recon = idoc.get("n_reconciliation", {})
    sections = (read_json(work / "sections.json", {}) or {}).get("sections", {})
    case_id = str(case.get("case_id") or case.get("caseId") or case.get("id")
                  or inventory.get("case_id") or "UNKNOWN")
    contract = (case.get("output_contract") or case.get("outputContract")
                or inventory.get("output_contract") or {})
    comp = inventory.get("text_completeness", {}) or {}
    truncated = comp.get("truncated") is True

    findings, clean, batches = [], [], []
    bdir = work / "findings"
    for path in sorted(bdir.glob("batch_*.json")) if bdir.exists() else []:
        data = read_json(path, {}) or {}
        bid = str(data.get("batch_id") or path.stem)
        qids = list(dict.fromkeys(data.get("queue_ids") or [
            x.get("queue_id") for x in (data.get("findings") or [])
            + (data.get("checked_clean") or []) if x.get("queue_id")]))
        fs = []
        for f in data.get("findings", []):
            f = dict(f)
            f["case_id"] = case_id
            fs.append(f)
        cs = [dict(c) for c in data.get("checked_clean", [])]
        findings.extend(fs)
        clean.extend(cs)
        batches.append({"batch": bid, "data": data, "queue_ids": qids,
                        "findings": fs, "clean": cs})

    def loc_key(loc):
        s = str(loc or "")
        m = re.search(r":L(\d+)", s)
        line = int(m.group(1)) if m else 10 ** 9
        m = re.search(r":p(\d+)", s)
        return (s.split(":")[0], int(m.group(1)) if m else 0, line, s)

    findings.sort(key=lambda f: (loc_key(f.get("locator")), str(f.get("facet")),
                                 str(f.get("finding_id"))))
    clean.sort(key=lambda c: (loc_key(c.get("locator")), str(c.get("queue_id"))))
    batches.sort(key=lambda b: b["batch"])

    issue_q, review_q, pass_q = set(), set(), set()
    for f in findings:
        (review_q if f.get("state") == "needs_review" else issue_q).add(f.get("queue_id"))
    for c in clean:
        pass_q.add(c.get("queue_id"))
    adjudicated_q = (issue_q | review_q | pass_q) & set(qmap)
    tier1 = [q["queue_id"] for q in queue if q.get("tier") == 1]

    q_to_req = {q["queue_id"]: q.get("requirement_id") for q in queue
                if q.get("requirement_id")}
    requirements = []
    for r in reqs:
        rid = r["id"]
        qids = [q for q, x in q_to_req.items() if x == rid]
        fids = sorted({str(f["finding_id"]) for f in findings if f.get("queue_id") in qids})
        cids = sorted({c["queue_id"] for c in clean if c.get("queue_id") in qids})
        if any(f.get("queue_id") in qids and f.get("state") == "needs_review"
               for f in findings):
            state, why, addressed = "to_recheck", "判读后仍需补充证据或口径", fids or cids
        elif fids:
            state, why, addressed = "issue", "已定位到问题条目", fids
        elif cids:
            state, why, addressed = "pass", "已判读且未发现问题", cids
        else:
            state = "not_checked"
            why = "truncated" if truncated else "budget"
            addressed = []
        requirements.append({"id": rid, "text": r.get("text"), "required": True,
                             "facet": r.get("facet"), "addressed_by": addressed,
                             "state": state, "reason": why})

    facets, categories = {}, {}
    for facet in FACETS:
        qids = [q["queue_id"] for q in queue if q.get("facet") == facet]
        if any(f.get("facet") == facet for f in findings):
            facets[facet] = "findings"
        elif any((c.get("facet") == facet) for c in clean) or \
                any(q in adjudicated_q for q in qids):
            facets[facet] = "checked"
        elif not qids:
            facets[facet] = "not_applicable"
        else:
            facets[facet] = "not_checked"
    facet_cats = {"design": ["method", "argument", "norms"],
                  "variables": ["method", "statistics", "norms"],
                  "statistics": ["statistics", "fact"],
                  "sample_size": ["statistics", "method"],
                  "reporting": ["fact", "statistics", "citation_support", "norms"]}
    for cat in CATEGORIES:
        qids = [q["queue_id"] for q in queue
                if cat in facet_cats.get(q.get("facet"), [])]
        if any(f.get("category") == cat for f in findings):
            categories[cat] = "findings"
        elif any(c.get("category") == cat for c in clean) or \
                any(q in adjudicated_q for q in qids):
            categories[cat] = "checked"
        elif not qids:
            categories[cat] = "not_applicable"
        else:
            categories[cat] = "not_checked"

    changes, accounted = [], set()
    for b in batches:
        qids = [q for q in b["queue_ids"] if q in qmap and q not in accounted]
        accounted.update(qids)
        changes.append({"batch": b["batch"], "adjudicated": len(qids),
                        "findings": len(b["findings"]), "clean": len(b["clean"]),
                        "downgraded": b["data"].get("downgraded") or []})
    adjudicated = len(adjudicated_q)
    if sum(c["adjudicated"] for c in changes) != adjudicated:
        changes.append({"batch": "ADJUST",
                        "adjudicated": adjudicated - sum(c["adjudicated"] for c in changes),
                        "findings": 0, "clean": 0, "downgraded": []})
    not_checked = [{"item": q["queue_id"], "reason": "truncated" if truncated else "budget"}
                   for q in queue if q["queue_id"] in tier1 and q["queue_id"] not in adjudicated_q]
    not_checked.sort(key=lambda x: (x["reason"], x["item"]))
    # Tier 2 is depth beyond the tier-1 guarantee; it is reported, not scored as a gap.
    depth_open = [q["queue_id"] for q in queue
                  if q.get("tier") != 1 and q["queue_id"] not in adjudicated_q]

    to_recheck = []
    for f in findings:
        if f.get("state") == "needs_review":
            to_recheck.append({"item": f.get("finding_id"), "why": f.get("basis"),
                               "what_would_resolve": f.get("revision")})
    for r in requirements:
        if r["state"] == "not_checked":
            to_recheck.append({"item": r["id"], "why": "未判读：" + r["reason"],
                               "what_would_resolve": "在预算内补判该要求"})
    for a in absence:
        if a.get("state") == "reported" and a.get("hits"):
            to_recheck.append({"item": a["element_id"],
                               "why": "该要素在文中出现，需判读其是否足以支持判断",
                               "what_would_resolve": "读被引行段后判 reported/insufficient"})

    recompute = []
    for k in sorted(checks, key=lambda x: (str(x.get("locator")), x.get("check_id"))):
        recompute.append({"check": k.get("rule"), "check_id": k.get("check_id"),
                          "status": k.get("status"), "reported": k.get("reported"),
                          "recomputed": k.get("recomputed"), "delta": k.get("delta"),
                          "tolerance": k.get("tolerance"), "missing": k.get("missing"),
                          "locator": k.get("locator"), "quote": k.get("quote"),
                          "detail": k.get("detail")})
    sources = [{"kind": "manuscript", "path": d.get("name"),
                "version_note": "input as provided; line_map=%s" % d.get("line_map"),
                "access": "in_input"} for d in inventory.get("docs", [])
               if d.get("name") != "none"]
    evidence = {
        "recompute": recompute,
        "absence": absence,
        "conflicts": sorted(conflicts, key=lambda x: str(x.get("conflict_id"))),
        "inference_checks": sorted(inferences, key=lambda x: str(x.get("check_id"))),
        "n_reconciliation": n_recon,
        "checked_clean": clean,
        "to_recheck": to_recheck,
        "sources": sources,
        "design_type": inventory.get("design_type"),
    }

    limits = []
    for d in inventory.get("degraded", []):
        limits.append("降级：" + str(d))
    if truncated:
        limits.append("输入在末尾中断，未覆盖部分按 truncated 留空；状态不得为 success")
    if comp.get("sections_missing"):
        limits.append("缺少章节：" + ", ".join(comp["sections_missing"]))
    if not_checked:
        limits.append("未判读队列条目 %d 条" % len(not_checked))
    if to_recheck:
        limits.append("待复核 %d 条，需补充证据或口径" % len(to_recheck))
    if depth_open:
        limits.append("队列第二档未判读 %d 条（超出第一档必判范围）" % len(depth_open))
    if not contract:
        limits.append("输入未提供 output_contract，按标准字段交付")
    mapped, unknown = contract_map(contract)
    if unknown:
        limits.append("契约键无同义映射，按 null 交付：" + ", ".join(unknown))

    has_text = any(d.get("chars", 0) > 0 for d in inventory.get("docs", []))
    tier1_done = all(q in adjudicated_q for q in tier1)
    if not has_text:
        status = "failed"
        limits.insert(0, "没有可读的正文文本，无法开展方法学审查")
    elif truncated or not tier1_done or any(v == "not_checked" for v in facets.values()) \
            or any(r["state"] == "not_checked" for r in requirements) or bool(not_checked):
        status = "partial"
    else:
        status = "success"
    limits = list(dict.fromkeys(limits))

    result = {
        "case_id": case_id, "status": status, "requirements": requirements,
        "findings": findings, "evidence": evidence,
        "coverage": {"facets": facets, "categories": categories, "queue_total": len(queue),
                     "adjudicated": adjudicated, "not_checked": not_checked,
                     "design_type": inventory.get("design_type"),
                     "sections_present": comp.get("sections_present")},
        "changes": changes, "limits": limits, "output_contract": contract,
    }
    for k, target in mapped.items():
        result[k] = ("audit_report.md" if target == "audit_report.md"
                     else result.get(target) if target else None)
    dump(out / "result.json", result)
    (out / "audit_report.md").write_text(render(result), encoding="utf-8")
    print("finalize: status=%s findings=%d adjudicated=%d/%d checks=%d absent=%d output=%s"
          % (status, len(findings), adjudicated, len(queue), len(recompute),
             sum(1 for a in absence if a.get("state") == "absent"), out / "result.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
