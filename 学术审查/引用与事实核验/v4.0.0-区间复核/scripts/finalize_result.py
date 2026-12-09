#!/usr/bin/env python3
"""Merge adjudicated batches into result.json and render review_report.md.

The renderer reads only result.json data. Sort orders are fixed so repeated
runs on the same work directory are byte-identical. No score, no comparison and
no new judgement is written here.
"""
import argparse
import json
import re
import sys
from pathlib import Path

CATEGORIES = ["fact", "citation_support", "method", "statistics", "argument", "norms"]
SECTIONS = ["abstract", "introduction", "methods", "results", "discussion", "references"]
LINK_KEYS = ["citation_support", "citation_binding", "promise_delivery", "cross_numbers"]
# batch linkage decision keys -> coverage linkage keys
LINK_DECISION = {"citation_support": "citation_support",
                 "citation_binding": "citation_binding",
                 "cross_numbers": "cross_section_numbers"}
CORE = {
    "case_id": "case_id", "status": "status", "requirements": "requirements",
    "findings": "findings", "evidence": "evidence", "coverage": "coverage",
    "changes": "changes", "limits": "limits", "output_contract": "output_contract",
}


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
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
    if line is None:
        return False
    if line > 100000:
        return rng.get("start_page") is not None
    return rng.get("start_line", 0) <= line <= rng.get("end_line", 0)


def section_state(rng, lines, findings, clean, queue, adjudicated, truncated,
                  references=False):
    if references:
        return "not_applicable"
    if rng is None:
        return "not_checked" if truncated else "not_applicable"
    has_f = any(in_section(line_of(f.get("locator")), rng) for f in findings)
    has_c = any(in_section(line_of(c.get("locator")), rng) for c in clean)
    if has_f:
        return "findings"
    if has_c:
        return "checked"
    qids = [q["queue_id"] for q in queue
            if in_section(q.get("line"), rng)]
    if qids and not any(q in adjudicated for q in qids):
        return "not_checked"
    return "checked" if qids else "not_checked"


def contract_map(contract):
    if isinstance(contract, dict):
        keys = list(contract.keys())
    elif isinstance(contract, list):
        keys = [str(k) for k in contract]
    else:
        keys = []
    out, unknown = {}, []
    for k in keys:
        kk = str(k)
        if kk in CORE:
            out[kk] = CORE[kk]
            continue
        low = re.sub(r"[\s_-]+", "", kk.lower())
        value = None
        if any(x in low for x in ("finding", "reviewreport", "issues", "审查报告",
                                  "问题清单")):
            value = "findings"
        elif any(x in low for x in ("evidence", "basis", "依据", "证据")):
            value = "evidence"
        elif any(x in low for x in ("status", "状态")):
            value = "status"
        elif any(x in low for x in ("coverage", "覆盖")):
            value = "coverage"
        elif any(x in low for x in ("requirement", "检查项", "要求")):
            value = "requirements"
        elif any(x in low for x in ("change", "变更")):
            value = "changes"
        elif any(x in low for x in ("limit", "uncertain", "边界", "不确定")):
            value = "limits"
        elif "case" in low and "id" in low:
            value = "case_id"
        elif any(x in low for x in ("reportmd", "reportmarkdown", "报告路径")):
            value = "review_report.md"
        if value is None:
            unknown.append(kk)
            out[kk] = None
        else:
            out[kk] = value
    return out, unknown


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render(result):
    lines = []
    lines.append("# 引用与事实核验报告")
    lines.append("")
    lines.append("- case_id: `%s`" % result.get("case_id"))
    lines.append("- status: `%s`" % result.get("status"))
    lines.append("- findings: %d" % len(result.get("findings") or []))
    lines.append("")
    lines.append("本文件是 `result.json` 的逐条渲染，不新增判断，不含评分。")
    lines.append("")
    lines.append("## 问题清单")
    lines.append("")
    lines.append("| 编号 | 定位 | 原文摘录 | 类型 | 严重度与依据 | 修改建议 | 规则 | 状态 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for f in result.get("findings") or []:
        lines.append("| %s | %s | %s | %s | %s: %s | %s | %s | %s |" % (
            esc(f.get("finding_id")), esc(f.get("locator")), esc(f.get("quote")),
            esc(f.get("issue_type")), esc(f.get("severity")),
            esc(f.get("severity_basis")), esc(f.get("revision")),
            esc(f.get("rule_id")), esc(f.get("status"))))
    if not result.get("findings"):
        lines.append("")
        lines.append("本次没有报出问题；已判读条目见 `evidence.checked_clean`。")
    lines.append("")
    rec = [f for f in result.get("findings") or [] if isinstance(f.get("recompute"), dict)]
    if rec:
        lines.append("## 复算明细")
        lines.append("")
        lines.append("| 编号 | 规则 | 定位 | 记录值 | 复算值 | 容差 | 判定 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for f in rec:
            r = f["recompute"]
            lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                esc(f.get("finding_id")), esc(f.get("rule_id")),
                esc(f.get("locator")), esc(r.get("reported")),
                esc(r.get("recomputed")), esc(r.get("tolerance")),
                esc(r.get("status"))))
        lines.append("")
    absn = [f for f in result.get("findings") or [] if isinstance(f.get("absence"), dict)]
    if absn:
        lines.append("## 缺项举证")
        lines.append("")
        lines.append("| 编号 | 要素 | 全文命中 | 检索词 | 判定 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for f in absn:
            a = f["absence"]
            lines.append("| %s | %s | %s | %s | %s |" % (
                esc(f.get("finding_id")), esc(a.get("element")),
                esc(a.get("hits")), esc(", ".join(a.get("terms_searched") or [])),
                "absent（已举证）" if a.get("verified") else "未举证"))
        lines.append("")
    cited = [f for f in result.get("findings") or [] if isinstance(f.get("citation"), dict)]
    if cited:
        lines.append("## 引用判定")
        lines.append("")
        lines.append("| 编号 | 引用句 | 判定 | 缺口 | 来源 | 来源定位 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for f in cited:
            c = f["citation"]
            s = c.get("source") or {}
            lines.append("| %s | %s | %s | %s | %s | %s |" % (
                esc(f.get("finding_id")), esc(f.get("quote"))[:80],
                esc(c.get("verdict")), esc(c.get("support_gap")),
                esc(s.get("work"))[:40], esc(s.get("locator"))))
        lines.append("")
    lines.append("## 检查项四态")
    lines.append("")
    lines.append("| 要求 | 状态 | 对应 finding 或判读项 | 理由 |")
    lines.append("| --- | --- | --- | --- |")
    for r in result.get("requirements") or []:
        lines.append("| %s %s | %s | %s | %s |" % (
            esc(r.get("id")), esc(r.get("text")), esc(r.get("state")),
            esc(", ".join(r.get("addressed_by") or [])), esc(r.get("reason"))))
    lines.append("")
    lines.append("## 六类覆盖")
    lines.append("")
    lines.append("| 类别 | 状态 |")
    lines.append("| --- | --- |")
    for c in CATEGORIES:
        lines.append("| %s | %s |" % (c, esc((result.get("coverage") or {})
                                               .get("categories", {}).get(c))))
    lines.append("")
    lines.append("## 跨节对照")
    lines.append("")
    lines.append("| 对照 | 状态 |")
    lines.append("| --- | --- |")
    for k in LINK_KEYS:
        lines.append("| %s | %s |" % (k, esc((result.get("coverage") or {})
                                               .get("linkage", {}).get(k))))
    lines.append("")
    lines.append("## 限制")
    lines.append("")
    for x in result.get("limits") or []:
        lines.append("- " + esc(x))
    if not result.get("limits"):
        lines.append("- 无记录的限制。")
    return "\n".join(lines) + "\n"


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
    queue_doc = read_json(work / "queue.json", {}) or {}
    queue = queue_doc.get("queue", [])
    qmap = {q["queue_id"]: q for q in queue}
    reqs = (read_json(work / "requirements.json", {}) or {}).get("requirements", [])
    claims = (read_json(work / "claims.json", {}) or {}).get("claims", [])
    promises = (read_json(work / "promises.json", {}) or {}).get("promises", [])
    sections = (read_json(work / "sections.json", {}) or {}).get("sections", {})
    decisions = read_json(work / "linkage_decisions.json", {}) or {}
    case_id = str(case.get("case_id") or case.get("caseId") or case.get("id")
                  or inventory.get("case_id") or "UNKNOWN")
    contract = case.get("output_contract") or case.get("outputContract") or \
        inventory.get("output_contract") or {}
    comp = inventory.get("text_completeness", {}) or {}
    truncated = comp.get("truncated") is True

    findings, clean, batches = [], [], []
    bdir = work / "findings"
    for path in sorted(bdir.glob("batch_*.json")) if bdir.exists() else []:
        data = read_json(path, {}) or {}
        bid = str(data.get("batch_id") or path.stem)
        qids = list(dict.fromkeys(data.get("queue_ids") or
                                  [x.get("queue_id") for x in
                                   (data.get("findings") or []) + (data.get("checked_clean") or [])
                                   if x.get("queue_id")]))
        if data.get("linkage"):
            decisions.update(data["linkage"])
        fs = []
        for f in data.get("findings", []):
            f = dict(f)
            f["case_id"] = case_id
            fs.append(f)
        findings.extend(fs)
        cs = [dict(c) for c in data.get("checked_clean", [])]
        clean.extend(cs)
        batches.append({"batch": bid, "data": data, "queue_ids": qids,
                        "findings": fs, "clean": cs})
    def loc_key(loc):
        s = str(loc or "")
        m = re.search(r":L(\d+)", s)
        line = int(m.group(1)) if m else 10 ** 9
        m = re.search(r":p(\d+)", s)
        page = int(m.group(1)) if m else 0
        return (s.split(":")[0], page, line, s)
    findings.sort(key=lambda f: (loc_key(f.get("locator")), str(f.get("issue_type")),
                                 str(f.get("finding_id"))))
    clean.sort(key=lambda c: (loc_key(c.get("locator")), str(c.get("queue_id")),
                              str(c.get("claim_id"))))
    batches.sort(key=lambda b: b["batch"])

    issue_q, review_q, pass_q = set(), set(), set()
    for f in findings:
        if f.get("status") == "to_recheck":
            review_q.add(f.get("queue_id"))
        else:
            issue_q.add(f.get("queue_id"))
    for c in clean:
        pass_q.add(c.get("queue_id"))
    adjudicated_q = (issue_q | review_q | pass_q) & set(qmap)
    tier1 = [q["queue_id"] for q in queue if q.get("tier") == 1]

    # Requirements
    q_to_req = {q["queue_id"]: q.get("requirement_id") or
                (q.get("source") if str(q.get("source", "")).startswith("REQ-") else None)
                for q in queue}
    requirements = []
    for r in reqs:
        rid = r["id"]
        qids = [q for q, x in q_to_req.items() if x == rid]
        own = {str(f["finding_id"]) for f in findings if f.get("queue_id") in qids}
        # A requirement is answered by its own queue item and by every finding in
        # its category: the task text asks for a review of that category, so a
        # finding there answers the requirement even when the placeholder item
        # itself was cleared.
        cat_ids = {str(f["finding_id"]) for f in findings
                   if f.get("category") == r.get("category")} if r.get("category") else set()
        fids = sorted(own | cat_ids)
        cids = sorted({c["queue_id"] for c in clean if c.get("queue_id") in qids})
        if any(f.get("queue_id") in qids and f.get("status") == "to_recheck"
               for f in findings):
            state, why = "to_recheck", "判读后仍需补充证据或口径"
            addressed = fids or cids
        elif fids:
            state, why, addressed = "issue", "已定位到问题条目", fids
        elif cids:
            state, why, addressed = "pass", "已判读且未发现问题", cids
        else:
            state = "not_checked"
            why = "truncated" if truncated else "budget"
            addressed = []
        requirements.append({"id": rid, "text": r.get("text"), "required": True,
                             "addressed_by": addressed, "state": state,
                             "reason": why})

    # Category coverage
    categories = {}
    for cat in CATEGORIES:
        qids = [q["queue_id"] for q in queue if q.get("category") == cat]
        if any(f.get("category") == cat for f in findings):
            categories[cat] = "findings"
        elif any(c.get("category") == cat for c in clean):
            categories[cat] = "checked"
        elif not qids:
            categories[cat] = "not_applicable"
        elif any(q in adjudicated_q for q in qids):
            categories[cat] = "checked"
        else:
            categories[cat] = "not_checked"

    # Linkage coverage and evidence
    link_cov = {}
    for key in LINK_KEYS:
        q = [x["queue_id"] for x in queue if x.get("linkage") == key]
        if any(f.get("queue_id") in q for f in findings):
            link_cov[key] = "issue"
        elif q and all(x in adjudicated_q for x in q):
            link_cov[key] = "pass" if all(x not in issue_q | review_q for x in q) else "issue"
        elif q and any(x in review_q for x in q):
            link_cov[key] = "to_recheck"
        elif not q:
            link_cov[key] = "not_applicable"
        else:
            link_cov[key] = "not_checked"

    dec_promises = {}
    if isinstance(decisions.get("promises"), dict):
        dec_promises = decisions["promises"]
    elif isinstance(decisions.get("promises"), list):
        dec_promises = {str(x.get("promise_id")): x for x in decisions["promises"]
                        if isinstance(x, dict)}
    promise_rows = []
    for p in promises:
        d = dec_promises.get(p.get("promise_id"), {}) if isinstance(dec_promises, dict) else {}
        st = d.get("state") or p.get("state") or "to_recheck"
        if st not in ("delivered", "partial", "not_delivered"):
            st = "to_recheck"
        at = d.get("delivered_at", p.get("delivered_at"))
        if p.get("claim_id") and any(c.get("claim_id") == p.get("claim_id") for c in clean):
            if st == "to_recheck":
                st = "delivered"
        promise_rows.append({"promise_id": p.get("promise_id"), "state": st,
                             "locator": p.get("locator"),
                             "quote": p.get("quote"), "delivered_at": at})
    for _k in ("citation_support", "citation_binding", "cross_numbers"):
        _v = decisions.get(LINK_DECISION[_k])
        if _v in ("issue", "findings"):
            link_cov[_k] = "issue"
        elif _v in ("checked", "pass"):
            link_cov[_k] = "pass"
        elif _v == "to_recheck":
            link_cov[_k] = "to_recheck"
    citation_support_state = (link_cov["citation_support"] if link_cov["citation_support"]
                              in ("issue", "pass")
                              else "to_recheck")
    citation_binding_state = (link_cov["citation_binding"] if link_cov["citation_binding"]
                              in ("issue", "pass")
                              else "to_recheck")
    number_state = (decisions.get("cross_section_numbers")
                    or ("issue" if link_cov["cross_numbers"] == "issue"
                        else "checked" if link_cov["cross_numbers"] == "pass"
                        else "to_recheck"))

    # Sections
    sec_states = {}
    for name in SECTIONS:
        sec_states[name] = section_state(sections.get(name), None, findings, clean,
                                         queue, adjudicated_q, truncated,
                                         references=(name == "references"))
    missing_sections = [s for s in SECTIONS if s not in sections and s != "references"]

    # Changes and accounting
    changes = []
    accounted = set()
    for b in batches:
        qids = [q for q in b["queue_ids"] if q in qmap and q not in accounted]
        accounted.update(qids)
        changes.append({"batch": b["batch"], "adjudicated": len(qids),
                        "findings": len(b["findings"]), "clean": len(b["clean"]),
                        "downgraded": b["data"].get("downgraded") or []})
    adjudicated = len(adjudicated_q)
    if sum(c["adjudicated"] for c in changes) != adjudicated:
        changes.append({"batch": "ADJUST", "adjudicated": adjudicated -
                        sum(c["adjudicated"] for c in changes), "findings": 0,
                        "clean": 0, "downgraded": []})

    not_checked = []
    for q in queue:
        if q["queue_id"] not in adjudicated_q:
            not_checked.append({"item": q["queue_id"], "reason":
                                "truncated" if truncated else "budget"})
    if missing_sections and truncated:
        not_checked.append({"item": "sections:" + ",".join(missing_sections),
                            "reason": "truncated"})
    if not comp.get("end_marker") and truncated:
        not_checked.append({"item": "document-end", "reason": "truncated"})
    not_checked.sort(key=lambda x: (x["reason"], x["item"]))

    # Evidence
    stance_counts = {s: 0 for s in ("author_claim", "result_report", "cited_view",
                                     "hypothesis", "stated_assumption", "control_design")}
    for c in claims:
        if c.get("stance") in stance_counts:
            stance_counts[c["stance"]] += 1
    to_recheck = []
    for f in findings:
        if f.get("status") == "to_recheck":
            to_recheck.append({"item": f.get("finding_id"), "why": f.get("basis"),
                               "what_would_resolve": f.get("revision")})
    for r in requirements:
        if r["state"] == "not_checked":
            to_recheck.append({"item": r["id"], "why": "未判读：" + r["reason"],
                               "what_would_resolve": "在预算内补判该要求"})
    for row in promise_rows:
        if row["state"] == "to_recheck":
            to_recheck.append({"item": row["promise_id"], "why": "承诺交付位置未判定",
                               "what_would_resolve": "在方法/结果节定位交付句并补 delivered_at"})
    sources = []
    for d in inventory.get("docs", []):
        if d.get("name") == "none":
            continue
        sources.append({"kind": "manuscript", "path": d.get("name"),
                        "version_note": "input as provided; line_map=%s" % d.get("line_map"),
                        "access": "in_input"})
    evidence = {
        "claims_summary": {"total": len(claims), **stance_counts},
        "linkage": {
            "promises": promise_rows,
            "citation_support": citation_support_state,
            "citation_binding": citation_binding_state,
            "cross_section_numbers": number_state,
        },
        "checked_clean": clean,
        "to_recheck": to_recheck,
        "sources": sources,
    }

    # Limits
    limits = []
    for d in inventory.get("degraded", []):
        limits.append("降级：" + str(d))
    if truncated:
        limits.append("输入在末尾中断，未覆盖部分按 truncated 留空；状态不得为 success")
    if missing_sections:
        limits.append("缺少章节：" + ", ".join(missing_sections))
    if not_checked:
        limits.append("未判读队列条目 %d 条" % len(not_checked))
    if not batches:
        limits.append("未收到任何判读批次：本文件只记录机械准备结果，"
                      "findings 为空，所有队列条目列入 not_checked，状态为 partial")
    if to_recheck:
        limits.append("待复核 %d 条，需补充证据或口径" % len(to_recheck))
    if not contract:
        limits.append("输入未提供 output_contract，按标准字段交付")
    if str(case.get("case_id") or case.get("caseId") or case.get("id") or "") == "":
        limits.append("case_id 未在 case.json 中声明，使用输入清单标识")

    mapped, unknown = contract_map(contract)
    if unknown:
        limits.append("契约键无同义映射，按 null 交付：" + ", ".join(unknown))

    # Status
    has_text = any(d.get("chars", 0) > 0 for d in inventory.get("docs", []))
    tier1_done = all(q in adjudicated_q for q in tier1)
    cat_bad = any(v == "not_checked" for v in categories.values())
    req_bad = any(r["state"] == "not_checked" for r in requirements)
    if not has_text:
        status = "failed"
    elif not batches:
        status = "partial"
        limits.insert(0, "没有可读的正文文本，无法开展论证审查")
    elif (truncated or not tier1_done or cat_bad or req_bad or unknown
          or bool(not_checked)):
        status = "partial"
    else:
        status = "success"
    limits = list(dict.fromkeys(limits))

    result = {
        "case_id": case_id,
        "status": status,
        "requirements": requirements,
        "findings": findings,
        "evidence": evidence,
        "coverage": {
            "categories": categories,
            "linkage": link_cov,
            "sections": sec_states,
            "text_completeness": {"truncated": truncated,
                                  "sections_missing": missing_sections},
            "queue_total": len(queue),
            "adjudicated": adjudicated,
            "not_checked": not_checked,
        },
        "changes": changes,
        "limits": limits,
        "output_contract": contract,
    }
    for k, target in mapped.items():
        if target == "review_report.md":
            result[k] = "review_report.md"
        elif target is not None:
            result[k] = result.get(target)
        else:
            result[k] = None

    dump(out / "result.json", result)
    (out / "review_report.md").write_text(render(result), encoding="utf-8")
    print("finalize: status=%s findings=%d adjudicated=%d/%d not_checked=%d output=%s"
          % (status, len(findings), adjudicated, len(queue), len(not_checked),
             out / "result.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
