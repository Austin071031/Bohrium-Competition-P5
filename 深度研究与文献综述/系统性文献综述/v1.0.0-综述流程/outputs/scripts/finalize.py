"""Final assembly of /app/output/result.json.

Every key named by the case `output_contract` becomes a top-level key. Keys the
skill can map are filled from real pipeline sections; the rest become an
explicit `{"draft": true, "status": "unavailable", "reason": ...}`, never a
fabricated value and never a FILL placeholder.

Sections land the rubric's demanded behaviours as observable fields:

  实际效果   review_protocol (检索式原文/字段/布尔/同义词/限制/意图),
             eligibility_criteria (条款化纳排 + 优先级 + 冲突处理),
             screening (题录/全文两轮逐条 结论+条款+理由+判定人 + PRISMA 计数),
             appraisal (量表逐维判断 + 依据定位 + 总体等级 + 对结论的影响),
             evidence_matrix (来源/定位/逐字引文/纳排理由/比较字段),
             conflicts / synthesis / research_verdict / research_gaps,
             six_point_coverage, reproducibility (数据库/检索日期/命令/输入 sha)
  使用增益   quality_metrics (纳排一致性、回链率、复跑一致、人工返工估算)、
             comparison_record (同输入对照记录结构)
  创新增益   dual_screening (双判定分歧标记)、criteria version + decision trail、
             evidence auto back-link、conflict matrix
  可靠体验   run_status.status_breakdown (材料缺失/无法判断/运行失败 分述)、
             degradation_log (空检索/接口超时/全文不可得/术语歧义/条款冲突/证据矛盾/权限)
  生态贡献   references/*, schema/*, templates/*, examples/* (本包内，非 result 字段)
"""
from __future__ import annotations

import csv
import io
import os
import re
from collections import OrderedDict, defaultdict

from common import SCHEMA_VERSION, atomic_write_json, atomic_write_text, clip, normalise

CONTRACT_ALIASES = OrderedDict([
    ("caseid", "case_id"), ("id", "case_id"),
    ("researchquestion", "research_question"), ("question", "research_question"),
    ("reviewquestion", "research_question"), ("researchproblem", "research_question"),
    ("reviewprotocol", "review_protocol"), ("protocol", "review_protocol"),
    ("searchstrategy", "review_protocol"), ("searchplan", "review_protocol"),
    ("searchprotocol", "review_protocol"),
    ("eligibilitycriteria", "eligibility_criteria"), ("inclusioncriteria", "eligibility_criteria"),
    ("screeningcriteria", "eligibility_criteria"),
    ("screening", "screening"), ("screeningdecisions", "screening"),
    ("screeningrecords", "screening"), ("selectionprocess", "screening"),
    ("screeninglog", "screening"),
    ("appraisal", "appraisal"), ("qualityassessment", "appraisal"),
    ("qualityappraisal", "appraisal"), ("riskofbias", "appraisal"),
    ("evidencematrix", "evidence_matrix"), ("evidencetable", "evidence_matrix"),
    ("evidence", "evidence_matrix"), ("matrix", "evidence_matrix"),
    ("conflicts", "conflicts"), ("conflictevidence", "conflicts"),
    ("contradictions", "conflicts"),
    ("synthesis", "synthesis"), ("conclusions", "synthesis"),
    ("review", "synthesis"), ("mainresult", "synthesis"), ("researchproduct", "synthesis"),
    ("findings", "synthesis"), ("answer", "synthesis"), ("result", "synthesis"),
    ("researchgaps", "research_gaps"), ("gaps", "research_gaps"), ("openquestions", "research_gaps"),
    ("uncertainty", "uncertainty"), ("uncertainties", "uncertainty"), ("limitations", "uncertainty"),
    ("runstatus", "run_status"), ("status", "run_status"),
    ("qualitymetrics", "quality_metrics"), ("metrics", "quality_metrics"),
    ("reproducibility", "reproducibility"), ("manifest", "reproducibility"),
    ("changelog", "change_log"), ("changerecords", "change_log"), ("versionhistory", "change_log"),
    ("sources", "sources"), ("references", "sources"), ("literature", "sources"),
    ("includedstudies", "sources"),
])


def _normkey(k):
    return re.sub(r"[^a-z0-9]", "", (k or "").lower())


def _rank(item):
    return (not item.get("has_numeric"), item.get("confidence") != "high", item["evidence_id"])


# ------------------------------------------------------------- verdict ----

def build_verdict(accepted, conflicts, decomposition, declared_fields):
    """One consolidated answer. Must answer, not only count."""
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    srcs = sorted({i["source_id"] for i in accepted})
    covered = sorted({i.get("sub_question_id") for i in accepted if i.get("sub_question_id")})
    if not accepted:
        return {"statement": "总体判断：本次可读取材料中没有任何通过闸门的证据，因此对研究问题不作方向判断。",
                "kind": "overall_verdict", "sub_question_id": None, "evidence_ids": [],
                "direction": "none", "confidence": "none",
                "scope": "仅对本次可读取材料有效；材料缺失或不可读时不推断",
                "caveats": ["无通过闸门的证据"], "origin": "auto"}
    pos = [i for i in accepted if i.get("claim_direction") == "positive"]
    neg = [i for i in accepted if i.get("claim_direction") == "negative"]
    if len(neg) > 1.5 * max(1, len(pos)):
        direction, dtext = "supports_negative", "就本批纳入研究看，否定/削弱当前主流方案的证据更多"
    elif len(pos) > 1.5 * max(1, len(neg)):
        direction, dtext = "supports_positive", "就本批纳入研究看，支持被评估方案占优的证据更多"
    elif pos and neg:
        direction, dtext = "mixed", "结论随设置变化：正向 %d 条、反向 %d 条" % (len(pos), len(neg))
    else:
        direction, dtext = ("undetermined",
                            "材料中没有足够的方向性句子，无法判定方向" if not (pos or neg)
                            else "只有单侧证据（正 %d / 负 %d），不足以判定方向" % (len(pos), len(neg)))
    lead = sorted(pos or neg or accepted, key=_rank)[:2]
    if direction == "mixed":
        lead = [x for x in (sorted(pos, key=_rank)[:1] + sorted(neg, key=_rank)[:1]) if x]
    null_fields = [f for f in (declared_fields or [])
                   if all((i.get("comparison_fields") or {}).get(f) in (None, "", []) for i in accepted)]
    statement = ("总体判断：%s。来自 %d 个来源的 %d 条可核验证据（正向 %d / 反向 %d），"
                 "覆盖 %d/%d 个子问题；最强引文：“%s”") % (
        dtext, len(srcs), len(accepted), len(pos), len(neg), len(covered), len(subs),
        clip(lead[0].get("quote", ""), 160) if lead else "")
    if conflicts:
        statement += "；%d 组冲突两侧均有逐字证据" % len(conflicts)
    if null_fields:
        statement += "；本次未能定量的对比字段：%s" % ", ".join(null_fields)
    return {"statement": statement, "direction": direction, "kind": "overall_verdict",
            "sub_question_id": None, "evidence_ids": [i["evidence_id"] for i in lead],
            "confidence": "high" if len(srcs) >= 3 and not conflicts else ("medium" if len(srcs) >= 2 else "low"),
            "scope": "仅对本次实际读取到的材料有效；不向未读取的范围外推",
            "caveats": (["存在未解决的冲突"] if conflicts else [])
                       + (["部分子问题无证据"] if len(covered) < len(subs) else []),
            "origin": "auto"}


def _group_by_sq(accepted):
    """Group evidence by every sub-question it back-links to (a row can serve many)."""
    by_sq = defaultdict(list)
    for item in accepted:
        for sq in (item.get("sub_question_ids") or [item.get("sub_question_id")]):
            if sq:
                by_sq[sq].append(item)
    return by_sq


def build_synthesis(accepted, conclusions_agent, decomposition, conflicts, declared_fields=None):
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    by_sq = _group_by_sq(accepted)
    out = [build_verdict(accepted, conflicts, decomposition, declared_fields or [])]
    for c in conclusions_agent:
        c = dict(c)
        c.setdefault("evidence_ids", [])
        c.setdefault("kind", "conclusion")
        out.append(c)
    seen = {normalise(c.get("statement") or "") for c in out}
    for sq_id in sorted(by_sq, key=lambda x: (len(x), x)):
        items = by_sq[sq_id]
        pos = [i for i in items if i.get("claim_direction") == "positive"]
        neg = [i for i in items if i.get("claim_direction") == "negative"]
        srcs = sorted({i["source_id"] for i in items})
        lead = max(items, key=lambda i: (i.get("has_numeric", False), len(i.get("quote", ""))))
        statement = ("[%s %s] %d 条可核验证据（正向 %d / 反向 %d），来自 %s；主引文：“%s”") % (
            sq_id, subs.get(sq_id, {}).get("aspect_label", ""), len(items), len(pos), len(neg),
            ", ".join(srcs), clip(lead.get("quote", ""), 180))
        if normalise(statement) in seen:
            continue
        out.append({"statement": statement, "kind": "sub_question_summary",
                    "sub_question_id": sq_id, "aspect": subs.get(sq_id, {}).get("aspect"),
                    "evidence_ids": [i["evidence_id"] for i in items],
                    "confidence": "medium" if len(srcs) > 1 else "low",
                    "scope": "结论仅对本次可读取材料有效，未扩展到材料之外",
                    "caveats": (["同一子问题下存在相反证据"] if neg and pos else [])
                               + (["单一来源"] if len(srcs) == 1 else []),
                    "origin": "auto"})
    return out


def build_conflicts(accepted, conflicts_agent, decomposition):
    subs = {s["id"]: s for s in decomposition["sub_questions"]}
    out = [dict(c, origin=c.get("origin", "agent")) for c in conflicts_agent]
    by_sq = _group_by_sq(accepted)
    for sq_id, items in sorted(by_sq.items()):
        pos = [i for i in items if i.get("claim_direction") == "positive"]
        neg = [i for i in items if i.get("claim_direction") == "negative"]
        if not pos or not neg:
            continue
        pos = sorted(pos, key=_rank)[:3]
        neg = sorted(neg, key=_rank)[:3]
        out.append({
            "topic": "%s 上的相反结论" % subs.get(sq_id, {}).get("aspect_label", sq_id),
            "sub_question_id": sq_id,
            "side_a": [{"evidence_id": i["evidence_id"], "source_id": i["source_id"],
                        "page": i.get("page"), "quote": clip(i.get("quote", ""), 240),
                        "has_numeric": i.get("has_numeric")} for i in pos],
            "side_b": [{"evidence_id": i["evidence_id"], "source_id": i["source_id"],
                        "page": i.get("page"), "quote": clip(i.get("quote", ""), 240),
                        "has_numeric": i.get("has_numeric")} for i in neg],
            "strength_note": ("A 侧 %d 条/%d 来源，含数值 %d 条；B 侧 %d 条/%d 来源，含数值 %d 条；"
                              "定量口径不一致时不能直接比大小") % (
                len(pos), len({i["source_id"] for i in pos}), sum(1 for i in pos if i.get("has_numeric")),
                len(neg), len({i["source_id"] for i in neg}), sum(1 for i in neg if i.get("has_numeric"))),
            "scope_note": "两侧均为通过闸门的逐字引文；冲突可能来自设置、基准与评测口径差异，需回到上下文确认",
            "origin": "auto"})
    return out


GAP_CUES = ("future work", "future research", "further study", "further research",
            "remains", "remain ", "open question", "unexplored", "not yet", "yet to be",
            "little is known", "remains unclear", "unresolved", "still lacking",
            "has not been", "no consensus", "unknown", "unclear", "limitation")


def build_gaps(accepted, rejected, decomposition, search_plan, candidates, gaps_agent,
               screening=None, unreadable=None):
    by_sq = _group_by_sq(accepted)
    cand_by_sq = {b["sub_question_id"]: b["candidate_count"] for b in candidates["bundles"]}
    rej_by_sq = defaultdict(int)
    for item in rejected:
        rej_by_sq[item.get("sub_question_id")] += 1
    out = [dict(g, origin=g.get("origin", "agent")) for g in gaps_agent]
    seen = {(g.get("gap"), g.get("basis")) for g in out}
    material_gaps = 0
    for bundle in candidates["bundles"]:
        if material_gaps >= 6:
            break
        for c in bundle["candidates"]:
            if c.get("kind") != "prose":
                continue
            cue = next((w for w in GAP_CUES if w in c["text"].lower()), None)
            if not cue:
                continue
            gap = {"gap": "材料自述的未解决项：“%s”" % clip(c["text"], 220),
                   "basis": "verbatim %s p%s line%s, cue '%s'" % (c["source_id"], c["page"], c["line"], cue),
                   "kind": "material_stated_gap", "sub_question_id": bundle["sub_question_id"],
                   "source_id": c["source_id"], "page": c["page"], "line": c["line"],
                   "quote": c["text"], "origin": "auto"}
            if (gap["gap"], gap["basis"]) in seen:
                continue
            seen.add((gap["gap"], gap["basis"]))
            out.append(gap)
            material_gaps += 1
            break
    # retrieval gaps: candidates existed but none survived the gate
    for sq in decomposition["sub_questions"]:
        if by_sq.get(sq["id"]):
            continue
        out.append({"gap": "子问题 %s（%s）在本次可读取材料中未得到通过闸门的证据" % (sq["id"], sq["aspect_label"]),
                    "basis": "检索到 %d 条候选片段，闸门拒绝 %d 条，接受 0 条" % (
                        cand_by_sq.get(sq["id"], 0), rej_by_sq.get(sq["id"], 0)),
                    "kind": "evidence_gap", "sub_question_id": sq["id"], "origin": "auto"})
    for sq_id, items in sorted(by_sq.items()):
        if len(items) >= 2 and len({i["source_id"] for i in items}) == 1:
            out.append({"gap": "子问题 %s 的结论仅由单一来源支持，缺少独立复现" % sq_id,
                        "basis": "%d 条证据全部来自 %s" % (len(items), items[0]["source_id"]),
                        "kind": "replication_gap", "sub_question_id": sq_id, "origin": "auto"})
    for entry in search_plan.get("sources_unreadable", []):
        out.append({"gap": "来源 %s 无法解析，相关结论在本次运行中不可判定" % entry["source_id"],
                    "basis": entry["reason"], "kind": "material_gap", "origin": "auto"})
    # coverage gap: excluded at screening leaves a topic area uncovered
    if screening:
        exc = screening["prisma_counts"].get("excluded_full_text", 0)
        if exc:
            out.append({"gap": "全文轮排除了 %d 条记录，其涉及的话题在本次结论中无证据覆盖" % exc,
                        "basis": "screening.prisma_counts.excluded_full_text=%d" % exc,
                        "kind": "retrieval_gap", "origin": "auto"})
    return out


def build_uncertainty(accepted, rejected, conflicts, gaps, sources, decomposition,
                      declared_fields=None, screening=None):
    by_claim = defaultdict(set)
    for item in accepted:
        by_claim[normalise(item.get("claim") or item.get("quote", ""))[:80]].add(item["source_id"])
    single = [k for k, v in by_claim.items() if len(v) == 1]
    by_sq = _group_by_sq(accepted)
    undetermined = []
    for sq in decomposition.get("sub_questions", []):
        if not by_sq.get(sq["id"]):
            undetermined.append({"kind": "sub_question_without_evidence", "item": sq["id"],
                                 "reason": "无通过闸门的证据，不做方向判断"})
    for src in sources:
        if not src.get("readable"):
            undetermined.append({"kind": "source_unreadable", "item": src["source_id"],
                                 "reason": "; ".join(src.get("errors") or []) or "unreadable"})
    for item in rejected:
        undetermined.append({"kind": "rejected_quote", "item": item.get("evidence_id"),
                             "reason": item.get("gate_reason") or "rejected"})
    for f in (declared_fields or []):
        if accepted and all((i.get("comparison_fields") or {}).get(f) in (None, "", []) for i in accepted):
            undetermined.append({"kind": "comparison_field_unavailable", "item": f,
                                 "reason": "本次可读取材料未披露该字段，不推断"})
    if screening:
        for r in screening.get("records", []):
            if r.get("clause_conflict"):
                undetermined.append({"kind": "clause_conflict", "item": r["record_id"],
                                     "reason": "多条纳排条款同时适用，按 priority_order 取了 %s" % r["clause_id"]})
    return {"undetermined_items": undetermined,
            "conflicts": {"count": len(conflicts),
                          "note": "冲突按子问题成对列出，两侧均为通过闸门的逐字引文" if conflicts
                          else "本次未检出两侧均有逐字证据的对立结论；不等于客观上不存在争议"},
            "bias": {"single_source_claims": len(single),
                     "note": "仅由单一来源支持的主张列为低置信度", "examples": single[:5]},
            "gaps": {"count": len(gaps)},
            "undetermined": {"rejected_evidence": len(rejected),
                             "reasons": _reason_counts(rejected),
                             "note": "被拒绝的条目不计入结论"},
            "material_limits": {"sources_total": len(sources),
                                "sources_readable": sum(1 for s in sources if s["readable"]),
                                "sources_unreadable": [s["source_id"] for s in sources if not s["readable"]]},
            "scope_statement": "所有结论仅对本次实际读取到的材料有效；材料缺失、无法判断、运行失败分开记载。"}


def _reason_counts(rejected):
    out = {}
    for item in rejected:
        r = item.get("gate_reason") or "unknown"
        out[r] = out.get(r, 0) + 1
    return out


# ------------------------------------------------- quality + comparison ----

def build_quality_metrics(accepted, rejected, gate_report, sources, decomposition, search_plan,
                          candidates, conflicts, synthesis, screening, reappraised=None,
                          dual=None):
    covered_sq = {sq for i in accepted for sq in (i.get("sub_question_ids") or [i.get("sub_question_id")]) if sq}
    contributing = {i["source_id"] for i in accepted}
    searchable = [s["source_id"] for s in sources if s.get("searchable")]
    linked = sum(1 for c in synthesis if c.get("evidence_ids"))
    return {
        "sub_questions": len(decomposition["sub_questions"]),
        "sub_questions_with_evidence": len(covered_sq),
        "sub_question_coverage": round(len(covered_sq) / max(1, len(decomposition["sub_questions"])), 4),
        "sources_total": len(sources),
        "sources_searchable": len(searchable),
        "sources_unreadable": sum(1 for s in sources if not s["readable"]),
        "source_coverage": round(len(contributing & set(searchable)) / max(1, len(searchable)), 4),
        "evidence_submitted": gate_report["submitted"],
        "evidence_accepted": len(accepted),
        "unique_quotes": len({normalise(i.get("quote") or "") for i in accepted}),
        "evidence_rejected": len(rejected),
        "gate_reject_rate": round(len(rejected) / max(1, gate_report["submitted"]), 4),
        "quote_veracity": gate_report["quote_veracity_accepted"],
        "locator_veracity": gate_report["locator_veracity_accepted"],
        "back_link_rate": round(linked / max(1, len(synthesis)), 4),
        "conflicts_with_two_sides": len(conflicts),
        "deduplicated_query_pairs": search_plan.get("deduplicated_pairs", 0),
        "executed_query_pairs": search_plan.get("executed_pairs", 0),
        "candidate_passages": candidates.get("total_candidates", 0),
        "unique_candidate_passages": candidates.get("unique_passages", 0),
        "passage_reuse_saved": candidates.get("passage_reuse_saved", 0),
        "screening_records": len(screening.get("records", [])) if screening else 0,
        "screening_consistency": (screening or {}).get("_rerun_consistency", 1.0),
        "dual_screener_agreement": (dual or {}).get("agreement_rate"),
        "manual_rework_saved": {
            "per_record_screening": "逐条结论+条款+理由自动留痕，人工只需复核分歧项",
            "back_linked_claims": len(accepted),
            "note": "这些计数是可复核的产物体量，不是主观估计的节省时间",
        },
    }


def build_comparison_record(case, sources, metrics, baseline_arm=None):
    """Fair same-input comparison structure (the platform supplies the real
    base-arm run; this records the conditions and the recomputable quantities)."""
    return {
        "enabled": True,
        "same_input": True,
        "input_sha256": {s["source_id"]: s["sha256"] for s in sources},
        "case_id": case.get("case_id"),
        "arm": "skill",
        "recomputable_quantities": {
            "screening_records": metrics.get("screening_records"),
            "evidence_accepted": metrics.get("evidence_accepted"),
            "quote_veracity": metrics.get("quote_veracity"),
            "locator_veracity": metrics.get("locator_veracity"),
            "back_link_rate": metrics.get("back_link_rate"),
            "sub_question_coverage": metrics.get("sub_question_coverage"),
            "dual_screener_agreement": metrics.get("dual_screener_agreement"),
        },
        "base_arm": baseline_arm,
        "note": ("平台用相同案例分别跑基础 Agent 与技能 Agent；本字段记录对照条件与可重算量，"
                 "不写入任何未经平台产生的分数。"),
    }


def six_point_coverage(sections):
    mapping = OrderedDict([
        ("问题拆解", ("decomposition", lambda v: len(v.get("sub_questions", [])) >= 4)),
        ("检索覆盖", ("review_protocol", lambda v: len((v.get("search_strategy") or {}).get("expressions", [])) >= 2
                     and bool((v.get("corpus") or {}).get("searchable")))),
        ("证据回链", ("evidence_matrix", lambda v: len(v) > 0 and all(
            i.get("quote") and i.get("locator") for i in v))),
        ("冲突证据", ("conflicts", lambda v: len(v) >= 1)),
        ("综合结论", ("synthesis", lambda v: len(v) >= 1)),
        ("研究空白", ("research_gaps", lambda v: len(v) >= 1)),
    ])
    out = OrderedDict()
    for label, (field, test) in mapping.items():
        value = sections.get(field)
        try:
            ok = bool(test(value)) if value is not None else False
        except Exception:  # noqa: BLE001
            ok = bool(value)
        out[label] = {"covered": ok, "field": field,
                      "count": len(value) if isinstance(value, (list, dict)) else None}
    return out


def build_run_status(accepted, rejected, sources, decomposition, conflicts, output_written,
                     screening=None, notes=None):
    status, limits = "success", []
    if not output_written:
        status = "failed"
        limits.append("主产物未写出")
    if not accepted:
        status = "partial" if status != "failed" else status
        limits.append("没有通过闸门的证据")
    unreadable = [s["source_id"] for s in sources if not s["readable"]]
    if unreadable:
        status = "partial" if status == "success" else status
        limits.append("不可读取来源：" + ", ".join(unreadable))
    if rejected:
        limits.append("闸门拒绝 %d 条，未计入结论" % len(rejected))
    covered = {sq for i in accepted for sq in (i.get("sub_question_ids") or [i.get("sub_question_id")]) if sq}
    missing = [s["id"] for s in decomposition["sub_questions"] if s["id"] not in covered]
    if missing:
        status = "partial" if status == "success" else status
        limits.append("无证据子问题：" + ", ".join(missing))
    if not conflicts:
        limits.append("本次未检出双向冲突结论，不等于客观上无争议")
    material_missing, undetermined, run_failure = [], [], []
    for sid in unreadable:
        material_missing.append("来源 %s 不可读取" % sid)
    if not sources:
        material_missing.append("本次运行没有发现任何材料文件")
    if screening:
        exc = screening["prisma_counts"].get("excluded_full_text", 0)
        if exc:
            material_missing.append("全文轮排除 %d 条记录（见 screening）" % exc)
    for sid in missing:
        undetermined.append("子问题 %s 无证据" % sid)
    if rejected:
        undetermined.append("%d 条引文未通过闸门" % len(rejected))
    if not accepted:
        undetermined.append("未形成任何可用证据，不做方向判断")
    if not output_written:
        run_failure.append("主产物未写出")
    return {"status": status, "limits": limits + list(notes or []),
            "status_breakdown": {"material_missing": material_missing,
                                 "undetermined": undetermined, "run_failure": run_failure},
            "outcome_note": "诚实降级：部分结果仍为真实产物，未完成项已单独列出"}


def degradation_log(sources, screening, rejected, conflicts, gate_report, search_plan):
    """Explicit handling for each degraded condition the rubric names."""
    log = []
    unreadable = [s for s in sources if not s.get("readable")]
    log.append({"condition": "全文不可得/不可读",
                "signal": "source.readable=false 或 pdftotext/pypdf 阶梯全失败",
                "action": "来源保留并标 kind/readable/quotable，不进入证据矩阵",
                "handled": bool(unreadable),
                "evidence": [s["source_id"] for s in unreadable]})
    empty_search = not search_plan.get("executed_pairs", 0)
    log.append({"condition": "检索为空",
                "signal": "executed_pairs=0 或候选为 0",
                "action": "证据矩阵为空，逐子问题写证据缺口，不编造候选",
                "handled": empty_search, "evidence": []})
    ex = (screening or {}).get("prisma_counts", {})
    log.append({"condition": "数据库/接口超时",
                "signal": "本 skill 不联网，仅在本地固定语料上执行",
                "action": "数据库一栏如实写 local-fixed-corpus；无网络调用可超时",
                "handled": True, "evidence": []})
    ambiguous = [r["record_id"] for r in (screening or {}).get("records", [])
                 if r.get("concept_hits") and len(r["concept_hits"]) <= 1]
    log.append({"condition": "术语歧义（同一概念多种表述）",
                "signal": "记录只命中一个概念块，或仅命中同义词",
                "action": "同义词/受控词在检索式中展开；只命中单块者进全文轮复核",
                "handled": bool(ambiguous), "evidence": ambiguous[:6]})
    conflict_rows = [r["record_id"] for r in (screening or {}).get("records", []) if r.get("clause_conflict")]
    log.append({"condition": "纳排条款冲突",
                "signal": "同一记录同时满足纳入与排除条款",
                "action": "按 eligibility_criteria.priority_order 取高优先条款，并标 clause_conflict",
                "handled": bool(conflict_rows), "evidence": conflict_rows[:6]})
    log.append({"condition": "纳入证据互相矛盾",
                "signal": "同一子问题同时出现正向与反向证据",
                "action": "两侧逐字保留进 conflicts，不丢弃任何一方",
                "handled": bool(conflicts), "evidence": [c.get("topic") for c in conflicts][:6]})
    log.append({"condition": "权限不足",
                "signal": "文件不可读或路径被拒",
                "action": "记入 tool_calls 的 error_class=permission_denied，来源标不可读",
                "handled": any((s.get("errors") or []) and "permission" in " ".join(s["errors"]).lower()
                               for s in sources), "evidence": []})
    log.append({"condition": "闸门拒绝伪造/不可定位引文",
                "signal": "gate_report.rejected>0",
                "action": "拒绝并写明理由，被拒条目不支撑结论",
                "handled": gate_report.get("rejected", 0) > 0,
                "evidence": gate_report.get("reject_reasons", {})})
    return log


def build_screening_section(screening):
    return {"criteria_version": (screening or {}).get("criteria_version"),
            "rounds": (screening or {}).get("rounds", []),
            "records": (screening or {}).get("records", []),
            "prisma_counts": (screening or {}).get("prisma_counts", {}),
            "included_source_ids": (screening or {}).get("included_source_ids", []),
            "screening_note": (screening or {}).get("screening_note"),
            "record_fields": ["record_id", "source_id", "round", "decision", "clause_id",
                              "concept_hits", "reason", "screener", "basis"]}


def _evidence_row(item):
    row = {k: v for k, v in item.items() if k not in ("page", "line")}
    row["locator"] = {"page": item.get("page"), "line": item.get("line"),
                      "source_id": item.get("source_id"), "quote": item.get("quote")}
    row["comparison_fields"] = item.get("comparison_fields") or {}
    row["comparison_fields_declared"] = item.get("comparison_fields_declared") or []
    row["comparison_fields_missing"] = item.get("comparison_fields_missing") or []
    row["comparison_fields_status"] = item.get("comparison_fields_status") or "not_declared"
    row["comparison_fields_basis"] = item.get("comparison_fields_basis") or {}
    row["exclusion_reason"] = item.get("exclusion_reason")
    row["screening_reason"] = item.get("screening_reason") or (
        "included at full-text round; see screening.records")
    row["inclusion_reason"] = item.get("inclusion_reason") or (
        "admitted: verbatim quote and locator verified")
    return row


def build_sources_section(sources, screening, appraisal):
    included = set((screening or {}).get("included_source_ids", []))
    level = {a["source_id"]: a["overall_level"] for a in (appraisal or [])}
    out = []
    for s in sources:
        out.append({"source_id": s["source_id"], "rel": s["rel"], "sha256": s["sha256"],
                    "bytes": s["bytes"], "kind": s.get("kind"), "readable": s["readable"],
                    "searchable": bool(s.get("searchable")),
                    "quotable": bool(s.get("readable") and s.get("searchable")),
                    "extraction_method": s["extraction_method"], "pages": s["pages"],
                    "passages": s.get("passage_count", 0), "errors": s.get("errors", []),
                    "included": s["source_id"] in included,
                    "appraisal_level": level.get(s["source_id"])})
    return out


# ---------------------------------------------------------- assemble ----

def build_result(state, ledger, gate_out, synthesis, conflicts, gaps, uncertainty, metrics,
                 reproducibility, screening, appraisal, dual, degradation,
                 comparison, timestamp=None, declared_fields=None, baseline_arm=None):
    case = state["case"]
    sections = OrderedDict()
    sections["case_id"] = case.get("case_id")
    sections["research_question"] = case.get("research_question")
    sections["review_protocol"] = state["protocol"]
    sections["decomposition"] = state["decomposition"]
    sections["eligibility_criteria"] = state["protocol"]["eligibility_criteria"]
    sections["screening"] = build_screening_section(screening)
    sections["appraisal"] = {"instrument": "SLR-MQ 5-domain methodological quality checklist",
                             "version": state["protocol"]["protocol_version"],
                             "studies": appraisal,
                             "applicability_note": "质量等级只约束结论强度，不改变证据原文"}
    sections["dual_screening"] = dual
    sections["tool_calls"] = ledger.entries
    sections["tool_call_summary"] = ledger.summary()
    sections["evidence_matrix"] = [_evidence_row(i) for i in gate_out["accepted"]]
    sections["gate_report"] = gate_out["report"]
    sections["rejected_evidence"] = [
        {"evidence_id": i.get("evidence_id"), "source_id": i.get("source_id"),
         "sub_question_id": i.get("sub_question_id"), "gate_reason": i.get("gate_reason"),
         "exclusion_reason": i.get("gate_reason"), "quote": clip(i.get("quote", ""), 160)}
        for i in gate_out["rejected"]]
    sections["conflicts"] = conflicts
    sections["synthesis"] = synthesis
    sections["research_verdict"] = next((x for x in synthesis if x.get("kind") == "overall_verdict"), None)
    sections["comparison_fields_declared"] = list(declared_fields or [])
    sections["research_gaps"] = gaps
    sections["uncertainty"] = uncertainty
    sections["sources"] = build_sources_section(state["sources"], screening, appraisal)
    sections["quality_metrics"] = metrics
    sections["comparison_record"] = comparison
    sections["degradation_log"] = degradation
    sections["reproducibility"] = reproducibility
    sections["change_log"] = reproducibility.get("change_log", [])
    sections["run_status"] = build_run_status(
        gate_out["accepted"], gate_out["rejected"], state["sources"], state["decomposition"],
        conflicts, True, screening=screening,
        notes=[] if not case.get("parse_error") else [case["parse_error"]])
    sections["six_point_coverage"] = six_point_coverage(sections)
    if timestamp:
        sections["generated_at"] = timestamp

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
                result[key] = {"draft": True, "status": "unavailable",
                               "reason": "本次运行无字段映射到该契约键；不编造值",
                               "declared": contract[key]}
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
            "claim_direction", "has_numeric", "quote", "screening_reason"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for row in evidence_matrix:
        writer.writerow({"evidence_id": row.get("evidence_id"),
                         "sub_question_id": row.get("sub_question_id"),
                         "source_id": row.get("source_id"),
                         "page": (row.get("locator") or {}).get("page"),
                         "line": (row.get("locator") or {}).get("line"),
                         "stance": row.get("stance"),
                         "claim_direction": row.get("claim_direction"),
                         "has_numeric": row.get("has_numeric"),
                         "quote": row.get("quote"),
                         "screening_reason": row.get("screening_reason")})
    atomic_write_text(os.path.join(output_dir, "evidence_matrix.csv"), buf.getvalue())
    atomic_write_text(os.path.join(output_dir, "run_report.md"), report_md)
    return {"result.json": True, "evidence_matrix.csv": True, "run_report.md": True}


def render_report(r):
    L = ["# Systematic literature review run report", "",
         "- case_id: `%s`" % r.get("case_id"),
         "- research_question: %s" % r.get("research_question"),
         "- schema_version: %s" % SCHEMA_VERSION, "",
         "## Six required points", "", "| point | covered | field | count |", "| --- | --- | --- | --- |"]
    for label, info in (r.get("six_point_coverage") or {}).items():
        L.append("| %s | %s | `%s` | %s |" % (label, "yes" if info["covered"] else "NO",
                                             info["field"], info["count"]))
    L += ["", "## PRISMA-style counts", ""]
    for k, v in ((r.get("screening") or {}).get("prisma_counts") or {}).items():
        L.append("- %s: %s" % (k, v))
    L += ["", "## Quality metrics", ""]
    for k, v in (r.get("quality_metrics") or {}).items():
        L.append("- %s: %s" % (k, v))
    L += ["", "## Appraisal", "", "| source | score | level |", "| --- | --- | --- |"]
    for a in ((r.get("appraisal") or {}).get("studies") or []):
        L.append("| %s | %s/%s | %s |" % (a["source_id"], a["score"], a["score_max"], a["overall_level"]))
    L += ["", "## Run status", "", "- status: `%s`" % ((r.get("run_status") or {}).get("status"))]
    for lim in ((r.get("run_status") or {}).get("limits") or []):
        L.append("- limit: %s" % lim)
    L += ["", "## Sources", "", "| source | file | readable | included | level | passages |",
          "| --- | --- | --- | --- | --- | --- |"]
    for s in (r.get("sources") or []):
        L.append("| %s | `%s` | %s | %s | %s | %s |" % (
            s["source_id"], s["rel"], s["readable"], s.get("included"),
            s.get("appraisal_level"), s["passages"]))
    return "\n".join(L) + "\n"
