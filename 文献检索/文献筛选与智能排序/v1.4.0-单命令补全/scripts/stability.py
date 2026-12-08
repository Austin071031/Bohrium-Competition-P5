#!/usr/bin/env python3
"""Stability audit: four weight/evidence perturbations, tier+core recomputed.

V1: coverage 0.55 / evidence 0.20 / design 0.15 / recency 0.05 / metadata 0.05
V2: title evidence only (abstract-derived matches disabled)
V3: recency weight zeroed (others renormalized)
V4: unknown scores 0 (strict mode)

Any tier change or core entry/exit marks the record fragile and it enters the
review queue.  This is the computable answer to "would the order survive a
different candidate batch / weight choice".
"""

from __future__ import annotations

from typing import Any

from rank import BASE_WEIGHTS, compute_score
from tier import TIER_ORDER, assign_tier


def _renormalize(w: dict[str, float]) -> dict[str, float]:
    total = sum(w.values())
    return {k: round(v / total, 6) for k, v in w.items()}


def run_stability(
    doc_bundles: list[dict[str, Any]],
    criteria: list[dict[str, Any]],
    question_type: str,
    year_window: tuple[int | None, int | None],
    core_k: int,
) -> dict[str, Any]:
    variants = ["V1", "V2", "V3", "V4"]
    v1_weights = _renormalize({"coverage": 0.55, "evidence": 0.20, "design": 0.15, "recency": 0.05, "metadata": 0.05})
    v3_weights = _renormalize(
        {"coverage": BASE_WEIGHTS["coverage"], "evidence": BASE_WEIGHTS["evidence"], "design": BASE_WEIGHTS["design"], "recency": 0.0, "metadata": BASE_WEIGHTS["metadata"]}
    )

    variant_scores: dict[str, dict[str, float]] = {v: {} for v in variants}
    variant_tiers: dict[str, str] = {}

    for d in doc_bundles:
        base_res = d["record_result"]
        base_kwargs = (criteria, d["profile"], year_window, question_type, d.get("meta"))
        variant_scores["V1"][d["doc_id"]] = compute_score(base_res, *base_kwargs, weights=v1_weights, unknown_value=0.35)["score"]
        variant_scores["V3"][d["doc_id"]] = compute_score(base_res, *base_kwargs, weights=v3_weights, unknown_value=0.35)["score"]
        variant_scores["V4"][d["doc_id"]] = compute_score(base_res, *base_kwargs, weights=BASE_WEIGHTS, unknown_value=0.0)["score"]

        v2_res = _strip_abstract_evidence(base_res)
        v2_tier = assign_tier(v2_res, criteria, d["profile"], question_type, d["unresolved_conflict"], d["no_criteria"])["tier"]
        variant_tiers[d["doc_id"]] = v2_tier
        variant_scores["V2"][d["doc_id"]] = compute_score(v2_res, *base_kwargs, weights=BASE_WEIGHTS, unknown_value=0.35)["score"]

    def make_rank(score_map: dict[str, float], tier_map: dict[str, str]) -> dict[str, int]:
        rows = []
        for d in doc_bundles:
            tier = tier_map.get(d["doc_id"], d["tier"])
            if tier == "D_excluded":
                continue
            rows.append((d["doc_id"], tier, score_map[d["doc_id"]]))
        rows.sort(key=lambda r: (TIER_ORDER.get(r[1], 9), -r[2], r[0]))
        return {doc_id: i + 1 for i, (doc_id, _, _) in enumerate(rows)}

    base_rank = make_rank({d["doc_id"]: d["score"] for d in doc_bundles}, {})
    variant_ranks: dict[str, dict[str, int]] = {}
    for v in variants:
        tier_map = variant_tiers if v == "V2" else {}
        variant_ranks[v] = make_rank(variant_scores[v], tier_map)

    by_doc: list[dict[str, Any]] = []
    fragile_ids: list[str] = []
    checked = 0

    for d in doc_bundles:
        flips: list[dict[str, Any]] = []
        for v in variants:
            checked += 1
            v_tier = variant_tiers.get(d["doc_id"], d["tier"]) if v == "V2" else d["tier"]
            if v_tier != d["tier"]:
                flips.append({"variant": v, "from": d["tier"], "to": v_tier, "reason": "tier changed under variant"})
            base_in_core = d["rank"] is not None and d["rank"] <= core_k
            v_rank = variant_ranks[v].get(d["doc_id"])
            in_core_v = v_rank is not None and v_rank <= core_k
            if in_core_v != base_in_core:
                flips.append(
                    {
                        "variant": v,
                        "from": "core" if base_in_core else "outside_core",
                        "to": "outside_core" if base_in_core else "core",
                        "reason": "core set membership changed under variant",
                    }
                )
        stability = "fragile" if flips else "stable"
        if flips:
            fragile_ids.append(d["doc_id"])
        by_doc.append(
            {
                "doc_id": d["doc_id"],
                "tier": d["tier"],
                "stability": stability,
                "flips": flips,
                "variant_scores": {v: variant_scores[v][d["doc_id"]] for v in variants},
            }
        )

    by_doc.sort(key=lambda x: x["doc_id"])
    return {
        "variants": variants,
        "checked": checked,
        "fragile": len(fragile_ids),
        "by_doc": by_doc,
        "fragile_doc_ids": sorted(fragile_ids),
    }


def _strip_abstract_evidence(record_result: dict[str, Any]) -> dict[str, Any]:
    """V2: title-evidence-only for the screening-critical facets.

    Abstract-derived matches are disabled for population / object /
    study_type (the facets where the "title keyword vs actual content"
    instability lives).  Intervention/outcome/context evidence stays, so a
    record whose screening-critical claims exist only in the abstract
    flips to pending — exactly the mechanism the challenge names.  See
    docs/METHOD.md for the rationale.
    """
    critical = {"population", "object", "study_type"}
    hits = []
    for h in record_result["hits"]:
        nh = dict(h)
        if h.get("facet") in critical and h.get("locator") and ".abstract" in h["locator"] and h.get("state") in ("match", "mismatch"):
            nh["state"] = "unknown"
            nh["polarity"] = "none"
            nh["strength"] = None
        hits.append(nh)
    out = dict(record_result)
    out["hits"] = hits
    return out