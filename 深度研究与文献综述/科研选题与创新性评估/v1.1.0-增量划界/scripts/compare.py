"""Axis delta, increment classification and coverage.

The delta between the idea and a work is per axis and explicit: `same`,
`differs` or `unknown`. Coverage is then a question of whether a named work
already holds the value a contribution claims, on the axis that contribution
claims. Everything unresolved stays `unverifiable` instead of becoming novelty.
"""
from __future__ import annotations

import re

from library import AXES, phrase, terms

# Overlap above which two free-text axis values are treated as the same setting.
SAME_THRESHOLD = 0.60
# A work this close on this many axes is not a different contribution, it is a rival.
RIVAL_AXES = 2

TYPE_CUES = {
    "method": ("we propose a", "we introduce a", "new architecture", "novel method",
               "our method", "we design", "algorithm", "we develop a model",
               "mechanism"),
    "data": ("new dataset", "we collect", "we curate", "corpus of", "novel dataset",
             "annotate", "data release"),
    "scenario": ("we apply", "applied to", "transfer", "in the domain of",
                 "for the first time in", "we deploy", "adapt"),
    "conclusion": ("we show that", "we find that", "contrary to", "we revise",
                   "we correct", "evidence that", "our results suggest"),
}

AXIS_FOR_TYPE = {
    "method": "method",
    "data": "data",
    "scenario": "task",
    "conclusion": "conclusion",
}


def classify(contribution):
    """Increment type from the case's own label, else from the claim's wording."""
    declared = (contribution.get("declared_type") or "").strip().lower()
    for key in ("method", "data", "scenario", "conclusion"):
        if declared.startswith(key):
            return key, "declared"
    low = contribution["text"].lower()
    best, hits = None, 0
    for kind, cues in TYPE_CUES.items():
        count = sum(1 for cue in cues if cue in low)
        if count > hits:
            best, hits = kind, count
    if best:
        return best, "inferred"
    return "conclusion", "default"


def relation(idea_value, work_value):
    """Per-axis relation between the idea and one work."""
    if not idea_value or not work_value:
        return "unknown", 0.0
    a, b = phrase(idea_value), phrase(work_value)
    if not a or not b:
        return "unknown", 0.0
    if a == b:
        return "same", 1.0
    ta, tb = terms(idea_value), terms(work_value)
    if not ta or not tb:
        return "unknown", 0.0
    overlap = len(ta & tb) / float(len(ta | tb))
    if overlap >= SAME_THRESHOLD:
        return "same", round(overlap, 4)
    return "differs", round(overlap, 4)


def delta(idea, work):
    per_axis, differs, unknown = {}, [], []
    for axis in AXES:
        rel, score = relation(idea["axes"].get(axis), work["axes"].get(axis))
        per_axis[axis] = {"relation": rel, "similarity": score,
                          "idea": idea["axes"].get(axis),
                          "work": work["axes"].get(axis)}
        if rel == "differs":
            differs.append(axis)
        elif rel == "unknown":
            unknown.append(axis)
    comparable = [a for a in AXES if per_axis[a]["relation"] != "unknown"]
    if differs and len(comparable) >= RIVAL_AXES:
        relation_label = "comparable_distinct"
    elif not differs and per_axis["task"]["relation"] == "same":
        relation_label = "duplicate"
    elif not comparable:
        relation_label = "not_directly_comparable"
    else:
        relation_label = "near_duplicate" if not differs else "thin_comparison"
    return {
        "work_id": work["work_id"],
        "title": work["title"],
        "year": work["year"],
        "relation": relation_label,
        "delta_score": len(differs),
        "differs_on": differs,
        "unknown_on": unknown,
        "comparable_axes": comparable,
        "per_axis": per_axis,
        "why_not_direct": _why(per_axis, comparable),
    }


def _why(per_axis, comparable):
    if not comparable:
        return "no axis is stated on both sides, so no comparison is possible"
    if len(comparable) < len(AXES):
        missing = [a for a in AXES if a not in comparable]
        return "axes unstated on one side: %s" % ", ".join(missing)
    return "all five axes stated on both sides"


def nearest(deltas):
    """Most distinctive comparable work: highest delta, then most axes stated."""
    ranked = [d for d in deltas if d["relation"] != "not_directly_comparable"]
    if not ranked:
        return None
    ranked.sort(key=lambda d: (-d["delta_score"], -len(d["comparable_axes"]),
                               str(d["work_id"])))
    return ranked[0]


def coverage(contribution, increment_type, deltas, idea):
    """Decide whether a named work already holds the component this claim asserts.

    Coverage is lexical and component-level: it asks whether the distinctive terms
    of the claim already appear in a work's value on the claimed axis. That is
    deliberately narrower than "the work is the same idea" - it catches reuse of
    an existing component, which is exactly what a novelty claim usually hides.
    """
    axis = contribution.get("claimed_axis") or AXIS_FOR_TYPE.get(increment_type)
    if axis not in AXES:
        axis = "method"

    claim_terms = distinctive(contribution["text"])
    if not claim_terms:
        return {"status": "unverifiable", "axis": axis, "covered_by": None,
                "reason": "the claim states no comparable technical term"}
    if not deltas:
        return {"status": "unverifiable", "axis": axis, "covered_by": None,
                "reason": "no prior work is supplied to compare against"}

    named = contribution.get("prior_work")
    candidates = deltas
    if named:
        candidates = [d for d in deltas if str(d["work_id"]) == str(named)]
        if not candidates:
            return {"status": "unverifiable", "axis": axis, "covered_by": None,
                    "reason": "the named prior work (%s) is not in the supplied set" % named}

    scored = []
    unknown_only = True
    for entry in candidates:
        cell = entry["per_axis"].get(axis) or {}
        if cell.get("relation") == "unknown":
            continue
        unknown_only = False
        # Compare against the work's whole profile: a claim is about a component,
        # and a component shows up on whichever axis the work states it on.
        work_text = " ".join(entry["per_axis"][a]["work"] or "" for a in AXES)
        work_terms = distinctive(work_text)
        held = sorted(claim_terms & work_terms)
        if not held:
            continue
        scored.append({"work_id": entry["work_id"],
                       "held": held,
                       "ratio": len(held) / float(len(claim_terms)),
                       "comparable": len(entry["comparable_axes"])})

    if unknown_only:
        return {"status": "unverifiable", "axis": axis, "covered_by": None,
                "reason": "the %s axis is unstated in the comparable works" % axis}
    if not scored:
        return {"status": "not_covered", "axis": axis, "covered_by": None,
                "reason": "no supplied work states any term of this claim on the %s axis"
                          % axis}

    scored.sort(key=lambda s: (-s["ratio"], -s["comparable"], str(s["work_id"])))
    best = scored[0]
    if best["ratio"] >= COVER_FULL:
        return {"status": "covered_by", "axis": axis, "covered_by": best["work_id"],
                "held_terms": best["held"],
                "reason": "%s already states this %s claim in full (%s)"
                          % (best["work_id"], axis, ", ".join(best["held"]))}
    if best["ratio"] >= COVER_PARTIAL:
        return {"status": "partially_covered", "axis": axis,
                "covered_by": best["work_id"], "held_terms": best["held"],
                "reason": "%s already holds %s on the %s axis; only %d of %d terms are new"
                          % (best["work_id"], ", ".join(best["held"]), axis,
                             len(claim_terms) - len(best["held"]), len(claim_terms))}
    return {"status": "not_covered", "axis": axis, "covered_by": None,
            "reason": "no supplied work states this claim on the %s axis" % axis}


GENERIC = {
    "we", "our", "this", "that", "propos", "introduc", "collect", "present",
    "appli", "appl", "show", "find", "demonstr", "first", "time", "new",
    "novel", "use", "using", "base", "approach", "method", "work", "paper",
    "result", "study", "develop", "design", "achiev", "improv",
}
COVER_FULL = 0.75
COVER_PARTIAL = 0.25


def distinctive(text):
    """Content terms of a claim, minus the verbs that appear in every claim."""
    return {t for t in terms(text) if t not in GENERIC}


def decide(contributions, deltas):
    """The decision rule. Any covered claim blocks `go`; partial coverage forces revise."""
    if not contributions:
        return "undetermined", "no contribution is stated, so nothing can be new"
    if not deltas:
        return "undetermined", "no prior work is supplied, so novelty is unmeasurable"

    statuses = [c["coverage"]["status"] for c in contributions]
    if all(s == "unverifiable" for s in statuses):
        return "undetermined", "every claim is unverifiable against the supplied works"
    if all(s == "covered_by" for s in statuses):
        return "no_go", "every claimed contribution is already held by a supplied work"
    if any(s == "covered_by" for s in statuses):
        return "revise", ("at least one contribution is already covered and must be "
                          "dropped or sharpened")

    partial = sum(1 for s in statuses if s == "partially_covered")
    best = nearest(deltas)
    if partial and partial * 2 >= len(statuses):
        return "revise", ("%d of %d contributions reuse a component a supplied work "
                          "already has; the claim must say what actually moved"
                          % (partial, len(statuses)))
    if all(s == "not_covered" for s in statuses) and best and best["delta_score"] >= 2:
        return "go", ("no supplied work covers any claim, and the nearest work differs "
                      "on %d axes" % best["delta_score"])
    return "revise", ("coverage is unresolved or the nearest work is too close to "
                      "separate the claim")
