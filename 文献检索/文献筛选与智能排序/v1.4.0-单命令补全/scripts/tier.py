#!/usr/bin/env python3
"""Five-tier assignment with hard gates.

Order of evaluation is fixed and documented in docs/CODEBOOK.md:
  D_excluded -> E_pending (conflict/unresolved/unknown) -> A_core ->
  B_method -> C_context -> E_pending (fallback).

Exclusion requires an E-class criterion match (positive polarity) or a
hard=true scope criterion with a profile-proven mismatch.  Nothing else
excludes: out-of-scope without an exclusion criterion is demoted, not removed.
"""

from __future__ import annotations

from typing import Any

TIER_ORDER = {"A_core": 0, "B_method": 1, "C_context": 2, "E_pending": 3, "D_excluded": 4}

DECISION_MAP = {"A_core": "keep", "B_method": "keep", "C_context": "keep", "E_pending": "pending", "D_excluded": "exclude"}
RELEVANCE_MAP = {"A_core": "direct", "B_method": "indirect", "C_context": "background", "E_pending": "unknown", "D_excluded": "irrelevant"}


def _required_hits(hits: list[dict[str, Any]], required_ids: set[str]) -> list[dict[str, Any]]:
    return [h for h in hits if h["id"] in required_ids]


def assign_tier(
    record_result: dict[str, Any],
    criteria: list[dict[str, Any]],
    profile: dict[str, Any],
    question_type: str,
    unresolved_conflict: bool,
    no_criteria: bool,
) -> dict[str, Any]:
    hits = record_result["hits"]
    required_ids = {c["id"] for c in criteria if c.get("required") and c.get("type") == "include"}
    req_hits = _required_hits(hits, required_ids)
    strong = sum(1 for h in hits if h.get("state") == "match" and h.get("strength") == "strong" and h.get("quote_verified"))
    verified_quotes = sum(1 for h in hits if h.get("quote_verified"))
    title_traps = record_result.get("title_traps") or []
    trap = bool(title_traps)
    pop_obj_mismatch = any(h.get("state") == "mismatch" for h in req_hits if h.get("facet") in ("population", "object"))
    strong_intervention = any(
        h.get("state") == "match" and h.get("strength") == "strong" and h.get("quote_verified") and h.get("facet") in ("intervention", "method")
        for h in hits
    )
    design = (profile.get("design") or {}).get("value")
    completeness = profile.get("profile_completeness", 0)

    # ---- D: exclusion ----
    excl_hits = [
        h
        for h in hits
        if h.get("type") == "exclude" and h.get("state") == "match" and h.get("polarity") == "positive"
    ]
    hard_scope = [
        h
        for h in hits
        if h.get("type") == "include" and h.get("hard") and h.get("facet") in ("population", "object") and h.get("state") == "mismatch"
    ]
    if excl_hits:
        ex = excl_hits[0]
        return _tier("D_excluded", ex["id"], ex.get("quote"), ex.get("locator"), record_result, profile, "E 类排除判据命中：" + ex["id"], 0.9)
    if hard_scope:
        hs = hard_scope[0]
        return _tier("D_excluded", "hard:" + hs["id"], hs.get("quote"), hs.get("locator"), record_result, profile, "硬范围判据明确不符：" + hs["id"], 0.85)

    if no_criteria:
        return _tier("E_pending", None, None, None, record_result, profile, "输入未提供任何可执行判据，无法按判据分层", 0.5)

    # ---- unresolved conflict ----
    if unresolved_conflict:
        return _tier("E_pending", None, None, None, record_result, profile, "输入意见冲突未裁定，升级人工复核", 0.5)

    # ---- unknown required criterion ----
    if any(h.get("state") == "unknown" for h in req_hits):
        missing = [h["id"] for h in req_hits if h.get("state") == "unknown"]
        return _tier("E_pending", None, None, None, record_result, profile, "必需判据证据不足：" + ",".join(missing), 0.55)

    # completeness zero -> cannot place (only title, no abstract, no type)
    if completeness <= 0:
        return _tier("E_pending", None, None, None, record_result, profile, "画像槽全部缺失（仅有标题或无可判文本），进入待定", 0.5)

    # ---- A: core evidence ----
    all_match = bool(req_hits) and all(h.get("state") == "match" for h in req_hits)
    if all_match and strong >= 1 and not trap:
        return _tier("A_core", None, None, None, record_result, profile, "全部必需判据命中且摘要强证据存在", _confidence(record_result, strong, verified_quotes, 1.0))

    # ---- B: method reference ----
    if trap and strong_intervention:
        return _tier("B_method", None, None, None, record_result, profile, "标题陷阱（" + ",".join(t["criterion"] for t in title_traps) + "），摘要仅证实方法/干预", 0.7)
    if strong_intervention and pop_obj_mismatch:
        return _tier("B_method", None, None, None, record_result, profile, "干预/方法命中但人群/对象不符，作方法参考", 0.7)
    if strong_intervention and not all_match:
        return _tier("B_method", None, None, None, record_result, profile, "干预/方法命中，其余必需判据未全命中", 0.68)

    # ---- title trap with population/object mismatch (待定, per codebook) ----
    if trap and pop_obj_mismatch:
        return _tier("E_pending", None, None, None, record_result, profile, "标题陷阱且摘要反证人群/对象不符，待人工裁定", 0.6)

    # ---- C: context / background ----
    if design == "review" and question_type == "original":
        return _tier("C_context", None, None, None, record_result, profile, "问题要原始研究，本文为综述，降为背景资料", 0.65)
    matched_any_required = any(h.get("state") == "match" for h in req_hits)
    if not matched_any_required:
        return _tier("C_context", None, None, None, record_result, profile, "无必需判据命中，仅背景/结局邻近相关", 0.55)

    # ---- fallback ----
    return _tier("E_pending", None, None, None, record_result, profile, "判据状态组合未落入上述分层，进入待定", 0.55)


def _confidence(record_result: dict[str, Any], strong: int, verified: int, cap: float) -> float:
    val = 0.55 + 0.25 * min(1, strong / 2) + 0.15 * min(1, verified / 4)
    return round(min(cap, val), 2)


def _tier(
    tier: str,
    exclusion_rule: str | None,
    exclusion_quote: str | None,
    exclusion_locator: str | None,
    record_result: dict[str, Any],
    profile: dict[str, Any],
    reason: str,
    confidence: float,
) -> dict[str, Any]:
    return {
        "tier": tier,
        "decision": DECISION_MAP[tier],
        "relevance": RELEVANCE_MAP[tier],
        "exclusion_rule": exclusion_rule,
        "exclusion_quote": exclusion_quote,
        "exclusion_locator": exclusion_locator,
        "reason": reason,
        "confidence": round(confidence, 2),
    }


def compose_one_line(record_result: dict[str, Any], tier_info: dict[str, Any], score: float) -> str:
    hits = record_result["hits"]
    matched = [h["id"] for h in hits if h.get("state") == "match"]
    mismatched = [h["id"] for h in hits if h.get("state") == "mismatch"]
    unknown = [h["id"] for h in hits if h.get("state") == "unknown"]
    parts: list[str] = []
    if matched:
        parts.append("命中 " + ",".join(matched[:6]))
    if mismatched:
        parts.append("违反 " + ",".join(mismatched[:4]))
    if unknown:
        parts.append("证据不足 " + ",".join(unknown[:4]))
    if tier_info.get("exclusion_rule"):
        parts.append("排除依据 " + tier_info["exclusion_rule"])
    reason = "; ".join(parts) if parts else "无判据证据"
    return f"{reason}（{tier_info['tier']}，{score:.1f} 分）"