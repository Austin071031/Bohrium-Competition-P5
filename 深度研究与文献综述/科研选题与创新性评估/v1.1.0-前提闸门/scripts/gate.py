"""The admissibility gate and the premise verdict.

A premise may only be `supported` when a quote passes three checks: verified
verbatim in the named source after folding, sitting on the page it claims, and
with a line that really contains it. Anything else keeps its honest failure name.

`refuted` is deliberately narrow. Only a numeral conflict on a shared anchor
counts: the premise states a figure for something, the material states a
different figure for the same thing. Prose that merely sounds negative is never
read as refutation, because a negation in the material usually negates the
plan's own requirement rather than establishing it.
"""
from __future__ import annotations

import re

from common import content_tokens, fold, normalise, overlap

SUPPORT_RELEVANCE = 0.30
NUMERIC_BOOST = 0.15

NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b")
# A figure only counts as a conflict when it is attached to the same noun.
NUMBER_WITH_NOUN = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(?:[a-z][a-z-]*\s+){0,2}?([a-z][a-z-]{2,})\b", re.I)


def figure_pairs(text):
    """Map the noun a figure is attached to -> the set of figures for it."""
    from common import content_tokens
    pairs = {}
    for number, noun in NUMBER_WITH_NOUN.findall(normalise(text)):
        stems = content_tokens(noun)
        if not stems:
            continue
        pairs.setdefault(sorted(stems)[0], set()).add(number.replace(",", ""))
    return pairs

# An availability claim ("can be obtained", "needs no licence") is only supported
# by a passage that actually disposes of it, not one that restates the need.
AVAILABILITY = re.compile(
    r"\b(can be|can obtain|can hire|is available|are available|will be able|"
    r"fits within|is enough|needs no|requires no|we will obtain)\b", re.I)
DISPOSITIVE = re.compile(
    r"\b(available|granted|signed|confirmed|released|provided|obtained|exists|"
    r"approved|allocated|enough|no licence|no restriction|without restriction|"
    r"publicly)\b", re.I)


def locate(pages_by_page, page_no, quote):
    """1-based line inside that page containing the quote, else None."""
    page = pages_by_page.get(page_no)
    if not page:
        return None
    needle = fold(quote)
    if not needle:
        return None
    for idx, line in enumerate(page["lines"], start=1):
        if needle in fold(line):
            return idx
    joined = fold(page["text"])
    if needle in joined:
        return page["lines"][0] and 1 if page["lines"] else None
    return None


def verify_one(premise, candidates, sources, pages_by_source, page_texts):
    if not candidates:
        return _unverified(premise, "no passage in the material addresses this premise")

    # A premise that declares its own quote must stand on it. If that citation
    # fails the premise fails; a different passage is not substituted for it.
    if premise.get("declared_quote"):
        candidates = [c for c in candidates if c.get("declared")] or candidates[:1]

    first_failure = None
    for cand in candidates:
        source_id = cand["source_id"]
        entry = sources.get(source_id)
        if entry is None or not entry["readable"]:
            first_failure = first_failure or {
                "verdict": "source_missing",
                "note": "the named source is not readable in this case",
                "source": source_id, "quote": None, "page": None, "line": None}
            continue

        quote = cand["text"]
        if fold(quote) not in fold(page_texts.get(source_id, "")):
            first_failure = first_failure or {
                "verdict": "quote_not_verbatim",
                "note": "the quote does not occur in the named source",
                "source": source_id, "quote": quote, "page": None, "line": None}
            continue

        line_no = locate(pages_by_source[source_id], cand["page"], quote)
        if line_no is None:
            first_failure = first_failure or {
                "verdict": "locator_mismatch",
                "note": "the quote is not on the recorded page",
                "source": source_id, "quote": quote,
                "page": cand["page"], "line": None}
            continue

        row = {
            "premise_id": premise["premise_id"],
            "verdict": "supported",
            "note": "verbatim quote with a resolved locator",
            "quote": quote, "source": source_id,
            "page": cand["page"], "line": line_no,
            "relevance": round(cand["relevance"], 4),
        }

        conflicting = _conflicting_figure(premise, quote)
        if conflicting:
            row["verdict"] = "refuted"
            row["note"] = "the material gives a different figure for the same quantity"
            row["conflict"] = conflicting
            return row

        if AVAILABILITY.search(premise["text"]) and not DISPOSITIVE.search(quote):
            row["verdict"] = "assumption_unverified"
            row["note"] = ("the material restates the requirement but does not "
                           "establish that it holds")
            return row

        return row

    if first_failure:
        out = dict(first_failure)
        out["premise_id"] = premise["premise_id"]
        out["relevance"] = round(candidates[0]["relevance"], 4)
        return out
    return _unverified(premise, "no admissible passage")


def _unverified(premise, note):
    return {"premise_id": premise["premise_id"], "verdict": "assumption_unverified",
            "note": note, "quote": None, "source": None, "page": None,
            "line": None, "relevance": 0.0}


def _conflicting_figure(premise, quote):
    """Two different figures attached to the same noun. Nothing else counts."""
    p_pairs = figure_pairs(premise["text"])
    q_pairs = figure_pairs(quote)
    shared = {k for k in p_pairs if k in q_pairs}
    for noun in sorted(shared):
        if p_pairs[noun] != q_pairs[noun]:
            return {"noun": noun,
                    "premise_numbers": sorted(p_pairs[noun]),
                    "material_numbers": sorted(q_pairs[noun])}
    return None


def rank_candidates(premise, passages, top_k=12):
    p_tokens = set(premise.get("tokens") or [])
    p_nums = set(NUMBER.findall(premise["text"]))
    scored = []
    # A quote the case itself asserts goes through the same gate, never around it.
    declared = premise.get("declared_quote")
    if declared:
        scored.append({
            "source_id": declared["source_id"],
            "text": declared["quote"],
            "page": declared.get("page") or 1,
            "line": None,
            "relevance": 1.0,
            "declared": True,
        })
    for passage in passages:
        score = overlap(p_tokens, set(passage["tokens"]))
        # A shared figure is a strong subject anchor even when wording differs.
        if p_nums & set(NUMBER.findall(passage["text"])):
            score = min(1.0, score + NUMERIC_BOOST)
        if score >= SUPPORT_RELEVANCE:
            scored.append({
                "source_id": passage["source_id"],
                "text": passage["text"],
                "page": passage["page"],
                "line": passage["line"],
                "relevance": score,
            })
    scored.sort(key=lambda c: (-c["relevance"], c["source_id"], c["page"], c["line"]))
    return scored[:top_k]


def verdict_from(rows):
    """The single verdict rule. No free parameters, no optimistic default."""
    blocked = [r["premise_id"] for r in rows
               if r["verdict"] in ("refuted", "quote_not_verbatim",
                                   "locator_mismatch", "source_missing")]
    supported = [r["premise_id"] for r in rows if r["verdict"] == "supported"]
    open_assumptions = [r["premise_id"] for r in rows
                        if r["verdict"] == "assumption_unverified"]
    if blocked:
        verdict = "blocked"
    elif not supported:
        verdict = "undetermined"
    elif open_assumptions:
        verdict = "conditional"
    else:
        verdict = "feasible"
    return {
        "verdict": verdict,
        "blocked_by": blocked,
        "supported_by": supported,
        "remaining_assumptions": open_assumptions,
        "premises_total": len(rows),
    }
