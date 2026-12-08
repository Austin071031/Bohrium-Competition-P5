#!/usr/bin/env python3
"""Three-value matching: match / mismatch / unknown per criterion per record.

- match: a criterion phrase/abbreviation/synonym appears in the abstract (or
  the matching profile slot) with no nearby negation.
- mismatch: explicit counter-evidence (negation within ~5 words, or a mutually
  exclusive profile slot such as adults vs pediatric, randomized trial vs
  review).
- unknown: no determinable evidence in abstract or title (a title-only hit is
  explicitly NOT a match; it carries a title_only flag).

Every match/mismatch carries a raw quote plus a locator; the quote is verified
against the source field at build time.  Verification failure downgrades the
hit to unknown (quote_verified=false).

Title traps: a required population/object/study_type criterion hit in the
title while the abstract gives mismatch/unknown for the same facet.

Two entry points produce the *same* hit structure, so everything downstream
consumes them unchanged:

* ``match_record`` -- the v1.1.0 keyword grid; the fallback path and the
  reference column of the local contrast.
* ``hits_from_judgment`` -- the evaluator Agent's semantic reading, already
  quote-gated by ``judge_io`` (see docs/METHOD.md §11).
"""

from __future__ import annotations

import re
from typing import Any

from normalize import (
    ABSTRACT_KEYS,
    TITLE_KEYS,
    norm_ws,
    text_of,
)

NEGATION_WORDS = (
    "not", "no", "without", "excluding", "except", "neither", "never",
    "lacks", "lack of", "absence", "unlike", "despite", "non-",
    "非", "不", "无", "除外", "缺乏", "未见", "未报告", "没有", "排除",
)
STUDY_TYPE_TERMS = {
    "rct": ["randomized controlled trial", "randomised controlled trial", "randomized", "randomly assigned", "rct", "随机对照", "随机"],
    "cohort": ["cohort", "prospective", "longitudinal", "retrospective", "队列", "前瞻", "回顾"],
    "case_control": ["case-control", "case control", "病例对照"],
    "cross_sectional": ["cross-sectional", "cross sectional", "survey", "横断面"],
    "case_report": ["case report", "case series", "病例报告", "个案"],
    "review": ["systematic review", "meta-analysis", "meta analysis", "review", "综述", "meta 分析", "荟萃"],
    "in_vitro": ["in vitro", "cell line", "体外", "细胞"],
    "animal": ["mice", "mouse", "rat", "murine", "animal", "animal model", "zebrafish", "小鼠", "大鼠", "动物"],
    "computational": ["benchmark", "dataset", "simulation", "algorithm", "machine learning", "deep learning", "算法", "仿真", "模型"],
}


def _phrase_variants(term: str) -> list[str]:
    """Plural/singular variants: 'randomized trials' -> 'randomized trial'."""
    words = term.split()
    variants = [term]
    if len(words) > 1:
        last = words[-1]
        if last.endswith("ies") and len(last) > 4:
            variants.append(" ".join(words[:-1] + [last[:-3] + "y"]))
        elif last.endswith("es") and len(last) > 3:
            variants.append(" ".join(words[:-1] + [last[:-2]]))
        elif last.endswith("s") and len(last) > 2 and not last.endswith("ss"):
            variants.append(" ".join(words[:-1] + [last[:-1]]))
        first = words[0]
        if first.endswith("s") and len(first) > 2 and not first.endswith("ss"):
            variants.append(" ".join([first[:-1]] + words[1:]))
    return list(dict.fromkeys(variants))


def _find_in_text(field: str, terms: list[str]) -> tuple[str, int, int] | None:
    low = field.lower()
    for term in terms:
        for t in _phrase_variants(term):
            t = t.strip().lower()
            if not t:
                continue
            if re.search(r"[\u4e00-\u9fff]", t):
                idx = low.find(t)
                if idx >= 0:
                    return term, idx, idx + len(t)
            pattern = _phrase_pattern(t)
            m = re.search(pattern, low)
            if m:
                return term, m.start(), m.end()
    return None


def _phrase_pattern(t: str) -> str:
    """Bounded word-level phrase pattern.

    For multi-word English phrases we allow up to 2 unspecified words between
    any two consecutive words, so "randomized trials" also matches
    "randomized controlled trial".  Single-word terms stay exact.
    """
    words = t.split()
    if len(words) <= 1:
        return r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])"
    parts = []
    for i, w in enumerate(words):
        if i == 0:
            parts.append(r"(?<![a-z0-9])" + re.escape(w))
        else:
            parts.append(r"(?:\s+[a-z0-9\-]+){0,2}\s+" + re.escape(w))
    return "".join(parts) + r"(?![a-z0-9])"


def _negation_near(low_field: str, start: int, end: int) -> bool:
    window = low_field[max(0, start - 120): min(len(low_field), end + 120)]
    # negative polarity: "not X" where the criterion term is X
    pre = low_field[max(0, start - 90): start]
    for w in NEGATION_WORDS:
        if w in pre:
            return True
    return False


def _sentence_window(field: str, start: int, end: int, width: int = 120) -> str:
    start_i = max(0, start - width)
    end_i = min(len(field), end + width)
    prefix = field[start_i:start]
    m = list(re.finditer(r"(?<=[.!?。！？])\s+", prefix))
    if m:
        start_i += m[-1].end()
    suffix = field[end:end_i]
    m = list(re.finditer(r"(?<=[.!?。！？])\s+", suffix))
    if m:
        end_i = end + m[0].start()
    quote = field[start_i:end_i].strip()
    if len(quote) > 300:
        mid = quote.find(field[start:end])
        if mid < 0:
            mid = len(quote) // 2
        s = max(0, mid - 120)
        e = min(len(quote), mid + (end - start) + 120)
        quote = quote[s:e].strip()
    return quote


def build_locator(base: str, field: str, chars: tuple[int, int] | None) -> str:
    if not base:
        return field
    loc = f"{base}.{field}"
    if chars is not None:
        loc += f"#chars={chars[0]}-{chars[1]}"
    return loc


def _verify(quote: str | None, field: str) -> bool:
    if not quote:
        return False
    return norm_ws(quote) in norm_ws(field)


def _profile_mismatch(criterion: dict[str, Any], profile: dict[str, Any], abstract: str, title: str) -> tuple[bool, str | None]:
    """Profile-based mutual exclusion: (is_mismatch, evidence_quote).

    Only include-type criteria participate: for an exclusion criterion the
    absence of its target population is the *normal* case, not a contradiction
    (exclusions are decided by positive term evidence instead).
    """
    if criterion.get("type") == "exclude":
        return False, None
    facet = criterion.get("facet")
    terms = [t.lower() for t in criterion.get("any_of") or [criterion.get("text", "")]]
    pop = profile.get("population") or {}
    pop_text = pop.get("text") or ""
    species = profile.get("species")
    design = (profile.get("design") or {}).get("value")
    if facet == "population":
        from profile import population_matches

        matched, proven = population_matches(pop_text, species, terms)
        if proven:
            return True, (pop.get("evidence") or None) or _evidence_from(pop_text, abstract, title)
        if matched:
            return False, None
        return False, None
    if facet == "study_type":
        want = _study_type_want(terms)
        if want and design and want != design and _study_type_conflicts(want, design):
            ev = (profile.get("design") or {}).get("evidence")
            return True, ev or _evidence_from(str(design), abstract, title)
        return False, None
    if facet == "species":
        if species and species != "unknown":
            if any(x in ("mice", "rat", "murine", "小鼠", "大鼠", "animal") for x in terms) and species not in ("animal",):
                return True, _evidence_from(str(species), abstract, title)
            if any(x in ("human", "patient", "成人", "患者") for x in terms) and species in ("animal", "cell", "material"):
                return True, _evidence_from(str(species), abstract, title)
        return False, None
    return False, None


def _evidence_from(term: str, abstract: str, title: str) -> str | None:
    low = abstract.lower()
    t = term.lower()
    if t in low:
        idx = low.find(t)
        return _sentence_window(abstract, idx, idx + len(t))
    low = title.lower()
    if t in low:
        idx = low.find(t)
        return _sentence_window(title, idx, idx + len(t))
    return None


def _study_type_want(terms: list[str]) -> str | None:
    wants = _study_type_wants(terms)
    return wants[0] if wants else None


def _study_type_wants(terms: list[str]) -> list[str]:
    out: list[str] = []
    for tag, pats in STUDY_TYPE_TERMS.items():
        for p in pats:
            if any(p in t for t in terms):
                out.append(tag)
                break
    return out


def _study_type_conflicts(want: str, design: str) -> bool:
    if want == "rct" and design in ("review", "cross_sectional", "case_report", "in_vitro", "animal", "computational", "case_control"):
        return True
    if want == "review" and design in ("rct", "cohort", "case_control", "case_report", "in_vitro"):
        return True
    if want == "cohort" and design in ("case_report", "in_vitro", "computational"):
        return True
    return False


def match_record(
    rec: dict[str, Any],
    criteria: list[dict[str, Any]],
    terms_table: dict[str, list[str]],
    profile: dict[str, Any],
    base_locator: str,
) -> dict[str, Any]:
    """Run the criterion grid; return {hits, title_traps, quote_stats, missing, has_abstract, title_only_count}."""
    abstract = text_of(rec, *ABSTRACT_KEYS)
    title = text_of(rec, *TITLE_KEYS)
    has_abstract = bool(abstract.strip())
    has_title = bool(title.strip())

    hits: list[dict[str, Any]] = []
    quote_stats = {"checked": 0, "verified": 0, "failed": 0}
    title_only_count = 0

    for criterion in criteria:
        cid = criterion["id"]
        terms = _criterion_search_terms(criterion, terms_table)
        hit: dict[str, Any] = {
            "id": cid,
            "facet": criterion.get("facet"),
            "type": criterion.get("type"),
            "state": "unknown",
            "polarity": "none",
            "quote": None,
            "locator": None,
            "quote_verified": None,
            "strength": None,
        }
        # 1. profile-based mismatch first (explicit counter-evidence)
        mismatched, ev_quote = _profile_mismatch(criterion, profile, abstract, title)
        if mismatched:
            field = abstract if abstract and norm_ws(ev_quote or "") in norm_ws(abstract) else title
            chars = _chars_of(field, ev_quote)
            quote = (ev_quote or "") if _verify(ev_quote, field) else None
            hit.update(
                {
                    "state": "mismatch",
                    "polarity": "negative",
                    "quote": quote,
                    "locator": build_locator(base_locator, "abstract" if field == abstract else "title", chars) if quote else build_locator(base_locator, "abstract" if field == abstract else "title", None),
                    "quote_verified": bool(quote),
                    "strength": "strong" if quote else None,
                }
            )
            quote_stats["checked"] += 1
            if hit["quote_verified"]:
                quote_stats["verified"] += 1
            else:
                quote_stats["failed"] += 1
                hit["state"] = "unknown"
                hit["polarity"] = "none"
            hits.append(hit)
            continue

        # 2. abstract hit
        abs_match = _find_in_text(abstract, terms) if has_abstract else None
        if abs_match:
            term, s, e = abs_match
            neg = _negation_near(abstract.lower(), s, e)
            quote = _sentence_window(abstract, s, e)
            verified = _verify(quote, abstract)
            quote_stats["checked"] += 1
            if neg:
                hit.update({"state": "mismatch", "polarity": "negative"})
            else:
                hit.update({"state": "match", "polarity": "positive"})
            hit["quote"] = quote if verified else None
            hit["locator"] = build_locator(base_locator, "abstract", (s, s + len(quote)) if verified else None)
            hit["quote_verified"] = verified
            hit["strength"] = "strong" if verified else None
            if not verified:
                quote_stats["failed"] += 1
                hit["state"] = "unknown"
                hit["polarity"] = "none"
            else:
                quote_stats["verified"] += 1
            hits.append(hit)
            continue

        # 3. design-based exclusion: an exclude-type study_type criterion whose
        # terms name a design tag ("animal", "in vitro", "review", ...) matches
        # when the profile design equals that tag, even without the verbatim
        # phrase (e.g. "animal studies" vs a mice cohort abstract).
        if not abs_match and criterion.get("type") == "exclude" and criterion.get("facet") == "study_type":
            design = (profile.get("design") or {}).get("value")
            if design and design in _study_type_wants(terms):
                ev = (profile.get("design") or {}).get("evidence")
                quote = ev if _verify(ev, abstract or title) else None
                quote_stats["checked"] += 1
                hit.update(
                    {
                        "state": "match",
                        "polarity": "positive",
                        "quote": quote,
                        "locator": build_locator(base_locator, "abstract", _chars_of(abstract, quote)) if quote and _verify(quote, abstract) else (build_locator(base_locator, "title", None) if quote else None),
                        "quote_verified": bool(quote),
                        "strength": "strong" if quote else None,
                    }
                )
                if hit["quote_verified"]:
                    quote_stats["verified"] += 1
                else:
                    quote_stats["failed"] += 1
                hits.append(hit)
                continue

        # 4. title hit -> NOT a match; title_only (unknown) unless profile supports
        title_match = _find_in_text(title, terms) if has_title else None
        if title_match:
            term, s, e = title_match
            quote = _sentence_window(title, s, e)
            verified = _verify(quote, title)
            quote_stats["checked"] += 1
            hit.update(
                {
                    "state": "unknown",
                    "polarity": "none",
                    "quote": quote if verified else None,
                    "locator": build_locator(base_locator, "title", (s, s + len(quote)) if verified else None),
                    "quote_verified": verified,
                    "strength": None,
                    "title_only": True,
                }
            )
            if verified:
                quote_stats["verified"] += 1
            else:
                quote_stats["failed"] += 1
            title_only_count += 1
            hits.append(hit)
            continue

        # 5. unknown (no evidence)
        hit["quote"] = None
        hit["locator"] = None
        hit["quote_verified"] = None
        hits.append(hit)

    # title traps: for a required population/object/study_type criterion, a
    # title hit combined with an abstract-side mismatch or unknown for the
    # same facet is a trap (title keywords outrun the actual content).
    title_traps = _title_traps_from_hits(title, criteria, terms_table, hits, has_title)

    missing = [k for k, ok in (("title", has_title), ("abstract", has_abstract), ("year", rec.get("_year") is not None)) if not ok]
    return {
        "hits": hits,
        "title_traps": title_traps,
        "quote_stats": quote_stats,
        "missing_fields": missing,
        "has_abstract": has_abstract,
        "title_only_count": title_only_count,
    }


def hits_from_judgment(
    rec: dict[str, Any],
    criteria: list[dict[str, Any]],
    gated: dict[str, Any],
    base_locator: str,
    terms_table: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Map a quote-gated Agent judgment onto the keyword grid's hit structure.

    ``gated`` comes from ``judge_io.gate_record``: every entry already passed
    (or failed) the verbatim gate, so nothing unverified can reach tiering.
    """
    abstract = text_of(rec, *ABSTRACT_KEYS)
    title = text_of(rec, *TITLE_KEYS)
    has_abstract = bool(abstract.strip())
    has_title = bool(title.strip())

    hits: list[dict[str, Any]] = []
    verified_count = 0
    title_only_count = 0
    for criterion in criteria:
        entry = (gated.get("criteria") or {}).get(criterion["id"]) or {}
        state = entry.get("state") if entry.get("state") in ("match", "mismatch", "unknown") else "unknown"
        hit: dict[str, Any] = {
            "id": criterion["id"],
            "facet": criterion.get("facet"),
            "type": criterion.get("type"),
            "state": "unknown",
            "polarity": "none",
            "quote": None,
            "locator": None,
            "quote_verified": None,
            "strength": None,
        }
        if state in ("match", "mismatch") and entry.get("quote_verified") and entry.get("quote") and entry.get("locator"):
            hit.update(
                {
                    "state": state,
                    "polarity": "positive" if state == "match" else "negative",
                    "quote": entry["quote"],
                    "locator": entry["locator"],
                    "quote_verified": True,
                    "strength": "strong",
                }
            )
            verified_count += 1
        if entry.get("title_only"):
            hit["title_only"] = True
            title_only_count += 1
        hits.append(hit)

    title_traps = _title_traps_from_hits(title, criteria, terms_table or {}, hits, has_title)
    missing = [k for k, ok in (("title", has_title), ("abstract", has_abstract), ("year", rec.get("_year") is not None)) if not ok]
    return {
        "hits": hits,
        "title_traps": title_traps,
        "quote_stats": {"checked": verified_count, "verified": verified_count, "failed": 0},
        "missing_fields": missing,
        "has_abstract": has_abstract,
        "title_only_count": title_only_count,
    }


def _title_traps_from_hits(
    title: str,
    criteria: list[dict[str, Any]],
    terms_table: dict[str, list[str]],
    hits: list[dict[str, Any]],
    has_title: bool,
) -> list[dict[str, Any]]:
    """Trap analysis shared by both entry points (title keywords outrun content)."""
    title_traps: list[dict[str, Any]] = []
    trap_facets = {"population", "object", "study_type"}
    hits_by_id = {h["id"]: h for h in hits}
    for criterion in criteria:
        if not (criterion.get("required") and criterion.get("type") == "include"):
            continue
        if criterion.get("facet") not in trap_facets:
            continue
        if not has_title:
            continue
        terms = _criterion_search_terms(criterion, terms_table)
        tmatch = _find_in_text(title, terms)
        if not tmatch:
            continue
        hit = hits_by_id.get(criterion["id"])
        if hit is None:
            continue
        if hit["state"] in ("mismatch", "unknown"):
            abstract_state = hit["state"]
            title_traps.append({"criterion": criterion["id"], "facet": criterion.get("facet"), "abstract_state": abstract_state})
    return _dedup_traps(title_traps)


def _chars_of(field: str, quote: str | None) -> tuple[int, int] | None:
    if not quote:
        return None
    idx = field.find(quote)
    if idx < 0:
        return None
    return idx, idx + len(quote)


def _criterion_search_terms(criterion: dict[str, Any], table: dict[str, list[str]]) -> list[str]:
    from criteria import criterion_terms

    return criterion_terms(criterion, table)


def _dedup_traps(traps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    out = []
    for t in traps:
        key = (t["criterion"], t["facet"])
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out


def title_trap_flag(record_result: dict[str, Any]) -> bool:
    return bool(record_result.get("title_traps"))


def strong_quote_count(hits: list[dict[str, Any]]) -> int:
    return sum(1 for h in hits if h.get("state") == "match" and h.get("strength") == "strong" and h.get("quote_verified"))

# ---------------------------------------------------------------------------
# v1.4.0: monotonic completion plumbing (never rewrites a decided state)
# ---------------------------------------------------------------------------


def quote_stats_of(hits: list[dict[str, Any]]) -> dict[str, int]:
    """checked/verified/failed recomputed from a hit list."""
    checked = verified = failed = 0
    for h in hits:
        v = h.get("quote_verified")
        if v is True:
            checked += 1
            verified += 1
        elif v is False:
            checked += 1
            failed += 1
    return {"checked": checked, "verified": verified, "failed": failed}


def merge_judgment_monotonic(
    base_res: dict[str, Any],
    judged_res: dict[str, Any],
    criteria: list[dict[str, Any]],
    rec: dict[str, Any],
    terms_table: dict[str, list[str]] | None = None,
    reported_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Use the Agent reading only where the grid abstained (unknown).

    A model state on a criterion the grid already decided is recorded as a
    ``monotonic_conflicts`` entry and **ignored** — this is the hard rule that
    keeps the v1.1.0 decision set intact.
    """
    title = text_of(rec, *TITLE_KEYS)
    merged: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for legacy_hit, model_hit in zip(base_res["hits"], judged_res["hits"]):
        h = dict(legacy_hit)
        h["legacy_state"] = legacy_hit.get("state")
        if (
            legacy_hit.get("state") == "unknown"
            and model_hit.get("state") in ("match", "mismatch")
            and model_hit.get("quote_verified")
            and model_hit.get("quote")
        ):
            filled = dict(model_hit)
            filled["legacy_state"] = "unknown"
            filled["completion_source"] = "model"
            filled["rule_id"] = f"model.{criterion_facet(criteria, filled['id'])}"
            filled["span"] = filled.get("quote")
            filled["span_verified"] = True
            merged.append(filled)
            changes.append(
                {
                    "doc_id": rec.get("_doc_id"),
                    "criterion_id": filled["id"],
                    "from": "unknown",
                    "to": filled["state"],
                    "family": "model.judgment",
                    "rule_id": filled["rule_id"],
                    "span": filled["span"],
                }
            )
            continue
        attempted = reported_ids is None or legacy_hit["id"] in reported_ids
        if attempted and legacy_hit.get("state") in ("match", "mismatch") and model_hit.get("state") != legacy_hit.get("state"):
            conflicts.append(
                {
                    "criterion_id": legacy_hit["id"],
                    "legacy": legacy_hit.get("state"),
                    "model": model_hit.get("state"),
                    "kept": legacy_hit.get("state"),
                }
            )
        merged.append(h)

    traps = _title_traps_from_hits(title, criteria, terms_table or {}, merged, bool(title.strip()))
    stats = dict(base_res.get("quote_stats") or {})
    return {
        "hits": merged,
        "title_traps": traps,
        "quote_stats": stats,
        "missing_fields": base_res.get("missing_fields") or [],
        "has_abstract": base_res.get("has_abstract"),
        "title_only_count": sum(1 for h in merged if h.get("title_only")),
        "judgment_changes": changes,
        "monotonic_conflicts": conflicts,
    }


def criterion_facet(criteria: list[dict[str, Any]], cid: str) -> str:
    for c in criteria:
        if c.get("id") == cid:
            return str(c.get("facet") or "na")
    return "na"


def annotate_hits(
    hits: list[dict[str, Any]],
    rec: dict[str, Any],
    base_locator: str,
) -> list[dict[str, Any]]:
    """Attach rule_id / span / span_verified / legacy_state to every hit.

    Legacy hits get a ``legacy.<field>.<facet>`` rule id derived from where the
    quote sits; completion hits already carry their family rule id.  A semantic
    hit arrives without a locator, so one is rebuilt from the verified span.
    """
    from normalize import ABSTRACT_KEYS as _ABS, TITLE_KEYS as _TIT

    abstract = text_of(rec, *_ABS)
    title = text_of(rec, *_TIT)
    for h in hits:
        h.setdefault("legacy_state", h.get("state"))
        state = h.get("state")
        if state not in ("match", "mismatch"):
            h["span"] = None
            h.setdefault("rule_id", None)
            h["span_verified"] = None
            continue
        span = h.get("span") or h.get("quote")
        h["span"] = span
        verified = bool(span) and (_verify(span, abstract) or _verify(span, title))
        h["span_verified"] = verified
        if not h.get("rule_id"):
            facet = str(h.get("facet") or "na")
            loc = str(h.get("locator") or "")
            field = "title" if ".title" in loc else ("abstract" if ".abstract" in loc else "abstract")
            h["rule_id"] = f"legacy.{field}.{facet}"
        if h.get("locator") is None and verified and span:
            field_text = abstract if _verify(span, abstract) else title
            field_name = "abstract" if _verify(span, abstract) else "title"
            h["locator"] = build_locator(base_locator, field_name, _chars_of(field_text, span))
        if verified and h.get("quote_verified") is None:
            h["quote_verified"] = True
    return hits
