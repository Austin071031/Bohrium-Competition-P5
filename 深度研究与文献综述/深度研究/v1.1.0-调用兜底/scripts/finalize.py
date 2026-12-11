"""Final assembly of /app/output/result.json.

Contract passthrough: every key named by the case `output_contract` becomes a
top-level key of result.json. Keys the skill can map are filled from real
pipeline sections; keys it cannot map are written as an explicit
`{"draft": true, "status": "unavailable", "reason": ...}` object, never a
fabricated value and never a FILL placeholder.

Sections land the six required points of the rubric: decomposition, retrieval
coverage, evidence back-link, conflicting evidence, synthesis, research gaps -
plus uncertainty, run status and a reproducibility manifest.
"""
from __future__ import annotations

import csv
import io
import os
import re
from collections import OrderedDict, defaultdict

from common import SCHEMA_VERSION, atomic_write_json, atomic_write_text, clip, normalise

CONTRACT_ALIASES = OrderedDict([
    ("caseid", "case_id"),
    ("id", "case_id"),
    ("researchquestion", "research_question"),
    ("question", "research_question"),
    ("researchproblem", "research_question"),
    ("decomposition", "decomposition"),
    ("subquestions", "decomposition"),
    ("questiontree", "decomposition"),
    ("problemdecomposition", "decomposition"),
    ("retrievalplan", "retrieval_plan"),
    ("searchplan", "retrieval_plan"),
    ("searchstrategy", "retrieval_plan"),
    ("searchprotocol", "retrieval_plan"),
    ("queries", "retrieval_plan"),
    ("toolcalls", "tool_calls"),
    ("toollog", "tool_calls"),
    ("toolledger", "tool_calls"),
    ("trace", "tool_calls"),
    ("steps", "tool_calls"),
    ("evidencematrix", "evidence_matrix"),
    ("evidencetable", "evidence_matrix"),
    ("evidence", "evidence_matrix"),
    ("evidences", "evidence_matrix"),
    ("matrix", "evidence_matrix"),
    ("conflicts", "conflicts"),
    ("conflictevidence", "conflicts"),
    ("contradictions", "conflicts"),
    ("synthesis", "synthesis"),
    ("conclusions", "synthesis"),
    ("conclusion", "synthesis"),
    ("mainresult", "synthesis"),
    ("researchproduct", "synthesis"),
    ("result", "synthesis"),
    ("findings", "synthesis"),
    ("answer", "synthesis"),
    ("researchgaps", "research_gaps"),
    ("gaps", "research_gaps"),
    ("openquestions", "research_gaps"),
    ("uncertainty", "uncertainty"),
    ("uncertainties", "uncertainty"),
    ("limitations", "uncertainty"),
    ("runstatus", "run_status"),
    ("status", "run_status"),
    ("qualitymetrics", "quality_metrics"),
    ("metrics", "quality_metrics"),
    ("reproducibility", "reproducibility"),
    ("manifest", "reproducibility"),
    ("changelog", "change_log"),
    ("changerecords", "change_log"),
    ("sources", "sources"),
    ("references", "sources"),
    ("literature", "sources"),
    ("recordsofincludedliterature", "sources"),
])


def _normkey(k):
    return re.sub(r"[^a-z0-9]", "", (k or "").lower())


def _sentence(text):
    return normalise(text)


def build_synthesis(accepted, conclusions_agent, decomposition, conflicts):
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    by_sq = defaultdict(list)
    for item in accepted:
        if item.get("sub_question_id"):
            by_sq[item["sub_question_id"]].append(item)
    out = []
    for c in conclusions_agent:
        c = dict(c)
        c.setdefault("evidence_ids", [])
        out.append(c)
    covered_statements = {normalise(c.get("statement") or "") for c in out}
    for sq_id in sorted(by_sq, key=lambda x: (len(x), x)):
        items = by_sq[sq_id]
        supp = [i for i in items if i.get("stance") == "supports"]
        chal = [i for i in items if i.get("stance") == "challenges"]
        qual = [i for i in items if i.get("stance") == "qualifies"]
        srcs = sorted({i["source_id"] for i in items})
        lead = max(items, key=lambda i: (i.get("has_numeric", False), len(i.get("quote", ""))))
        statement = ("[%s %s] %d \u6761\u53ef\u6838\u9a8c\u8bc1\u636e\uff08\u652f\u6301 %d / \u53cd\u5bf9 %d / "
                     "\u9650\u5b9a %d\uff09\uff0c\u6765\u81ea %s\uff1b\u4e3b\u5f15\u6587\uff1a\u201c%s\u201d") % (
            sq_id, subs.get(sq_id, {}).get("aspect_label", ""), len(items), len(supp), len(chal),
            len(qual), ", ".join(srcs), clip(lead.get("quote", ""), 180))
        if normalise(statement) in covered_statements:
            continue
        out.append({
            "statement": statement,
            "sub_question_id": sq_id,
            "aspect": subs.get(sq_id, {}).get("aspect"),
            "evidence_ids": [i["evidence_id"] for i in items],
            "confidence": "medium" if len(srcs) > 1 else "low",
            "scope": "\u7ed3\u8bba\u4ec5\u5bf9\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u6709\u6548\uff0c\u672a\u6269\u5c55\u5230\u6750\u6599\u4e4b\u5916",
            "caveats": (["\u540c\u4e00\u5b50\u95ee\u4e0b\u5b58\u5728\u76f8\u53cd\u8bc1\u636e"] if chal else []) +
                       (["\u5355\u4e00\u6765\u6e90"] if len(srcs) == 1 else []),
            "origin": "auto",
        })
    return out


GAP_CUES = ("future work", "future research", "further study", "further research",
            "remains", "remain ", "open question", "unexplored", "not yet", "yet to be",
            "little is known", "remains unclear", "unresolved", "still lacking",
            "has not been", "no consensus", "unknown", "unclear", "limitation")


def build_gaps(accepted, rejected, decomposition, retrieval_plan, candidates, gaps_agent):
    """Gaps must rest on something observable, never on generic phrasing.

    Three real bases are used: (1) a gap the material itself states, quoted
    verbatim at its locator; (2) a sub-question that retrieved candidates but
    produced no gated evidence; (3) a source that could not be read. A
    single-source sub-question is flagged as a replication gap.
    """
    by_sq = defaultdict(list)
    for item in accepted:
        by_sq[item.get("sub_question_id")].append(item)
    cand_by_sq = {b["sub_question_id"]: b["candidate_count"] for b in candidates["bundles"]}
    rej_by_sq = defaultdict(int)
    for item in rejected:
        rej_by_sq[item.get("sub_question_id")] += 1

    out = [dict(g, origin=g.get("origin", "agent")) for g in gaps_agent]
    seen = {(g.get("gap"), g.get("basis")) for g in out}

    # 1. gaps stated by the material itself
    material_gaps = 0
    for bundle in candidates["bundles"]:
        if material_gaps >= 6:
            break
        for c in bundle["candidates"]:
            if c.get("kind") != "prose":
                continue
            low = c["text"].lower()
            cue = next((w for w in GAP_CUES if w in low), None)
            if not cue:
                continue
            key = (c["source_id"], c.get("passage_id"))
            gap = {
                "gap": "\u6750\u6599\u81ea\u8ff0\u7684\u672a\u89e3\u51b3\u9879\uff1a\u201c%s\u201d" % clip(c["text"], 220),
                "basis": "verbatim %s p%s line%s, cue '%s'" % (c["source_id"], c["page"], c["line"], cue),
                "kind": "material_stated_gap",
                "sub_question_id": bundle["sub_question_id"],
                "source_id": c["source_id"],
                "page": c["page"],
                "line": c["line"],
                "quote": c["text"],
                "origin": "auto",
            }
            if (gap["gap"], gap["basis"]) in seen:
                continue
            seen.add((gap["gap"], gap["basis"]))
            out.append(gap)
            material_gaps += 1
            if material_gaps >= 6:
                break

    # 2. retrieval gaps: candidates were retrieved but none survived the gate
    for sq in decomposition["sub_questions"]:
        sq_id = sq["id"]
        if by_sq.get(sq_id):
            continue
        gap = {
            "gap": "\u5b50\u95ee\u9898 %s\uff08%s\uff09\u5728\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u4e2d\u672a\u5f97\u5230\u901a\u8fc7\u95f8\u95e8\u7684\u8bc1\u636e" % (sq_id, sq["aspect_label"]),
            "basis": "\u68c0\u7d22\u5230 %d \u6761\u5019\u9009\u7247\u6bb5\uff0c\u95f8\u95e8\u62d2\u7edd %d \u6761\uff0c\u63a5\u53d7 0 \u6761" % (
                cand_by_sq.get(sq_id, 0), rej_by_sq.get(sq_id, 0)),
            "kind": "evidence_gap",
            "sub_question_id": sq_id,
            "origin": "auto",
        }
        out.append(gap)

    # 3. replication gaps: all evidence for a sub-question comes from one source
    for sq_id, items in sorted(by_sq.items()):
        if len(items) < 2:
            continue
        srcs = {i["source_id"] for i in items}
        if len(srcs) == 1:
            out.append({
                "gap": "\u5b50\u95ee\u9898 %s \u7684\u7ed3\u8bba\u4ec5\u7531\u5355\u4e00\u6765\u6e90\u652f\u6301\uff0c\u7f3a\u5c11\u72ec\u7acb\u590d\u73b0" % sq_id,
                "basis": "%d \u6761\u8bc1\u636e\u5168\u90e8\u6765\u81ea %s" % (len(items), list(srcs)[0]),
                "kind": "replication_gap",
                "sub_question_id": sq_id,
                "origin": "auto",
            })

    # 4. material gaps: unreadable sources
    for entry in retrieval_plan.get("sources_unreadable", []):
        out.append({
            "gap": "\u6765\u6e90 %s \u65e0\u6cd5\u89e3\u6790\uff0c\u76f8\u5173\u7ed3\u8bba\u5728\u672c\u6b21\u8fd0\u884c\u4e2d\u4e0d\u53ef\u5224\u5b9a" % entry["source_id"],
            "basis": entry["reason"],
            "kind": "material_gap",
            "origin": "auto",
        })
    return out


def build_uncertainty(accepted, rejected, conflicts, gaps, sources, decomposition):
    by_claim = defaultdict(set)
    for item in accepted:
        by_claim[normalise(item.get("claim") or item.get("quote", ""))[:80]].add(item["source_id"])
    single = [k for k, v in by_claim.items() if len(v) == 1]
    by_sq = defaultdict(list)
    for item in accepted:
        by_sq[item.get("sub_question_id")].append(item)
    return {
        "conflicts": {
            "count": len(conflicts),
            "note": "\u51b2\u7a81\u6309\u5b50\u95ee\u9898\u6210\u5bf9\u5217\u51fa\uff0c\u4e24\u4fa7\u5747\u4e3a\u901a\u8fc7\u95f8\u95e8\u7684\u9010\u5b57\u5f15\u6587" if conflicts
                    else "\u672c\u6b21\u672a\u68c0\u51fa\u4e24\u4fa7\u5747\u6709\u9010\u5b57\u8bc1\u636e\u7684\u5bf9\u7acb\u7ed3\u8bba\uff1b\u4e0d\u7b49\u4e8e\u5ba2\u89c2\u4e0a\u4e0d\u5b58\u5728\u4e89\u8bae",
        },
        "bias": {
            "single_source_claims": len(single),
            "note": "\u4ec5\u7531\u5355\u4e00\u6765\u6e90\u652f\u6301\u7684\u4e3b\u5f20\u5217\u4e3a\u4f4e\u7f6e\u4fe1\u5ea6",
            "examples": single[:5],
        },
        "gaps": {"count": len(gaps)},
        "undetermined": {
            "rejected_evidence": len(rejected),
            "reasons": _reason_counts(rejected),
            "note": "\u88ab\u62d2\u7edd\u7684\u6761\u76ee\u4e0d\u8ba1\u5165\u7ed3\u8bba",
        },
        "material_limits": {
            "sources_total": len(sources),
            "sources_readable": sum(1 for s in sources if s["readable"]),
            "sources_unreadable": [s["source_id"] for s in sources if not s["readable"]],
        },
        "scope_statement": "\u6240\u6709\u7ed3\u8bba\u4ec5\u5bf9\u672c\u6b21\u5b9e\u9645\u8bfb\u53d6\u5230\u7684\u6750\u6599\u6709\u6548\uff1b"
                           "\u6750\u6599\u7f3a\u5931\u3001\u65e0\u6cd5\u5224\u65ad\u3001\u8fd0\u884c\u5931\u8d25\u5206\u5f00\u8bb0\u8f7d\u3002",
    }


def _reason_counts(rejected):
    out = {}
    for item in rejected:
        r = item.get("gate_reason") or "unknown"
        out[r] = out.get(r, 0) + 1
    return out


def build_conflicts(accepted, conflicts_agent, decomposition):
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    out = []
    for c in conflicts_agent:
        c = dict(c)
        c.setdefault("origin", "agent")
        out.append(c)
    by_sq = defaultdict(list)
    for item in accepted:
        by_sq[item.get("sub_question_id")].append(item)
    for sq_id, items in sorted(by_sq.items()):
        pro = [i for i in items if i.get("stance") == "supports"]
        con = [i for i in items if i.get("stance") == "challenges"]
        if not pro or not con:
            continue
        pro = sorted(pro, key=lambda i: (not i.get("has_numeric"), i["evidence_id"]))[:3]
        con = sorted(con, key=lambda i: (not i.get("has_numeric"), i["evidence_id"]))[:3]
        srcs_a = sorted({i["source_id"] for i in pro})
        srcs_b = sorted({i["source_id"] for i in con})
        out.append({
            "topic": "%s \u4e0a\u7684\u76f8\u53cd\u7ed3\u8bba" % subs.get(sq_id, {}).get("aspect_label", sq_id),
            "sub_question_id": sq_id,
            "side_a": [{"evidence_id": i["evidence_id"], "source_id": i["source_id"],
                        "page": i.get("page"), "quote": clip(i.get("quote", ""), 240),
                        "has_numeric": i.get("has_numeric")} for i in pro],
            "side_b": [{"evidence_id": i["evidence_id"], "source_id": i["source_id"],
                        "page": i.get("page"), "quote": clip(i.get("quote", ""), 240),
                        "has_numeric": i.get("has_numeric")} for i in con],
            "strength_note": ("A \u4fa7 %d \u6761/%d \u6765\u6e90\uff0c\u542b\u6570\u503c %d \u6761\uff1bB \u4fa7 %d \u6761/%d \u6765\u6e90\uff0c"
                              "\u542b\u6570\u503c %d \u6761\uff1b\u5b9a\u91cf\u53e3\u5f84\u4e0e\u57fa\u51c6\u4e0d\u4e00\u81f4\u65f6\u4e0d\u80fd\u76f4\u63a5\u6bd4\u5927\u5c0f"
                              ) % (len(pro), len(srcs_a), sum(1 for i in pro if i.get("has_numeric")),
                                   len(con), len(srcs_b), sum(1 for i in con if i.get("has_numeric"))),
            "scope_note": ("\u4e24\u4fa7\u5747\u4e3a\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u4e2d\u7684\u9010\u5b57\u5f15\u6587\uff1b"
                           "\u51b2\u7a81\u53ef\u80fd\u6765\u81ea\u8bbe\u7f6e\u3001\u57fa\u51c6\u4e0e\u8bc4\u6d4b\u53e3\u5f84\u5dee\u5f02\uff0c"
                           "\u9700\u56de\u5230\u5404\u81ea\u4e0a\u4e0b\u6587\u786e\u8ba4"),
            "origin": "auto",
        })
    return out


def build_quality_metrics(accepted, rejected, gate_report, sources, decomposition, retrieval_plan,
                          candidates, conflicts, synthesis):
    covered_sq = {i.get("sub_question_id") for i in accepted if i.get("sub_question_id")}
    contributing = {i["source_id"] for i in accepted}
    searchable = [s["source_id"] for s in sources if s.get("searchable")]
    linked = sum(1 for c in synthesis if c.get("evidence_ids"))
    unlinked = sum(1 for i in accepted if not i.get("sub_question_id"))
    return {
        "sub_questions": len(decomposition["sub_questions"]),
        "sub_questions_with_evidence": len(covered_sq),
        "sub_question_coverage": round(len(covered_sq) / max(1, len(decomposition["sub_questions"])), 4),
        "sources_total": len(sources),
        "sources_searchable": len(searchable),
        "sources_metadata_only": sum(1 for s in sources if s["readable"] and not s.get("searchable")),
        "sources_unreadable": sum(1 for s in sources if not s["readable"]),
        "source_coverage": round(len(contributing & set(searchable)) / max(1, len(searchable)), 4),
        "sources_in_evidence_matrix": len(contributing),
        "evidence_submitted": gate_report["submitted"],
        "evidence_accepted": len(accepted),
        "evidence_rejected": len(rejected),
        "gate_reject_rate": round(len(rejected) / max(1, gate_report["submitted"]), 4),
        "quote_veracity": gate_report["quote_veracity_accepted"],
        "locator_veracity": gate_report["locator_veracity_accepted"],
        "back_link_rate": round(linked / max(1, len(synthesis)), 4),
        "evidence_without_sub_question": unlinked,
        "conflicts_with_two_sides": len(conflicts),
        "deduplicated_query_pairs": retrieval_plan.get("deduplicated_pairs", 0),
        "executed_query_pairs": retrieval_plan.get("executed_pairs", 0),
        "candidate_passages": candidates.get("total_candidates", 0),
        "unique_candidate_passages": candidates.get("unique_passages", 0),
        "passage_reuse_saved": candidates.get("passage_reuse_saved", 0),
        "candidate_kind_counts": candidates.get("kind_counts", {}),
    }


def six_point_coverage(result_sections):
    mapping = OrderedDict([
        ("\u95ee\u9898\u62c6\u89e3", ("decomposition", lambda v: len(v.get("sub_questions", [])) >= 4)),
        ("\u68c0\u7d22\u8986\u76d6", ("retrieval_plan", lambda v: len(v.get("steps", [])) >= 4 and
                                 bool(v.get("sources_readable")))),
        ("\u8bc1\u636e\u56de\u94fe", ("evidence_matrix", lambda v: all(
            i.get("quote") and i.get("locator") for i in v) and len(v) > 0)),
        ("\u51b2\u7a81\u8bc1\u636e", ("conflicts", lambda v: len(v) >= 1)),
        ("\u7efc\u5408\u7ed3\u8bba", ("synthesis", lambda v: len(v) >= 1)),
        ("\u7814\u7a76\u7a7a\u767d", ("research_gaps", lambda v: len(v) >= 1)),
    ])
    out = OrderedDict()
    for label, (field, test) in mapping.items():
        value = result_sections.get(field)
        ok = False
        try:
            ok = bool(test(value)) if value is not None else False
        except Exception:  # noqa: BLE001
            ok = bool(value)
        out[label] = {"covered": ok, "field": field,
                      "count": len(value) if isinstance(value, list) else (len(value or {}) if isinstance(value, dict) else None)}
    return out


def run_status(accepted, rejected, sources, decomposition, conflicts, output_written, notes):
    six = six_point_coverage  # noqa: F841 - referenced by caller for clarity
    status = "success"
    limits = []
    if not output_written:
        status = "failed"
        limits.append("\u4e3b\u4ea7\u7269\u672a\u5199\u51fa")
    if not accepted:
        status = "partial" if status != "failed" else status
        limits.append("\u6ca1\u6709\u901a\u8fc7\u95f8\u95e8\u7684\u8bc1\u636e")
    unreadable = [s["source_id"] for s in sources if not s["readable"]]
    if unreadable:
        if status == "success":
            status = "partial"
        limits.append("\u4e0d\u53ef\u8bfb\u53d6\u6765\u6e90\uff1a" + ", ".join(unreadable))
    if rejected:
        limits.append("\u95f8\u95e8\u62d2\u7edd %d \u6761\uff0c\u672a\u8ba1\u5165\u7ed3\u8bba" % len(rejected))
    covered = {i.get("sub_question_id") for i in accepted}
    missing = [s["id"] for s in decomposition["sub_questions"] if s["id"] not in covered]
    if missing:
        if status == "success":
            status = "partial"
        limits.append("\u65e0\u8bc1\u636e\u5b50\u95ee\u9898\uff1a" + ", ".join(missing))
    if not conflicts:
        limits.append("\u672c\u6b21\u672a\u68c0\u51fa\u53cc\u5411\u51b2\u7a81\u7ed3\u8bba\uff0c\u4e0d\u7b49\u4e8e\u5ba2\u89c2\u4e0a\u65e0\u4e89\u8bae")
    return {"status": status, "limits": limits + list(notes),
            "outcome_note": "\u8bda\u5b9e\u964d\u7ea7\uff1a\u90e8\u5206\u7ed3\u679c\u4ecd\u4e3a\u771f\u5b9e\u4ea7\u7269\uff0c\u672a\u5b8c\u6210\u9879\u5df2\u5355\u72ec\u5217\u51fa"}


def build_result(case, decomposition, retrieval_plan, candidates, ledger, gate_out, sources,
                 synthesis, conflicts, gaps, uncertainty, metrics, reproducibility,
                 contract_extra=None, timestamp=None):
    sections = OrderedDict()
    sections["case_id"] = case.get("case_id")
    sections["research_question"] = case.get("research_question")
    sections["decomposition"] = decomposition
    sections["retrieval_plan"] = retrieval_plan
    sections["tool_calls"] = ledger.entries
    sections["tool_call_summary"] = ledger.summary()
    sections["evidence_matrix"] = [
        {
            "evidence_id": i["evidence_id"],
            "sub_question_id": i.get("sub_question_id"),
            "aspect": i.get("aspect"),
            "source_id": i["source_id"],
            "source_rel": i.get("source_rel"),
            "locator": {"page": i.get("page"), "line": i.get("line"),
                        "source_id": i["source_id"],
                        "quote": i.get("quote")},
            "quote": i.get("quote"),
            "claim": i.get("claim"),
            "stance": i.get("stance"),
            "kind": i.get("kind"),
            "has_numeric": i.get("has_numeric"),
            "inclusion_reason": "\u5f15\u6587\u9010\u5b57\u53ef\u6838\u9a8c\u4e14\u5b9a\u4f4d\u547d\u4e2d",
            "confidence": i.get("confidence"),
            "scope": i.get("scope"),
            "origin": i.get("origin"),
            "quote_veracity": i.get("quote_veracity"),
            "locator_veracity": i.get("locator_veracity"),
        }
        for i in gate_out["accepted"]
    ]
    sections["gate_report"] = gate_out["report"]
    sections["rejected_evidence"] = [
        {"evidence_id": i.get("evidence_id"), "source_id": i.get("source_id"),
         "sub_question_id": i.get("sub_question_id"), "gate_reason": i.get("gate_reason"),
         "quote": clip(i.get("quote", ""), 160)}
        for i in gate_out["rejected"]
    ]
    sections["conflicts"] = conflicts
    sections["synthesis"] = synthesis
    sections["research_gaps"] = gaps
    sections["uncertainty"] = uncertainty
    sections["sources"] = [
        {"source_id": s["source_id"], "rel": s["rel"], "sha256": s["sha256"], "bytes": s["bytes"],
         "readable": s["readable"], "extraction_method": s["extraction_method"],
         "pages": s["pages"], "passages": s.get("passage_count", 0),
         "errors": s.get("errors", [])}
        for s in sources
    ]
    sections["quality_metrics"] = metrics
    sections["reproducibility"] = reproducibility
    sections["change_log"] = reproducibility.get("change_log", [])
    sections["run_status"] = run_status(gate_out["accepted"], gate_out["rejected"], sources,
                                        decomposition, conflicts, True,
                                        [] if not case.get("parse_error") else [case["parse_error"]])
    sections["six_point_coverage"] = six_point_coverage(sections)
    if timestamp:
        sections["generated_at"] = timestamp
    if contract_extra:
        sections.update(contract_extra)

    result = OrderedDict()
    result["case_id"] = sections["case_id"]
    result["research_question"] = sections["research_question"]
    contract = case.get("output_contract") or {}
    contract_map = OrderedDict()
    if contract:
        for key in contract:
            target = CONTRACT_ALIASES.get(_normkey(key))
            if target and target in sections:
                result[key] = sections[target]
                contract_map[key] = {"filled_by": target, "status": "mapped"}
            else:
                result[key] = {
                    "draft": True,
                    "status": "unavailable",
                    "reason": "\u672c\u6b21\u8fd0\u884c\u65e0\u5b57\u6bb5\u6620\u5c04\u5230\u8be5\u5951\u7ea6\u952e\uff1b"
                              "\u4e0d\u7f16\u9020\u503c",
                    "declared": contract[key],
                }
                contract_map[key] = {"filled_by": None, "status": "unavailable",
                                     "declared": contract[key]}
    else:
        contract_map["_none"] = {"filled_by": None, "status": "no_contract_in_case"}
    for name, value in sections.items():
        if name not in result:
            result[name] = value
    result["contract_map"] = contract_map
    return result


def write_result(output_dir, result, evidence_matrix, report_md):
    atomic_write_json(os.path.join(output_dir, "result.json"), result)
    buf = io.StringIO()
    cols = ["evidence_id", "sub_question_id", "source_id", "page", "line", "stance",
            "has_numeric", "quote"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for row in evidence_matrix:
        writer.writerow({
            "evidence_id": row.get("evidence_id"),
            "sub_question_id": row.get("sub_question_id"),
            "source_id": row.get("source_id"),
            "page": (row.get("locator") or {}).get("page"),
            "line": (row.get("locator") or {}).get("line"),
            "stance": row.get("stance"),
            "has_numeric": row.get("has_numeric"),
            "quote": row.get("quote"),
        })
    atomic_write_text(os.path.join(output_dir, "evidence_matrix.csv"), buf.getvalue())
    atomic_write_text(os.path.join(output_dir, "run_report.md"), report_md)
    return {
        "result.json": True,
        "evidence_matrix.csv": True,
        "run_report.md": True,
    }


def render_report(result_dict):
    lines = []
    lines.append("# Deep research run report")
    lines.append("")
    lines.append("- case_id: `%s`" % result_dict.get("case_id"))
    lines.append("- research_question: %s" % result_dict.get("research_question"))
    lines.append("- schema_version: %s" % SCHEMA_VERSION)
    lines.append("")
    lines.append("## Six required points")
    lines.append("")
    lines.append("| point | covered | field | count |")
    lines.append("| --- | --- | --- | --- |")
    for label, info in (result_dict.get("six_point_coverage") or {}).items():
        lines.append("| %s | %s | `%s` | %s |" % (label, "yes" if info["covered"] else "NO",
                                                  info["field"], info["count"]))
    lines.append("")
    lines.append("## Quality metrics")
    lines.append("")
    for k, v in (result_dict.get("quality_metrics") or {}).items():
        lines.append("- %s: %s" % (k, v))
    lines.append("")
    lines.append("## Run status")
    lines.append("")
    rs = result_dict.get("run_status") or {}
    lines.append("- status: `%s`" % rs.get("status"))
    for lim in rs.get("limits", []):
        lines.append("- limit: %s" % lim)
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append("| source | file | readable | method | pages | passages |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for s in (result_dict.get("sources") or []):
        lines.append("| %s | `%s` | %s | %s | %s | %s |" % (
            s["source_id"], s["rel"], s["readable"], s["extraction_method"],
            s["pages"], s["passages"]))
    lines.append("")
    return "\n".join(lines) + "\n"
