#!/usr/bin/env python3
"""Assemble the final result.json: candidates, ranking rules, counts, summary,
review queue, and the contrast block.  Everything is derived from code output;
nothing is filled with invented values.
"""

from __future__ import annotations

import json
from typing import Any

from normalize import (
    ABSTRACT_KEYS,
    AUTHOR_KEYS,
    DOI_KEYS,
    TITLE_KEYS,
    TYPE_KEYS,
    VENUE_KEYS,
    YEAR_KEYS,
    record_field,
    text_of,
)
from tier import compose_one_line


def doc_id(rec: dict[str, Any], index: int) -> str:
    for key in ("id", "record_id", "uid", "local_id", "paper_id", "citation_id", "编号"):
        val = rec.get(key)
        if val not in (None, ""):
            return str(val)
    doi = text_of(rec, *DOI_KEYS).strip()
    if doi:
        return f"doi-{doi[:64]}"
    title = text_of(rec, *TITLE_KEYS).strip()
    if title:
        return f"doc-{index:02d}"
    return f"record-{index:02d}"


def build_candidate(
    rec: dict[str, Any],
    match_res: dict[str, Any],
    tier_info: dict[str, Any],
    score_res: dict[str, Any],
    profile: dict[str, Any],
    assignment: dict[str, Any] | None,
    stability: str,
    flags: list[str],
    rel_loc: str,
) -> dict[str, Any]:
    title = text_of(rec, *TITLE_KEYS)
    authors_raw = record_field(rec, *AUTHOR_KEYS)
    year_raw = record_field(rec, *YEAR_KEYS)
    venue = record_field(rec, *VENUE_KEYS)
    doi = text_of(rec, *DOI_KEYS).strip() or None
    doc_type = record_field(rec, *TYPE_KEYS)
    metadata: dict[str, Any] = {
        "authors": authors_raw if authors_raw is not None else None,
        "year": year_raw if year_raw is not None else None,
        "venue": venue if venue is not None else None,
        "doi": doi,
        "document_type": doc_type if doc_type is not None else None,
    }
    score_parts = {k: v for k, v in score_res["score_parts"].items() if not k.startswith("_")}
    hits_out = []
    for h in match_res["hits"]:
        hits_out.append(
            {
                "id": h["id"],
                "facet": h.get("facet"),
                "state": h["state"],
                "polarity": h["polarity"],
                "quote": h.get("quote"),
                "locator": h.get("locator"),
                "quote_verified": h.get("quote_verified"),
                "strength": h.get("strength"),
                "title_only": h.get("title_only", False),
            }
        )
    reason = tier_info["reason"]
    one_line = compose_one_line(match_res, tier_info, score_res["score"])
    candidate = {
        "doc_id": rec["_doc_id"],
        "title": title,
        "metadata": metadata,
        "metadata_source": f"{rel_loc}#{rec.get('_source_pointer') or '$'}",
        "profile": profile,
        "decision": tier_info["decision"],
        "tier": tier_info["tier"],
        "relevance": tier_info["relevance"],
        "rank": None,
        "score": score_res["score"],
        "score_parts": score_parts,
        "criteria_hits": hits_out,
        "reason": reason,
        "one_line_reason": one_line,
        "confidence": tier_info["confidence"],
        "flags": sorted(set(flags)),
        "cluster_id": (assignment or {}).get("cluster_id"),
        "cluster_relation": (assignment or {}).get("relation"),
        "companion_of": None,
        "stability": stability,
        "exclusion_rule": tier_info.get("exclusion_rule"),
        "exclusion_quote": tier_info.get("exclusion_quote"),
        "exclusion_locator": tier_info.get("exclusion_locator"),
    }
    return candidate


def build_review_queue(
    bundles: list[dict[str, Any]],
    fragile_ids: list[str],
    unresolved_conflicts: list[dict[str, Any]],
    records: list[dict[str, Any]],
    core_k_effective: int,
    cut_tie: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    queue: list[dict[str, Any]] = []
    seen: set[str] = set()
    by_doc = {b["_rec"]["_doc_id"]: b for b in bundles}

    def add(doc_id: str, code: str, text: str, if_confirmed: str, minutes: float) -> None:
        if doc_id in seen:
            return
        seen.add(doc_id)
        res = by_doc[doc_id]["record_result"]
        rec = by_doc[doc_id]["_rec"]
        fields = res.get("missing_fields") or []
        field = "abstract" if "abstract" in fields else ("year" if "year" in fields else "title")
        loc = _queued_locator(rec)
        queue.append(
            {
                "doc_id": doc_id,
                "reason_code": code,
                "open_at": loc,
                "check": text,
                "if_confirmed": if_confirmed,
                "est_minutes": round(minutes, 2),
            }
        )

    for doc_id in fragile_ids:
        add(doc_id, "stability", "该条在四组扰动下分层或 core 归属翻转，请核对判据证据与权重是否恰当", by_doc[doc_id]["tier"], 2.0)
    for c in unresolved_conflicts:
        add(c["doc_id"], "conflict", "输入意见分歧未裁定，请人工按证据裁定", "E_pending", 2.0)
    for b in bundles:
        fields = b["record_result"].get("missing_fields") or []
        missing_ev = [f for f in fields if f in ("abstract", "year", "title")]
        if missing_ev:
            add(b["doc_id"], "missing_field", f"缺 {'/'.join(missing_ev)}：请补查字段后确认分层", "E_pending", 1.5)
    # borderline: within 3 points of the max score of the tier below
    from tier import TIER_ORDER

    tier_scores: dict[str, list[float]] = {}
    for b in bundles:
        if b["tier"] == "D_excluded":
            continue
        tier_scores.setdefault(b["tier"], []).append(b["score"])
    for b in bundles:
        if b["tier"] == "D_excluded":
            continue
        lower = None
        for t, order in TIER_ORDER.items():
            if order > TIER_ORDER[b["tier"]] and t in tier_scores and tier_scores[t]:
                lower = max(tier_scores[t])
                break
        if lower is not None and b["score"] - lower <= 3.0:
            add(b["doc_id"], "borderline", f"得分距下一层最高分 ≤3（{lower:.1f}），请确认分层边界", b["tier"], 1.0)
    if cut_tie and core_k_effective:
        tie_boundary = _find_tie_boundary(bundles, core_k_effective)
        if tie_boundary:
            add(tie_boundary[0], "cut_tie", "core 切分处同分已全部纳入；请确认 k_effective 是否符合人工预期", "core", 0.5)

    queue.sort(key=lambda q: (q["reason_code"], q["doc_id"]))
    limit = max(3, int(round(0.15 * len(records))))
    effort = {
        "items": len(queue),
        "est_minutes": round(sum(q["est_minutes"] for q in queue), 2),
        "pct_of_records": round(len(queue) / len(records), 3) if records else 0,
        "target_limit": limit,
        "under_limit": len(queue) <= limit,
    }
    return queue, effort


def _find_tie_boundary(bundles: list[dict[str, Any]], k_effective: int) -> list[str]:
    """doc_ids at the core boundary (rank == k_effective shared tie block)."""
    ids = [b["doc_id"] for b in bundles if b["rank"] == k_effective]
    return sorted(ids)


def _queued_locator(rec: dict[str, Any]) -> str:
    source = str(rec.get("_source_path") or "")
    pointer = rec.get("_source_pointer") or "$"
    if pointer.startswith("line[") or pointer.startswith("csv_row["):
        return f"{source}#{pointer}"
    return f"{source}#{pointer}.abstract" if (rec.get("_abstract") or "").strip() else f"{source}#{pointer}.title"


def _existing_answer_note(case: dict[str, Any]) -> list[str]:
    notes: list[str] = []
    blob = json.dumps(case, ensure_ascii=False)
    for key in ("gold_label", "gold_decision", "expected_decision", "expected_rank", "official_rank", "whiteboard", "answer", "gold"):
        if key in blob:
            notes.append(f"input contains {key} field; it was ignored (not used as an answer)")
    return notes


def build_summary(candidates: list[dict[str, Any]], criteria: list[dict[str, Any]], quote_stats: dict[str, int], clusters: list[dict[str, Any]], stability: dict[str, Any], queue: list[dict[str, Any]], core_k: int, records_total: int) -> dict[str, Any]:
    count = lambda t: sum(1 for c in candidates if c["tier"] == t)
    with_abs = sum(1 for c in candidates if (c.get("profile") or {}).get("profile_completeness", 0) > 0 and c.get("criteria_hits"))
    has_abs_field = sum(1 for c in candidates if _candidate_has_abstract(c))
    return {
        "records_total": records_total,
        "with_abstract": has_abs_field,
        "without_abstract": records_total - has_abs_field,
        "criteria_total": len(criteria),
        "criteria_required": sum(1 for c in criteria if c.get("required")),
        "core": count("A_core"),
        "method": count("B_method"),
        "context": count("C_context"),
        "pending": count("E_pending"),
        "excluded": count("D_excluded"),
        "title_traps": sum(1 for c in candidates if "title_trap" in c.get("flags", [])),
        "quotes_checked": quote_stats["checked"],
        "quotes_failed": quote_stats["failed"],
        "clusters": len(clusters),
        "companions": sum(1 for c in clusters if c["relation"] == "companion"),
        "conflicts": 0,
        "fragile": stability.get("fragile", 0),
        "queue_items": len(queue),
        "core_k": core_k,
    }


def _candidate_has_abstract(c: dict[str, Any]) -> bool:
    hit_locs = [h.get("locator") or "" for h in c.get("criteria_hits", [])]
    return any(".abstract" in loc for loc in hit_locs) or bool((c.get("profile") or {}).get("intervention", {}).get("evidence"))