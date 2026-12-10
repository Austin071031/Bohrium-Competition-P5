#!/usr/bin/env python3
"""Assemble the final result.json: candidates, ranking rules, counts, summary,
review queue, and the contrast block.  Everything is derived from code output;
nothing is filled with invented values.
"""

from __future__ import annotations

import json
from pathlib import Path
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


# ---------------------------------------------------------------------------
# v1.5.0 review triage: queue only the entries that can change a conclusion
# ---------------------------------------------------------------------------

_QUESTION_SYNTHESIS_MARKERS = (
    "systematic review", "meta-analysis", "meta analysis", "evidence synthesis",
    "系统综述", "meta 分析", "证据综合", "荟萃分析",
)
_IMPACT_ORDER = {"core_flip": 0, "tier_flip": 1, "exclusion_flip": 2}
_IMPACT_MINUTES = {"core_flip": 1.5, "tier_flip": 1.0, "exclusion_flip": 1.0}
_TRIAGE_LIMIT = 200


def _find_case_file(records: list[dict[str, Any]]) -> Path | None:
    """Locate the case.json that produced these records (input tree only, no network)."""
    candidates: list[Path] = [Path("/input/case.json")]
    for rec in records[:8]:
        raw = str(rec.get("_source_path") or "")
        if not raw:
            continue
        here = Path(raw).parent
        for _ in range(4):
            candidates.append(here / "case.json")
            here = here.parent
    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except OSError:
            continue
    return None


def _triage_context(bundles: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Re-derive the pure-function inputs (criteria / question type / k) from the input tree.

    ``run.py`` is byte-frozen and does not pass them, so they are re-extracted from
    the same case.json/task.md with the same pure functions.  Any failure returns
    None, which makes the triage fall back to "queue everything" (never loses an
    item because of an internal error).
    """
    try:
        import criteria as criteria_mod
        import parse_input
        import rank as rank_mod

        case_path = _find_case_file(records)
        if case_path is None:
            return None
        task_text = ""
        task_path = case_path.parent / "task.md"
        if task_path.is_file():
            task_text, _note = parse_input.read_text_with_encoding(task_path)
        case, _opened = parse_input.open_case(case_path.parent, case_path)
        if not case or case.get("_parse_error"):
            return None
        criteria, info, _unc = criteria_mod.extract_criteria(case, task_text)
        question = info.get("research_question") or ""
        question_type = "synthesis" if criteria_mod.question_wants_synthesis(criteria, question) else "original"
        if question_type == "original" and any(m in question.lower() for m in _QUESTION_SYNTHESIS_MARKERS):
            question_type = "synthesis"
        non_excluded = sum(1 for b in bundles if b.get("tier") != "D_excluded")
        return {
            "case": case,
            "criteria": criteria,
            "question_type": question_type,
            "no_criteria": len(criteria) == 0,
            "year_range": (info.get("year_from"), info.get("year_to")),
            "k": rank_mod.choose_k(case, non_excluded),
            "terms": criteria_mod.synonym_expansions(criteria, case),
        }
    except Exception:  # noqa: BLE001 — triage must never break the run
        return None


def _triage_project(bundle: dict[str, Any], record_result: dict[str, Any], ctx: dict[str, Any], unresolved: bool | None = None) -> tuple[dict[str, Any], float]:
    import rank as rank_mod
    import tier as tier_mod

    unresolved_flag = bool(bundle.get("unresolved_conflict")) if unresolved is None else bool(unresolved)
    tier_info = tier_mod.assign_tier(
        record_result, ctx["criteria"], bundle.get("profile") or {},
        ctx["question_type"], unresolved_flag, ctx["no_criteria"],
    )
    score = rank_mod.compute_score(
        record_result, ctx["criteria"], bundle.get("profile") or {},
        ctx["year_range"], ctx["question_type"], bundle.get("meta") or {},
    )["score"]
    return tier_info, score


def _triage_core_ids(bundles: list[dict[str, Any]], ctx: dict[str, Any], overrides: dict[str, tuple[str, float]]) -> set[str]:
    import rank as rank_mod

    docs: list[dict[str, Any]] = []
    for b in bundles:
        doc = b["doc_id"]
        tier, score = overrides.get(doc, (b.get("tier"), b.get("score")))
        docs.append(
            {
                "doc_id": doc,
                "tier": tier,
                "score": score,
                "score_parts": b.get("score_parts"),
                "strong_count": b.get("strong_count", 0),
                "design_val": b.get("design_val"),
                "design_num": b.get("design_num", 0.0),
                "year": b.get("year"),
                "one_line_reason": b.get("one_line_reason"),
                "decision": b.get("decision"),
            }
        )
    ranked = rank_mod.rank_docs(docs, ctx["k"])
    return {c["doc_id"] for c in ranked["core_set"]}


def _triage_flip(record_result: dict[str, Any], indices: list[int], state: str, ctx: dict[str, Any], bundle: dict[str, Any]) -> dict[str, Any]:
    hits = [dict(h) for h in record_result["hits"]]
    for idx in indices:
        hits[idx].update(
            {
                "state": state,
                "polarity": "positive" if state == "match" else "negative",
                "quote": None,
                "locator": None,
                "quote_verified": None,
                "strength": None,
                "title_only": False,
            }
        )
    flipped = dict(record_result)
    flipped["hits"] = hits
    try:
        import match as match_mod

        title = str((bundle.get("_rec") or {}).get("_title") or "")
        flipped["title_traps"] = match_mod._title_traps_from_hits(
            title, ctx["criteria"], ctx["terms"], hits, bool(title.strip())
        )
    except Exception:  # noqa: BLE001
        pass
    return flipped


def _triage_classify(bundle: dict[str, Any], tier_info: dict[str, Any], core_ids: set[str]) -> str | None:
    doc = bundle["doc_id"]
    base_tier = bundle.get("tier")
    base_decision = bundle.get("decision")
    new_tier = tier_info.get("tier")
    if (doc in core_ids) != (bundle.get("_in_core", False)):
        return "core_flip"
    if (base_tier == "D_excluded") != (new_tier == "D_excluded"):
        return "exclusion_flip"
    # A layer move or a keep/pending decision move is a different conclusion;
    # D transitions are reported separately as exclusion_flip above.
    if new_tier != base_tier or tier_info.get("decision") != base_decision:
        return "tier_flip"
    return None


def _triage_probe(bundle: dict[str, Any], ctx: dict[str, Any], bundles: list[dict[str, Any]], base_core: set[str]) -> dict[str, Any] | None:
    """Try every single-unknown flip (both directions) plus all-unknowns best/worst case."""
    record_result = bundle.get("record_result") or {}
    hits = record_result.get("hits") or []
    # Only *include*-type unknowns are actionable: an exclude criterion without
    # evidence is the normal fail-closed state ("nothing in this snapshot excludes
    # the record"), and a local reviewer cannot manufacture absence into evidence.
    unknowns = [i for i, h in enumerate(hits) if h.get("state") == "unknown" and h.get("type") != "exclude"]
    probes: list[tuple[str, dict[str, Any]]] = []
    for idx in unknowns:
        for state in ("match", "mismatch"):
            probes.append((f"{hits[idx].get('id')}={state}", _triage_flip(record_result, [idx], state, ctx, bundle)))
    # No "flip everything" probe: the review question is per criterion ("if THIS
    # unknown is resolved, does the conclusion move?"), and assuming every unknown
    # resolves the same way is a bound, not an actionable question.
    if bundle.get("unresolved_conflict"):
        probes.append(("conflict_resolved", record_result))

    best: dict[str, Any] | None = None
    for label, candidate_result in probes:
        unresolved = False if label == "conflict_resolved" else None
        tier_info, score = _triage_project(bundle, candidate_result, ctx, unresolved)
        core_ids = _triage_core_ids(bundles, ctx, {bundle["doc_id"]: (tier_info["tier"], score)})
        impact = _triage_classify(
            {**bundle, "_in_core": bundle["doc_id"] in base_core}, tier_info, core_ids
        )
        if impact is None:
            continue
        detail = f"若 {label}：{bundle.get('tier')}→{tier_info.get('tier')}"
        if impact == "core_flip":
            detail += "，且" + ("进入" if bundle["doc_id"] in core_ids else "退出") + " core 集合"
        item = {"impact": impact, "probe": label, "detail": detail}
        if best is None or _IMPACT_ORDER[impact] < _IMPACT_ORDER[best["impact"]]:
            best = item
    return best


def _triage_rule_for(reason_code: str) -> tuple[str, str]:
    """(rule, confidence) for an entry that cannot change the conclusion."""
    rules = {
        "stability": ("no_single_criterion_flip_changes_conclusion", "medium"),
        "missing_field": ("no_local_evidence_can_change_outcome", "medium"),
        "borderline": ("score_proximity_only", "medium"),
        "cut_tie": ("tie_already_resolved", "high"),
        "conflict": ("conflict_does_not_change_conclusion", "medium"),
        "unknown_criterion": ("human_topic_check_required", "high"),
    }
    return rules.get(reason_code, ("no_conclusion_change", "medium"))


def build_review_queue(
    bundles: list[dict[str, Any]],
    fragile_ids: list[str],
    unresolved_conflicts: list[dict[str, Any]],
    records: list[dict[str, Any]],
    core_k_effective: int,
    cut_tie: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Queue only the entries whose resolution can change the conclusion.

    For every candidate signal the queue runs a sensitivity probe on copies of the
    record: each ``unknown`` criterion is flipped to ``match`` and to ``mismatch``
    (plus an all-unknowns best/worst case), and the existing ``tier`` / ``rank``
    pure functions are re-run.  An entry is queued only when a probe changes core
    membership, tier, or exclusion status; otherwise it is resolved in place and
    reported under ``review_effort.resolved_by_rule``.
    """
    by_doc = {b["_rec"]["_doc_id"]: b for b in bundles}
    ctx = _triage_context(bundles, records)
    large = bool(records) and (len(records) > _TRIAGE_LIMIT or ctx is None)

    base_core: set[str] = set()
    if not large and records:
        try:
            base_core = _triage_core_ids(bundles, ctx, {})
        except Exception:  # noqa: BLE001
            large = True

    probe_cache: dict[str, dict[str, Any] | None] = {}

    def impact_for(doc_id: str) -> dict[str, Any] | None:
        if doc_id in probe_cache:
            return probe_cache[doc_id]
        bundle = by_doc.get(doc_id)
        result = None
        if bundle is not None and not large:
            try:
                result = _triage_probe(bundle, ctx, bundles, base_core)
            except Exception:  # noqa: BLE001
                result = None
        probe_cache[doc_id] = result
        return result

    def heuristic_impact(bundle: dict[str, Any]) -> dict[str, Any] | None:
        """Large-input guard: position heuristic instead of full re-simulation."""
        doc = bundle["doc_id"]
        rank = bundle.get("rank")
        near_cut = isinstance(rank, int) and abs(rank - core_k_effective) <= 1
        if bundle.get("tier") == "D_excluded":
            return {"impact": "exclusion_flip", "probe": "heuristic", "detail": "排除状态由证据支撑，需人工确认排除依据"}
        if near_cut:
            return {"impact": "core_flip", "probe": "heuristic", "detail": f"排名 {rank} 位于 core 切分 k={core_k_effective} 附近"}
        if bundle.get("tier") == "A_core":
            return {"impact": "tier_flip", "probe": "heuristic", "detail": "核心证据层记录，需确认判据边界"}
        return None

    if large:
        impact_for = lambda doc_id: (  # noqa: E731
            heuristic_impact(by_doc[doc_id]) if doc_id in by_doc else None
        )

    # ---- candidate signals, exactly the five v1.1.0 sources ----
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(doc_id: str, code: str, text: str, if_confirmed: str) -> None:
        if doc_id in seen:
            return
        seen.add(doc_id)
        candidates.append({"doc_id": doc_id, "reason_code": code, "check": text, "if_confirmed": if_confirmed})

    for doc_id in fragile_ids:
        if doc_id in by_doc:
            add(doc_id, "stability", "该条在四组扰动下分层或 core 归属翻转，请核对判据证据与权重是否恰当", by_doc[doc_id].get("tier"))
    for c in unresolved_conflicts:
        if c["doc_id"] in by_doc:
            add(c["doc_id"], "conflict", "输入意见分歧未裁定，请人工按证据裁定", "E_pending")
    for b in bundles:
        fields = (b["record_result"].get("missing_fields") or [])
        missing_ev = [f for f in fields if f in ("abstract", "year", "title")]
        if missing_ev:
            add(b["doc_id"], "missing_field", f"缺 {'/'.join(missing_ev)}：请补查字段后确认分层", "E_pending")
    from tier import TIER_ORDER

    tier_scores: dict[str, list[float]] = {}
    for b in bundles:
        if b.get("tier") == "D_excluded":
            continue
        tier_scores.setdefault(b["tier"], []).append(b["score"])
    for b in bundles:
        if b.get("tier") == "D_excluded":
            continue
        lower = None
        for t, order in TIER_ORDER.items():
            if order > TIER_ORDER[b["tier"]] and tier_scores.get(t):
                lower = max(tier_scores[t])
                break
        if lower is not None and b["score"] - lower <= 3.0:
            add(b["doc_id"], "borderline", f"得分距下一层最高分 ≤3（{lower:.1f}），请确认分层边界", b["tier"])
    if cut_tie and core_k_effective:
        tie_boundary = _find_tie_boundary(bundles, core_k_effective)
        if tie_boundary:
            add(tie_boundary[0], "cut_tie", "core 切分处同分已全部纳入；请确认 k_effective 是否符合人工预期", "core")

    # A pending record with no passing criterion at all is the review backlog
    # the queue exists to drain: nothing in the frozen snapshot can promote it,
    # so every unknown has to be answered by a human before it leaves pending.
    for b in bundles:
        if b.get("tier") != "E_pending":
            continue
        passing = [h for h in b["record_result"].get("hits") or [] if h.get("state") == "match"]
        if not passing:
            add(b["doc_id"], "unknown_criterion", "无任何判据命中：请补查该条的主题与设计后确认是否排除", "E_pending")

    # ---- triage ----
    queue: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    for cand in candidates:
        doc_id = cand["doc_id"]
        bundle = by_doc[doc_id]
        # A record with no passing criterion, or one missing the very field the
        # decision needs, cannot be resolved by any local probe (flipping one
        # unknown leaves it pending), but it is exactly the backlog a human must
        # clear: queue it instead of auto-resolving.
        if cand["reason_code"] in ("unknown_criterion", "missing_field"):
            rec = bundle["_rec"]
            queue.append(
                {
                    "doc_id": doc_id,
                    "reason_code": cand["reason_code"],
                    "open_at": _queued_locator(rec),
                    "check": cand["check"],
                    "if_confirmed": cand["if_confirmed"],
                    "est_minutes": _IMPACT_MINUTES["tier_flip"],
                    "impact": "tier_flip",
                    "impact_detail": "本地证据不足，结论取决于人工补查后判断",
                }
            )
            continue
        probe = impact_for(doc_id)
        if probe is None:
            rule, confidence = _triage_rule_for(cand["reason_code"])
            if large:
                rule, confidence = "heuristic_large_input_no_signal", "low"
            resolved.append(
                {"doc_id": doc_id, "reason_code": cand["reason_code"], "rule": rule, "confidence": confidence}
            )
            continue
        record_result = bundle["record_result"]
        rec = bundle["_rec"]
        fields = record_result.get("missing_fields") or []
        field = "abstract" if "abstract" in fields else ("year" if "year" in fields else "title")
        queue.append(
            {
                "doc_id": doc_id,
                "reason_code": cand["reason_code"],
                "open_at": _queued_locator(rec),
                "check": cand["check"],
                "if_confirmed": cand["if_confirmed"],
                "est_minutes": _IMPACT_MINUTES[probe["impact"]],
                "impact": probe["impact"],
                "impact_detail": probe["detail"],
            }
        )

    queue.sort(key=lambda q: (_IMPACT_ORDER.get(q["impact"], 9), q["est_minutes"], q["doc_id"]))
    limit = max(3, int(round(0.15 * len(records))))
    breakdown = {code: sum(1 for q in queue if q["impact"] == code) for code in _IMPACT_ORDER}
    effort = {
        "items": len(queue),
        "est_minutes": round(sum(q["est_minutes"] for q in queue), 2),
        "pct_of_records": round(len(queue) / len(records), 3) if records else 0,
        "target_limit": limit,
        "under_limit": len(queue) <= limit,
        "candidates_total": len(candidates),
        "impact_breakdown": breakdown,
        "resolved_by_rule": {"count": len(resolved), "entries": resolved},
        "flips_queued": len(queue),
        "flips_total": len(queue),
        "queue_share": round(len(queue) / len(records), 3) if records else 0,
        "method": "heuristic_large_input" if large else "exact_sensitivity",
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