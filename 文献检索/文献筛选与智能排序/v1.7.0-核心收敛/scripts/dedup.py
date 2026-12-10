#!/usr/bin/env python3
"""Version-family clustering: duplicate / preprint-published / variant / companion.

Four relations are handled separately; merging never drops members.  merged_count
feeds unique_studies; companion clusters merge nothing (merged_count=0).
"""

from __future__ import annotations

import re
from typing import Any

from normalize import (
    author_overlap,
    first_author_key,
    is_preprint_venue,
    norm_doi,
    title_key,
    title_similarity,
    year_of,
)

PREPRINT_LIKE = ("preprint", "arxiv", "biorxiv", "medrxiv", "ssrn", "research square")


def _shared_intervention(a: dict[str, Any], b: dict[str, Any]) -> bool:
    ia = set((a.get("_profile") or {}).get("intervention", {}).get("terms") or [])
    ib = set((b.get("_profile") or {}).get("intervention", {}).get("terms") or [])
    if not ia or not ib:
        return False
    norm = lambda t: t.lower().strip()
    na = {norm(t) for t in ia}
    nb = {norm(t) for t in ib}
    return bool(na & nb)


def _same_venue(a: dict[str, Any], b: dict[str, Any]) -> bool:
    va = str(a.get("_venue") or "").strip().lower()
    vb = str(b.get("_venue") or "").strip().lower()
    return bool(va and vb and (va == vb or va in vb or vb in va))


def trial_ids(rec: dict[str, Any]) -> set[str]:
    """Registry identifiers named in the text (NCT..., ISRCTN..., EudraCT...)."""
    blob = f"{rec.get('_abstract') or ''} {rec.get('_title') or ''}"
    return {m.upper() for m in re.findall(r"\b(NCT\d{8}|ISRCTN\d{8,}|EUCTR\d{4}-\d{6}-\d{2})\b", blob, re.I)}


_SECONDARY_MARKERS = (
    "secondary analysis", "post hoc", "post-hoc", "substudy", "sub-study",
    "subgroup analysis", "ancillary study", "secondary endpoint analysis",
)
_ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9]{2,}-[A-Za-z0-9]+\b")


def trial_acronyms(rec: dict[str, Any], title_only: bool = False) -> set[str]:
    """Trial/study acronyms as written (DAPA-HF, EMPEROR-Reduced).

    Requires an internal hyphen so generic caps ("HR", "CI", "USA") never qualify.
    """
    if title_only:
        blob = rec.get("_title") or ""
    else:
        blob = f"{rec.get('_title') or ''} {rec.get('_abstract') or ''}"
    return {m for m in _ACRONYM_RE.findall(blob)}


def _is_primary_design(rec: dict[str, Any]) -> bool:
    design = ((rec.get("_profile") or {}).get("design") or {}).get("value")
    return design in ("rct", "cohort", "case_control", "cross_sectional")


def _is_secondary_report(rec: dict[str, Any]) -> bool:
    blob = f"{rec.get('_title') or ''} {rec.get('_abstract') or ''}".lower()
    return any(m in blob for m in _SECONDARY_MARKERS) or bool(
        re.search(r"secondary\s+analysis", blob) or re.search(r"(post[- ]hoc|sub-?stud(y|ies))\s+analysis", blob)
    )


def pair_relation(a: dict[str, Any], b: dict[str, Any]) -> tuple[str, list[str]] | None:
    """Return (relation, basis) or None when unrelated."""
    doi_a = norm_doi(a.get("_doi"))
    doi_b = norm_doi(b.get("_doi"))
    if doi_a and doi_b and doi_a == doi_b:
        return "duplicate", ["same_doi"]
    # a shared registry id means linked reports of one and the same trial, even
    # when the author lists differ (a secondary analysis has its own authors)
    ta, tb = trial_ids(a), trial_ids(b)
    if ta and tb and (ta & tb):
        return "companion", ["shared_trial_id=" + ",".join(sorted(ta & tb))]
    # named-trial link: a secondary/substudy report of a trial carries the same
    # acronym as the primary trial. The primary side must be an RCT (so a cohort
    # policy study that merely names "EMPEROR-Reduced" never joins), the acronym
    # must be in the SECONDARY report's title, and exactly one side must declare
    # itself a secondary report.
    if _is_secondary_report(a) != _is_secondary_report(b):
        sec = a if _is_secondary_report(a) else b
        prim = b if sec is a else a
        if (prim.get("_profile") or {}).get("design", {}).get("value") == "rct" and _is_primary_design(sec):
            shared = trial_acronyms(sec, title_only=True) & trial_acronyms(prim)
            if shared:
                return "companion", ["shared_trial_acronym=" + ",".join(sorted(shared)), "linked_report"]
    ta, tb = title_key(a.get("_title")), title_key(b.get("_title"))
    fa, fb = first_author_key(a), first_author_key(b)
    ya, yb = a.get("_year"), b.get("_year")
    if ta and tb and fa and fb and ya and yb and ta == tb and fa == fb and ya == yb:
        return "duplicate", ["same_title_author_year"]

    sim = title_similarity(a.get("_title"), b.get("_title"))
    overlap = author_overlap(a.get("_authors"), b.get("_authors"))
    va, vb = is_preprint_venue(a.get("_venue")), is_preprint_venue(b.get("_venue"))
    if sim >= 0.92 and overlap >= 1 and (va != vb) and (va or vb):
        ydiff = abs((ya or 0) - (yb or 0))
        if ydiff <= 2:
            return "preprint_published", [f"title_similarity={sim:.2f}", f"author_overlap={overlap}", "preprint_published_pair"]

    ydiff = abs((ya or 0) - (yb or 0))
    if overlap >= 2 and _shared_intervention(a, b) and ydiff <= 3 and sim >= 0.55:
        return "companion", [f"author_overlap={overlap}", "shared_intervention", f"title_similarity={sim:.2f}"]

    if sim >= 0.85 and overlap >= 1 and _same_venue(a, b) and ydiff <= 1:
        return "variant", [f"title_similarity={sim:.2f}", "same_venue", f"author_overlap={overlap}"]

    return None


def cluster_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (clusters, per-record cluster assignment)."""
    n = len(records)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    # First pass: merging relations (duplicate / preprint_published / variant)
    merge_pairs: dict[tuple[str, str], tuple[str, list[str]]] = {}
    rel_pairs: dict[tuple[str, str], tuple[str, list[str]]] = {}
    for i in range(n):
        for j in range(i + 1, n):
            rel = pair_relation(records[i], records[j])
            if rel is None:
                continue
            rel_pairs[(i, j)] = rel
            if rel[0] != "companion":
                merge_pairs[(i, j)] = rel
                union(i, j)

    # Second pass: companion unions among remaining records (never merged above)
    companion_pairs: list[tuple[int, int, str, list[str]]] = []
    for i in range(n):
        for j in range(i + 1, n):
            if (i, j) in merge_pairs:
                continue
            rel = rel_pairs.get((i, j))
            if rel and rel[0] == "companion":
                companion_pairs.append((i, j, rel[0], rel[1]))
                union(i, j)

    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    clusters: list[dict[str, Any]] = []
    assigned: list[dict[str, Any] | None] = [None] * n
    for gi, members in enumerate(sorted(groups.values(), key=lambda m: min(m)), start=1):
        cid = f"S{gi:02d}"
        merged = False
        for (i, j), rel in merge_pairs.items():
            if i in members and j in members:
                merged = True
                break
        companion_here = False
        for (i, j, _, _) in companion_pairs:
            if i in members and j in members:
                companion_here = True
        if len(members) == 1:
            relation = "singleton"
            basis: list[str] = []
        elif merged:
            relations = [rel_pairs[(i, j)][0] for (i, j), _ in merge_pairs.items() if i in members and j in members]
            if "duplicate" in relations:
                relation = "duplicate"
            elif "preprint_published" in relations:
                relation = "preprint_published"
            else:
                relation = "variant"
            basis = _merged_basis(merge_pairs, members)
        elif companion_here:
            relation = "companion"
            basis = _merged_basis(rel_pairs, members)
        else:  # unrelated records grouped? shouldn't happen
            relation = "singleton"
            basis = []
        merged_count = len(members) - 1 if relation in ("duplicate", "preprint_published", "variant") else 0
        canonical = _pick_canonical([records[m] for m in members]) if merged_count > 0 else None
        cluster = {
            "cluster_id": cid,
            "relation": relation,
            "members": [records[m]["_doc_id"] for m in members],
            "basis": basis,
            "canonical": canonical,
            "merged_count": merged_count,
        }
        if relation != "singleton" or True:
            clusters.append(cluster)
        for m in members:
            assigned[m] = {"cluster_id": cid, "relation": relation, "canonical": canonical, "merged_count": merged_count}
    clusters.sort(key=lambda c: c["cluster_id"])
    return clusters, assigned


def _merged_basis(pairs: dict[tuple[int, int], tuple[str, list[str]]], members: list[int]) -> list[str]:
    out: list[str] = []
    for (i, j), (rel, basis) in pairs.items():
        if i in members and j in members:
            out.extend(basis)
            out.append("relation=" + rel)
    seen: set[str] = set()
    ded: list[str] = []
    for b in out:
        if b not in seen:
            seen.add(b)
            ded.append(b)
    return ded


def _pick_canonical(members: list[dict[str, Any]]) -> str | None:
    if not members:
        return None

    def rank(m: dict[str, Any]) -> tuple[int, int, int, str]:
        venue = str(m.get("_venue") or "").lower()
        preprint = 0 if (is_preprint_venue(venue) or venue in PREPRINT_LIKE) else 1
        fields = sum(1 for f in ("_title", "_abstract", "_doi", "_venue", "_year") if m.get(f))
        year = m.get("_year") or 0
        return (preprint, fields, year, m["_doc_id"])

    best = max(members, key=rank)
    return best["_doc_id"]


def study_units(clusters: list[dict[str, Any]]) -> int:
    """Distinct studies, counting a linked report as part of its parent trial.

    ``unique_studies`` only counts byte-level merges (duplicate/preprint/variant).
    A companion cluster whose basis is ``linked_report`` is one trial reported
    twice (a secondary analysis), so it must not inflate the study count either.
    A companion cluster of co-author reports on different outcomes stays separate.
    """
    total = 0
    for c in clusters:
        if c["relation"] == "singleton":
            total += 1
        elif c["relation"] != "companion":
            total += 1
        elif any("linked_report" in b for b in c["basis"]):
            total += 1
        else:
            total += len(c["members"])
    return total


def unique_studies(records: list[dict[str, Any]], clusters: list[dict[str, Any]]) -> int:
    """Distinct studies; a linked secondary report shares its parent trial's unit."""
    return study_units(clusters)