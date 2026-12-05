#!/usr/bin/env python3
"""Conclusion layer for v1.2.0: facts, coverage matrix, grades, guards.

Every number in facts is computed from the structured result, never handwritten.
conclusion_grade rules (fixed):
  A_可核对   target hit + no number conflicts + official_extract status +
             >=1 locatable claim version + all five coverage facets covered.
  B_线索级   target hit and numbers normalizable, but official status missing,
             claims missing, or family evidence local-only.
  C_不可用于决策  target not hit, numbers unnormalizable, or material unreadable.
Guards run before the result is written; blocked sentences are counted in
guards{} and never silently kept. Quotes in evidence are not touched.
"""

from __future__ import annotations

import re
from typing import Any

FACETS = ("target_patent", "family", "technical_literature",
          "legal_status_and_scope", "access_limits")

STATUS_TRIGGERS = ("有效", "在审", "失效", "in force", "active", "pending", "expired")
LEGAL_TRIGGERS = ("侵权", "自由实施", "FTO", "infringement", "freedom to operate", "稳定性结论")
NEG_BEFORE = ("不能", "无法", "不构成", "不支持", "未", "不", "无", "非", "缺", "not ", "no ", "without ", "never ")


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。；;！？!?])", text or "")
    return [p for p in parts if p.strip()]


def _has_unnegated(text: str, triggers: tuple[str, ...]) -> bool:
    low = text.lower()
    for trig in triggers:
        t = trig.lower()
        if t.isascii():
            positions = [m.start() for m in re.finditer(r"\b" + re.escape(t) + r"\b", low)]
        else:
            positions = []
            start = 0
            while True:
                idx = low.find(t, start)
                if idx < 0:
                    break
                positions.append(idx)
                start = idx + len(t)
        for idx in positions:
            if t == "有效" and low[idx:idx + 3] == "有效性":
                continue
            before = low[max(0, idx - 8):idx]
            if any(neg in before for neg in NEG_BEFORE):
                continue
            return True
    return False


def run_guards(answers: list[dict[str, Any]], official_doc_ids: set[str]) -> dict[str, int]:
    guards = {"status_claims_blocked": 0, "legal_conclusions_blocked": 0}
    for ans in answers:
        hit_docs = set(ans.get("_hit_doc_ids") or [])
        has_official = bool(hit_docs & official_doc_ids)
        for field in ("conclusion",):
            sentences = _split_sentences(ans.get(field) or "")
            kept = []
            for s in sentences:
                if _has_unnegated(s, LEGAL_TRIGGERS):
                    guards["legal_conclusions_blocked"] += 1
                    continue
                if not has_official and _has_unnegated(s, STATUS_TRIGGERS):
                    guards["status_claims_blocked"] += 1
                    continue
                kept.append(s)
            ans[field] = "".join(kept)
        for cs in ans.get("cannot_support") or []:
            why = cs.get("why") or ""
            sentences = _split_sentences(why)
            kept = []
            for s in sentences:
                if _has_unnegated(s, LEGAL_TRIGGERS):
                    guards["legal_conclusions_blocked"] += 1
                    continue
                if not has_official and _has_unnegated(s, STATUS_TRIGGERS):
                    guards["status_claims_blocked"] += 1
                    continue
                kept.append(s)
            cs["why"] = "".join(kept)
    return guards


def _facet(status: str, basis: list[str], gap: str | None) -> dict[str, Any]:
    return {"status": status, "basis": basis, "gap": gap}


def build_answers(queries: list[dict[str, Any]],
                  hits_by_query: dict[str, list[dict[str, Any]]],
                  documents: list[dict[str, Any]],
                  records: list[dict[str, Any]],
                  families: list[dict[str, Any]],
                  legal_status: list[dict[str, Any]],
                  claims: list[dict[str, Any]],
                  claim_diff: list[dict[str, Any]],
                  review_queue: list[dict[str, Any]],
                  number_conflicts: list[dict[str, Any]],
                  red_sources: set[str]) -> dict[str, Any]:
    doc_by_id = {d["doc_id"]: d for d in documents}
    ls_by_doc = {ls["doc_id"]: ls for ls in legal_status}
    claims_by_doc: dict[str, list[dict[str, Any]]] = {}
    for c in claims:
        claims_by_doc.setdefault(c["doc_id"], []).append(c)
    single_version_docs = {cd["doc_id"] for cd in claim_diff if cd.get("single_version")}
    official_docs = {ls["doc_id"] for ls in legal_status
                     if ls.get("register_class") == "official_extract"
                     and ls.get("current_official_status")}
    fam_docs = {m["doc_id"] for f in families for m in f["members"]}
    rec_doc = {}
    for d in documents:
        for rid in d["record_ids"]:
            rec_doc[rid] = d["doc_id"]

    answers: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    for q in queries:
        qid = q["id"]
        hits = hits_by_query.get(qid) or []
        hit_ids = [h["doc_id"] for h in hits]
        hit_docs = [doc_by_id[x] for x in hit_ids if x in doc_by_id]
        patent_hits = [d for d in hit_docs if d["document_type"] == "patent"]
        technical_hits = [d for d in hit_docs if d["document_type"] == "technical"]
        excluded = sum(1 for r in records if rec_doc.get(r.get("record_id")) not in set(hit_ids))
        q_families = [f for f in families if any(m["doc_id"] in set(hit_ids) for m in f["members"])]
        official_avail = sum(1 for d in patent_hits if d["doc_id"] in official_docs)
        claims_avail = sum(1 for d in hit_docs if claims_by_doc.get(d["doc_id"]))
        restricted = sum(1 for r in records
                         if rec_doc.get(r.get("record_id")) in set(hit_ids)
                         and (r.get("source") in red_sources or r.get("source_file") in red_sources))
        facts = {
            "records_considered": len(records),
            "documents_matched": len(hits),
            "patent_hits": len(patent_hits),
            "technical_hits": len(technical_hits),
            "excluded": excluded,
            "families": len(q_families),
            "official_status_available": official_avail,
            "claims_available": claims_avail,
            "restricted_sources": restricted,
        }

        # ---- coverage matrix (same counts as facts) ----
        is_number = q.get("type") == "number" or bool(q.get("numbers"))
        if is_number:
            target_status = "covered" if patent_hits else "not_covered"
            target_gap = None if patent_hits else "目标号码未在本地语料命中"
        else:
            target_status = "covered" if patent_hits else "not_covered"
            target_gap = None if patent_hits else "主题查询未命中任何专利文献"
        target_basis = [d["doc_id"] for d in patent_hits]

        if q_families:
            fam_facet = _facet("partial", [f["family_id"] for f in q_families],
                               "同族仅本地共享优先权证据，扩展族需外部登记数据，本地不可证")
        else:
            fam_facet = _facet("not_covered", [],
                               "本地未见共享优先权证据；未接外部族数据" if patent_hits else "无专利命中，同族核验不适用")

        if technical_hits:
            tech_facet = _facet("covered", [d["doc_id"] for d in technical_hits], None)
        elif any(d["document_type"] == "technical" for d in documents):
            tech_facet = _facet("partial", [],
                                "语料含技术文献但本查询未命中（号码查询不检索技术文献）" if is_number
                                else "主题词或分类号未命中语料中的技术文献")
        else:
            tech_facet = _facet("not_covered", [], "本地语料无技术文献")

        if patent_hits:
            missing_status = [d["doc_id"] for d in patent_hits if d["doc_id"] not in official_docs]
            missing_claims = [d["doc_id"] for d in patent_hits if not claims_by_doc.get(d["doc_id"])]
            if not missing_status and not missing_claims:
                scope_facet = _facet("covered", [d["doc_id"] for d in patent_hits], None)
            else:
                gaps = []
                if missing_status:
                    gaps.append("缺官方登记摘录: " + ",".join(missing_status))
                if missing_claims:
                    gaps.append("缺可定位权项文本: " + ",".join(missing_claims))
                scope_facet = _facet("partial", [d["doc_id"] for d in patent_hits], "; ".join(gaps))
        else:
            scope_facet = _facet("not_covered", [], "无专利命中，状态与范围核验不适用")

        if restricted:
            access_facet = _facet("partial", sorted(red_sources)[:5],
                                  "红标来源已降级展示，原文不对外展示")
        else:
            access_facet = _facet("covered", ["authorization[]"], None)

        coverage.append({
            "query_id": qid,
            "target_patent": _facet(target_status, target_basis, target_gap),
            "family": fam_facet,
            "technical_literature": tech_facet,
            "legal_status_and_scope": scope_facet,
            "access_limits": access_facet,
        })

        # ---- grade ----
        unreadable = bool(records) and all(r.get("record_kind") == "unreadable" for r in records)
        q_conflicts = [c for c in number_conflicts
                       if any(c.get("raw") in [n.get("raw") for n in d.get("numbers") or []]
                              for d in hit_docs)]
        all_covered = all(coverage[-1][f]["status"] == "covered" for f in FACETS)
        if not hits or unreadable or (is_number and not q.get("numbers")):
            grade = "C_不可用于决策"
        elif (patent_hits or not is_number) and not q_conflicts and official_avail == len(patent_hits) \
                and patent_hits and claims_avail >= len(patent_hits) and all_covered:
            grade = "A_可核对"
        elif hits:
            grade = "B_线索级"
        else:
            grade = "C_不可用于决策"

        # ---- conclusion (<=3 sentences, facts numbers + doc_ids only) ----
        s1 = (f"本地语料 {facts['records_considered']} 条记录中，本查询命中 {facts['documents_matched']} 篇文献"
              f"（{facts['patent_hits']} 件专利、{facts['technical_hits']} 篇技术文献），"
              f"另有 {facts['excluded']} 条记录未进入本查询候选。")
        if patent_hits:
            ids = "、".join(d["doc_id"] for d in patent_hits[:3])
            status_part = ("现势法律状态有官方登记摘录" if official_avail == len(patent_hits)
                           else "现势法律状态无官方登记摘录")
            if claims_avail == 0:
                claim_part = "权利要求未见可定位文本"
            elif claims_avail < len(patent_hits):
                claim_part = "权利要求仅部分文献可定位"
            else:
                n_ver = len({c["version_id"] for d in patent_hits for c in claims_by_doc.get(d["doc_id"], [])})
                claim_part = f"权利要求 {n_ver} 个版本可定位"
            s2 = f"目标文献 {ids} 的{status_part}，{claim_part}。"
        else:
            s2 = "本查询未命中专利文献，法律状态与权项核验不适用。"
        if grade.startswith("A"):
            s3 = "该结果可在标注口径内用于研发决策参考。"
        elif grade.startswith("B"):
            s3 = "该结果可用于技术主题线索，不能用于有效性或范围判断。"
        else:
            s3 = "该结果不可用于决策，需补充材料后重查。"
        conclusion = s1 + s2 + s3

        # ---- cannot_support ----
        cannot: list[dict[str, Any]] = []
        if patent_hits and official_avail < len(patent_hits):
            cannot.append({
                "claim": "现势法律状态",
                "why": "本地材料缺少官方登记摘录，转载页与号码形态都不能替代登记核验",
                "missing": "官方登记簿摘录（USPTO Patent Center / EPO Register）及查询日期",
            })
        if patent_hits:
            cannot.append({
                "claim": "扩展同族",
                "why": "同族归并只用了本地共享优先权证据，未接入外部族数据",
                "missing": "DocDB/INPADOC 扩展族数据",
            })
        if patent_hits and (claims_avail < len(patent_hits)
                            or any(d["doc_id"] in single_version_docs for d in patent_hits)):
            cannot.append({
                "claim": "权利要求范围",
                "why": "权项文本缺失或仅有单一版本，授权文本与公开文本的措辞差异无法完整核对",
                "missing": "授权公告全文权利要求书（含全部版本）",
            })
        cannot.append({
            "claim": "侵权/自由实施（FTO）判断",
            "why": "课题边界排除此类法律判断，本地语料也不含被控实施行为的全部技术特征比对事实",
            "missing": "实施行为证据、官方授权公告全文、专业法律意见",
        })
        cannot.append({
            "claim": "专利价值评估",
            "why": "课题不做价值评估，本地语料缺少市场、实施与许可数据",
            "missing": "市场与许可数据、评估模型",
        })

        # ---- next_checks: same source as review_queue ----
        next_checks = []
        for item in review_queue:
            covers = item.get("covers") or []
            if any(c.split(":")[0] in set(hit_ids) for c in covers):
                next_checks.append({
                    "action": item["action"],
                    "target": item.get("where"),
                    "covers": covers,
                })

        answers.append({
            "query_id": qid,
            "question": q.get("query"),
            "facts": facts,
            "conclusion_grade": grade,
            "conclusion": conclusion,
            "cannot_support": cannot,
            "next_checks": next_checks,
            "_hit_doc_ids": hit_ids,
        })

    guards = run_guards(answers, official_docs)
    for ans in answers:
        ans.pop("_hit_doc_ids", None)
    return {"answers": answers, "coverage_matrix": coverage, "guards": guards}
