#!/usr/bin/env python3
"""Fail-closed gate for the citation-and-fact audit.

Reads batches, queue, inventory and (when present) result.json. It writes
nothing and exits 1 on a hard failure. The gate checks only form, source
identity and citation-support bookkeeping: it never decides whether a claim is
true or whether a source is reliable.

A citation_support finding must carry a `citation` object:

    {"verdict": "supported|partially_supported|unsupported|undetermined",
     "support_gap": "...",                 # required unless verdict=supported
     "source": {"work": "...", "access": "in_input|not_in_input",
                "locator": "paper.pdf:L88-L96 | refs.json:ref[12]",
                "quote": "...verbatim..."}}  # quote required iff access=in_input

When access=not_in_input the quote must be empty and support_gap must contain
`source_not_in_input`; the verdict must then be `undetermined`. External source
identity (DOI/arXiv/URL) is never invented: any identifier printed in a finding
must already appear in the input text.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ISSUE_TYPES = {
    "fact_error", "evidence_gap", "citation_overreach", "citation_chain",
    "quote_drift", "orphan_citation", "citation_ambiguity", "source_status",
    "method_design_gap", "stats_inconsistency", "causality_confusion",
    "reasoning_gap", "contradiction", "linkage_break", "norms_issue", "suggestion",
}
CATEGORIES = {"fact", "citation_support", "method", "statistics", "argument", "norms"}
STANCES = {"author_claim", "result_report", "cited_view", "hypothesis",
           "stated_assumption", "control_design"}
EVIDENCE_STATUS = {"present_insufficient", "absent", "contradictory", "not_checkable"}
SEVERITIES = {"critical", "major", "minor", "suggestion"}
STATUSES = {"confirmed", "to_recheck"}
CONFIDENCE = {"high", "medium", "low"}
VERDICTS = {"supported", "partially_supported", "unsupported", "undetermined"}
CHECK_STATUS = {"consistent", "inconsistent", "indeterminate", "unspecified",
                "scale_mismatch"}
ACCESS = {"in_input", "not_in_input"}
REQUIRED = ["finding_id", "queue_id", "issue_type", "category", "rule_id",
            "stance", "locator", "quote", "evidence_status", "severity",
            "severity_basis", "revision", "basis", "counter_evidence_checked",
            "status", "confidence", "recheck"]
CATEGORY_OK = {
    "fact_error": {"fact"},
    "evidence_gap": {"citation_support", "argument", "statistics", "method"},
    "citation_overreach": {"citation_support"},
    "citation_chain": {"citation_support"},
    "quote_drift": {"citation_support"},
    "orphan_citation": {"citation_support"},
    "citation_ambiguity": {"citation_support"},
    "source_status": {"citation_support", "fact"},
    "method_design_gap": {"method"},
    "stats_inconsistency": {"statistics"},
    "causality_confusion": {"argument"},
    "reasoning_gap": {"argument"},
    "contradiction": {"argument"},
    "linkage_break": {"argument"},
    "norms_issue": {"norms"},
    "suggestion": CATEGORIES,
}
RESULT_KEYS = ["case_id", "status", "requirements", "findings", "evidence",
               "coverage", "changes", "limits", "output_contract"]
CONTRACT_GROUPS = {
    "findings": {"findings", "review_report", "issues", "审查报告", "问题清单"},
    "evidence": {"evidence", "basis", "依据与边界", "依据", "证据"},
    "status": {"status", "review_status", "结果状态", "状态"},
    "coverage": {"coverage", "覆盖", "检查覆盖"},
    "requirements": {"requirements", "检查项", "要求"},
    "changes": {"changes", "change_records", "变更记录"},
    "limits": {"limits", "uncertainties", "不确定性", "边界"},
}
GENERIC_REVISION = [
    "加强论证", "完善逻辑", "进一步研究", "补充论证", "增强说服力",
    "优化表达", "提高质量", "strengthen the argument", "improve the logic",
    "建议核查", "建议修改", "进一步核实",
]
STRENGTH_TERMS = (r"相关|关联|提示|支持|可能|表明|显示|证明|证实|确立|"
                  r"suggest|indicate|associated|may|correlat|support|confirm|establish")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\]\)]+", re.I)
ARXIV_RE = re.compile(r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


def norm_quote(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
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
    if not loc or not isinstance(loc, str):
        return None, "empty"
    names = sorted(docs, key=len, reverse=True)
    doc = None
    rest = loc
    for name in names:
        if loc.startswith(name + ":"):
            doc, rest = name, loc[len(name) + 1:]
            break
    if doc is None:
        if len(docs) == 1:
            doc = next(iter(docs))
        else:
            return None, "doc_not_found"
    if rest.startswith("§"):
        return None, "section_only_locator"
    m = re.match(r"^(?:表|Table)\s*(\d+):r(\d+):c(\d+)$", rest, re.I)
    if m:
        return {"doc": doc, "kind": "table", "table": int(m.group(1)),
                "row": int(m.group(2)), "col": int(m.group(3))}, "ok"
    m = re.match(r"^(?:图|Figure)\s*(\d+):caption$", rest, re.I)
    if m:
        return {"doc": doc, "kind": "figure", "figure": int(m.group(1))}, "ok"
    m = re.match(r"^p(\d+)(?:¶(\d+))?(?::L(\d+)(?:-L?(\d+))?)?$", rest)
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
        if re.match(r"^\s*(?:Table|表)\s*%d\b" % number, row["text"], re.I):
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
                if re.match(r"^\s*(?:Table|表)\s*\d+", cur, re.I):
                    break
                if "|" in cur:
                    cells = [c.strip() for c in cur.strip("|").split("|")]
                else:
                    cells = [c.strip() for c in re.split(r"\s{2,}", cur) if c.strip()]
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
    if p["kind"] == "table":
        table = find_table(lines, p["table"])
        if not table:
            return None, "table_not_found"
        if p["row"] < 1 or p["row"] > len(table["rows"]):
            return None, "table_row_out_of_range"
        cells = table["rows"][p["row"] - 1]
        if p["col"] < 1 or p["col"] > len(cells):
            return None, "table_col_out_of_range"
        return cells[p["col"] - 1], "ok"
    if p["kind"] == "figure":
        for i, row in enumerate(lines):
            if re.match(r"^\s*(?:Figure|图)\s*%d\b" % p["figure"], row["text"], re.I):
                cap = [row["text"]]
                for extra in lines[i + 1:i + 4]:
                    if not extra["text"].strip():
                        break
                    cap.append(extra["text"])
                return "\n".join(cap), "ok"
        return None, "figure_not_found"
    if p.get("l1") is not None:
        if p["l1"] < 1 or p["l2"] < p["l1"] or p["l2"] > len(lines):
            return None, "line_out_of_range"
        picked = [r for r in lines if p["l1"] <= r["line"] <= p["l2"]]
        if p.get("para") is not None and not any(r.get("para") == p["para"] for r in picked):
            return None, "paragraph_out_of_range"
        return "\n".join(r["text"] for r in picked), "ok"
    if p["kind"] == "page":
        pages = data.get("page_count") or 1
        if p["page"] < 1 or p["page"] > pages:
            return None, "page_out_of_range"
        picked = [r for r in lines if r.get("page") == p["page"]]
        if p.get("para") is not None and not any(r.get("para") == p["para"] for r in picked):
            return None, "paragraph_out_of_range"
        return "\n".join(r["text"] for r in picked), "ok"
    return None, "locator_unparsable"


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
            if any("severity" in c.lower() or "严重" in c for c in cells):
                headers = [c.lower() for c in cells]
            continue
        cap = "major"
        cap_idx = None
        if headers:
            for i, h in enumerate(headers):
                if "cap" in h or "上限" in h:
                    cap_idx = i
                    break
        if cap_idx is not None and cap_idx < len(cells):
            found = re.findall(r"critical|major|minor|suggestion", cells[cap_idx].lower())
            if found:
                cap = found[-1]
        else:
            found = re.findall(r"critical|major|minor|suggestion", cells[-1].lower())
            if found:
                cap = found[-1]
        out[cells[0]] = cap
    return out


def revision_ok(rev):
    r = norm_quote(rev)
    if not r or len(r) < 8:
        return False
    generic = any(g in r for g in GENERIC_REVISION)
    specific = False
    if re.search(r'"[^"\n]{6,}"|“[^”\n]{6,}”', r):
        specific = True
    if re.search(r"补(?:充|齐|做|加|交|报|入|采|设|增|上)?[^。；\n]{0,24}"
                 r"(实验|数据|样本|分析|检验|图表|对照|随访|队列|机制|证据|测量|"
                 r"统计|文献|原文|来源|引文|敏感性|置信|功效|访谈|量表|重复|独立|"
                 r"原始|样本量|版本|撤稿|预印本|声明|段落|定义|公式)", r):
        specific = True
    if re.search(r"(改为|替换为|降为|弱化为|→|->)[^。\n]{0,48}(%s)" % STRENGTH_TERMS, r, re.I):
        specific = True
    if re.search(r"(?:%s)\s*(?:→|->)\s*(?:%s)" % (STRENGTH_TERMS, STRENGTH_TERMS), r, re.I):
        specific = True
    if re.search(r"(?:add|collect|report|provide|include|run|repeat|cite|obtain)[^.\n]{0,40}"
                 r"(?:experiment|data|sample|analysis|test|table|figure|control|follow-up|"
                 r"sensitivity|evidence|measurement|source|paper|version|detail)", r, re.I):
        specific = True
    return specific and (not generic or len(r) > len(max(GENERIC_REVISION, key=len)) + 10)


def severity_basis_ok(s):
    t = norm_quote(s).lower()
    main = bool(re.search(r"主结论|主要结论|核心结论|main conclusion|primary conclusion|"
                          r"principal claim|headline claim", t))
    fix = bool(re.search(r"可修正|可补救|需补|无法补救|改一句|修正|fix|correct|remedi|"
                         r"reparable", t))
    repro = bool(re.search(r"复现|重现|重复|reproduc|replicat", t))
    return main and fix and repro


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def check_identifiers(text, all_norm, label, errors):
    for pattern in (DOI_RE, ARXIV_RE, URL_RE):
        for m in pattern.finditer(text or ""):
            token = m.group(0).rstrip(".,;)")
            if norm_quote(token).lower() not in all_norm.lower():
                errors.append(("identifier_not_in_input", "%s: %s" % (label, token)))


def validate_citation(f, docs, all_norm, case_id, errors):
    """Validate the citation object required on citation_support findings.

    A finding that only reports a binding defect (orphan marker, ambiguous
    marker, uncited reference entry) has no passage to judge and is exempt from
    the citation object: the quote, when the queue item carried one, is still
    verified against the finding locator.
    """
    fid = str(f.get("finding_id") or "?")
    cit = f.get("citation")
    binding_only = f.get("issue_type") in ("orphan_citation", "citation_ambiguity")
    if not isinstance(cit, dict):
        if binding_only:
            return
        errors.append(("citation_block_missing",
                       "%s: a judgeable citation_support finding needs a citation object" % fid))
        return
    verdict = cit.get("verdict")
    if verdict not in VERDICTS:
        errors.append(("citation_verdict_enum", "%s: %r" % (fid, verdict)))
    gap = str(cit.get("support_gap") or "")
    if verdict and verdict != "supported" and not gap.strip():
        errors.append(("citation_gap_empty", "%s: %s needs support_gap" % (fid, verdict)))
    source = cit.get("source")
    if not isinstance(source, dict):
        errors.append(("citation_source_missing", "%s: citation.source required" % fid))
        return
    access = source.get("access")
    if access not in ACCESS:
        errors.append(("citation_access_enum", "%s: %r" % (fid, access)))
        return
    work = str(source.get("work") or "").strip()
    if not work:
        errors.append(("citation_source_work_empty", fid))
    check_identifiers(str(source.get("doi_or_id") or ""), all_norm,
                      "%s.source.doi_or_id" % fid, errors)
    quote = str(source.get("quote") or "")
    if access == "not_in_input":
        if quote.strip():
            errors.append(("citation_external_quote", "%s: quote set but access=not_in_input" % fid))
        if "source_not_in_input" not in gap:
            errors.append(("citation_missing_source_gap",
                           "%s: support_gap must contain source_not_in_input" % fid))
        if verdict not in (None, "undetermined"):
            errors.append(("citation_external_verdict",
                           "%s: an absent source can only be undetermined" % fid))
        return
    # access == in_input: source locator and quote are load-bearing.
    loc = str(source.get("locator") or "")
    if not loc:
        errors.append(("citation_source_locator_empty", fid))
        return
    ref = re.fullmatch(r"(?:refs\.json:)?ref\[(\d+)\]", norm_quote(loc))
    if ref:
        errors.append(("citation_source_ref_only",
                       "%s: a reference entry locator cannot carry an in_input source; use the passage" % fid))
        return
    text, why = locator_text(loc, docs)
    if text is None:
        errors.append(("citation_source_locator_invalid", "%s: %s (%s)" % (fid, loc, why)))
        return
    if not quote.strip():
        errors.append(("citation_source_quote_empty", "%s: in_input source needs a verbatim quote" % fid))
    elif norm_quote(quote) not in norm_quote(text):
        errors.append(("citation_source_quote_unverified",
                       "%s: source quote not found at %s" % (fid, loc)))


def validate_finding(f, docs, registry, case_id, ids, loc_issue, errors, truncated,
                     all_norm):
    fid = str(f.get("finding_id") or "?")
    for k in REQUIRED:
        if f.get(k) in (None, "", [], {}):
            errors.append(("missing_field", "%s missing %s" % (fid, k)))
    if f.get("issue_type") not in ISSUE_TYPES:
        errors.append(("enum_issue_type", "%s bad issue_type" % fid))
    if f.get("category") not in CATEGORIES:
        errors.append(("enum_category", "%s bad category" % fid))
    if f.get("stance") not in STANCES:
        errors.append(("enum_stance", "%s bad stance" % fid))
    if f.get("evidence_status") not in EVIDENCE_STATUS:
        errors.append(("enum_evidence_status", "%s bad evidence_status" % fid))
    if f.get("severity") not in SEVERITIES:
        errors.append(("enum_severity", "%s bad severity" % fid))
    if f.get("status") not in STATUSES:
        errors.append(("enum_status", "%s bad status" % fid))
    if f.get("confidence") not in CONFIDENCE:
        errors.append(("enum_confidence", "%s bad confidence" % fid))
    if fid in ids:
        errors.append(("duplicate_finding_id", fid))
    ids.add(fid)
    if f.get("case_id") and str(f["case_id"]) != str(case_id):
        errors.append(("case_id_mismatch", "%s %s" % (fid, f["case_id"])))
    it, cat = f.get("issue_type"), f.get("category")
    if it in CATEGORY_OK and cat not in CATEGORY_OK[it]:
        errors.append(("category_issue_mismatch", "%s %s/%s" % (fid, it, cat)))
    sev = f.get("severity")
    if it == "suggestion" and sev != "suggestion":
        errors.append(("severity_combo", "%s suggestion type needs suggestion severity" % fid))
    if sev == "suggestion" and it != "suggestion":
        errors.append(("severity_combo", "%s suggestion severity needs suggestion type" % fid))
    if it == "norms_issue" and sev == "critical":
        errors.append(("severity_combo", "%s norms cannot be critical" % fid))
    if sev == "critical" and it in ("evidence_gap", "norms_issue", "suggestion"):
        errors.append(("severity_combo", "%s critical type" % fid))
    text, why = locator_text(f.get("locator"), docs)
    if text is None:
        errors.append(("locator_invalid", "%s %s %s" % (fid, f.get("locator"), why)))
    elif norm_quote(f.get("quote")) not in norm_quote(text):
        errors.append(("quote_unverified", "%s quote not in %s" % (fid, f.get("locator"))))
    if not severity_basis_ok(f.get("severity_basis")):
        errors.append(("severity_basis_incomplete", fid))
    if not revision_ok(f.get("revision")):
        errors.append(("revision_unexecutable", fid))
    if f.get("evidence_status") == "not_checkable" and f.get("status") != "to_recheck":
        errors.append(("not_checkable_needs_review", fid))
    if sev in ("critical", "major") and f.get("counter_evidence_checked") is not True:
        if f.get("status") != "to_recheck" or f.get("confidence") != "low":
            errors.append(("counter_evidence_unchecked", fid))
    cq, cl = f.get("counter_quote"), f.get("counter_locator")
    if bool(cq) != bool(cl):
        errors.append(("counter_anchor_incomplete", fid))
    if cq and cl:
        ctext, cwhy = locator_text(cl, docs)
        if ctext is None:
            errors.append(("counter_locator_invalid", "%s %s" % (fid, cwhy)))
        elif norm_quote(cq) not in norm_quote(ctext):
            errors.append(("counter_quote_unverified", fid))
    if it == "contradiction":
        if f.get("stance") != "author_claim" or f.get("counter_stance") != "author_claim":
            errors.append(("stance_defense", "%s contradiction needs author_claim both sides" % fid))
        if not cq or not cl:
            errors.append(("contradiction_needs_double_anchor", fid))
    if cat == "citation_support":
        validate_citation(f, docs, all_norm, case_id, errors)
    for field in ("revision", "basis", "severity_basis", "recheck"):
        check_identifiers(str(f.get(field) or ""), all_norm, "%s.%s" % (fid, field), errors)
    key = (norm_quote(f.get("locator")), f.get("issue_type"), f.get("rule_id"))
    if key in loc_issue:
        errors.append(("duplicate_locator_issue", "%s %s/%s" % (fid, key[0], key[1])))
    loc_issue.add(key)
    rid = f.get("rule_id")
    if rid not in registry:
        errors.append(("rule_unknown", "%s %s" % (fid, rid)))
    else:
        rank = {"suggestion": 0, "minor": 1, "major": 2, "critical": 3}
        if rank.get(sev, 3) > rank.get(registry[rid], 3):
            errors.append(("rule_severity_cap", "%s %s>" % (fid, registry[rid])))
    if truncated and re.search(r"全文审查完成|完成全文审查|full[- ]text (?:review )?complete|"
                               r"reviewed the full (?:paper|text)", norm_quote(str(f)), re.I):
        errors.append(("truncated_fulltext_claim", fid))



def load_artifacts(work):
    st = read_json(work / "stat_checks.json", {}) or {}
    ab = read_json(work / "absence_scan.json", {}) or {}
    cx = read_json(work / "citation_contexts.json", {}) or {}
    return ({(k["rule"], k["locator"], k.get("quote", "")[:80]): k
             for k in st.get("checks", [])},
            {a["element_id"]: a for a in ab.get("elements", [])},
            {c["citation_id"]: c for c in cx.get("contexts", [])})


def check_recompute_block(f, q, checks, errors):
    """A stat_check item must copy the script's numbers, not invent them."""
    fid = str(f.get("finding_id") or "?")
    rc = f.get("recompute")
    if not isinstance(rc, dict):
        errors.append(("recompute_missing",
                       "%s: stat_check queue items need a recompute block" % fid))
        return
    cid = q.get("check_id")
    src = next((k for k in checks.values()
                if cid and k.get("check_id") == cid), None)
    if src is None:
        src = checks.get((q.get("rule_id"), q.get("locator"), q.get("quote", "")[:80]))
    if src is None:
        errors.append(("recompute_unknown", "%s: no matching stat check" % fid))
        return
    st = rc.get("status")
    if st not in CHECK_STATUS:
        errors.append(("recompute_status", "%s %r" % (fid, st)))
        return
    if st != src.get("status"):
        errors.append(("recompute_status_mismatch",
                       "%s: said %s, script computed %s"
                       % (fid, st, src.get("status"))))
    for field in ("reported", "recomputed"):
        if field in src and rc.get(field) is not None:
            try:
                if abs(float(rc[field]) - float(src[field])) > 1e-6:
                    errors.append(("recompute_value_mismatch",
                                   "%s: %s %s != %s" % (fid, field, rc[field],
                                                        src[field])))
            except (TypeError, ValueError):
                errors.append(("recompute_shape", "%s: %s not numeric" % (fid, field)))
    if st == "inconsistent" and f.get("evidence_status") == "absent":
        errors.append(("recompute_evidence", "%s: inconsistent is contradictory or "
                                             "present_insufficient, never absent" % fid))


def check_absence_block(f, q, absence, errors):
    fid = str(f.get("finding_id") or "?")
    eid = str(q.get("source") or "").replace("absence:", "")
    el = absence.get(eid)
    if el is None:
        errors.append(("absence_unknown", "%s: %s" % (fid, eid)))
        return
    ab = f.get("absence")
    if el["state"] == "absent":
        if not isinstance(ab, dict):
            errors.append(("absence_block_missing",
                           "%s: a zero-hit element needs an absence block" % fid))
            return
        if ab.get("verified") is not True:
            errors.append(("absence_unproven", fid))
        if str(ab.get("hits")) not in ("0", "None", ""):
            errors.append(("absence_hits_mismatch", "%s: %s" % (fid, ab.get("hits"))))
        if ab.get("terms_searched") and len(ab["terms_searched"]) < len(el["terms"]):
            errors.append(("absence_terms_incomplete",
                           "%s: search every synonym, not a subset" % fid))
        if f.get("issue_type") not in ("norms_issue", "evidence_gap", "method_design_gap"):
            errors.append(("absence_issue_type", "%s: %s" % (fid, f.get("issue_type"))))
        if f.get("evidence_status") != "absent":
            errors.append(("absence_evidence_status", fid))
    else:
        if isinstance(ab, dict):
            errors.append(("absence_false_claim",
                           "%s: scan found %d hit(s) for %s, cannot report absence"
                           % (fid, el["hits"], eid)))


def check_conflict_block(f, q, conflicts, errors):
    fid = str(f.get("finding_id") or "?")
    key = q.get("item", "")
    if not re.search(r"1\.02|differs", key) and "differs" not in key:
        return
    also = f.get("also_at") or []
    if not also:
        errors.append(("conflict_needs_second_anchor",
                       "%s: a cross-section value conflict needs also_at" % fid))


def check_citation_against_context(f, q, contexts, errors):
    fid = str(f.get("finding_id") or "?")
    if q.get("source") != "citation_context":
        return
    cid = next((c for c in contexts.values()
                if c["citing_locator"] == q.get("locator")
                and c["claim_id"] == q.get("claim_id")), None)
    if cid is None:
        return
    cit = f.get("citation")
    if not isinstance(cit, dict):
        return
    src = cit.get("source") or {}
    if src.get("access") != "in_input":
        return
    loc = str(src.get("locator") or "")
    allowed = {c["ref_locator"] for c in contexts.values() if c.get("ref_locator")}
    allowed |= {p["locator"] for c in contexts.values()
                for p in c.get("in_input_passages", [])}
    if loc and loc not in allowed and not any(loc.endswith(a) for a in allowed if a):
        errors.append(("citation_source_not_bound",
                       "%s: %s is neither the entry line nor an in-input passage" % (fid, loc)))


def validate_batches(work, queue, docs, registry, case_id, errors, all_norm):
    qmap = {q["queue_id"]: q for q in queue}
    checks, absence, contexts = load_artifacts(work)
    conflicts = read_json(work / "numeric_conflicts.json", {}) or {}
    bdir = work / "findings"
    batches = sorted(bdir.glob("batch_*.json")) if bdir.exists() else []
    ids, loc_issue = set(), set()
    seen_q, batch_ids = {}, set()
    all_batch_items = 0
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
            qids = []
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
            validate_finding(f, docs, registry, case_id, ids, loc_issue, errors,
                             False, all_norm)
            item = qmap.get(q, {})
            if item.get("kind") == "stat_check":
                check_recompute_block(f, item, checks, errors)
            elif item.get("kind") == "absence":
                check_absence_block(f, item, absence, errors)
            elif item.get("kind") == "numeric_conflict":
                check_conflict_block(f, item, conflicts.get("conflicts", []), errors)
            elif item.get("kind") == "interval_conflict":
                check_conflict_block(f, item, conflicts.get("conflicts", []), errors)
            elif item.get("kind") == "citation":
                check_citation_against_context(f, item, contexts, errors)
        for c in data.get("checked_clean", []):
            q = c.get("queue_id")
            if q not in qids:
                errors.append(("clean_queue_mismatch", "%s" % q))
            if q in covered:
                errors.append(("queue_multi_result", q))
            covered[q] = "clean"
            if not c.get("basis"):
                errors.append(("clean_without_basis", str(q)))
            item = qmap.get(q, {})
            if item.get("kind") == "stat_check":
                src_check = next((k for k in checks.values()
                                  if k.get("check_id") == item.get("check_id")
                                  or (k["locator"] == item.get("locator")
                                      and k["rule"] == item.get("rule_id"))), None)
                if src_check and src_check.get("status") == "inconsistent":
                    errors.append(("clean_on_inconsistent",
                                   "%s: script computed inconsistent, cannot be clean" % q))
            if item.get("kind") == "absence":
                eid = str(item.get("source") or "").replace("absence:", "")
                el = absence.get(eid)
                if el and el["state"] == "absent":
                    errors.append(("clean_on_absence",
                                   "%s: element %s has zero hits, cannot be clean" % (q, eid)))
            text, why = locator_text(c.get("locator"), docs)
            if text is None:
                errors.append(("clean_locator_invalid", "%s %s" % (q, why)))
            if c.get("claim_id") and not re.match(r"^C-\d{3,}$", c["claim_id"]):
                errors.append(("clean_claim_id", str(q)))
        for q in qids:
            if q not in covered:
                errors.append(("queue_unadjudicated", "%s %s" % (bid, q)))
        all_batch_items += len(qids)
    return len(batches), all_batch_items


def validate_result(out, queue, docs, registry, case_id, contract, inventory, errors):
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
    cats = cov.get("categories") or {}
    for c in CATEGORIES:
        if c not in cats:
            errors.append(("coverage_category_missing", c))
    links = cov.get("linkage") or {}
    for k in ("citation_support", "citation_binding", "promise_delivery",
              "cross_numbers"):
        if k not in links:
            errors.append(("coverage_linkage_missing", k))
    comp = cov.get("text_completeness") or {}
    if inventory.get("text_completeness", {}).get("truncated") is True:
        if result.get("status") == "success":
            errors.append(("truncated_success", "truncated case cannot be success"))
        if comp.get("truncated") is not True:
            errors.append(("truncated_flag_missing", "coverage.text_completeness"))
        if not any(str(x).lower().find("truncat") >= 0 for x in result.get("limits") or []):
            errors.append(("truncated_limit_missing", "limits"))
        for s in strings(result):
            if re.search(r"全文审查完成|完成全文审查|full[- ]text (?:review )?complete", s, re.I):
                errors.append(("truncated_fulltext_claim", "result text"))
                break
    keys = []
    if isinstance(contract, dict):
        keys = list(contract.keys())
    elif isinstance(contract, list):
        keys = [str(k) for k in contract]
    for k in keys:
        if k not in result:
            errors.append(("contract_key_missing", k))
        if isinstance(result.get("output_contract"), dict) and k not in result["output_contract"]:
            errors.append(("contract_echo_missing", k))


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
    contract = case.get("output_contract") or case.get("outputContract") or \
        inventory.get("output_contract") or {}
    docs = load_docs(work, inventory)
    all_norm = "\n".join("\n".join(r["text"] for r in d.get("lines", []))
                         for d in docs.values())
    registry = parse_registry(Path(__file__).resolve().parent.parent /
                              "references" / "rule-registry.md")
    errors = []
    if not docs:
        errors.append(("no_doc_maps", "text/*.lines.json missing"))
    if not queue:
        errors.append(("no_queue", "queue.json empty"))
    truncated = inventory.get("text_completeness", {}).get("truncated") is True
    n_batches, n_items = validate_batches(work, queue, docs, registry, case_id, errors,
                                          all_norm)
    validate_result(args.output, queue, docs, registry, case_id, contract,
                    inventory, errors)
    errors = list(dict.fromkeys(errors))
    if errors:
        print(json.dumps({"status": "failed", "errors": [
            {"code": c, "detail": d} for c, d in errors]},
            ensure_ascii=False, indent=2))
        print("check: %d hard failure(s)" % len(errors), file=sys.stderr)
        return 1
    print(json.dumps({"status": "ok", "batches": n_batches,
                      "adjudicated": n_items, "queue_total": len(queue),
                      "truncated": truncated}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
