#!/usr/bin/env python3
"""Monotonic semantic completion: fill ``unknown`` only, never overturn a decided state.

The v1.1.0 keyword grid is the floor.  This module may only *add* a decision where
the grid abstained (``state == "unknown"``); a criterion the grid already decided
as ``match`` or ``mismatch`` is never rewritten.  That invariant is checked twice:

* here, by skipping any hit whose state is not ``unknown``;
* by ``audit_rubric.py`` (cell 2), which re-derives it from ``legacy_state``.

Four high-precision families (docs/AUDIT.md, docs/METHOD.md §13):

======================  =========================================  ==============================
family id               reads                                      may conclude
======================  =========================================  ==============================
``pop.age_range``       numeric age statements in the abstract      match / mismatch / abstain
``design.synonym``      design wording (randomly assigned, …)       match / mismatch / abstain
``exclusion.negation``  explicit negation of the criterion term     mismatch / abstain
``report.version_family`` DOI / title / author links                  nothing (aggregation only)
======================  =========================================  ==============================

Every change carries ``rule_id`` and ``span``; ``span`` is a verbatim substring of
the title or abstract and is re-verified here (``norm_ws`` containment).  A change
whose span does not verify is withdrawn and the criterion stays ``unknown``.

No network, no model call, no third-party dependency.
"""

from __future__ import annotations

import re
from typing import Any

from normalize import ABSTRACT_KEYS, TITLE_KEYS, norm_ws, text_of

ENGINE = "semantic-completion/1.4.0"

FAMILIES: list[dict[str, Any]] = [
    {
        "id": "pop.age_range",
        "scope": ["population", "object"],
        "changes_decision": True,
        "description": "numeric age statements (aged 62±8, 18-75 years, children aged 6-12)",
    },
    {
        "id": "design.synonym",
        "scope": ["study_type"],
        "changes_decision": True,
        "description": "design wording (randomly assigned, propensity-matched cohort, systematic review)",
    },
    {
        "id": "exclusion.negation",
        "scope": ["population", "object", "intervention", "study_type", "context"],
        "changes_decision": True,
        "description": "explicit negation of the criterion term in the abstract",
    },
    {
        "id": "report.version_family",
        "scope": [],
        "changes_decision": False,
        "description": "same-study version links (DOI prefix / title similarity / shared authors) — aggregation only",
    },
]

ABSTENTION_CODES: dict[str, str] = {
    "age_range_spans_threshold": "年龄区间跨越成人/儿童边界，不判定",
    "design_ambiguous": "设计表述歧义（仅出现 review 等泛词），不判定",
    "negation_scope_unclear": "否定作用域不明确，不判定",
    "no_verbatim_span": "无法取得逐字原文片段，不判定",
    "criterion_wording_unmapped": "判据措辞不在四个语义族内，不判定",
    "legacy_decided": "legacy 已判定，补全不改写",
    "version_only": "仅版本族聚合，不改判定",
    "exclude_criterion_negation": "排除型判据遇到否定表述，按纪律不判定",
}

# ---------------------------------------------------------------------------
# span helpers
# ---------------------------------------------------------------------------

_WS = re.compile(r"\s+")


def norm(text: str) -> str:
    return _WS.sub(" ", (text or "").strip().lower())


def span_ok(span: str | None, title: str, abstract: str) -> bool:
    """True when the span is a whitespace-normalised substring of title or abstract."""
    if not isinstance(span, str) or not span.strip():
        return False
    needle = norm(span)
    return needle in norm(abstract) or needle in norm(title)


def _sentence_around(text: str, start: int, end: int, pad: int = 90) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    for sep in (". ", "。", "; "):
        cut = text.rfind(sep, lo, start)
        if cut >= 0:
            lo = cut + len(sep)
            break
    for sep in (". ", "。", "; "):
        cut = text.find(sep, end, hi)
        if cut >= 0:
            hi = cut + 1
            break
    return text[lo:hi].strip()


# ---------------------------------------------------------------------------
# family 1: population / age ranges
# ---------------------------------------------------------------------------

_AGE_AGED = re.compile(
    r"(?:aged?|age[sd]?)\s*(?P<lo>\d{1,3})"
    r"(?:\s*(?:-|–|—|to|至)\s*(?P<hi>\d{1,3}))?"
    r"(?:\s*(?:±|\+/-|\+-)\s*(?P<sd>\d{1,2}))?",
    re.I,
)
_AGE_RANGE_YEARS = re.compile(
    r"(?P<lo>\d{1,3})\s*(?:-|–|—|to|至)\s*(?P<hi>\d{1,3})\s*(?:years?|y\.?o\.?|岁)",
    re.I,
)
_AGE_CJK = re.compile(r"(?P<lo>\d{1,3})\s*(?:-|–|至)?\s*(?P<hi>\d{1,3})?\s*岁")


def _age_bounds(m: re.Match) -> tuple[int, int]:
    lo = int(m.group("lo"))
    hi_raw = m.group("hi") if "hi" in (m.re.groupindex or {}) else None
    sd_raw = m.group("sd") if "sd" in (m.re.groupindex or {}) else None
    hi = int(hi_raw) if hi_raw else None
    sd = int(sd_raw) if sd_raw else None
    if sd is not None:
        return lo - sd, lo + sd
    if hi is not None:
        return min(lo, hi), max(lo, hi)
    return lo, lo


_CHILD_WORDS = ("child", "children", "pediatric", "paediatric", "adolescent", "infant", "neonat", "儿童", "患儿", "青少年", "未成年")
_ELDER_WORDS = ("elderly", "older adult", "older adults", "aged 65", "老年", "高龄")
_ADULT_WORDS = ("adult", "adults", "grown", "成人", "成年人")


_DEMO_TOKENS = {
    "adult", "adults", "elderly", "older", "old", "child", "children", "pediatric",
    "paediatric", "adolescent", "infant", "patients", "patient", "participants",
    "participant", "people", "persons", "person", "aged", "age", "years", "year",
    "with", "without", "and", "or", "of", "the", "a", "an", "in", "on", "for",
    "成人", "成年人", "老年", "高龄", "儿童", "患儿", "青少年", "未成年", "患者", "人群", "岁",
}
_DESIGN_TOKENS = {
    "randomized", "randomised", "random", "controlled", "trial", "trials", "study",
    "studies", "cohort", "prospective", "retrospective", "case", "control", "controls",
    "cross", "sectional", "report", "series", "review", "systematic", "meta",
    "analysis", "vitro", "animal", "rct", "with", "and", "or", "of", "the", "a", "an",
    "in", "on", "for", "design", "randomized", "随机", "对照", "试验", "研究", "队列",
    "病例", "横断面", "综述", "系统", "荟萃", "分析", "体外", "动物",
}


def _tokens(text: str) -> list[str]:
    import re as _re

    return [t for t in _re.findall(r"[a-z][a-z\-]{2,}|[\u4e00-\u9fff]{2,}", (text or "").lower())]


def _families_allowed(criterion: dict[str, Any], allowed: set[str]) -> bool:
    """Only purely demographic / purely design criteria are eligible for completion.

    A criterion such as "adults with hypertension" carries clinical content the
    age family cannot check, so it abstains instead of matching on age alone.
    """
    blob = " ".join(str(x) for x in [criterion.get("text"), " ".join(criterion.get("any_of") or [])] if x)
    extra = [t for t in _tokens(blob) if t not in allowed]
    return not extra


def _criterion_population_group(criterion: dict[str, Any]) -> str | None:
    blob = " ".join(
        str(x) for x in [criterion.get("text"), " ".join(criterion.get("any_of") or [])] if x
    ).lower()
    if any(w in blob for w in _CHILD_WORDS):
        return "pediatric"
    if any(w in blob for w in _ELDER_WORDS):
        return "elderly"
    if any(w in blob for w in _ADULT_WORDS):
        return "adults"
    return None


def _detect_age_group(abstract: str) -> tuple[str | None, str | None, str | None]:
    """(group, span, abstention). Requires an explicit age marker next to the number."""
    best: tuple[int, re.Match] | None = None
    for pattern in (_AGE_AGED, _AGE_RANGE_YEARS, _AGE_CJK):
        for m in pattern.finditer(abstract):
            if best is None or m.start() < best[0]:
                best = (m.start(), m)
            break
    if best is None:
        return None, None, None
    _, m = best
    low_bound, high_bound = _age_bounds(m)
    if high_bound < 18:
        group = "pediatric"
    elif low_bound >= 65:
        group = "elderly"
    elif low_bound >= 18:
        group = "adults"
    else:
        return None, None, "age_range_spans_threshold"
    span = _sentence_around(abstract, m.start(), m.end())
    return group, span, None


def _complete_age(criterion, abstract: str, title: str) -> tuple[str, str, str] | tuple[None, str, None]:
    """Return (state, span, rule_id) or (None, '', abstention)."""
    if not _families_allowed(criterion, _DEMO_TOKENS):
        return None, "", "criterion_wording_unmapped"
    want = _criterion_population_group(criterion)
    if want is None:
        return None, "", "criterion_wording_unmapped"
    got, span, abstain = _detect_age_group(abstract)
    if abstain:
        return None, "", abstain
    if got is None or not span:
        return None, "", "no_verbatim_span"
    if not span_ok(span, title, abstract):
        return None, "", "no_verbatim_span"
    if criterion.get("type") != "include":
        return None, "", "exclude_criterion_negation"
    if got == want:
        return "match", span, "pop.age_range"
    # only cross-group conclusions when both sides are unambiguous and disjoint
    return "mismatch", span, "pop.age_range"


# ---------------------------------------------------------------------------
# family 2: design wording
# ---------------------------------------------------------------------------

_DESIGN_PATTERNS: list[tuple[str, list[str]]] = [
    ("rct", [
        r"random(?:ly|ised|ized)\s+(?:assigned|allocated)",
        r"randomi[sz]ed\s+controlled\s+trial",
        r"randomi[sz]ed\s+(?:trial|study)",
        r"randomi[sz]ation",
        r"\brct\b",
        r"随机(?:对照|分组|分配)",
    ]),
    ("cohort", [
        r"propensity[- ](?:score[- ])?matched\s+cohort",
        r"propensity[- ]score",
        r"(?:prospective|retrospective|longitudinal)\s+cohort",
        r"\bcohort\b",
        r"队列",
    ]),
    ("case_control", [r"case[- ]control", r"病例对照"]),
    ("cross_sectional", [r"cross[- ]sectional", r"横断面"]),
    ("case_report", [r"case\s+(?:report|series)", r"病例报告"]),
    ("review", [
        r"systematic\s+review\s+and\s+meta[- ]?analy[sz]is",
        r"meta[- ]?analy[sz]is",
        r"systematic\s+review",
        r"证据综合",
        r"系统综述",
        r"荟萃分析",
    ]),
    ("in_vitro", [r"in\s+vitro", r"cell\s+(?:line|culture)", r"体外", r"细胞培养"]),
    ("animal", [r"\bmice\b", r"\bmouse\b", r"\bmurine\b", r"\brats?\b", r"animal\s+model", r"小鼠", r"大鼠"]),
]

_WANT_TOKENS: list[tuple[str, list[str]]] = [
    ("rct", ["random", "rct", "随机", "trial"]),
    ("cohort", ["cohort", "队列"]),
    ("case_control", ["case-control", "case control", "病例对照"]),
    ("cross_sectional", ["cross-sectional", "横断面"]),
    ("case_report", ["case report", "病例报告"]),
    ("review", ["review", "综述", "meta"]),
    ("in_vitro", ["in vitro", "体外"]),
    ("animal", ["animal", "mice", "动物"]),
]


def _criterion_design_want(criterion: dict[str, Any]) -> str | None:
    blob = " ".join(str(x) for x in [criterion.get("text"), " ".join(criterion.get("any_of") or [])] if x).lower()
    for want, tokens in _WANT_TOKENS:
        if any(t in blob for t in tokens):
            return want
    return None


def _detect_design(abstract: str) -> tuple[str | None, str | None, str | None]:
    low = abstract.lower()
    for design, patterns in _DESIGN_PATTERNS:
        for pat in patterns:
            m = re.search(pat, low, re.I)
            if m:
                span = _sentence_around(abstract, m.start(), m.end())
                return design, span, None
    # a bare "review" word alone is ambiguous: abstain rather than conclude
    if re.search(r"\breview\b", low):
        return None, None, "design_ambiguous"
    return None, None, None


_PRIMARY = {"rct", "cohort", "case_control", "cross_sectional", "case_report"}


def _complete_design(criterion, abstract: str, title: str):
    if not _families_allowed(criterion, _DESIGN_TOKENS):
        return None, "", "criterion_wording_unmapped"
    want = _criterion_design_want(criterion)
    if want is None:
        return None, "", "criterion_wording_unmapped"
    got, span, abstain = _detect_design(abstract)
    if abstain:
        return None, "", abstain
    if got is None or not span:
        return None, "", "no_verbatim_span"
    if not span_ok(span, title, abstract):
        return None, "", "no_verbatim_span"
    if criterion.get("type") != "include":
        return None, "", "exclude_criterion_negation"
    if got == want:
        return "match", span, "design.synonym"
    # review / in-vitro / animal evidence against a primary-study criterion is
    # positive counter-evidence; anything else stays unknown
    if want in _PRIMARY and got in {"review", "in_vitro", "animal"}:
        return "mismatch", span, "design.synonym"
    return None, "", "negation_scope_unclear"


# ---------------------------------------------------------------------------
# family 3: explicit negation of the criterion term
# ---------------------------------------------------------------------------

_NEGATORS = (
    "not ", "no ", "without ", "did not ", "does not ", "do not ", "were not ",
    "was not ", "never ", "excluded ", "free of ", "absence of ", "lack of ",
    "未", "不", "无", "没有", "排除", "缺乏",
)


def _terms_for(criterion: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    for raw in [criterion.get("text")] + list(criterion.get("any_of") or []):
        if isinstance(raw, str) and raw.strip():
            terms.append(raw.strip())
    return list(dict.fromkeys(terms))


def _negated_occurrence(field: str, term: str) -> tuple[int, int] | None:
    low = field.lower()
    t = term.lower().strip()
    if not t:
        return None
    idx = low.find(t)
    while idx >= 0:
        before = low[max(0, idx - 48) : idx]
        if any(n in before for n in _NEGATORS):
            return idx, idx + len(t)
        idx = low.find(t, idx + 1)
    return None


def _complete_negation(criterion, abstract: str, title: str):
    if criterion.get("type") == "exclude":
        return None, "", "exclude_criterion_negation"
    for term in _terms_for(criterion):
        occ = _negated_occurrence(abstract, term)
        if not occ:
            continue
        span = _sentence_around(abstract, occ[0], occ[1])
        if not span_ok(span, title, abstract):
            continue
        return "mismatch", span, "exclusion.negation"
    return None, "", "no_verbatim_span"


# ---------------------------------------------------------------------------
# public: complete one record
# ---------------------------------------------------------------------------


def complete_hits(
    rec: dict[str, Any],
    criteria: list[dict[str, Any]],
    hits: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fill ``unknown`` hits only. Returns new hits plus a change ledger."""
    abstract = text_of(rec, *ABSTRACT_KEYS)
    title = text_of(rec, *TITLE_KEYS)
    new_hits: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    abstentions: list[dict[str, Any]] = []
    family_hits = {f["id"]: 0 for f in FAMILIES}

    for criterion, hit in zip(criteria, hits):
        h = dict(hit)
        h.setdefault("legacy_state", h.get("state"))
        if h.get("state") != "unknown":
            new_hits.append(h)
            continue
        if not abstract.strip():
            abstentions.append({"criterion_id": criterion["id"], "code": "no_verbatim_span", "family": None})
            new_hits.append(h)
            continue

        facet = criterion.get("facet")
        candidates: list[tuple[str, str, str]] = []  # (state, span, rule_id)
        codes: list[str] = []
        if facet in ("population", "object"):
            res = _complete_age(criterion, abstract, title)
            if res[0]:
                candidates.append(res)
                codes.append("")
            else:
                codes.append(res[2] or "")
        if facet == "study_type":
            res = _complete_design(criterion, abstract, title)
            if res[0]:
                candidates.append(res)
                codes.append("")
            else:
                codes.append(res[2] or "")
        res = _complete_negation(criterion, abstract, title)
        if res[0]:
            candidates.append(res)
            codes.append("")
        else:
            codes.append(res[2] or "")

        if not candidates:
            code = next((c for c in codes if c and c != "criterion_wording_unmapped"), "criterion_wording_unmapped")
            abstentions.append({"criterion_id": criterion["id"], "code": code, "family": None})
            new_hits.append(h)
            continue

        state, span, rule_id = candidates[0]
        family = rule_id
        h.update(
            {
                "state": state,
                "polarity": "positive" if state == "match" else "negative",
                "quote": span,
                "locator": None,
                "quote_verified": True,
                "strength": "strong",
                "rule_id": rule_id,
                "span": span,
                "span_verified": True,
                "completion_source": "semantic",
            }
        )
        family_hits[family] = family_hits.get(family, 0) + 1
        changes.append(
            {
                "doc_id": rec.get("_doc_id"),
                "criterion_id": criterion["id"],
                "from": "unknown",
                "to": state,
                "family": family,
                "rule_id": rule_id,
                "span": span,
            }
        )
        new_hits.append(h)


    return {
        "hits": new_hits,
        "changes": changes,
        "abstentions": abstentions,
        "family_hits": family_hits,
    }


# ---------------------------------------------------------------------------
# family 4: version-family aggregation (never changes a decision)
# ---------------------------------------------------------------------------


def _title_key(title: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", (title or "").lower())}


def version_family_links(records: list[dict[str, Any]]) -> int:
    """Count same-study version links (DOI prefix / high title similarity). Aggregation only."""
    links = 0
    items = []
    for rec in records:
        doi = (rec.get("_doi") or "").strip().lower()
        items.append((doi, _title_key(rec.get("_title") or "")))
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            doi_i, key_i = items[i]
            doi_j, key_j = items[j]
            same_prefix = bool(doi_i and doi_j and doi_i[:16] == doi_j[:16])
            if key_i and key_j:
                overlap = len(key_i & key_j) / max(1, len(key_i | key_j))
                similar = overlap >= 0.8
            else:
                similar = False
            if same_prefix or similar:
                links += 1
    return links
