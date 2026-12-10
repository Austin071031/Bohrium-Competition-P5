#!/usr/bin/env python3
"""Fail-closed form gate for the methods-and-statistics audit.

Reads batches, queue, inventory and, when present, result.json. It writes
nothing and exits 1 on a hard failure. It checks form and source identity only:
it never decides whether a statistical judgement is right or wrong.

The gate is deliberately narrow. Every rule here can be checked by a machine
from the input alone, so a batch that passes is guaranteed to carry a verbatim
quote, a resolvable locator, a rule from the registry, a severity that matches
its defect class, and a revision that names what to change.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

FACETS = {"design", "variables", "statistics", "sample_size", "reporting"}
CATEGORIES = {"fact", "citation_support", "method", "statistics", "argument", "norms"}
DEFECT = {"error", "insufficient", "norms", "suggestion"}
STATES = {"issue", "needs_review"}
SEVERITIES = {"critical", "major", "minor", "suggestion"}
CONFIDENCE = {"high", "medium", "low"}
CHECK_STATUS = {"consistent", "inconsistent", "indeterminate", "unspecified", "not_recomputable"}
REQUIRED = ["finding_id", "queue_id", "facet", "category", "rule_id", "defect_class",
            "state", "severity", "locator", "quote", "impact", "basis", "revision",
            "recheck", "confidence"]
RESULT_KEYS = ["case_id", "status", "requirements", "findings", "evidence",
               "coverage", "changes", "limits", "output_contract"]
GENERIC_REVISION = ["加强", "完善", "优化表达", "提高质量", "进一步研究", "补充说明",
                    "strengthen", "improve", "better describe"]
# The six review categories are cross-cutting: a normative omission or a
# citation-support defect can attach to any facet, so those two are allowed under
# every facet. The facet-specific categories stay as they were.
CROSS_CUTTING = {"norms", "citation_support"}
FACET_CATEGORY = {
    facet: cats | CROSS_CUTTING for facet, cats in {
        "design": {"method", "argument"},
        "variables": {"method", "statistics"},
        "statistics": {"statistics", "fact"},
        "sample_size": {"statistics", "method"},
        "reporting": {"fact", "statistics"},
    }.items()
}


def norm_quote(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"\s+", " ", s).strip()


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def load_docs(work, inventory):
    docs = {}
    for d in inventory.get("docs", []):
        data = read_json(work / d.get("lines_path", ""), {}) or {}
        if d.get("name") and data.get("lines"):
            docs[d["name"]] = data
    if not docs:
        for p in sorted((work / "text").glob("*.lines.json")):
            data = read_json(p, {}) or {}
            if data.get("doc"):
                docs[data["doc"]] = data
    return docs


def parse_locator(loc, docs):
    loc = norm_quote(loc)
    if not loc:
        return None, "empty"
    doc, rest = None, loc
    for name in sorted(docs, key=len, reverse=True):
        if loc.startswith(name + ":"):
            doc, rest = name, loc[len(name) + 1:]
            break
    if doc is None:
        if len(docs) == 1:
            doc = next(iter(docs))
        else:
            return None, "doc_not_found"
    m = re.match(r"^(?:(?:Table|\u8868)\s*(\d+)):r(\d+):c(\d+)$", rest, re.I)
    if m:
        return {"doc": doc, "kind": "table", "table": int(m.group(1)),
                "row": int(m.group(2)), "col": int(m.group(3))}, "ok"
    m = re.match(r"^(?:(?:Table|\u8868)\s*(\d+)):r(\d+)$", rest, re.I)
    if m:
        return {"doc": doc, "kind": "table_row", "table": int(m.group(1)),
                "row": int(m.group(2))}, "ok"
    m = re.match(r"^p(\d+)(?:\u00b6(\d+))?(?::L(\d+)(?:-L?(\d+))?)?$", rest)
    if m:
        return {"doc": doc, "kind": "page", "page": int(m.group(1)),
                "para": int(m.group(2)) if m.group(2) else None,
                "l1": int(m.group(3)) if m.group(3) else None,
                "l2": int(m.group(4) or m.group(3)) if m.group(3) else None}, "ok"
    m = re.match(r"^L(\d+)(?:-L?(\d+))?$", rest)
    if m:
        return {"doc": doc, "kind": "line", "l1": int(m.group(1)),
                "l2": int(m.group(2) or m.group(1))}, "ok"
    return None, "locator_unparsable"


def find_table(lines, number):
    for i, row in enumerate(lines):
        if re.match(r"^\s*(?:Table|\u8868)\s*%d\b" % number, row["text"], re.I):
            rows, j, blanks = [], i + 1, 0
            while j < len(lines) and j < i + 120:
                cur = lines[j]["text"].strip()
                if not cur:
                    blanks += 1
                    if blanks >= 2 and rows:
                        break
                    j += 1
                    continue
                blanks = 0
                if re.match(r"^\s*(?:Table|\u8868)\s*\d+", cur, re.I):
                    break
                cells = ([c.strip() for c in cur.strip("|").split("|")] if "|" in cur
                         else [c.strip() for c in re.split(r"\s{2,}", cur) if c.strip()])
                if cells:
                    rows.append(cells)
                j += 1
            return {"caption_line": row["line"], "rows": rows}
    return None


def locator_text(loc, docs):
    p, why = parse_locator(loc, docs)
    if not p:
        return None, why
    data = docs.get(p["doc"])
    if not data:
        return None, "doc_not_found"
    lines = data.get("lines") or []
    if p["kind"] in ("table", "table_row"):
        table = find_table(lines, p["table"])
        if not table:
            return None, "table_not_found"
        if p["row"] < 1 or p["row"] > len(table["rows"]):
            return None, "table_row_out_of_range"
        cells = table["rows"][p["row"] - 1]
        if p["kind"] == "table_row":
            return " | ".join(cells), "ok"
        if p["col"] < 1 or p["col"] > len(cells):
            return None, "table_col_out_of_range"
        return cells[p["col"] - 1], "ok"
    if p.get("l1") is not None:
        if p["l1"] < 1 or p["l2"] < p["l1"] or p["l2"] > len(lines):
            return None, "line_out_of_range"
        return "\n".join(r["text"] for r in lines if p["l1"] <= r["line"] <= p["l2"]), "ok"
    pages = data.get("page_count") or 1
    if p["page"] < 1 or p["page"] > pages:
        return None, "page_out_of_range"
    return "\n".join(r["text"] for r in lines if r.get("page") == p["page"]), "ok"


def parse_registry(path):
    out = {}
    if not path.exists():
        return out
    headers = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not re.match(r"^[A-Z]{2,4}-\d{2}$", cells[0]):
            if any("cap" in c.lower() or "\u4e0a\u9650" in c or "severity" in c.lower()
                   for c in cells):
                headers = [c.lower() for c in cells]
            continue
        cap, cap_idx = "major", None
        if headers:
            for i, h in enumerate(headers):
                if "cap" in h or "\u4e0a\u9650" in h:
                    cap_idx = i
                    break
        cell = cells[cap_idx] if cap_idx is not None and cap_idx < len(cells) else cells[-1]
        found = re.findall(r"critical|major|minor|suggestion", cell.lower())
        if found:
            cap = found[-1]
        out[cells[0]] = cap
    return out


def revision_ok(rev):
    r = norm_quote(rev)
    if len(r) < 8:
        return False
    if any(g in r for g in GENERIC_REVISION) and len(r) < 40:
        return False
    if re.search(r'"[^"\n]{6,}"|\u201c[^\u201d\n]{6,}\u201d', rev or ""):
        return True
    if re.search(r"(?:add|report|provide|include|state|use|run|collect|repeat|switch)"
                 r"[^.\n]{0,60}(?:test|model|interval|sample|size|analysis|table|figure|"
                 r"assumption|software|version|method|adjust)", r, re.I):
        return True
    if re.search(r"(?:补|改|换|删|加|写明|列出|报告|给出|使用|采用|校正|调整|改为|替换|统一)"
                 r"[^\u3002\uff1b\n]{0,60}(?:检验|模型|区间|样本量|估算|分析|表格|图|假设|"
                 r"软件|版本|方法|校正|调整|定义|切点|单位|效应量|p\s*值|自由度|数值|"
                 r"数据|资助|利益冲突|伦理|批件|可得性|声明|名称)", r, re.I):
        return True
    if re.search(r"(?:改为|替换为|change to|replace with|correct(?:ed)? to)"
                 r"[^\u3002\uff1b\n]{0,60}\d", r, re.I):
        return True
    return False


def gate_finding(f, docs, registry, case_id, ids, loc_issue, errors, queue_ids=None):
    fid = str(f.get("finding_id") or "?")
    for k in REQUIRED:
        if f.get(k) in (None, "", [], {}):
            errors.append(("missing_field", "%s missing %s" % (fid, k)))
    if f.get("facet") not in FACETS:
        errors.append(("enum_facet", "%s %s" % (fid, f.get("facet"))))
    if f.get("category") not in CATEGORIES:
        errors.append(("enum_category", "%s %s" % (fid, f.get("category"))))
    if f.get("defect_class") not in DEFECT:
        errors.append(("enum_defect", "%s %s" % (fid, f.get("defect_class"))))
    if f.get("state") not in STATES:
        errors.append(("enum_state", "%s %s" % (fid, f.get("state"))))
    if f.get("severity") not in SEVERITIES:
        errors.append(("enum_severity", "%s %s" % (fid, f.get("severity"))))
    if f.get("confidence") not in CONFIDENCE:
        errors.append(("enum_confidence", "%s %s" % (fid, f.get("confidence"))))
    if fid in ids:
        errors.append(("duplicate_finding_id", fid))
    ids.add(fid)
    if f.get("case_id") and str(f["case_id"]) != str(case_id):
        errors.append(("case_id_mismatch", "%s" % fid))
    if queue_ids is not None and f.get("queue_id") not in queue_ids:
        errors.append(("queue_unknown", "%s %s" % (fid, f.get("queue_id"))))

    cls, sev, state = f.get("defect_class"), f.get("severity"), f.get("state")
    facet, cat = f.get("facet"), f.get("category")
    if cat not in FACET_CATEGORY.get(facet, set()):
        errors.append(("facet_category_mismatch", "%s %s/%s" % (fid, facet, cat)))
    if cls == "suggestion" and sev != "suggestion":
        errors.append(("severity_combo", "%s suggestion class needs suggestion severity" % fid))
    if cls == "norms" and sev not in ("minor", "major"):
        errors.append(("severity_combo", "%s norms is minor/major only" % fid))
    if cls == "insufficient" and sev not in ("minor", "major"):
        errors.append(("severity_combo", "%s insufficient is minor/major only" % fid))
    if state == "needs_review" and sev in ("critical",):
        errors.append(("severity_combo", "%s needs_review cannot be critical" % fid))
    if sev == "critical" and cls != "error":
        errors.append(("severity_combo", "%s critical needs error class" % fid))

    text, why = locator_text(f.get("locator"), docs)
    if text is None:
        errors.append(("locator_invalid", "%s %s %s" % (fid, f.get("locator"), why)))
    elif norm_quote(f.get("quote")) not in norm_quote(text):
        errors.append(("quote_unverified", "%s quote not in %s" % (fid, f.get("locator"))))
    for extra in f.get("also_at") or []:
        if not isinstance(extra, dict):
            continue
        t2, w2 = locator_text(extra.get("locator"), docs)
        if t2 is None:
            errors.append(("locator_invalid", "%s also_at %s" % (fid, w2)))
        elif norm_quote(extra.get("quote")) not in norm_quote(t2):
            errors.append(("quote_unverified", "%s also_at %s" % (fid, extra.get("locator"))))

    rc = f.get("recompute")
    if rc is not None:
        if not isinstance(rc, dict):
            errors.append(("recompute_shape", fid))
        else:
            st = rc.get("status")
            if st not in CHECK_STATUS:
                errors.append(("recompute_status", "%s %s" % (fid, st)))
            if cls == "error" and st != "inconsistent":
                errors.append(("recompute_class", "%s error needs inconsistent" % fid))
            if st == "indeterminate" and (cls != "insufficient" or state != "needs_review"):
                errors.append(("recompute_class",
                               "%s indeterminate is insufficient+needs_review" % fid))
            if st == "inconsistent" and rc.get("reported") is None \
                    and rc.get("recomputed") is None:
                errors.append(("recompute_values", fid))
    ab = f.get("absence")
    if ab is not None and isinstance(ab, dict):
        if ab.get("verified") is not True:
            errors.append(("absence_unproven", fid))
        if ab.get("hits") not in (0, "0"):
            errors.append(("absence_unproven", "%s hits=%s" % (fid, ab.get("hits"))))
            errors.append(("absence_needs_hits_zero", fid))
        if cls not in ("norms", "insufficient"):
            errors.append(("absence_class", "%s absence needs norms/insufficient" % fid))
    if cls == "norms" and ab is None:
        errors.append(("norms_needs_absence", fid))
    if re.search(r"\u672a\u62a5\u544a|not reported|not available in (?:the|this) (?:text|input)",
                 norm_quote(f.get("basis") or ""), re.I) and ab is None:
        errors.append(("absence_unproven", "%s claims absence with no absence block" % fid))
    if not revision_ok(f.get("revision")):
        errors.append(("revision_unexecutable", fid))
    key = (norm_quote(f.get("locator")), f.get("rule_id"))
    if key in loc_issue:
        errors.append(("duplicate_locator_rule", "%s" % fid))
    loc_issue.add(key)
    rid = f.get("rule_id")
    if rid not in registry:
        errors.append(("rule_unknown", "%s %s" % (fid, rid)))
    else:
        rank = {"suggestion": 0, "minor": 1, "major": 2, "critical": 3}
        if rank.get(sev, 3) > rank.get(registry[rid], 3):
            errors.append(("rule_severity_cap", "%s %s>%s" % (fid, rid, registry[rid])))


def gate_batches(work, queue, docs, registry, case_id, errors):
    qmap = {q["queue_id"]: q for q in queue}
    bdir = work / "findings"
    batches = sorted(bdir.glob("batch_*.json")) if bdir.exists() else []
    ids, loc_issue, seen_q, batch_ids = set(), set(), {}, set()
    total = 0
    for path in batches:
        data = read_json(path, {}) or {}
        bid = str(data.get("batch_id") or path.stem)
        if bid in batch_ids:
            errors.append(("batch_duplicate", bid))
        batch_ids.add(bid)
        if data.get("case_id") and str(data["case_id"]) != str(case_id):
            errors.append(("case_id_mismatch", "batch %s" % bid))
        qids = data.get("queue_ids") or []
        if not qids:
            errors.append(("batch_without_queue_ids", bid))
        for q in qids:
            if q not in qmap:
                errors.append(("queue_unknown", "%s %s" % (bid, q)))
            if q in seen_q:
                errors.append(("queue_duplicate", "%s in %s and %s" % (q, seen_q[q], bid)))
            seen_q[q] = bid
        covered = {}
        for f in data.get("findings", []):
            q = f.get("queue_id")
            if q not in qids:
                errors.append(("finding_queue_mismatch", "%s %s" % (f.get("finding_id"), q)))
            if q in covered:
                errors.append(("queue_multi_result", q))
            covered[q] = "finding"
            gate_finding(f, docs, registry, case_id, ids, loc_issue, errors, set(qmap))
        for c in data.get("checked_clean", []):
            q = c.get("queue_id")
            if q not in qids:
                errors.append(("clean_queue_mismatch", str(q)))
            if q in covered:
                errors.append(("queue_multi_result", q))
            covered[q] = "clean"
            if not c.get("basis"):
                errors.append(("clean_without_basis", str(q)))
            t2, w2 = locator_text(c.get("locator"), docs)
            if t2 is None:
                errors.append(("clean_locator_invalid", "%s %s" % (q, w2)))
        for q in qids:
            if q not in covered:
                errors.append(("queue_unadjudicated", "%s %s" % (bid, q)))
        total += len(qids)
    return len(batches), total


def gate_result(out, queue, case_id, contract, errors):
    path = Path(out) / "result.json"
    if not path.exists():
        return
    result = read_json(path, {}) or {}
    for k in RESULT_KEYS:
        if k not in result:
            errors.append(("result_missing_key", k))
    if str(result.get("case_id")) != str(case_id):
        errors.append(("result_case_id", str(result.get("case_id"))))
    if result.get("status") not in {"success", "partial", "failed"}:
        errors.append(("result_status", str(result.get("status"))))
    findings = result.get("findings") or []
    if len(findings) != len({str(f.get("finding_id")) for f in findings}):
        errors.append(("result_duplicate_findings", "duplicate finding_id"))
    cov = result.get("coverage") or {}
    if int(cov.get("adjudicated", -1)) != sum(int(c.get("adjudicated", 0))
                                              for c in result.get("changes") or []):
        errors.append(("changes_adjudicated_mismatch", "changes vs coverage"))
    if len(findings) != sum(int(c.get("findings", 0)) for c in result.get("changes") or []):
        errors.append(("changes_findings_mismatch", "changes vs findings"))
    if int(cov.get("queue_total", -1)) != len(queue):
        errors.append(("coverage_queue_total", "coverage.queue_total != queue"))
    for f in cov.get("facets") or {}:
        if f not in FACETS:
            errors.append(("coverage_facet_unknown", f))
    for c in CATEGORIES:
        if c not in (cov.get("categories") or {}):
            errors.append(("coverage_category_missing", c))
    if isinstance(contract, dict):
        for k in contract:
            if k not in result:
                errors.append(("contract_key_missing", str(k)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    work = Path(args.work)
    inventory = read_json(work / "input_inventory.json", {}) or {}
    queue_doc = read_json(work / "queue.json", {}) or {}
    queue = queue_doc.get("queue", [])
    case = read_json(Path(args.input) / "case.json", {}) or {}
    case_id = str(case.get("case_id") or case.get("caseId") or case.get("id")
                  or inventory.get("case_id") or "UNKNOWN")
    contract = (case.get("output_contract") or case.get("outputContract")
                or inventory.get("output_contract") or {})
    docs = load_docs(work, inventory)
    registry = parse_registry(Path(__file__).resolve().parent.parent
                              / "references" / "rule-registry.md")
    errors = []
    if not docs:
        errors.append(("no_doc_maps", "text/*.lines.json missing"))
    if not queue:
        errors.append(("no_queue", "queue.json empty"))
    n_batches, n_items = gate_batches(work, queue, docs, registry, case_id, errors)
    gate_result(args.output, queue, case_id, contract, errors)
    errors = list(dict.fromkeys(errors))
    if errors:
        print(json.dumps({"status": "failed", "errors": [
            {"code": c, "detail": d} for c, d in errors]}, ensure_ascii=False, indent=2))
        print("check: %d hard failure(s)" % len(errors), file=sys.stderr)
        return 1
    print(json.dumps({"status": "ok", "batches": n_batches, "adjudicated": n_items,
                      "queue_total": len(queue)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
