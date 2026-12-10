#!/usr/bin/env python3
"""Structured literature profile: six slots, abstract-first, title as backup.

population / design / intervention / outcome / year / species.  Every slot
carries evidence text and a locator.  A record with no extractable profile
gets profile_completeness=0 and is screened as pending.
"""

from __future__ import annotations

import re
from typing import Any

from normalize import ABSTRACT_KEYS, TITLE_KEYS, year_of

DESIGN_PATTERNS: list[tuple[str, list[str]]] = [
    ("rct", ["randomized controlled trial", "randomised controlled trial", "randomized", "randomised", "randomly assigned", "randomly allocated", "double-blind", "double blind", "随机对照", "随机分组"]),
    ("cohort", ["cohort", "prospective", "longitudinal", "retrospective", "队列", "前瞻性", "回顾性", "纵向"]),
    ("case_control", ["case-control", "case control", "病例对照"]),
    ("cross_sectional", ["cross-sectional", "cross sectional", "survey", "横断面", "问卷调查"]),
    ("case_report", ["case report", "case series", "病例报告", "个案"]),
    ("review", ["systematic review", "meta-analysis", "meta analysis", "metaanalysis", "review", "综述", "meta 分析", "荟萃"]),
    ("economic", ["cost-utility", "cost-effectiveness", "cost benefit analysis", "economic evaluation", "经济评价", "成本效果"]),
    ("in_vitro", ["in vitro", "cell line", "cultured cells", "体外", "细胞系", "细胞株"]),
    ("animal", ["mice", "mouse", "rats", "rat", "murine", "animal model", "in vivo", "rabbit", "rabbits", "zebrafish", "小鼠", "大鼠", "兔子", "动物"]),
    ("computational", ["benchmark", "dataset", "simulation", "algorithm", "model training", "machine learning", "deep learning", "算法", "数据集", "仿真", "模型训练"]),
]

SPECIES_PATTERNS: list[tuple[str, list[str]]] = [
    ("human", ["patients", "participants", "adults", "children", "pediatric", "elderly", "women", "men", "subjects", "volunteers", "clinical", "患者", "参与者", "人群", "成人", "儿童", "受试者"]),
    ("animal", ["mice", "mouse", "rats", "rat", "murine", "animal model", "rabbit", "rabbits", "zebrafish", "小鼠", "大鼠", "兔子", "动物模型"]),
    ("cell", ["cell line", "cultured", "in vitro", "细胞系", "细胞株", "体外"]),
    ("material", ["material", "sample", "specimen", "材料", "样品", "样本材料"]),
]

def contains_term(text_low: str, term: str) -> bool:
    """Substring test with word boundaries for short ASCII terms.

    Without this, "rat" matches "hazard ratio" and every trial abstract is
    misclassified as an animal study.  Long phrases and CJK terms stay
    substring-only (they do not occur inside other words).
    """
    t = term.lower()
    if re.search(r"[\u4e00-\u9fff]", t) or len(t) > 6:
        return t in text_low
    return re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", text_low) is not None


NEGATION_WORDS = (
    "not", "no", "without", "excluding", "except", "neither", "never",
    "lacks", "lack of", "absence", "unlike", "non-",
    "非", "不", "无", "除外", "缺乏", "未见", "没有", "排除",
)


def negated_before(text_low: str, idx: int, window: int = 24) -> bool:
    """Is the term at text_low[idx:] negated?

    Only a short window immediately before the term counts, and each word is
    matched on word boundaries.  A wide window over abstract prose is wrong:
    "regardless of the presence or absence of type 2 diabetes" would count as a
    negation for anything up to ~90 chars later, flipping real RCTs to unknown.
    """
    pre = text_low[max(0, idx - window): idx]
    for w in NEGATION_WORDS:
        if re.search(r"[\u4e00-\u9fff]", w):
            if w in pre:
                return True
        elif re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", pre):
            return True
    return False

POPULATION_PATTERNS: list[str] = [
    "adults with", "adult patients with", "patients with", "children with", "pediatric",
    "elderly", "women with", "men with", "participants", "subjects", "adults",
    "mice", "rats", "murine", "samples of", "materials", "patient cohort",
    "患者", "成人", "儿童", "老年", "女性", "男性", "受试者", "参与者",
]

INTERVENTION_HINTS: list[str] = [
    "therapy", "treatment", "intervention", "inhibitor", "agonist", "antagonist",
    "vaccine", "surgery", "dose", "drug", "administered", "received", "regimen",
    "治疗", "干预", "抑制剂", "受体", "疫苗", "给药", "剂量",
]

OUTCOME_HINTS: list[str] = [
    "mortality", "death", "hospitalization", "recurrence", "survival", "efficacy",
    "safety", "response rate", "remission", "progression", "outcome", "endpoint",
    "死亡", "住院", "复发", "生存", "疗效", "安全", "缓解", "进展", "终点",
]


def _evidence_window(text: str, term: str, width: int = 120) -> str | None:
    """Return a raw substring of text around the first case-insensitive hit of term."""
    idx = text.lower().find(term.lower())
    if idx < 0:
        return None
    start = max(0, idx - width)
    end = min(len(text), idx + len(term) + width)
    # extend to sentence boundaries
    prefix = text[start:idx]
    m = list(re.finditer(r"(?<=[.!?。！？])\s+", prefix))
    if m:
        start += m[-1].end()
    suffix = text[idx + len(term): end]
    m = list(re.finditer(r"(?<=[.!?。！？])\s+", suffix))
    if m:
        end = idx + len(term) + m[0].start()
    quote = text[start:end].strip()
    if not quote:
        return None
    if len(quote) > 300:
        mid = quote.find(term)
        if mid < 0:
            mid = len(quote) // 2
        start2 = max(0, mid - 120)
        end2 = min(len(quote), mid + len(term) + 120)
        quote = quote[start2:end2].strip()
    return quote


def abstract_field(rec: dict[str, Any]) -> str:
    """Re-exported from normalize for this module's imports."""
    from normalize import text_of

    return text_of(rec, *ABSTRACT_KEYS)


def title_field(rec: dict[str, Any]) -> str:
    from normalize import text_of

    return text_of(rec, *TITLE_KEYS)


def profile_record(rec: dict[str, Any], locator: str) -> dict[str, Any]:
    """Build the six-slot profile.  locator is the record base locator string."""
    abstract = abstract_field(rec)
    title = title_field(rec)
    year = year_of(rec)
    blob = (abstract + " " + title).lower()

    # --- design: an explicit design marker in the TITLE wins over the abstract.
    # A "Systematic Review and Meta-Analysis" of randomised trials must not be
    # classified rct just because its abstract says "randomized trials".
    title_low = title.lower()
    TITLE_DESIGN = (
        ("review", ["systematic review", "meta-analysis", "meta analysis", "scoping review", "narrative review", "review of"]),
        ("economic", ["cost-utility analysis", "cost-effectiveness analysis", "economic evaluation"]),
        ("rct", ["randomized controlled trial", "randomised controlled trial", "randomized trial", "randomised trial", "a randomized", "a randomised"]),
        ("cohort", ["cohort study", "prospective cohort", "retrospective cohort"]),
        ("case_report", ["case report", "case series"]),
    )
    design = "unknown"
    design_evidence = ""
    title_design = None
    for tag, pats in TITLE_DESIGN:
        for p in pats:
            if contains_term(title_low, p):
                title_design = (tag, p)
                break
        if title_design:
            break
    if title_design:
        design, design_evidence = title_design[0], _evidence_window(title, title_design[1]) or title_design[1]
    else:
        for source_text, src_kind in ((abstract, "abstract"), (title, "title")):
            low = source_text.lower()
            found = None
            for tag, pats in DESIGN_PATTERNS:
                for p in pats:
                    if contains_term(low, p):
                        idx = low.find(p)
                        if negated_before(low, idx):
                            continue
                        found = (tag, p)
                        break
                if found:
                    break
            if found:
                design, design_evidence = found[0], _evidence_window(source_text, found[1]) or found[1]
                break

    # species (abstract first, title as backup)
    species = "unknown"
    for source_text in (abstract, title):
        low = source_text.lower()
        for tag, pats in SPECIES_PATTERNS:
            if any(contains_term(low, p) for p in pats):
                species = tag
                break
        if species != "unknown":
            break
    if species == "unknown" and re.search(r"\b(human|clinical|patient)\b", blob):
        species = "human"

    # population terms (abstract first; title only as a fallback)
    population_terms: list[str] = []
    population_evidence = ""
    for source_text, src_kind in ((abstract, "abstract"), (title, "title")):
        found_terms: list[str] = []
        found_evidence = ""
        low = source_text.lower()
        for p in POPULATION_PATTERNS:
            if contains_term(low, p):
                found_terms.append(p)
                if not found_evidence:
                    found_evidence = _evidence_window(source_text, p) or p
        if found_terms:
            population_terms = found_terms
            population_evidence = found_evidence
            break
    population_terms = _dedup_terms(population_terms)

    # intervention terms
    intervention_terms: list[str] = []
    intervention_evidence = ""
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9 \-]{2,40}(?:inhibitor|agonist|antagonist|therapy|treatment|intervention|vaccine|surgery|drug|agent|regimen|algorithm|model|system|tool)", blob):
        term = m.group(0).strip()
        if term not in intervention_terms and term not in STOP_WORDS:
            intervention_terms.append(term)
    # also capture named phrases before "in patients/with"
    for m in re.finditer(r"([A-Z][A-Za-z0-9 \-]{2,40}(?:inhibitor|agonist|antagonist|therapy|vaccine|drug|agent))\s+(?:in|on|for)", blob):
        term = m.group(1).strip()
        if term not in intervention_terms:
            intervention_terms.append(term)
    intervention_terms = _dedup_terms(intervention_terms)[:8]
    if intervention_terms and not intervention_evidence:
        intervention_evidence = _evidence_window(abstract or title, intervention_terms[0]) or intervention_terms[0]

    # outcome terms
    outcome_terms: list[str] = []
    outcome_evidence = ""
    for p in OUTCOME_HINTS:
        if p in blob and len(p) >= 4:
            outcome_terms.append(p)
    outcome_terms = _dedup_terms(outcome_terms)[:6]
    if outcome_terms and not outcome_evidence:
        outcome_evidence = _evidence_window(abstract or title, outcome_terms[0]) or outcome_terms[0]

    # context terms from title keywords not otherwise used
    context_terms = _dedup_terms([t for t in re.findall(r"[A-Za-z]{4,20}", title) if t.lower() not in {"study", "analysis", "review", "patients", "effects", "effect"}][:6])

    slots_filled = sum(
        [
            bool(design != "unknown"),
            bool(species != "unknown"),
            bool(population_terms),
            bool(intervention_terms),
            bool(outcome_terms),
            year is not None,
        ]
    )
    completeness = round(slots_filled / 6.0, 2)

    profile = {
        "population": {"text": ", ".join(population_terms) or None, "terms": population_terms, "evidence": population_evidence or None, "locator": _slot_locator(locator, "abstract" if abstract else "title")},
        "design": {"value": design, "evidence": design_evidence or None, "locator": _slot_locator(locator, "abstract" if abstract else "title")},
        "intervention": {"terms": intervention_terms, "evidence": intervention_evidence or None, "locator": _slot_locator(locator, "abstract" if abstract else "title")},
        "outcome": {"terms": outcome_terms, "evidence": outcome_evidence or None, "locator": _slot_locator(locator, "abstract" if abstract else "title")},
        "year": year,
        "species": species,
        "context_terms": context_terms,
        "profile_completeness": completeness,
    }
    return profile


STOP_WORDS = {
    "randomized controlled trial", "randomised controlled trial", "double-blind", "double blind",
    "the", "and", "for", "with", "from", "study", "studies", "patients", "treatment",
}

DESIGN_ORDER = ["rct", "cohort", "case_control", "cross_sectional", "case_report", "review", "in_vitro", "animal", "computational", "other", "unknown"]


def design_score(design: str, question_type: str) -> float:
    base = {
        "rct": 1.0,
        "cohort": 0.85,
        "case_control": 0.70,
        "cross_sectional": 0.60,
        "case_report": 0.45,
        "review": 0.35,
        "in_vitro": 0.40,
        "animal": 0.45,
        "computational": 0.50,
        "other": 0.50,
        "unknown": 0.40,
    }
    if question_type == "synthesis" and design == "review":
        return 0.9
    return base.get(design, 0.4)


def _slot_locator(base: str, field: str) -> str:
    if base and "#" in base:
        return f"{base}.{field}"
    return f"{base}#{field}"


def _dedup_terms(terms: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for t in terms:
        key = t.lower().strip()
        if key and key not in seen:
            seen.add(key)
            out.append(t.strip())
    return out


def population_matches(pop_text: str | None, species: str, criterion_terms: list[str]) -> tuple[bool, bool]:
    """(match, mismatch_proven).  Population criterion vs profile."""
    if not pop_text:
        return False, False
    t = pop_text.lower()
    if any("adult" in x or "成人" in x for x in criterion_terms):
        if any(p in t for p in ("pediatric", "child", "儿童", "adolescent")):
            return False, True
        if "adult" in t or "成人" in t or "patient" in t:
            return True, False
        if species == "animal":
            return False, True
    if any("child" in x or "儿童" in x for x in criterion_terms):
        if any(p in t for p in ("pediatric", "child", "儿童", "adolescent")):
            return True, False
        if any(p in t for p in ("adult", "成人", "elderly", "老年")):
            return False, True
    if any("patient" in x or "患者" in x for x in criterion_terms):
        if "patient" in t or "患者" in t or "participant" in t or "受试者" in t or "subject" in t:
            return True, False
        if species in ("animal", "cell", "material"):
            return False, True
    if any("mice" in x or "小鼠" in x or "rat" in x or "大鼠" in x for x in criterion_terms):
        if any(p in t for p in ("mice", "mouse", "rat", "小鼠", "大鼠", "murine", "animal")):
            return True, False
    return False, False