"""Case parsing and trend-oriented question decomposition.

Trend questions do not share the "does A beat B" shape of a comparison question,
so the fixed aspect list is the trend one: time basis, output per year, theme
terms, stage partition, representatives, gaps, and the boundary of each claim.
Every aspect is always instantiated, so a scored branch can never be dropped by
a ranking; the ranking only decides the order.
"""
from __future__ import annotations

import os
import re

from common import normalise, read_json, read_text, tokenize

CASE_CANDIDATES = ("case.json", "case.JSON", "input.json", "case_input.json")
CONTRACT_KEYS = ("output_contract", "outputContract", "contract", "expected_outputs",
                 "expectedOutputs", "submission_contract", "required_fields", "outputs")
QUESTION_KEYS = ("research_question", "researchQuestion", "question", "research_problem",
                 "problem", "topic", "title", "objective", "aim", "goal", "query")
ID_KEYS = ("case_id", "caseId", "id", "case", "case_name")
CONSTRAINT_KEYS = ("constraints", "scope", "inclusion", "inclusion_criteria",
                   "exclusion", "exclusion_criteria", "time_range", "years",
                   "time_basis", "gap_rule", "population", "domain")

TREND_ASPECTS = [
    ("time_basis", "时间口径",
     ["year", "time_range", "2019", "2020", "2021", "2022", "2023", "time basis", "publication"],
     "时间口径", "每篇文献的年份取自哪里，以及该口径对结论的影响"),
    ("output_per_year", "年度产出分布",
     ["per year", "annual", "count", "output", "publication count", "growth", "trend"],
     "年度分布", "按年份统计的产出量与增减，区分转折点与单年波动"),
    ("theme_terms", "主题词与子领域",
     ["theme", "topic", "keyword", "subfield", "term", "drift"],
     "主题", "主题词的出现、合并、分裂、衰退与术语漂移"),
    ("stage_partition", "阶段划分",
     ["stage", "phase", "period", "era", "evolution", "shift"],
     "阶段", "阶段边界及其划分依据"),
    ("representative", "代表作",
     ["representative", "seminal", "first", "pioneer", "key paper", "citation"],
     "代表作", "各阶段的代表作选取口径与覆盖范围"),
    ("gap", "研究空白",
     ["gap", "unresolved", "open question", "future work", "unexplored", "lack"],
     "空白", "被反复提出却未被解决的问题，附检索范围与排除条件"),
    ("evidence", "证据回链",
     ["evidence", "quote", "locator", "traceable", "cite"],
     "证据", "每条判断回链到具体文献段落"),
    ("boundary", "结论边界",
     ["limit", "bias", "conflict", "uncertainty", "scope", "not general"],
     "边界", "结论不越界的条件与不确定性"),
]

ASPECT_QUESTION = {
    "time_basis": "本批材料的年份取自哪个口径（见刊 / arXiv 首次发布 / 版本日期），各口径是否给出不同结论？",
    "output_per_year": "按声明的年份口径，各年产出如何变化，哪些变化是转折点、哪些只是单年波动？",
    "theme_terms": "哪些主题词与子领域在各年份出现，它们如何合并、分裂或衰退，是否存在术语漂移或同名异义？",
    "stage_partition": "按年份与主题证据可以划分出哪些阶段，阶段边界依据是什么？",
    "representative": "各阶段的代表作是哪些，选取口径是什么，是否覆盖长尾中的方法首创？",
    "gap": "哪些问题被反复提出却始终没有可靠答案，检索范围与排除条件分别是什么？",
    "evidence": "每条趋势、演化、代表作与空白判断回链到哪条逐字引文与定位？",
    "boundary": "这些结论在什么条件下不成立，存在哪些偏倚、冲突与无法确定项？",
}


def _find_case_file(input_dir):
    for name in CASE_CANDIDATES:
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            return p
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if name.lower() == "case.json":
                return os.path.join(root, name)
    return None


def _dig(obj, keys):
    if not isinstance(obj, dict):
        return None, None
    frontier = [(obj, 0)]
    while frontier:
        node, depth = frontier.pop(0)
        for k in keys:
            for nk, nv in node.items():
                if nk.lower() == k.lower():
                    return nv, nk
        if depth < 3:
            for nv in node.values():
                if isinstance(nv, dict):
                    frontier.append((nv, depth + 1))
                elif isinstance(nv, list):
                    for item in nv[:20]:
                        if isinstance(item, dict):
                            frontier.append((item, depth + 1))
    return None, None


def normalise_contract(raw):
    keys = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, str):
                keys[k] = normalise(v)[:200]
            elif isinstance(v, dict):
                desc = v.get("description") or v.get("desc") or v.get("type")
                keys[k] = normalise(str(desc))[:200] if desc is not None else "declared field"
            elif isinstance(v, list):
                keys[k] = "list: " + ", ".join(str(x) for x in v[:6])
            else:
                keys[k] = "declared field"
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                keys[item] = "declared field"
            elif isinstance(item, dict) and (item.get("name") or item.get("key")):
                keys[str(item.get("name") or item.get("key"))] = "declared field"
    return keys


def load_case(input_dir):
    path = _find_case_file(input_dir)
    raw = read_json(path) if path else None
    case = {"case_file": path, "case_id": None, "research_question": None,
            "output_contract": {}, "constraints": {}, "comparison_fields": [],
            "keys_seen": sorted(raw.keys()) if isinstance(raw, dict) else [],
            "parse_error": None}
    if raw is None:
        case["parse_error"] = "case.json absent or unparseable"
        return case, raw
    if not isinstance(raw, dict):
        case["parse_error"] = "case.json root is not an object"
        return case, raw
    cid, _ = _dig(raw, ID_KEYS)
    q, _ = _dig(raw, QUESTION_KEYS)
    contract_raw, _ = _dig(raw, CONTRACT_KEYS)
    constraints, _ = _dig(raw, CONSTRAINT_KEYS)
    case["case_id"] = str(cid) if cid is not None else None
    case["research_question"] = normalise(str(q)) if q else None
    case["output_contract"] = normalise_contract(contract_raw)
    if isinstance(constraints, dict):
        case["constraints"] = {k: normalise(str(v))[:300] for k, v in constraints.items()}
    cf, _ = _dig(raw, ("comparison_fields", "comparisonFields", "comparison_columns"))
    if isinstance(cf, list):
        case["comparison_fields"] = [str(x) for x in cf if str(x).strip()]
    return case, raw


def _aspect_scores(question, task_text):
    blob = ("%s %s" % (question or "", task_text or "")).lower()
    return {k: sum(1 for c in cues if c in blob) for k, _l, cues, _s, _d in TREND_ASPECTS}


def decompose(question, task_text="", trend_aspects=True):
    q = normalise(question) or "未指定研究问题"
    scores = _aspect_scores(q, task_text)
    order = [a[0] for a in TREND_ASPECTS]
    by_key = {a[0]: a for a in TREND_ASPECTS}
    pinned = ["time_basis", "output_per_year"]
    rest = sorted([k for k in order if k not in pinned],
                  key=lambda k: (-scores.get(k, 0), order.index(k)))
    subs = []
    for i, key in enumerate(pinned + rest, 1):
        label, cues, short, desc = by_key[key][1:]
        deps = [] if key == "time_basis" else (["SQ1"] if key == "output_per_year"
                                               else ["SQ1", "SQ2"])
        subs.append({
            "id": "SQ%d" % i, "aspect": key, "aspect_label": label,
            "question": ASPECT_QUESTION[key], "rationale": desc,
            "depends_on": deps, "parallelizable": not deps,
            "search_terms": sorted(set(cues + tokenize(q)[:6]))[:14],
            "expected_evidence": desc, "relevance_score": scores.get(key, 0),
        })
    return {
        "research_question": q,
        "required_aspects": [a[1] for a in TREND_ASPECTS],
        "sub_questions": subs,
        "dependency_edges": [{"from": d, "to": s["id"]} for s in subs for d in s["depends_on"]],
        "decomposition_rule": "all trend aspects instantiated so no scored branch can be "
                              "dropped; time basis and yearly output are prerequisites and every "
                              "judgement aspect depends on them",
    }
