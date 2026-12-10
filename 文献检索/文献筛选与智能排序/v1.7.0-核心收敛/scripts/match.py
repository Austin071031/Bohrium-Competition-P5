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
    "economic": ["cost-utility", "cost-effectiveness", "cost benefit", "economic evaluation", "economic analysis", "成本效果", "经济学评价"],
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
    """Negation check scoped to the words right before the hit.

    A 90-character window over flowing abstract prose is too wide: "regardless
    of the presence or absence of type 2 diabetes. Methods In this ... we
    randomly assigned" would flag "randomly assigned" as negated.  28 chars
    covers "not a", "no significant", "缺乏" without spanning a sentence.
    """
    pre = low_field[max(0, start - 28): start]
    for w in NEGATION_WORDS:
        if re.search(r"[\u4e00-\u9fff]", w):
            if w in pre:
                return True
        elif re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", pre):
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
    if want == "rct" and design in ("review", "cross_sectional", "case_report", "in_vitro", "animal", "computational", "case_control", "cohort", "economic"):
        return True
    if want == "review" and design in ("rct", "cohort", "case_control", "case_report", "in_vitro"):
        return True
    if want == "cohort" and design in ("case_report", "in_vitro", "computational"):
        return True
    return False


_STOP = {
    "with", "without", "and", "or", "the", "a", "an", "of", "in", "on", "for", "to", "from",
    "are", "is", "be", "by", "as", "at", "that", "which", "who", "those", "this", "these",
    "reports", "reported", "reporting", "report", "reported_us", "any", "all", "only",
}


def _content_words(text: str) -> list[str]:
    """Content words of a criterion phrase (grammar and reporting verbs removed)."""
    words = re.findall(r"[a-z][a-z0-9\-]{1,}", text.lower())
    return [w for w in words if w not in _STOP]


def _word_present(word: str, low: str) -> bool:
    """Word-boundary test tolerant of British/American -is/-iz and plural -s."""
    stems = [word]
    if word.endswith("isation"):
        stems.append(word[:-6] + "ization")
    tail = "[a-z]{0,3}"
    for stem in stems:
        pattern = "(?<![a-z0-9])" + re.escape(stem) + tail + "(?![a-z0-9])"
        if re.search(pattern, low):
            return True
    return False


def _content_overlap(criterion: dict[str, Any], text: str) -> bool:
    """Does the criterion's specific vocabulary occur in the text?

    Requires at least two distinct content words and 60% of them: an abstract
    that mentions the population and the outcome in different words is a real
    match even when the criterion's exact phrase never appears.
    """
    if not text:
        return False
    low = text.lower()
    for variant in criterion.get("any_of") or [criterion.get("text", "")]:
        words = _content_words(variant)
        if not words:
            continue
        hits = sum(1 for w in set(words) if _word_present(w, low))
        if hits >= 2 and hits >= 0.6 * len(set(words)):
            return True
    return False


def _content_support(criterion: dict[str, Any], abstract: str, title: str, base: str) -> tuple[str, str] | None:
    """Quote the sentence containing the first specific content word."""
    for field, name in ((abstract, "abstract"), (title, "title")):
        if not field:
            continue
        low = field.lower()
        for variant in criterion.get("any_of") or [criterion.get("text", "")]:
            for w in _content_words(variant)[:3]:
                m = re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", low)
                if not m:
                    continue
                quote = _sentence_window(field, m.start(), m.end())
                if _verify(quote, field):
                    return quote, build_locator(base, name, _chars_of(field, quote))
    return None


_NUM_CMP = (
    (r"(?:<=|≤|at most|no more than|up to)\s*(\d+(?:\.\d+)?)\s*%", "<="),
    (r"(?:<|less than|below|under)\s*(\d+(?:\.\d+)?)\s*%", "<"),
    (r"(?:>=|≥|at least)\s*(\d+(?:\.\d+)?)\s*%", ">="),
    (r"(?:>|more than|greater than|above|over)\s*(\d+(?:\.\d+)?)\s*%", ">"),
    (r"(\d+(?:\.\d+)?)\s*%\s*(?:or|and)\s*(?:less|lower|fewer)", "<="),
    (r"(\d+(?:\.\d+)?)\s*%\s*(?:or|and)\s*(?:more|higher|greater)", ">="),
)

_CMP_SATISFIED = {
    ("<=", "<="): True, ("<=", "<"): True,
    ("<", "<"): True,
    (">=", ">="): True, (">=", ">"): True,
    (">", ">"): True,
}


def _threshold(text: str) -> tuple[str, float] | None:
    """First numeric percentage bound in a phrase, e.g. 'EF <= 40%' -> ('<=', 40.0)."""
    low = text.lower()
    for pattern, cmp_ in _NUM_CMP:
        for m in re.finditer(pattern, low):
            return cmp_, float(m.group(1))
    return None


def _numeric_conflict(criterion: dict[str, Any], abstract: str, title: str) -> str | None:
    """Return a contradicting abstract sentence when a numeric bound is violated.

    DELIVER enrolled an ejection fraction "of more than 40%" while the criterion
    says "EF <= 40%": phrase overlap alone ranked it core.  Both bounds are read
    off the text, so the decision stays checkable and quotes the abstract.
    """
    want = _threshold(criterion.get("text") or "")
    if want is None:
        return None
    want_cmp, want_val = want
    for field in (abstract, title):
        if not field:
            continue
        got = _threshold(field)
        if got is None:
            continue
        got_cmp, got_val = got
        if got_val == want_val and not _CMP_SATISFIED.get((want_cmp, got_cmp), False):
            # same cut-off, opposite side: explicit counter-evidence
            for pattern, cmp_ in _NUM_CMP:
                m = re.search(pattern, field.lower())
                if m and float(m.group(1)) == got_val:
                    return _sentence_window(field, m.start(), m.end()) or None
    return None


def _profile_support(criterion: dict[str, Any], profile: dict[str, Any], abstract: str, title: str, base: str) -> tuple[str, str] | None:
    """Facet-level corroboration for an include criterion whose exact phrase
    never appears verbatim.

    Real abstracts say "we randomly assigned 4744 patients ... class II-IV heart
    failure" for a criterion written "randomised controlled trial".  Requiring
    the literal phrase marks a correct paper as unknown and blocks A_core
    entirely (measured on 16 real records: 0 keep).  The profile slot is derived
    from the abstract itself, so its evidence text is still a verbatim quote.
    Only include-type criteria qualify; exclusions stay literal + fail-closed.
    """
    if criterion.get("type") == "exclude":
        return None
    facet = criterion.get("facet")
    terms = [t.lower() for t in criterion.get("any_of") or [criterion.get("text", "")]]

    if facet == "population":
        from profile import population_matches

        pop = profile.get("population") or {}
        matched, proven = population_matches(pop.get("text"), profile.get("species"), terms)
        if proven:
            return None
        ok = matched
        if not ok:
            # condition-level criterion ("heart failure with reduced ejection
            # fraction") against a population slot phrased differently ("patients
            # with ... class II-IV heart failure"): require the criterion's own
            # content words to co-occur in the abstract, then quote that window.
            ok = _content_overlap(criterion, abstract or title)
        if not ok:
            return None
        ev = pop.get("evidence")
        if ev and _verify(ev, abstract or title):
            return ev, build_locator(base, "abstract" if _verify(ev, abstract) else "title", _chars_of(abstract if _verify(ev, abstract) else title, ev))
        return _content_support(criterion, abstract, title, base)

    if facet == "study_type":
        design = (profile.get("design") or {}).get("value")
        wants = _study_type_wants(terms)
        if not wants or not design or design not in wants or _study_type_conflicts(wants[0], design):
            return None
        ev = (profile.get("design") or {}).get("evidence")
        if ev and _verify(ev, abstract or title):
            # the slot window is wider than the matched word; keep the sentence
            return ev, build_locator(base, "abstract" if _verify(ev, abstract) else "title", _chars_of(abstract if _verify(ev, abstract) else title, ev))
        return None

    if facet == "intervention":
        terms_all: list[str] = []
        for t in profile.get("intervention", {}).get("terms") or []:
            terms_all.append(str(t).lower())
        if terms_all and any(any(x in t for t in terms_all) for x in terms if len(x) > 4):
            ev = (profile.get("intervention") or {}).get("evidence")
            if ev and _verify(ev, abstract or title):
                return ev, build_locator(base, "abstract" if _verify(ev, abstract) else "title", _chars_of(abstract if _verify(ev, abstract) else title, ev))
        return None
    if facet == "outcome" or facet == "context":
        if _content_overlap(criterion, abstract or title):
            return _content_support(criterion, abstract, title, base)
        return None
    return None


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
        numeric = _numeric_conflict(criterion, abstract, title)
        if numeric:
            field = abstract if _verify(numeric, abstract) else title
            chars = _chars_of(field, numeric)
            quote_stats["checked"] += 1
            quote_stats["verified"] += 1
            hit.update(
                {
                    "state": "mismatch",
                    "polarity": "negative",
                    "quote": numeric,
                    "locator": build_locator(base_locator, "abstract" if field == abstract else "title", chars),
                    "quote_verified": True,
                    "strength": "strong",
                    "match_basis": "numeric_bound",
                }
            )
            hits.append(hit)
            continue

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
        # when the profile design equals that tag, but only with a verbatim
        # quote: a tag without locatable evidence stays unknown, never match.
        # For an OR-list ("review, meta-analysis or economic evaluation") the
        # design only has to be *one* of the tags, so membership anywhere counts.
        if not abs_match and criterion.get("type") == "exclude" and criterion.get("facet") == "study_type":
            design = (profile.get("design") or {}).get("value")
            wanted = _study_type_wants(terms)
            applies = design in ("review", "economic") and any(w in ("review", "economic") for w in wanted)
            if design and (applies or design in wanted):
                ev = (profile.get("design") or {}).get("evidence")
                quote = None
                locator = None
                if ev:
                    # The design sentence is taken from abstract first, title as
                    # fallback; cite whichever field actually contains it.
                    for field_name, field_text in (("abstract", abstract), ("title", title)):
                        if field_text and _verify(ev, field_text):
                            quote = ev
                            locator = build_locator(base_locator, field_name, _chars_of(field_text, ev))
                            break
                if not quote:
                    hit.update(
                        {
                            "state": "unknown",
                            "polarity": "none",
                            "quote": None,
                            "locator": None,
                            "quote_verified": None,
                            "strength": None,
                            "match_basis": "design_tag_unquoted",
                        }
                    )
                    hits.append(hit)
                    continue
                quote_stats["checked"] += 1
                quote_stats["verified"] += 1
                hit.update(
                    {
                        "state": "match",
                        "polarity": "positive",
                        "quote": quote,
                        "locator": locator,
                        "quote_verified": True,
                        "strength": "strong",
                        "match_basis": "design_tag",
                    }
                )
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

        # 5. facet-level corroboration from the record's own profile, then unknown
        support = _profile_support(criterion, profile, abstract, title, base_locator)
        if support:
            quote, locator = support
            quote_stats["checked"] += 1
            quote_stats["verified"] += 1
            hit.update(
                {
                    "state": "match",
                    "polarity": "positive",
                    "quote": quote,
                    "locator": locator,
                    "quote_verified": True,
                    "strength": "moderate",
                    "match_basis": "profile_facet",
                }
            )
            hits.append(hit)
            continue

        hit["quote"] = None
        hit["locator"] = None
        hit["quote_verified"] = None
        hits.append(hit)

    # title traps: for a required population/object/study_type criterion, a
    # title hit combined with an abstract-side mismatch or unknown for the
    # same facet is a trap (title keywords outrun the actual content).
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
    title_traps = _dedup_traps(title_traps)

    missing = [k for k, ok in (("title", has_title), ("abstract", has_abstract), ("year", rec.get("_year") is not None)) if not ok]
    return {
        "hits": hits,
        "title_traps": title_traps,
        "quote_stats": quote_stats,
        "missing_fields": missing,
        "has_abstract": has_abstract,
        "title_only_count": title_only_count,
    }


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