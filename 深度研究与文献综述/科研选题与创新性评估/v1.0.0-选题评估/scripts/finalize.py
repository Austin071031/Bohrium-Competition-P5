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

from common import SCHEMA_VERSION, atomic_write_json, atomic_write_text, clip, normalise, term_hits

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
    ("problemdefinition", "problem_definition"),
    ("problemdefinitionandtestability", "problem_definition"),
    ("researchquestiondefinition", "problem_definition"),
    ("testablequestion", "problem_definition"),
    ("priorwork", "prior_work_comparison"),
    ("priorworkcomparison", "prior_work_comparison"),
    ("existingworkcomparison", "prior_work_comparison"),
    ("comparisonmatrix", "prior_work_comparison"),
    ("relatedwork", "prior_work_comparison"),
    ("novelty", "novelty"),
    ("noveltyidentification", "novelty"),
    ("innovationpoints", "novelty"),
    ("innovativeness", "novelty"),
    ("feasibility", "feasibility"),
    ("feasibilityassessment", "feasibility"),
    ("feasibilityjudgement", "feasibility"),
    ("topicassessment", "topic_assessment"),
    ("researchtopicassessment", "topic_assessment"),
])


def _normkey(k):
    return re.sub(r"[^a-z0-9]", "", (k or "").lower())


def _sentence(text):
    return normalise(text)



def build_verdict(accepted, conflicts, gaps, decomposition, declared_fields):
    """One consolidated answer to the research question.

    Per-sub-question tallies are labelled as summaries; this item is the
    review verdict a reader can actually use, and it states its own bounds.
    """
    subs = {x["id"]: x for x in decomposition["sub_questions"]}
    supp = [i for i in accepted if i.get("stance") == "supports"]
    chal = [i for i in accepted if i.get("stance") == "challenges"]
    qual = [i for i in accepted if i.get("stance") == "qualifies"]
    quan = [i for i in accepted if i.get("stance") == "quantitative"]
    srcs = sorted({i["source_id"] for i in accepted})
    covered = sorted({i.get("sub_question_id") for i in accepted if i.get("sub_question_id")})
    if not accepted:
        return {
            "statement": "\u603b\u4f53\u5224\u65ad\uff1a\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u4e2d\u6ca1\u6709\u4efb\u4f55\u901a\u8fc7\u95f8\u95e8\u7684\u8bc1\u636e\uff0c\u56e0\u6b64\u5bf9\u7814\u7a76\u95ee\u9898\u4e0d\u4f5c\u65b9\u5411\u5224\u65ad\u3002",
            "kind": "overall_verdict", "sub_question_id": None, "evidence_ids": [],
            "confidence": "none",
            "scope": "\u4ec5\u5bf9\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u6709\u6548\uff1b\u6750\u6599\u7f3a\u5931\u6216\u4e0d\u53ef\u8bfb\u65f6\u4e0d\u63a8\u65ad",
            "caveats": ["\u65e0\u901a\u8fc7\u95f8\u95e8\u7684\u8bc1\u636e"],
            "origin": "auto",
        }
    if len(chal) > 1.5 * max(1, len(supp)):
        direction = "\u8bc1\u636e\u603b\u4f53\u4e0a\u6311\u6218\u8be5\u4e3b\u5f20"
    elif len(supp) > 1.5 * max(1, len(chal)):
        direction = "\u8bc1\u636e\u603b\u4f53\u4e0a\u652f\u6301\u8be5\u4e3b\u5f20"
    else:
        direction = "\u8bc1\u636e\u65b9\u5411\u4e0d\u4e00\u81f4\uff0c\u7ed3\u8bba\u4f9d\u8d56\u8bbe\u7f6e\u4e0e\u57fa\u51c6\u9009\u62e9"
    _rank = lambda i: (not i.get("has_numeric"), i.get("confidence") != "high", i["evidence_id"])
    if "\u4e0d\u4e00\u81f4" in direction and supp and chal:
        # an "inconsistent" verdict must quote both sides, not only the positive one
        lead = [sorted(supp, key=_rank)[0], sorted(chal, key=_rank)[0]]
    else:
        lead = sorted(accepted, key=_rank)[:2]
    null_fields = []
    for f in declared_fields or []:
        if all((i.get("comparison_fields") or {}).get(f) in (None, "", []) for i in accepted):
            null_fields.append(f)
    statement = ("\u603b\u4f53\u5224\u65ad\uff1a%s\u3002\u6765\u81ea %d \u4e2a\u6765\u6e90\u7684 %d \u6761\u53ef\u6838\u9a8c\u8bc1\u636e"
                 "\uff08\u652f\u6301 %d / \u53cd\u5bf9 %d / \u9650\u5b9a %d / \u5b9a\u91cf %d\uff09\uff0c\u8986\u76d6 %d/%d \u4e2a\u5b50\u95ee\u9898\uff1b"
                 "\u6700\u5f3a\u5f15\u6587\uff1a\u201c%s\u201d") % (
        direction, len(srcs), len(accepted), len(supp), len(chal), len(qual), len(quan),
        len(covered), len(subs), clip(lead[0].get("quote", ""), 160) if lead else "")
    if conflicts:
        statement += "\uff1b%d \u7ec4\u51b2\u7a81\u4e24\u4fa7\u5747\u6709\u9010\u5b57\u8bc1\u636e" % len(conflicts)
    if null_fields:
        statement += "\uff1b\u672c\u6b21\u672a\u80fd\u5b9a\u91cf\u7684\u5bf9\u6bd4\u5b57\u6bb5\uff1a%s" % ", ".join(null_fields)
    return {
        "statement": statement,
        "kind": "overall_verdict",
        "sub_question_id": None,
        "evidence_ids": [i["evidence_id"] for i in lead],
        "confidence": "high" if len(srcs) >= 3 and not conflicts else ("medium" if len(srcs) >= 2 else "low"),
        "scope": "\u4ec5\u5bf9\u672c\u6b21\u5b9e\u9645\u8bfb\u53d6\u5230\u7684\u6750\u6599\u6709\u6548\uff1b\u4e0d\u5411\u672a\u8bfb\u53d6\u7684\u8303\u56f4\u5916\u63a8",
        "caveats": (["\u5b58\u5728\u672a\u89e3\u51b3\u7684\u51b2\u7a81"] if conflicts else [])
                   + (["\u90e8\u5206\u5b50\u95ee\u9898\u65e0\u8bc1\u636e"] if len(covered) < len(subs) else []),
        "origin": "auto",
    }

def build_synthesis(accepted, conclusions_agent, decomposition, conflicts, declared_fields=None):
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    by_sq = defaultdict(list)
    for item in accepted:
        if item.get("sub_question_id"):
            by_sq[item["sub_question_id"]].append(item)
    out = [build_verdict(accepted, conflicts, [], decomposition, declared_fields or [])]
    for c in conclusions_agent:
        c = dict(c)
        c.setdefault("evidence_ids", [])
        c.setdefault("kind", "conclusion")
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
            "kind": "sub_question_summary",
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


def build_uncertainty(accepted, rejected, conflicts, gaps, sources, decomposition, declared_fields=None):
    by_claim = defaultdict(set)
    for item in accepted:
        by_claim[normalise(item.get("claim") or item.get("quote", ""))[:80]].add(item["source_id"])
    single = [k for k, v in by_claim.items() if len(v) == 1]
    by_sq = defaultdict(list)
    for item in accepted:
        by_sq[item.get("sub_question_id")].append(item)

    # 无法判断 single-listed, separate from 材料缺失 and 运行失败
    undetermined = []
    for sq in decomposition.get("sub_questions", []):
        if not by_sq.get(sq["id"]):
            undetermined.append({
                "kind": "sub_question_without_evidence",
                "item": sq["id"],
                "reason": "\u65e0\u901a\u8fc7\u95f8\u95e8\u7684\u8bc1\u636e\uff0c\u4e0d\u505a\u65b9\u5411\u5224\u65ad",
            })
    for src in sources:
        if not src.get("readable"):
            undetermined.append({
                "kind": "source_unreadable", "item": src["source_id"],
                "reason": "; ".join(src.get("errors") or []) or "unreadable",
            })
    for item in rejected:
        undetermined.append({
            "kind": "rejected_quote", "item": item.get("evidence_id"),
            "reason": item.get("gate_reason") or "rejected",
        })
    for field in (declared_fields or []):
        if accepted and all((i.get("comparison_fields") or {}).get(field) in (None, "", [])
                            for i in accepted):
            undetermined.append({
                "kind": "comparison_field_unavailable", "item": field,
                "reason": "\u672c\u6b21\u53ef\u8bfb\u53d6\u6750\u6599\u672a\u62ab\u9732\u8be5\u5b57\u6bb5\uff0c\u4e0d\u63a8\u65ad",
            })
    return {
        "undetermined_items": undetermined,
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
        "unique_quotes": len({normalise(i.get("quote") or "") for i in accepted}),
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
    material_missing = ["\u6765\u6e90 %s \u4e0d\u53ef\u8bfb\u53d6" % sid for sid in unreadable]
    if not sources:
        material_missing.append("\u672c\u6b21\u8fd0\u884c\u6ca1\u6709\u53d1\u73b0\u4efb\u4f55\u6750\u6599\u6587\u4ef6")
    undetermined = ["\u5b50\u95ee\u9898 %s \u65e0\u8bc1\u636e" % sid for sid in missing]
    if rejected:
        undetermined.append("%d \u6761\u5f15\u6587\u672a\u901a\u8fc7\u95f8\u95e8" % len(rejected))
    run_failure = []
    if not output_written:
        run_failure.append("\u4e3b\u4ea7\u7269\u672a\u5199\u51fa")
    if not accepted:
        # an empty evidence set is a material/undetermined outcome, not a
        # failure of the run: the pipeline completed and wrote its artifact
        undetermined.append("\u672a\u5f62\u6210\u4efb\u4f55\u53ef\u7528\u8bc1\u636e\uff0c\u4e0d\u505a\u65b9\u5411\u5224\u65ad")
    return {"status": status, "limits": limits + list(notes),
            "status_breakdown": {"material_missing": material_missing,
                                 "undetermined": undetermined,
                                 "run_failure": run_failure},
            "outcome_note": "\u8bda\u5b9e\u964d\u7ea7\uff1a\u90e8\u5206\u7ed3\u679c\u4ecd\u4e3a\u771f\u5b9e\u4ea7\u7269\uff0c\u672a\u5b8c\u6210\u9879\u5df2\u5355\u72ec\u5217\u51fa"}



def _evidence_row(item):
    """Pass every field through, then fix the canonical ones.

    Rebuilding rows from a fixed key list silently dropped fields the agent had
    added (for example the case-declared comparison fields), so the row is
    copied first and only the canonical keys are overwritten.
    """
    row = {k: v for k, v in item.items() if k not in ("page", "line")}
    row["locator"] = {"page": item.get("page"), "line": item.get("line"),
                      "source_id": item.get("source_id"), "quote": item.get("quote")}
    row["comparison_fields"] = item.get("comparison_fields") or {}
    row["comparison_fields_declared"] = item.get("comparison_fields_declared") or []
    row["comparison_fields_missing"] = item.get("comparison_fields_missing") or []
    row["comparison_fields_status"] = item.get("comparison_fields_status") or "not_declared"
    row["exclusion_reason"] = item.get("exclusion_reason")
    row["comparison_fields_basis"] = item.get("comparison_fields_basis") or {}
    row["inclusion_reason"] = item.get("inclusion_reason") or (
        "admitted: verbatim quote and locator verified")
    return row



# --------------------------------------------- research-topic assessment ----
# The topic (科研选题与创新性评估) requires four interlocking deliverables:
# problem definition, prior-work comparison, novelty identification and
# feasibility. Each is assembled here from gated evidence only, so a claim in
# any of them can be traced back to a located quote. Every statement carries the
# evidence ids it rests on; a deliverable with no gated evidence says so instead
# of inventing content.

TESTABILITY_CUES = ("hypothes", "variable", "predict", "expect", "baseline", "compar",
                    "falsif", "we test", "we evaluate", "research question", "aim to",
                    "objective", "measure", "assess whether", "determine whether")
NOVELTY_CUES = ("novel", "for the first time", "first to", "new ", "unlike", "in contrast to",
                "we propose", "we introduce", "our contribution", "differ from", "address",
                "remedy", "overcome", "prior work", "unlike prior")
FEASIBILITY_CUES = ("dataset", "compute", "gpu", "resource", "budget", "cost", "require",
                    "available", "time", "participant", "annotation", "license", "access",
                    "preprocess", "hardware", "hour", "memory")
FEASIBILITY_RISK_CUES = ("limitation", "challeng", "difficult", "expensive", "scarce",
                         "unavailable", "not available", "restrict", "prone", "risk",
                         "cannot", "fail", "but", "however")
PRIOR_WORK_CUES = ("previous", "prior", "existing", "related work", "state-of-the-art",
                   "earlier", "compare", "baseline", "outperform", "better than", "worse than")


def _evidence_quote(item, n=200):
    return clip(item.get("quote") or "", n)


def build_topic_assessment(accepted, agent_blocks, decomposition):
    """Assemble the four required deliverables, each tied to gated evidence ids.

    `agent_blocks` may supply curated items under `problem_definition`,
    `prior_work`, `novelty`, `feasibility`; auto-assembly fills whatever the
    agent left out so a missing judgement file degrades to a smaller honest
    assessment rather than an empty one.
    """
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    by_aspect = defaultdict(list)
    for item in accepted:
        sq = subs.get(item.get("sub_question_id"))
        if sq:
            by_aspect[sq["aspect"]].append(item)

    def _pick(items, cues, limit=6):
        scored = []
        for it in items:
            q = (it.get("quote") or "").lower()
            hit = term_hits(q, cues)
            scored.append((hit, it.get("has_numeric", False), it))
        scored.sort(key=lambda x: (-x[0], -x[1], x[2].get("evidence_id", "")))
        return [it for hit, _n, it in scored if hit > 0][:limit] or scored[:0]

    def _statements(items):
        out = []
        for it in items:
            out.append({
                "statement": it.get("claim") or _evidence_quote(it, 160),
                "quote": _evidence_quote(it, 240),
                "source_id": it.get("source_id"),
                "page": it.get("page"),
                "line": it.get("line"),
                "evidence_ids": [it.get("evidence_id")],
                "confidence": it.get("confidence") or "medium",
                "origin": "auto",
            })
        return out

    agent = agent_blocks or {}

    # 1. problem definition / testability
    pd = dict(agent.get("problem_definition") or {})
    pd_ev = _pick(by_aspect.get("testability", []) + by_aspect.get("proposal", []),
                  TESTABILITY_CUES)
    if not pd.get("statements"):
        pd["statements"] = _statements(pd_ev)
    # always emit the declared testability skeleton; derive from gated evidence
    # where the material supports it, leave null otherwise (never a placeholder)
    pd.setdefault("problem_statement", (pd["statements"][0]["statement"]
                                        if pd["statements"] else None))
    pd.setdefault("object", None)
    pd.setdefault("key_variables", [])
    baseline = next((((it.get("comparison_fields") or {}).get("baseline"))
                     for it in pd_ev if (it.get("comparison_fields") or {}).get("baseline")), None)
    pd.setdefault("comparison_baseline", baseline)
    pd.setdefault("expected_conclusion", None)
    pd.setdefault("falsification_condition", None)
    pd.setdefault("testable", bool(pd.get("statements")))
    pd.setdefault("status", "reported" if pd.get("statements") else "no_evidence")
    pd["deliverable"] = "problem_definition"

    # 2. prior-work comparison matrix
    pw = dict(agent.get("prior_work") or {})
    pw_ev = _pick(by_aspect.get("prior_work", []) + by_aspect.get("comparability", []),
                  PRIOR_WORK_CUES)
    pw.setdefault("comparison_matrix", _build_comparison_matrix(pw_ev))
    pw.setdefault("statements", _statements(pw_ev))
    pw.setdefault("status", "reported" if pw_ev else "no_evidence")
    pw["deliverable"] = "prior_work_comparison"

    # 3. novelty identification
    nv = dict(agent.get("novelty") or {})
    nv_ev = _pick(by_aspect.get("novelty", []), NOVELTY_CUES)
    nv.setdefault("statements", _statements(nv_ev))
    if not nv.get("increment_ledger"):
        nv["increment_ledger"] = _build_increment_ledger(nv_ev, accepted)
    nv.setdefault("status", "reported" if nv_ev else "no_evidence")
    nv["deliverable"] = "novelty"

    # 4. feasibility
    fs = dict(agent.get("feasibility") or {})
    fs_ev = _pick(by_aspect.get("feasibility", []), FEASIBILITY_CUES)
    fs_premises = []
    for it in fs_ev:
        q = (it.get("quote") or "").lower()
        fs_premises.append({
            "premise": it.get("claim") or _evidence_quote(it, 160),
            "quote": _evidence_quote(it, 240),
            "source_id": it.get("source_id"), "page": it.get("page"), "line": it.get("line"),
            "evidence_ids": [it.get("evidence_id")],
            "basis": "material_stated",
            "supported": True,
        })
    # premises the material never states are recorded as assumptions, not facts
    stated = {p["premise"] for p in fs_premises}
    for name in ("data availability", "compute budget", "time window", "personnel"):
        if not any(name.split()[0] in s.lower() for s in stated):
            fs_premises.append({
                "premise": name, "quote": None, "source_id": None, "page": None, "line": None,
                "evidence_ids": [], "basis": "assumption_unverified", "supported": False,
            })
    fs.setdefault("premises", fs_premises)
    fs.setdefault("risk_statements", _statements(_pick(by_aspect.get("boundary", []),
                                                       FEASIBILITY_RISK_CUES)))
    fs.setdefault("conditional_conclusion", _feasibility_conclusion(fs_premises, accepted))
    fs.setdefault("status", "reported" if fs_ev else "no_evidence")
    fs["deliverable"] = "feasibility"

    return {
        "problem_definition": pd,
        "prior_work": pw,
        "novelty": nv,
        "feasibility": fs,
        "deliverables_required": ["problem_definition", "prior_work_comparison",
                                  "novelty", "feasibility"],
        "all_present": all(x.get("status") == "reported" for x in (pd, pw, nv, fs)),
    }


def _build_comparison_matrix(items):
    rows = []
    for it in items:
        cf = it.get("comparison_fields") or {}
        q = (it.get("quote") or "").lower()
        if term_hits(q, ("previous", "prior", "existing", "earlier", "related work", "state-of-the-art")):
            relation = "prior_work_reference"
        elif term_hits(q, ("outperform", "better", "worse", "surpass", "exceed", "reduc")):
            relation = "reported_comparison"
        else:
            relation = "context"
        rows.append({
            "source_id": it.get("source_id"),
            "evidence_id": it.get("evidence_id"),
            "task": cf.get("dataset") or cf.get("task"),
            "method": cf.get("baseline") or cf.get("method"),
            "metric": cf.get("metric"),
            "value": cf.get("reported_value"),
            "relation": relation,
            "quote": _evidence_quote(it, 200),
            "page": it.get("page"), "line": it.get("line"),
        })
    return rows


def _build_increment_ledger(novelty_items, accepted):
    """Classify each candidate increment and say whether prior work covers it."""
    ledger = []
    kinds = (
        ("method", ("method", "architecture", "model", "algorithm", "approach", "framework")),
        ("data", ("dataset", "data", "corpus", "benchmark", "annotation")),
        ("scenario", ("scenario", "domain", "application", "setting", "transfer", "generaliz")),
        ("conclusion", ("finding", "result", "conclusion", "correction", "revise", "contradict")),
    )
    for it in novelty_items:
        q = (it.get("quote") or "").lower()
        kind = next((k for k, cues in kinds if term_hits(q, cues)), "unclassified")
        # covered when a prior-work-flavoured sentence makes the same move
        covered = term_hits(q, ("previous", "prior", "existing", "already", "has been",
                                "earlier work", "state-of-the-art")) > 0
        ledger.append({
            "increment": it.get("claim") or _evidence_quote(it, 160),
            "innovation_type": kind,
            "covered_by_prior_work": covered,
            "coverage_basis": "material states prior work already does this" if covered
                              else "no direct prior-work statement in the gated evidence",
            "evidence_ids": [it.get("evidence_id")],
            "source_id": it.get("source_id"),
        })
    return ledger


def _feasibility_conclusion(premises, accepted):
    supported = [p for p in premises if p.get("supported")]
    unverified = [p for p in premises if not p.get("supported")]
    if not accepted:
        return {"statement": "证据不足，无法判断可行性（本次无可核验证据）。",
                "verdict": "undetermined", "evidence_ids": []}
    if unverified:
        return {
            "statement": "带条件的可行性结论：材料支持 %d 项前提，另有 %d 项前提无来源，"
                         "须先证实这些假设（%s）才能推进。"
                         % (len(supported), len(unverified),
                            ", ".join(p["premise"] for p in unverified)),
            "verdict": "conditional",
            "evidence_ids": [e for p in supported for e in p.get("evidence_ids", [])],
        }
    return {"statement": "材料中每项前提均有来源支持，可行性结论成立（受材料范围限制）。",
            "verdict": "feasible", "evidence_ids": [e for p in supported
                                                    for e in p.get("evidence_ids", [])]}


def build_screening(sources, accepted, retrieval_plan):
    """Per-source 纳排 decision with the rule and the reason applied."""
    contributed = {i["source_id"] for i in accepted}
    out = []
    for src in sources:
        sid = src["source_id"]
        if not src.get("readable"):
            decision, rule = "exclude", "source must be readable"
            reason = "; ".join(src.get("errors") or []) or "unreadable"
        elif not src.get("searchable"):
            decision, rule = "exclude", "source must be quotable evidence"
            reason = "metadata-only / non-text source; kept for provenance, never quoted"
        elif sid in contributed:
            decision, rule = "include", "readable, searchable and contributed >=1 gated quote"
            reason = "%d gated evidence rows" % sum(1 for i in accepted if i["source_id"] == sid)
        else:
            decision, rule = "exclude", "source must contribute at least one gated quote"
            reason = "searched; no quote survived the gate, so it supports no conclusion"
        out.append({"source_id": sid, "rel": src.get("rel"), "decision": decision,
                    "rule": rule, "reason": reason,
                    "contributed_evidence": sid in contributed})
    return out


def build_result(case, decomposition, retrieval_plan, candidates, ledger, gate_out, sources,
                 synthesis, conflicts, gaps, uncertainty, metrics, reproducibility,
                 contract_extra=None, timestamp=None, declared_fields=None, agent_blocks=None):
    sections = OrderedDict()
    sections["case_id"] = case.get("case_id")
    sections["research_question"] = case.get("research_question")
    sections["decomposition"] = decomposition
    sections["retrieval_plan"] = retrieval_plan
    sections["tool_calls"] = ledger.entries
    sections["tool_call_summary"] = ledger.summary()
    sections["evidence_matrix"] = [_evidence_row(i) for i in gate_out["accepted"]]
    sections["gate_report"] = gate_out["report"]
    sections["rejected_evidence"] = [
        {"evidence_id": i.get("evidence_id"), "source_id": i.get("source_id"),
         "sub_question_id": i.get("sub_question_id"), "gate_reason": i.get("gate_reason"),
         "exclusion_reason": i.get("gate_reason"),
         "quote": clip(i.get("quote", ""), 160)}
        for i in gate_out["rejected"]
    ]
    sections["conflicts"] = conflicts
    sections["synthesis"] = synthesis
    sections["research_verdict"] = next(
        (x for x in synthesis if x.get("kind") == "overall_verdict"), None)
    sections["comparison_fields_declared"] = list(declared_fields or [])
    sections["screening_decisions"] = build_screening(sources, gate_out["accepted"], retrieval_plan)
    sections["research_gaps"] = gaps
    sections["uncertainty"] = uncertainty
    ta = build_topic_assessment(gate_out["accepted"], agent_blocks, decomposition)
    sections["topic_assessment"] = ta
    sections["problem_definition"] = ta["problem_definition"]
    sections["prior_work_comparison"] = ta["prior_work"]
    sections["novelty"] = ta["novelty"]
    sections["feasibility"] = ta["feasibility"]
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
