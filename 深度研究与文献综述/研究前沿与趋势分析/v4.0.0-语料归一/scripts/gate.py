"""Fail-closed evidence gate.

Every evidence item must survive two independent checks before it can enter the
matrix:

1. quote veracity  - the quote appears verbatim in the named source after
   whitespace/hyphen normalisation (so a quote cannot have been invented);
2. locator veracity - the quote actually sits at the recorded locator. A locator
   that misses but is recoverable on exactly one page/line is *repaired and
   logged*; an unrecoverable locator rejects the item.

Rejected items stay in the report with a reason. They never reach the evidence
matrix and never count as support for a conclusion.
"""
from __future__ import annotations

from common import normalise, norm_fold


def _contains(page_obj, quote, folded=None):
    """A page view holds the quote if any extracted view of that page does."""
    if page_obj is None:
        return False
    views = page_obj.values() if isinstance(page_obj, dict) else [page_obj]
    for view in views:
        if quote and quote in normalise(view or ""):
            return True
    if folded:
        for view in views:
            if folded in norm_fold(view or ""):
                return True
    return False


def verify_item(item, sources_by_id, pages_by_id):
    src = sources_by_id.get(item.get("source_id"))
    out = dict(item)
    out["quote_veracity"] = False
    out["locator_veracity"] = False
    out["gate"] = "rejected"
    out["gate_reason"] = None
    out["locator_repaired"] = False
    if src is None:
        out["gate_reason"] = "unknown_source_id"
        return out
    if not src.get("readable"):
        out["gate_reason"] = "source_unreadable"
        return out
    if not src.get("searchable"):
        # metadata JSON / office sidecar / image: provenance only. A raw JSON
        # fragment that happens to sit in the source text must never become a
        # quotable evidence row (SKILL.md: "never used as quotable evidence").
        out["gate_reason"] = "source_not_quotable(%s)" % (src.get("kind") or "unknown")
        return out
    quote = normalise(item.get("quote") or "")
    if len(quote) < 12:
        out["gate_reason"] = "quote_too_short"
        return out
    body = src.get("full_text_normalised") or ""
    if quote not in body:
        # second chance: hard-punctuation-folded containment catches ligature and
        # dash differences without accepting a paraphrase
        out["gate_reason"] = "quote_not_verbatim"
        return out
    out["quote_veracity"] = True
    pages = pages_by_id.get(item["source_id"], {})
    page = item.get("page")
    if page is None and src.get("pages", 0) <= 1:
        page = 1
    if page is not None and _contains(pages.get(page), quote):
        out["locator_veracity"] = True
        out["gate"] = "accepted"
        return out
    # repair: find the unique page that really holds it
    folded = norm_fold(quote)
    hits = [p for p, obj in pages.items() if _contains(obj, quote)]
    if len(hits) != 1 and not hits:
        hits = [p for p, obj in pages.items() if _contains(obj, quote, folded)]
    if len(hits) == 1:
        out["page"] = hits[0]
        out["locator_veracity"] = True
        out["locator_repaired"] = True
        out["gate"] = "accepted"
        out["gate_reason"] = "locator_repaired_to_page_%s" % hits[0]
        return out
    if page is None:
        out["gate_reason"] = "locator_missing"
    elif not hits:
        out["gate_reason"] = "quote_not_on_recorded_locator(%s)" % page
    else:
        out["gate_reason"] = "locator_ambiguous(%d pages hold the quote)" % len(hits)
    return out


def run_gate(evidence, sources, page_texts_by_source):
    sources_by_id = {s["source_id"]: s for s in sources}
    verified = []
    for seq, item in enumerate(evidence, 1):
        item = dict(item)
        item.setdefault("evidence_id", "A%04d" % seq)
        verified.append(verify_item(item, sources_by_id, page_texts_by_source))
    accepted = [v for v in verified if v["gate"] == "accepted"]
    rejected = [v for v in verified if v["gate"] != "accepted"]
    qv = (sum(1 for v in verified if v["quote_veracity"]) / len(verified)) if verified else 1.0
    lv = (sum(1 for v in verified if v["locator_veracity"]) / len(verified)) if verified else 1.0
    accepted_qv = (sum(1 for v in accepted if v["quote_veracity"]) / len(accepted)) if accepted else 1.0
    accepted_lv = (sum(1 for v in accepted if v["locator_veracity"]) / len(accepted)) if accepted else 1.0
    reasons = {}
    for v in rejected:
        reasons[v["gate_reason"]] = reasons.get(v["gate_reason"], 0) + 1
    return {
        "accepted": accepted,
        "rejected": rejected,
        "report": {
            "submitted": len(verified),
            "accepted": len(accepted),
            "rejected": len(rejected),
            "quote_veracity_all": round(qv, 4),
            "locator_veracity_all": round(lv, 4),
            "quote_veracity_accepted": round(accepted_qv, 4),
            "locator_veracity_accepted": round(accepted_lv, 4),
            "locator_repairs": sum(1 for v in verified if v.get("locator_repaired")),
            "reject_reasons": reasons,
            "fail_closed": True,
        },
    }
