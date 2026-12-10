#!/usr/bin/env python3
"""Layer-first ranking, decomposable score, k / core set, and tie handling.

Score = 100 * (0.45*coverage + 0.25*evidence + 0.15*design + 0.10*recency + 0.05*metadata).
Score only orders within a tier; a low A_core always precedes a high B_method.
"""

from __future__ import annotations

from typing import Any

from normalize import doi_valid, year_of  # noqa: F401  (re-exported helpers)

FACET_WEIGHTS = {"population": 3, "object": 3, "intervention": 3, "method": 3, "study_type": 2, "outcome": 2, "time": 1, "context": 1}

BASE_WEIGHTS = {"coverage": 0.45, "evidence": 0.25, "design": 0.15, "recency": 0.10, "metadata": 0.05}
STABILITY_VARIANTS = {
    "V1": {"coverage": 0.55, "evidence": 0.20, "design": 0.15, "recency": 0.05, "metadata": 0.05},
    "V3": None,  # recency zeroed, others renormalized
}


def compute_score(
    record_result: dict[str, Any],
    criteria: list[dict[str, Any]],
    profile: dict[str, Any],
    year_window: tuple[int | None, int | None],
    question_type: str,
    metadata: dict[str, Any] | None = None,
    weights: dict[str, float] | None = None,
    unknown_value: float = 0.35,
) -> dict[str, Any]:
    if weights is None:
        weights = BASE_WEIGHTS
    hits = record_result["hits"]
    required = [c for c in criteria if c.get("required") and c.get("type") == "include"]

    # coverage over required criteria
    total_w = 0.0
    acc = 0.0
    for c in required:
        w = FACET_WEIGHTS.get(c.get("facet"), 1)
        total_w += w
        state = "unknown"
        for h in hits:
            if h["id"] == c["id"]:
                state = h["state"]
                break
        if state == "match":
            acc += 1.0 * w
        elif state == "unknown":
            acc += unknown_value * w
        # mismatch -> 0
    coverage = round(acc / total_w, 3) if total_w else 0.0

    strong = sum(1 for h in hits if h.get("state") == "match" and h.get("strength") == "strong" and h.get("quote_verified"))
    any_verified = any(h.get("quote_verified") for h in hits)
    evidence = round(min(1.0, strong / 3) * 0.7 + (0.3 if any_verified else 0.0), 3)

    design = (profile.get("design") or {}).get("value", "unknown")
    from profile import design_score

    dscore = design_score(design, question_type)

    y0, y1 = year_window
    year = profile.get("year")
    if y0 is not None and y1 is not None and y1 > y0:
        if year is None:
            recency = 0.0
        else:
            recency = round(max(0.0, min(1.0, (year - y0) / (y1 - y0))), 3)
    else:
        recency = 0.5

    meta = metadata or {}
    meta_score = sum(
        [
            0.25 if doi_valid(meta.get("doi")) else 0.0,
            0.25 if meta.get("year") is not None else 0.0,
            0.25 if (meta.get("venue") or "").strip() else 0.0,
            0.25 if (meta.get("authors")) else 0.0,
        ]
    )

    parts = {
        "coverage": coverage,
        "evidence": evidence,
        "design": round(dscore, 3),
        "recency": recency,
        "metadata": round(meta_score, 3),
    }
    wsum = sum(weights.values())
    score = 100.0 * sum(weights[k] * parts[k] for k in parts) / (wsum if wsum else 1.0)
    parts["_weights"] = dict(weights)
    return {"score": round(score, 2), "score_parts": parts}


def choose_k(case: dict[str, Any], non_excluded_count: int) -> int:
    for key in ("k", "top_k", "expected_top_k", "core_size"):
        val = case.get(key)
        if isinstance(val, (int, float)) and val > 0:
            return int(val)
    return min(10, max(0, non_excluded_count))


def rank_docs(
    docs: list[dict[str, Any]],
    k: int | None = None,
) -> dict[str, Any]:
    """docs: list of {doc_id, tier, score, score_parts, strong_count, design_val, year, one_line_reason, decision, ...}."""
    from tier import TIER_ORDER

    def sort_key(d: dict[str, Any]) -> tuple[Any, ...]:
        return (
            TIER_ORDER.get(d["tier"], 9),
            -d["score"],
            -d.get("strong_count", 0),
            -d.get("design_num", 0.0),
            -(d.get("year") if d.get("year") is not None else 0),
            d["doc_id"],
        )

    ordered = sorted(docs, key=sort_key)
    ranked: list[dict[str, Any]] = []
    rank_counter = 0
    for d in ordered:
        if d["tier"] == "D_excluded":
            d["rank"] = None
        else:
            rank_counter += 1
            d["rank"] = rank_counter
        ranked.append(d)

    if k is None:
        k = min(10, rank_counter)
    # core set: top-k non-excluded records that carry evidence-backed tiers
    # (A/B).  E_pending records keep their rank and stay in the ranked list and
    # review queue, but they do not occupy a core slot: the core set is the
    # priority list a user actually reads.  Contract: len(core_set) <= k.
    eligible = [d for d in ranked if d["rank"] is not None]
    evidentiary = [d for d in eligible if d["tier"] in ("A_core", "B_method")]
    k_effective = min(k, len(evidentiary))
    cut_splits_tie = False
    core: list[dict[str, Any]] = []
    for i, d in enumerate(evidentiary):
        if i < k_effective:
            core.append(d)
            continue
        # extend if tied with the last included one
        prev = evidentiary[k_effective - 1]
        if (d["tier"], d["score"]) == (prev["tier"], prev["score"]):
            core.append(d)
            k_effective = i + 1
            cut_splits_tie = True
            continue
        break
    core_set = [
        {
            "rank": d["rank"],
            "doc_id": d["doc_id"],
            "tier": d["tier"],
            "score": d["score"],
            "one_line_reason": d.get("one_line_reason"),
        }
        for d in core
    ]

    # tie groups
    tie_groups: list[dict[str, Any]] = []
    i = 0
    while i < len(eligible):
        j = i
        while j + 1 < len(eligible) and (eligible[j + 1]["tier"], eligible[j + 1]["score"]) == (eligible[i]["tier"], eligible[i]["score"]):
            j += 1
        if j > i:
            group = eligible[i : j + 1]
            tie_groups.append(
                {
                    "members": [g["doc_id"] for g in group],
                    "score": eligible[i]["score"],
                    "tier": eligible[i]["tier"],
                    "final_order": [g["doc_id"] for g in sorted(group, key=sort_key)],
                    "cut_position": (group[0]["rank"], group[-1]["rank"]),
                }
            )
        i = j + 1

    ranking_rules = {
        "k": k,
        "k_effective": k_effective,
        "core_rule": "core_set = top-k records whose tier is evidence-backed (A_core/B_method); E_pending keeps its rank in `ranked` and in the review queue but never occupies a core slot; boundary ties grow k_effective",
        "formula": "score=100*(0.45*coverage+0.25*evidence+0.15*design+0.10*recency+0.05*metadata); order=tier(A>B>C>E>D), then score desc, strong desc, design desc, year desc, doc_id asc",
        "weights": dict(BASE_WEIGHTS),
        "tie_policy": "same (tier,score): strong verified quotes desc, design desc, year desc, doc_id asc; core-boundary ties all included with k_effective grown",
        "cut_splits_tie": cut_splits_tie,
    }
    return {
        "ranked": ranked,
        "core_set": core_set,
        "ranking_rules": ranking_rules,
        "tie_groups": tie_groups,
        "k_effective": k_effective,
    }


def jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    return round(len(sa & sb) / len(sa | sb), 3)