#!/usr/bin/env python3
"""Criteria extraction and numbering (I1..., E1...).

Priority of sources (highest first): annotation_standard / labeling_guide /
codebook / screening_rules, then inclusion[] / exclusion[], then
retrieval_scope / pico, then research question + task.md (derived lines).

Every criterion carries a source anchor; nothing is invented by the model.
"""

from __future__ import annotations

import json
import re
from typing import Any

from normalize import parse_year_window, token_set

FACETS = ("population", "object", "intervention", "comparison", "outcome", "time", "study_type", "context")

FACET_KEY_MAP = {
    "population": "population",
    "人群": "population",
    "participants": "population",
    "subjects": "population",
    "species": "population",
    "object": "object",
    "对象": "object",
    "intervention": "intervention",
    "干预": "intervention",
    "exposure": "intervention",
    "method": "intervention",
    "方法": "intervention",
    "comparison": "comparison",
    "对照组": "comparison",
    "c": "comparison",
    "outcome": "outcome",
    "结局": "outcome",
    "结果": "outcome",
    "time": "time",
    "时间": "time",
    "year": "time",
    "years": "time",
    "窗口": "time",
    "study_type": "study_type",
    "design": "study_type",
    "类型": "study_type",
    "研究设计": "study_type",
    "context": "context",
    "背景": "context",
    "topic": "context",
    "主题": "context",
    "scope": "context",
    "范围": "context",
    "settings": "context",
}

RULE_WORDS = ("include", "exclude", "must", "only", "limit", "纳入", "排除", "仅限", "必须", "不得", "除外", "限定")

CASE_TEXT_KEYS = (
    "case_id",
    "id",
    "research_question",
    "question",
    "research_question_zh",
    "topic",
    "title",
    "研究问题",
    "任务",
    "task",
)
# Standard list under keys that describe inclusion/exclusion scope.
STANDARD_KEYS = ("annotation_standard", "annotation_guide", "labeling_guide", "labeling_standard", "codebook", "screening_rules", "标注标准", "标注指南")

BUILTIN_SYNONYMS: dict[str, list[str]] = {
    "rct": ["randomized controlled trial", "randomised controlled trial", "randomized", "randomly assigned"],
    "randomized controlled trial": ["rct", "randomised controlled trial"],
    "randomised controlled trial": ["rct", "randomized controlled trial"],
    "hfref": ["heart failure with reduced ejection fraction"],
    "heart failure with reduced ejection fraction": ["hfref", "heart failure with reduced ejection fraction (hfref)"],
    "hfpef": ["heart failure with preserved ejection fraction"],
    "heart failure with preserved ejection fraction": ["hfpef"],
    "ai": ["artificial intelligence", "machine learning"],
    "artificial intelligence": ["ai", "machine learning"],
    "llm": ["large language model"],
    "large language model": ["llm", "large language models"],
    "sr": ["systematic review", "meta-analysis"],
    "systematic review": ["meta-analysis", "systematic review and meta-analysis"],
    "meta-analysis": ["meta analysis", "metaanalysis", "systematic review"],
    "cvd": ["cardiovascular disease", "cardiovascular"],
    "t2dm": ["type 2 diabetes", "type 2 diabetes mellitus"],
    "sglt2": ["sglt2 inhibitor", "sodium-glucose cotransporter 2 inhibitor"],
    "gip": ["glucose-dependent insulinotropic polypeptide"],
}

DERIVED_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("population", "population",
     re.compile(r"(?:in|among|for)\s+(adults?|children|pediatric|elderly|patients?|women|men|people|participants|mice|rats)\s*(?:with|aged|who)?\s*([^,.;]{2,60}?)(?=[,.;]|$)", re.I)),
    ("study_type", "study_type",
     re.compile(r"((?:randomized|randomised)\s+controlled\s+trial|cohort\s+stud\w*|case[- ]control|cross[- ]sectional|systematic\s+review|meta[- ]analysis|clinical\s+trial|observational\s+stud\w*|animal\s+stud\w*|in\s+vitro)", re.I)),
    ("time", "time",
     re.compile(r"(?:between|from)\s+((?:19|20)\d{2})\s*(?:to|and|\u2013|-)\s*((?:19|20)\d{2})", re.I)),
    ("intervention", "intervention",
     re.compile(r"(?:comparing|compare|evaluate?|assess|test(?:ing)?|effects? of|impact of)\s+([a-z0-9][a-z0-9 \-/]*(?:inhibitor|therapy|treatment|intervention|drug|agent|surgery|vaccine|model|algorithm|method|system|tool))", re.I)),
    ("outcome", "outcome",
     re.compile(r"(?:outcomes?|endpoints?|measures?):?\s+([^,.;]{2,60}?)(?=[,.;]|$)", re.I)),
]


def facet_of_key(key: str) -> str:
    k = str(key).strip().lower()
    for alias, facet in FACET_KEY_MAP.items():
        if k == alias or k.startswith(alias + "_") or k.startswith(alias + "."):
            return facet
    return "context"


def _to_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        # bullet / numbered lists inside one string
        parts = [p.strip() for p in re.split(r"[\n\r;]+|\d+[.、)]\s*|[-*]\s+", value) if p.strip()]
        return parts or [value]
    if isinstance(value, dict):
        return [value]
    return [value]


def _split_items(text: str) -> list[str]:
    out = [p.strip() for p in re.split(r"[\n\r]+|\d+[.、)]\s+|[-*]\s+", text) if p.strip()]
    return out


def extract_criteria(
    case: dict[str, Any],
    task_text: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Return (criteria, info, uncertainty)."""
    uncertainty: list[dict[str, Any]] = []

    question = (
        case.get("research_question")
        or case.get("question")
        or case.get("research_question_zh")
        or case.get("topic")
        or case.get("title")
        or case.get("研究问题")
        or ""
    )
    scope = case.get("retrieval_scope") or case.get("scope") or case.get("pico") or case.get("范围") or {}
    if question is None or question == "":
        for line in (task_text or "").splitlines():
            s = re.sub(r"^#+\s*", "", line).strip()
            if s:
                question = s
                break
    if not isinstance(scope, dict):
        scope = {"scope_text": str(scope)}

    inclusion = case.get("inclusion") or case.get("include") or case.get("inclusion_criteria") or case.get("纳入") or case.get("纳排") or []
    exclusion = case.get("exclusion") or case.get("exclude") or case.get("exclusion_criteria") or case.get("排除") or []

    standard = None
    standard_key = None
    for key in STANDARD_KEYS:
        val = case.get(key)
        if val not in (None, "", [], {}):
            standard = val
            standard_key = key
            break

    criteria: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    counters = {"inc": 0, "exc": 0}

    def add_criterion(
        cid: str | None,
        text: str,
        ctype: str,
        facet: str,
        source: str,
        *,
        required: bool | None = None,
        hard: bool | None = None,
        verbatim: bool = True,
        derived: bool = False,
        confidence: float = 1.0,
    ) -> None:
        t = text.strip()
        if not t or len(t) < 2:
            return
        # a bare year range (2019-2024) is a window, not a phrase criterion
        if facet == "time" and re.match(r"^(?:19|20)\d{2}\s*(?:-|to|–|至)\s*(?:19|20)\d{2}\s*$", t, re.I):
            return
        key = (ctype, facet, t.lower())
        if key in seen_texts:
            return
        seen_texts.add(key)
        if cid is None:
            if ctype == "exclude":
                counters["exc"] += 1
                cid = f"E{counters['exc']}"
            else:
                counters["inc"] += 1
                cid = f"I{counters['inc']}"
        if required is None:
            required = (ctype == "include") and (not derived)
        if hard is None:
            hard = ctype == "exclude"
        criteria.append(
            {
                "id": cid,
                "facet": facet,
                "text": t,
                "type": ctype,
                "required": bool(required),
                "hard": bool(hard),
                "any_of": _any_of_variants(t),
                "source": source,
                "verbatim": verbatim,
                "derived": derived,
                "confidence": round(confidence, 2),
            }
        )

    # --- priority 1: annotation / labeling standard ---
    if standard is not None:
        if isinstance(standard, str):
            chunks = _split_items(standard)
            for k, chunk in enumerate(chunks, start=1):
                add_criterion(None, chunk, "include", _facet_of_text(chunk), f"case.json#{standard_key}", verbatim=True)
        elif isinstance(standard, list):
            for k, item in enumerate(standard, start=1):
                if isinstance(item, str):
                    add_criterion(None, item, "include", _facet_of_text(item), f"case.json#{standard_key}[{k - 1}]")
                elif isinstance(item, dict):
                    txt = item.get("criterion") or item.get("text") or item.get("condition") or item.get("rule") or ""
                    ex = item.get("type") or item.get("kind") or "include"
                    if not txt:
                        continue
                    facet = facet_of_key(item.get("facet") or _facet_of_text(txt))
                    ctype = "exclude" if str(ex).lower() in ("exclude", "exclusion", "排除") else "include"
                    add_criterion(None, txt, ctype, facet, f"case.json#{standard_key}[{k - 1}]")
        uncertainty.append({"item": "annotation_standard", "code": "standard_applied", "reason": f"判据来源标注标准 {standard_key}，优先于 inclusion/exclusion"})

    # --- priority 2: inclusion[] / exclusion[] ---
    inc_idx = 0
    exc_idx = 0
    for item in _to_list(inclusion):
        if isinstance(item, dict):
            txt = item.get("criterion") or item.get("text") or item.get("condition") or item.get("rule") or str(item)
            facet = facet_of_key(item.get("facet") or _facet_of_text(txt))
        else:
            txt = str(item)
            facet = _facet_of_text(txt)
        inc_idx += 1
        add_criterion(None, txt, "include", facet, f"case.json#inclusion[{inc_idx - 1}]", verbatim=True)
    for item in _to_list(exclusion):
        if isinstance(item, dict):
            txt = item.get("criterion") or item.get("text") or item.get("condition") or item.get("rule") or str(item)
            facet = facet_of_key(item.get("facet") or _facet_of_text(txt))
        else:
            txt = str(item)
            facet = _facet_of_text(txt)
        exc_idx += 1
        add_criterion(None, txt, "exclude", facet, f"case.json#exclusion[{exc_idx - 1}]", verbatim=True, hard=True)

    # --- priority 3: retrieval_scope / pico ---
    # Scope restates inclusion/exclusion in different words ("adults with HFrEF"
    # vs "adults").  Adding it as new required criteria inflates the required
    # set until no real paper matches every phrase, which is what turned 9/9
    # genuine hits into "pending" on real abstracts.  Scope only contributes a
    # facet when that facet is otherwise missing from the criteria.
    scope_items = sorted(scope.items()) if isinstance(scope, dict) else []
    SCOPE_REQUIRED_FACETS = ("population", "object", "intervention", "study_type")
    covered_facets = {c["facet"] for c in criteria}
    for k, v in scope_items:
        if k in ("source", "note", "说明"):
            continue
        facet = facet_of_key(k)
        if facet in covered_facets:
            continue
        text = str(v).strip()
        hard = False
        for w in ("only", "must", "strictly", "仅", "必须", "限定"):
            if w in text.lower():
                hard = True
        # outcome/time/context scope values are descriptive; phrase matching
        # against them over-requires and floods pending, so they stay
        # non-required (they still feed score evidence via coverage weights).
        required_here = facet in SCOPE_REQUIRED_FACETS
        add_criterion(None, text, "include", facet, f"case.json#retrieval_scope.{k}", verbatim=True, required=required_here, hard=hard)
        covered_facets.add(facet)

    # --- priority 4: research question + task.md ---
    q_tokens: set[str] = set()
    for line in _question_lines(question, task_text):
        low = line.lower()
        if _is_process_instruction(line):
            continue
        if any(w in low for w in RULE_WORDS):
            kind = "exclude" if any(w in low for w in ("exclude", "排除", "除外", "不得", "exclusion")) else "include"
            facet = _facet_of_text(line)
            # A rule restating a facet already covered is a duplicate requirement.
            if (kind, facet) in {(c["type"], c["facet"]) for c in criteria}:
                continue
            add_criterion(None, line, kind, facet, "task.md/研究问题", verbatim=False, derived=True, confidence=0.7)
        else:
            q_tokens |= token_set(line)
    for facet, _, pattern in DERIVED_PATTERNS:
        for line in _question_lines(question, task_text):
            if _is_process_instruction(line):
                continue
            m = pattern.search(line)
            if m and m.group(1).strip():
                text = m.group(1).strip() if facet != "time" else f"{m.group(1)} to {m.group(2)}"
                add_criterion(None, text, "include", facet, "研究问题/scope（推导）", verbatim=False, derived=True, required=False, confidence=0.6)
                break

    # scope year window
    y0, y1 = parse_year_window(scope) if scope else (None, None)
    if y0 is None and y1 is None:
        y0, y1 = parse_year_window(str(question) + " " + (task_text or ""))

    if not criteria:
        uncertainty.append({"item": "criteria", "code": "no_criteria", "reason": "输入未提供纳入/排除/标注标准，也未从研究问题推导出判据；只做本地记录筛选与排序"})

    info: dict[str, Any] = {
        "research_question": str(question),
        "scope": scope,
        "inclusion": inclusion,
        "exclusion": exclusion,
        "question_tokens": sorted(q_tokens),
        "year_from": y0,
        "year_to": y1,
    }
    return criteria, info, uncertainty


def _facet_of_text(text: str) -> str:
    lowered = text.lower()
    if any(p in lowered for p in ("outcome", "endpoint", "结局", "终点")) or re.search(r"\breport(s|ed|ing)?\b.*(death|mortality|hospitali|survival|recurrence)", lowered):
        return "outcome"
    if any(p in lowered for p in ("children", "pediatric", "adult", "patient", "participant", "mice", "rats", "elderly", "women", "men", "人群", "患者", "儿童", "成人")):
        if "study" in lowered or "design" in lowered:
            return "context"
        return "population"
    # a named condition defines the target population ("heart failure with ...",
    # "type 2 diabetes", "breast cancer"); without this it fell through to
    # "context" and became an over-strict required phrase.
    if re.search(r"\b(heart failure|diabetes|cancer|carcinoma|stroke|hypertension|asthma|covid|depression|obesity|kidney disease|dementia|alzheimer)\b", lowered):
        return "population"
    if any(p in lowered for p in ("randomized", "randomised", "cohort", "case-control", "case control", "cross-sectional", "cross sectional", "systematic review", "meta-analysis", "meta analysis", "review", "trial", "试验", "研究类型", "随机", "animal", "in vitro", "动物", "体外")):
        return "study_type"
    if any(p in lowered for p in ("year", "between ", "from ", "20", "19", "年份", "时间")):
        if re.search(r"(19|20)\d{2}", lowered):
            return "time"
    if any(p in lowered for p in ("outcome", "endpoint", "结局", "终点")):
        return "outcome"
    if any(p in lowered for p in ("compare", "versus", "vs", "对照组", "比较")):
        return "comparison"
    if any(p in lowered for p in ("inhibit", "therapy", "treatment", "intervention", "drug", "vaccine", "surgery", "算法", "模型", "method", "干预", "治疗")):
        return "intervention"
    return "context"


def _any_of_variants(text: str) -> list[str]:
    variants: list[str] = [text]
    # "A or B", "A/B", "A（B）"
    t = text.strip()
    for m in re.finditer(r"\(([^()]{2,60})\)", t):
        variants.append(m.group(1))
    joined = re.sub(r"[（(]\s*([^（()]{1,40})\s*[)）]", lambda m: " " + m.group(1), t)
    for sep in (" or ", " OR ", "、", ", "):
        if sep in joined:
            for part in joined.split(sep):
                part = part.strip(" .,;:()[]")
                if len(part) > 2:
                    variants.append(part)
    for m in re.finditer(r"([A-Za-z][A-Za-z0-9 \-]{0,40})\s*/\s*([A-Za-z][A-Za-z0-9 \-]{0,40})", joined):
        a, b = m.group(1).strip(), m.group(2).strip()
        variants.append(a)
        variants.append(b)
    out: list[str] = []
    seen: set[str] = set()
    for v in variants:
        v = v.strip()
        if v and v not in seen:
            seen.add(v)
            out.append(v)
    return out


PROCESS_BLOCK_PHRASES = (
    "each record", "screened set", "every decision", "expected answer", "fixture", "illustrative",
    "not an official", "do not call", "do not invent", "invent papers", "treated as", "input fixture",
    "file:line", "file line", "locator", "rank the screened", "keep a reason", "for every", "please",
    "output", "result.json", "case.json", "you should", "the following", "this folder", "formal answer",
    "leave pending", "rank the", "keep, leave", "and keep", "as an input",
)


def _is_process_instruction(line: str) -> bool:
    low = line.lower()
    if any(p in low for p in PROCESS_BLOCK_PHRASES):
        return True
    if low.startswith(("do not", "don't", "please", "treat ", "write ")):
        return True
    if low.count(" ") > 18 and not any(w in low for w in ("patients", "participants", "adults", "children", "mice", "outcome", "intervention")):
        return True
    return False


def _question_lines(question: str, task_text: str) -> list[str]:
    lines: list[str] = []
    for blob in (question, task_text or ""):
        if not blob:
            continue
        for line in blob.splitlines():
            s = re.sub(r"^#+\s*|\d+[.、)]\s*|[-*]\s+", "", line).strip()
            if s and len(s) >= 4:
                lines.append(s)
    return lines


def synonym_expansions(criteria: list[dict[str, Any]], case: dict[str, Any]) -> dict[str, list[str]]:
    """Expansion maps: normalized term -> list of variant terms (for matching)."""
    table: dict[str, list[str]] = {}
    for key, vals in BUILTIN_SYNONYMS.items():
        table.setdefault(key.lower(), [])
        base = key.lower()
        table[base] = list(dict.fromkeys(table[base] + [base] + [v for v in vals]))
        for v in vals:
            table.setdefault(v.lower(), [])
            table[v.lower()] = list(dict.fromkeys(table[v.lower()] + [base] + vals))
    blob = json.dumps(case, ensure_ascii=False)
    for m in re.finditer(r"([A-Za-z][A-Za-z0-9 &\-]{2,60})\s*\(([A-Z]{1,12})\)", blob):
        full, abbr = m.group(1).strip(), m.group(2).strip()
        table.setdefault(abbr.lower(), [])
        table[abbr.lower()] = list(dict.fromkeys(table[abbr.lower()] + [abbr, full]))
        table.setdefault(full.lower(), [])
        table[full.lower()] = list(dict.fromkeys(table[full.lower()] + [full, abbr]))
    for c in criteria:
        for v in c.get("any_of") or []:
            key = v.lower()
            table.setdefault(key, [])
            table[key] = list(dict.fromkeys(table[key] + [v]))
            for other in c.get("any_of") or []:
                if other.lower() != key:
                    table[key].append(other)
    return table


def criterion_terms(criterion: dict[str, Any], table: dict[str, list[str]]) -> list[str]:
    """All searchable phrases for a criterion, expanded via the synonym table."""
    out: list[str] = []
    seen: set[str] = set()
    for v in criterion.get("any_of") or [criterion.get("text")]:
        key = v.lower()
        candidates = [key] + list(table.get(key, [])) + [v]
        for cand in candidates:
            c = cand.strip()
            # drop clutter trailing qualifiers that never appear verbatim
            for suffix in (" only", " exclusively", " 仅限"):
                if c.lower().endswith(suffix):
                    c = c[: -len(suffix)].strip()
                    break
            if c and c not in seen:
                seen.add(c)
                out.append(c)
    return out


def required_criteria(criteria: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for c in criteria if c.get("required") and c.get("type") == "include"]


def question_wants_synthesis(criteria: list[dict[str, Any]], question: str) -> bool:
    q = (question or "").lower()
    if any("systematic review" in q or "meta-analysis" in q or "evidence synthesis" in q or "meta 分析" in q or "系统综述" in q or "证据综合" in q for q in [q]):
        return True
    for c in criteria:
        if c.get("facet") == "study_type" and any(
            p in c.get("text", "").lower() for p in ("systematic review", "meta-analysis", "meta分析", "综述")
        ):
            return True
    return False