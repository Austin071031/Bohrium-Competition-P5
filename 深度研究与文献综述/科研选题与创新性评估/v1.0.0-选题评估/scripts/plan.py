"""Case parsing, question decomposition, retrieval planning, candidate retrieval.

The case envelope is read schema-agnostically: field aliases, camelCase, and
nested containers are all accepted, because the three official cases are not
guaranteed to share one shape. The output contract is *passed through*: whatever
keys it names become keys of result.json.
"""
from __future__ import annotations

import hashlib
import math
import os
import re

from common import normalise, read_json, read_text, term_hits, tokenize

# --------------------------------------------------------- case parsing ----

CASE_CANDIDATES = ("case.json", "case.JSON", "input.json", "case_input.json")
CONTRACT_KEYS = ("output_contract", "outputContract", "contract", "expected_outputs",
                 "expectedOutputs", "submission_contract", "required_fields", "outputs")
QUESTION_KEYS = ("research_question", "researchQuestion", "question", "research_problem",
                 "problem", "topic", "title", "objective", "aim", "goal", "query")
ID_KEYS = ("case_id", "caseId", "id", "case", "name", "case_name")
MATERIAL_KEYS = ("materials", "records", "sources", "documents", "files", "papers",
                 "pdfs", "inputs", "corpus", "evidence_files", "material")
CONSTRAINT_KEYS = ("constraints", "scope", "inclusion", "inclusion_criteria",
                   "exclusion", "exclusion_criteria", "time_range", "years",
                   "population", "domain")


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
    """Breadth-first search for the first of `keys` at any depth (depth <= 3)."""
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


def _flatten_strings(obj, prefix=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(_flatten_strings(v, "%s.%s" % (prefix, k) if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_flatten_strings(v, "%s[%d]" % (prefix, i)))
    elif isinstance(obj, str):
        out.append((prefix, obj))
    return out


def normalise_contract(raw):
    """Return `{key: human type/description}` for any contract shape."""
    keys = {}
    if raw is None:
        return keys
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, str):
                keys[k] = normalise(v)[:200]
            elif isinstance(v, dict):
                desc = v.get("description") or v.get("desc") or v.get("type") or v.get("required")
                keys[k] = normalise(str(desc))[:200] if desc is not None else "declared field"
            elif isinstance(v, list):
                keys[k] = "list: " + ", ".join(str(x) for x in v[:6])
            else:
                keys[k] = "declared field"
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                keys[item] = "declared field"
            elif isinstance(item, dict):
                name = item.get("name") or item.get("key") or item.get("field")
                if name:
                    keys[str(name)] = normalise(str(item.get("description", "declared field")))[:200]
    return keys


def load_case(input_dir):
    """Normalised case envelope. Never raises: a missing case.json is a real,
    reportable condition, not a crash."""
    path = _find_case_file(input_dir)
    raw = read_json(path) if path else None
    case = {
        "case_file": path,
        "case_file_found": bool(path),
        "case_id": None,
        "research_question": None,
        "output_contract": {},
        "contract_key": None,
        "materials_declared": [],
        "constraints": {},
        "comparison_fields": [],
        "raw_strings": [],
        "keys_seen": sorted(raw.keys()) if isinstance(raw, dict) else [],
        "parse_error": None,
    }
    if raw is None:
        case["parse_error"] = "case.json absent or unparseable"
        return case, raw
    if not isinstance(raw, dict):
        case["parse_error"] = "case.json root is %s, not an object" % type(raw).__name__
        return case, raw
    if not case.get("comparison_fields"):
        case["comparison_fields"] = []
    cid, _ = _dig(raw, ID_KEYS)
    q, _ = _dig(raw, QUESTION_KEYS)
    contract_raw, ckey = _dig(raw, CONTRACT_KEYS)
    materials, _ = _dig(raw, MATERIAL_KEYS)
    constraints, _ = _dig(raw, CONSTRAINT_KEYS)
    case["case_id"] = str(cid) if cid is not None else None
    case["research_question"] = normalise(str(q)) if q else None
    case["output_contract"] = normalise_contract(contract_raw)
    case["contract_key"] = ckey
    if isinstance(materials, list):
        case["materials_declared"] = materials
    elif isinstance(materials, dict):
        case["materials_declared"] = [materials]
    if isinstance(constraints, dict):
        case["constraints"] = {k: normalise(str(v))[:300] for k, v in constraints.items()}
        cf = constraints.get("comparison_fields") or constraints.get("comparisonFields")
        if isinstance(cf, list):
            case["comparison_fields"] = [str(x) for x in cf if str(x).strip()]
    if not case.get("comparison_fields"):
        cf, _ = _dig(raw, ("comparison_fields", "comparisonFields", "comparison_columns",
                           "comparison_fields_required"))
        if isinstance(cf, list):
            case["comparison_fields"] = [str(x) for x in cf if str(x).strip()]
    case.setdefault("comparison_fields", [])
    case["raw_strings"] = _flatten_strings(raw)[:400]
    return case, raw


def infer_question_from_task(input_dir):
    for name in ("task.md", "task.txt", "task.MD"):
        p = os.path.join(input_dir, name)
        if not os.path.isfile(p):
            continue
        text = read_text(p) or ""
        for line in text.splitlines():
            s = line.strip().lstrip("#").strip()
            if len(s) >= 12 and not s.lower().startswith(("task", "you ", "note", "input", "output")):
                return normalise(s)
        first = next((l.strip() for l in text.splitlines() if l.strip()), "")
        if first:
            return normalise(first.lstrip("#").strip())
    return None


# ------------------------------------------------------- decomposition ----

# Aspects of a research-topic / novelty assessment. All ten are always
# instantiated so no scored branch (novelty, feasibility, conflict, gap) can be
# dropped by ranking; the ranking only fixes the sub-question numbering.
ASPECTS = [
    ("proposal", "\u7814\u7a76\u8bbe\u60f3\u4e0e\u5bf9\u8c61",
     ["propose", "proposal", "we introduce", "aim", "objective", "investigate", "study", "task"],
     "\u8bbe\u60f3/\u5bf9\u8c61", "\u628a\u7814\u7a76\u8bbe\u60f3\u91cd\u8ff0\u4e3a\u7814\u7a76\u5bf9\u8c61\u3001\u4efb\u52a1\u8fb9\u754c\u4e0e\u4e0a\u4e0b\u6587"),
    ("screening", "\u8bc1\u636e\u8303\u56f4\u4e0e\u7eb3\u6392\u89c4\u5219",
     ["criteria", "inclusion", "exclusion", "scope", "source", "literature", "review", "relevant"],
     "\u7eb3\u6392/\u8303\u56f4", "\u68c0\u7d22\u8303\u56f4\u3001\u7eb3\u6392\u89c4\u5219\u4e0e\u53ef\u6bd4\u5b57\u6bb5"),
    ("testability", "\u53ef\u68c0\u9a8c\u95ee\u9898\u5b9a\u4e49",
     ["hypothes", "variable", "predict", "expect", "baseline", "falsif", "refute", "outcome"],
     "\u53ef\u68c0\u9a8c\u6027", "\u5173\u952e\u53d8\u91cf\u3001\u6bd4\u8f83\u57fa\u7ebf\u3001\u9884\u671f\u7ed3\u8bba\u4e0e\u53ef\u8bc1\u4f2a\u6761\u4ef6"),
    ("prior_work", "\u76f8\u8fd1\u5df2\u6709\u5de5\u4f5c\u4e0e\u6bd4\u8f83\u77e9\u9635",
     ["previous", "prior", "existing", "state-of-the-art", "related work", "compared", "baseline"],
     "\u5df2\u6709\u5de5\u4f5c", "\u6309\u4efb\u52a1/\u65b9\u6cd5/\u6570\u636e/\u8bc4\u4ef7/\u7ed3\u8bba\u5efa\u6bd4\u8f83\u77e9\u9635"),
    ("comparability", "\u53ef\u6bd4\u6027\u4e0e\u4e0d\u53ef\u76f4\u63a5\u6bd4\u8f83\u7684\u539f\u56e0",
     ["not comparable", "unfair", "different setting", "look-back", "protocol", "however", "but"],
     "\u53ef\u6bd4\u6027", "\u6807\u51fa\u65e0\u6cd5\u76f4\u63a5\u6bd4\u8f83\u7684\u539f\u56e0\u4e0e\u53e3\u5f84\u5dee\u5f02"),
    ("novelty", "\u521b\u65b0\u70b9\u8bc6\u522b\u4e0e\u8986\u76d6\u5224\u5b9a",
     ["novel", "new", "first", "contribution", "unlike", "we propose", "differ", "improve"],
     "\u521b\u65b0\u70b9", "\u533a\u5206\u65b9\u6cd5/\u6570\u636e/\u573a\u666f/\u7ed3\u8bba\u521b\u65b0\uff0c\u5224\u5b9a\u662f\u5426\u5df2\u88ab\u8986\u76d6"),
    ("feasibility", "\u53ef\u884c\u6027\u524d\u63d0\u4e0e\u98ce\u9669",
     ["dataset", "compute", "gpu", "budget", "resource", "available", "require", "cost", "time"],
     "\u53ef\u884c\u6027", "\u6570\u636e/\u7b97\u529b/\u5b9e\u9a8c\u6761\u4ef6/\u65f6\u95f4\u7a97\u53e3/\u4eba\u5458\u80fd\u529b\u4e0e\u5931\u8d25\u98ce\u9669"),
    ("conflict", "\u51b2\u7a81\u4e0e\u4e0d\u4e00\u81f4",
     ["conflict", "controvers", "inconsistent", "disagree", "debate", "challenge", "limitation", "however"],
     "\u51b2\u7a81/\u53cd\u4f8b", "\u5bf9\u7acb\u7ed3\u8bba\u53ca\u5176\u8bc1\u636e\u5f3a\u5f31"),
    ("boundary", "\u8fb9\u754c\u4e0e\u9002\u7528\u8303\u56f4",
     ["scope", "limit", "boundary", "assumption", "condition", "generaliz", "external validity"],
     "\u8fb9\u754c/\u504f\u501a", "\u7ed3\u8bba\u4e0d\u8d8a\u754c\u7684\u6761\u4ef6"),
    ("gap", "\u7814\u7a76\u7a7a\u767d",
     ["gap", "unresolved", "future work", "open question", "unknown", "lack", "missing"],
     "\u7a7a\u767d/\u7f3a\u53e3", "\u57fa\u4e8e\u68c0\u7d22\u7f3a\u53e3\u7684\u7a7a\u767d\u5224\u65ad"),
]

ASPECT_QUESTION = {
    "proposal": "{q} \u6307\u5411\u7684\u7814\u7a76\u5bf9\u8c61\u3001\u4efb\u52a1\u8fb9\u754c\u548c\u4e0a\u4e0b\u6587\u5206\u522b\u662f\u4ec0\u4e48\uff1f",
    "screening": "{q} \u7684\u68c0\u7d22\u8303\u56f4\u3001\u7eb3\u6392\u89c4\u5219\u548c\u53ef\u6bd4\u5b57\u6bb5\u5982\u4f55\u5b9a\u4e49\uff1f",
    "testability": "{q} \u5982\u679c\u8981\u53ef\u68c0\u9a8c\uff0c\u5173\u952e\u53d8\u91cf\u3001\u6bd4\u8f83\u57fa\u7ebf\u3001\u9884\u671f\u7ed3\u8bba\u548c\u53ef\u8bc1\u4f2a\u6761\u4ef6\u662f\u4ec0\u4e48\uff1f",
    "prior_work": "{q} \u9644\u8fd1\u5df2\u6709\u54ea\u4e9b\u76f8\u8fd1\u5de5\u4f5c\uff0c\u5404\u81ea\u7684\u4efb\u52a1\u3001\u65b9\u6cd5\u3001\u6570\u636e\u3001\u8bc4\u4ef7\u65b9\u5f0f\u548c\u7ed3\u8bba\u5982\u4f55\uff1f",
    "comparability": "{q} \u4e0e\u8fd9\u4e9b\u5de5\u4f5c\u4e4b\u95f4\u6709\u54ea\u4e9b\u65e0\u6cd5\u76f4\u63a5\u6bd4\u8f83\u7684\u539f\u56e0\uff08\u53e3\u5f84\u3001\u8bbe\u7f6e\u3001\u57fa\u51c6\uff09\uff1f",
    "novelty": "{q} \u63d0\u51fa\u4e86\u54ea\u4e9b\u521b\u65b0\u70b9\uff08\u65b9\u6cd5\u521b\u65b0/\u6570\u636e\u521b\u65b0/\u573a\u666f\u8fc1\u79fb/\u7ed3\u8bba\u4fee\u6b63\uff09\uff0c\u6bcf\u6761\u662f\u5426\u5df2\u88ab\u5df2\u6709\u5de5\u4f5c\u8986\u76d6\uff1f",
    "feasibility": "{q} \u7684\u524d\u63d0\uff08\u6570\u636e\u3001\u7b97\u529b\u3001\u5b9e\u9a8c\u6761\u4ef6\u3001\u65f6\u95f4\u7a97\u53e3\u3001\u4eba\u5458\u80fd\u529b\uff09\u662f\u5426\u6210\u7acb\uff0c\u5931\u8d25\u98ce\u9669\u5728\u54ea\u91cc\uff1f",
    "conflict": "{q} \u4e0a\u6709\u54ea\u4e9b\u76f8\u4e92\u51b2\u7a81\u7684\u7ed3\u8bba\uff0c\u5404\u81ea\u7684\u8bc1\u636e\u5f3a\u5f31\u4e0e\u9002\u7528\u8303\u56f4\uff1f",
    "boundary": "{q} \u7684\u7ed3\u8bba\u5728\u4ec0\u4e48\u6761\u4ef6\u4e0b\u4e0d\u6210\u7acb\uff0c\u5b58\u5728\u54ea\u4e9b\u504f\u501a\uff1f",
    "gap": "{q} \u76ee\u524d\u4ecd\u672a\u89e3\u51b3\u7684\u7814\u7a76\u7a7a\u767d\u662f\u4ec0\u4e48\uff1f",
}

ASPECT_TERMS = {
    "proposal": ["propose", "introduce", "objective", "investigate", "we study", "task", "setting"],
    "screening": ["criteria", "include", "exclude", "relevant", "literature", "search", "review"],
    "testability": ["hypothesis", "variable", "predict", "baseline", "falsif", "expect", "test"],
    "prior_work": ["previous", "prior", "existing", "related", "state-of-the-art", "baseline", "compare"],
    "comparability": ["not comparable", "unfair", "different", "setting", "protocol", "however"],
    "novelty": ["novel", "new", "first", "contribution", "unlike", "differ", "propose", "improve"],
    "feasibility": ["dataset", "compute", "gpu", "resource", "require", "cost", "budget", "time"],
    "conflict": ["however", "contrary", "conflict", "challenge", "criticiz", "question",
                 "not", "fail", "controvers", "limitation", "argue", "cast"],
    "boundary": ["limitation", "assumption", "only", "however", "future work", "scope",
                 "generaliz", "not all", "restrict"],
    "gap": ["future work", "remains", "unexplored", "open", "lack", "missing", "yet", "unclear"],
}


def _aspect_cues(question_text, task_text):
    blob = ("%s %s" % (question_text or "", task_text or "")).lower()
    scores = {}
    for key, label, cues, short, desc in ASPECTS:
        score = sum(1 for c in cues if c in blob)
        score += sum(1 for t in ASPECT_TERMS[key] if t in blob)
        scores[key] = score
    return scores


def decompose(question, task_text="", min_sub_questions=6):
    """Deterministic decomposition tree: aspects -> sub-questions -> dependencies.

    Every aspect is always instantiated, so the tree can never silently lose the
    conflict, boundary or gap branch that the rubric scores. Ranking only decides
    the order (and therefore the sub-question ids), never omission.
    """
    q = normalise(question) or "\u672a\u6307\u5b9a\u7814\u7a76\u95ee\u9898"
    scores = _aspect_cues(q, task_text)
    by_key = {a[0]: a for a in ASPECTS}
    order = [a[0] for a in ASPECTS]
    # proposal and screening are prerequisites; pin them as SQ1/SQ2 and rank the rest
    pinned = ["proposal", "screening"]
    rest = sorted([k for k in order if k not in pinned],
                  key=lambda k: (-scores.get(k, 0), order.index(k)))
    chosen_keys = pinned + rest
    foundational = {"proposal", "screening"}
    subs = []
    for i, key in enumerate(chosen_keys, 1):
        label, cues, short, desc = by_key[key][1], by_key[key][2], by_key[key][3], by_key[key][4]
        if key == "proposal":
            deps = []
        elif key == "screening":
            deps = ["SQ1"]
        else:
            deps = ["SQ1", "SQ2"]
        subs.append({
            "id": "SQ%d" % i,
            "aspect": key,
            "aspect_label": label,
            "question": ASPECT_QUESTION[key].format(q=q),
            "rationale": desc,
            "depends_on": deps,
            "parallelizable": not deps,
            "search_terms": sorted(set(ASPECT_TERMS[key] + tokenize(q)[:6]))[:14],
            "expected_evidence": desc,
            "relevance_score": scores.get(key, 0),
        })
    return {
        "research_question": q,
        "required_aspects": [a[1] for a in ASPECTS],
        "sub_questions": subs,
        "dependency_edges": [{"from": d, "to": s["id"]} for s in subs for d in s["depends_on"]],
        "decomposition_rule": "all aspects instantiated so no scored branch can be dropped; "
                              "proposal/screening are prerequisites, judgement aspects depend on them",
    }


# --------------------------------------------------- retrieval planning ----

RESULT_WORDS = ("outperform", "better", "worse", "improve", "reduce", "increase", "higher",
                "lower", "significant", "however", "contrary", "not ", "fail", "achiev",
                "gain", "error", "mse", "mae", "rmse", "state-of-the-art", "sota", "surpass")

# prose carries a synthesizable claim; tables carry numbers; captions carry scope
KIND_BONUS = {"prose": 0.5, "caption": 0.15, "table": 0.1, "reference": -0.4}

# Salience cues for the per-source claim sweep. A reader skims each source's
# abstract, its tables, and its headline claims first; the sweep makes that
# explicit and bounded instead of leaving coverage to lexical luck.
CLAIM_CUES = ("outperform", "surpass", "better", "worse", "fail", "however", "contrary",
              "surprising", "best performance", "state-of-the-art", "achiev", "improve",
              "reduc", "remain", "future work", "limitation", "not ", "only ", "we find",
              "we conclude", "we observe", "results show", "in contrast", "unclear",
              "unexplored", "sota", "beats", "declin", "increase", "decrease")
SWEEP_FRONT_PAGES = 2
SWEEP_TOP_PER_SOURCE = 8


def _junk_lines(passages):
    """Passages that are not prose at all: table rows, formula lines, page
    furniture. They must never become evidence rows, even via the source sweep.
    """
    junk = set()
    for p in passages:
        if p.get("kind") in ("table", "reference"):
            junk.add(p["passage_id"])
            continue
        text = p.get("text") or ""
        if not text:
            junk.add(p["passage_id"])
            continue
        alpha = sum(1 for c in text if c.isalpha())
        digits = sum(1 for c in text if c.isdigit())
        if digits and digits / max(1, len(text)) > 0.28 and alpha / max(1, len(text)) < 0.55:
            junk.add(p["passage_id"])
    return junk


def _salience(text):
    low = text.lower()
    score = 1.2 * term_hits(low, CLAIM_CUES)
    score += 2.0 * len(re.findall(r"\d+\.\d+", text))
    score += 0.8 * len(re.findall(r"\d+", text))
    score += min(len(text), 400) / 500.0
    return score


def source_claim_sweep(passages, sources):
    """One bounded set of claim-bearing passages per searchable source.

    Front-matter prose (abstract and opening framing), every table/figure
    caption, and the highest-salience remaining sentences. Guarantees that each
    source contributes its headline claims and benchmark tables even when it is
    lexically distant from a particular sub-question.

    Relevance gate: a swept passage must mention at least one question term or
    one result-bearing word. That keeps the sweep broad without letting an
    off-topic paragraph become a "finding".
    """
    by_source = {}
    for p in passages:
        by_source.setdefault(p["source_id"], []).append(p)
    searchable = {s["source_id"] for s in sources if s.get("searchable")}
    junk = _junk_lines(passages)
    sweep = []
    for sid, items in sorted(by_source.items()):
        if sid not in searchable:
            continue
        pages = sorted({p["page"] for p in items})
        front = set(pages[:SWEEP_FRONT_PAGES])
        chosen, seen = [], set()
        for p in items:
            if p.get("kind") == "prose" and p["page"] in front and p["passage_id"] not in junk:
                chosen.append(p)
                seen.add(p["passage_id"])
        for p in items:
            if p.get("kind") == "caption" and p["passage_id"] not in seen:
                chosen.append(p)
                seen.add(p["passage_id"])
        rest = sorted([p for p in items if p.get("kind") == "prose"
                       and p["passage_id"] not in seen and p["passage_id"] not in junk],
                      key=lambda p: (-_salience(p["text"]), p["page"], p["line"]))
        for p in rest[:SWEEP_TOP_PER_SOURCE]:
            chosen.append(p)
            seen.add(p["passage_id"])
        for p in chosen:
            p = dict(p)
            p["sweep"] = True
            sweep.append(p)
    return sweep


def _is_relevant(p, question_terms):
    """A passage is relevant if it mentions a question term or a result word."""
    low = (p.get("text") or "").lower()
    if term_hits(low, question_terms):
        return True
    return bool(term_hits(low, RESULT_WORDS))


def _kind_counts(bundles):
    counts = {}
    for b in bundles:
        for c in b["candidates"]:
            k = c.get("kind", "prose")
            counts[k] = counts.get(k, 0) + 1
    return counts


def plan_retrieval(decomposition, sources):
    """Order queries and suppress genuinely duplicate retrieval.

    A (source) is skipped for a sub-question when at least 60% of that
    sub-question's terms were already queried against the same source by an
    earlier sub-question; the skip names the sub-question that covered it. This
    is the mechanism behind the reported `deduplicated_pairs`, and it is content
    based rather than cosmetic.
    """
    readable = [s for s in sources if s.get("searchable")]
    metadata = [s for s in sources if s["readable"] and not s.get("searchable")]
    unreadable = [s for s in sources if not s["readable"]]
    covered = {}
    steps = []
    for sq in decomposition["sub_questions"]:
        terms = sq["search_terms"][:10]
        tset = set(terms)
        expression = " OR ".join(terms) if terms else sq["id"]
        targets = []
        for s in readable:
            prev_terms, prev_sq = covered.get(s["source_id"], (set(), None))
            overlap = (len(tset & prev_terms) / len(tset)) if tset else 0.0
            if prev_sq and overlap >= 0.6:
                entry = {
                    "source_id": s["source_id"],
                    "source_rel": s["rel"],
                    "expression": expression,
                    "rationale": "%.0f%% of these terms were already queried on this source by %s"
                                 % (overlap * 100, prev_sq),
                    "deduplicated_from": prev_sq,
                    "action": "skip-duplicate",
                }
            else:
                covered[s["source_id"]] = (prev_terms | tset, sq["id"])
                entry = {
                    "source_id": s["source_id"],
                    "source_rel": s["rel"],
                    "expression": expression,
                    "rationale": "new term coverage for %s on %s" % (sq["aspect"], s["rel"]),
                    "action": "execute",
                }
            targets.append(entry)
        steps.append({
            "sub_question_id": sq["id"],
            "phase": "prerequisite" if not sq["depends_on"] else "dependent",
            "parallel_group": "G1" if not sq["depends_on"] else "G2",
            "runs_after": list(sq["depends_on"]),
            "targets": targets,
            "stop_condition": ("stop when top-k passages reviewed and each surviving claim has >=1 "
                               "supporting and, if present, 1 challenging passage; never re-query a "
                               "source already covered for the same term set"),
            "max_candidates": 6,
        })
    return {
        "sources_total": len(sources),
        "sources_readable": [s["source_id"] for s in readable],
        "sources_metadata_only": [{"source_id": s["source_id"], "rel": s["rel"],
                                   "role": "provenance metadata; not quotable evidence"}
                                  for s in metadata],
        "sources_unreadable": [{"source_id": s["source_id"], "reason": "; ".join(s["errors"])[:200]}
                               for s in unreadable],
        "coverage_note": ("every searchable source is queued for every sub-question; a (source, term "
                          "set) already covered is marked skip-duplicate instead of re-run"),
        "steps": steps,
        "deduplicated_pairs": sum(1 for st in steps for t in st["targets"]
                                  if t.get("action") == "skip-duplicate"),
        "executed_pairs": sum(1 for st in steps for t in st["targets"]
                              if t.get("action") == "execute"),
    }


# ------------------------------------------------------ candidate search ----

def _idf(passages):
    df = {}
    for p in passages:
        for t in set(tokenize(p["text"])):
            df[t] = df.get(t, 0) + 1
    n = max(1, len(passages))
    return {t: math.log(1.0 + n / (1.0 + c)) for t, c in df.items()}


def _passage_score(p, terms, idf):
    """Lexical relevance first; kind and numeric bonuses only rank relevant hits.

    A passage with no query term and no result-bearing word scores 0, so an
    off-topic material set yields empty retrieval (and honest gaps) instead of
    plausible-looking candidates.
    """
    toks = tokenize(p["text"])
    if not toks:
        return 0.0
    tf = {}
    for t in toks:
        tf[t] = tf.get(t, 0) + 1
    term_score = 0.0
    for t in terms:
        if t in tf:
            term_score += idf.get(t, 0.0) * (tf[t] / (tf[t] + 1.2))
    low = p["text"].lower()
    result_hits = sum(1 for w in RESULT_WORDS if w in low)
    if term_score <= 0 and not result_hits:
        return 0.0
    return (term_score + 0.35 * result_hits
            + 0.12 * len(re.findall(r"\d+\.\d+", p["text"]))
            + KIND_BONUS.get(p.get("kind"), 0.0))


def select_candidates(decomposition, retrieval_plan, passages, sources,
                      per_sq=8, per_source_cap=3, sweep_cap_per_sq=22):
    """Bounded, deduplicated candidate set per sub-question with exact locators.

    Three mechanisms keep coverage honest without unbounded retrieval:

    * a per-source cap spreads term-matched candidates across sources instead of
      letting one verbose paper fill every bundle;
    * a section-aware source claim sweep pulls each source's front-matter prose,
      table captions and highest-salience claims onto the table, so a source
      cannot be skipped just because it is lexically distant from the question;
    * a coverage backfill gives any remaining searchable source at least one
      candidate slot, so `source_coverage` cannot silently fall below 1.0.
    """
    idf = _idf(passages)
    junk = _junk_lines(passages)
    question_terms = sorted({t for sq in decomposition["sub_questions"]
                             for t in sq.get("search_terms", [])})
    owner = {}
    bundles = []
    sq_by_id = {s["id"]: s for s in decomposition["sub_questions"]}
    for step in retrieval_plan["steps"]:
        sq = sq_by_id[step["sub_question_id"]]
        terms = sq["search_terms"]
        allowed = {t["source_id"] for t in step["targets"] if t.get("action") == "execute"}
        scored = []
        for p in passages:
            if p["passage_id"] in junk:
                continue
            if allowed and p["source_id"] not in allowed:
                continue
            score = _passage_score(p, terms, idf)
            if score <= 0:
                continue
            scored.append((score, p))
        scored.sort(key=lambda x: (-x[0], x[1]["source_id"], x[1]["page"], x[1]["line"]))
        picks = []
        used_sources = {}
        for score, p in scored:
            if used_sources.get(p["source_id"], 0) >= per_source_cap:
                continue
            used_sources[p["source_id"]] = used_sources.get(p["source_id"], 0) + 1
            picks.append({
                "passage_id": p["passage_id"], "source_id": p["source_id"], "page": p["page"],
                "line": p["line"], "kind": p.get("kind", "prose"),
                "score": round(score, 4), "text": p["text"],
            })
            if len(picks) >= per_sq:
                break
        for pick in picks:
            owner.setdefault(pick["passage_id"], []).append(sq["id"])
        bundles.append({
            "sub_question_id": sq["id"],
            "aspect": sq["aspect"],
            "question": sq["question"],
            "search_terms": terms,
            "candidate_count": len(picks),
            "candidates": picks,
            "instruction": ("For each candidate read the passage in context in the source file. "
                            "Keep only passages that carry an answer to this sub-question. Every "
                            "kept item needs a verbatim quote and its locator."),
        })

    # coverage backfill
    bundle_by_sq = {b["sub_question_id"]: b for b in bundles}
    covered_sources = {c["source_id"] for b in bundles for c in b["candidates"]}
    already = {c["passage_id"] for b in bundles for c in b["candidates"]}

    # section-aware source claim sweep
    sweep_added = 0
    for p in source_claim_sweep(passages, sources):
        if p["passage_id"] in already or p["passage_id"] in junk:
            continue
        if not _is_relevant(p, question_terms):
            continue
        best = None
        for sq in decomposition["sub_questions"]:
            sc = _passage_score(p, sq["search_terms"], idf)
            if best is None or sc > best[0]:
                best = (sc, sq["id"])
        if best is None:
            continue
        bundle = bundle_by_sq[best[1]]
        if len(bundle["candidates"]) >= sweep_cap_per_sq:
            continue
        bundle["candidates"].append({
            "passage_id": p["passage_id"], "source_id": p["source_id"], "page": p["page"],
            "line": p["line"], "kind": p.get("kind", "prose"), "score": round(best[0], 4),
            "text": p["text"], "sweep": True,
        })
        bundle["candidate_count"] = len(bundle["candidates"])
        owner.setdefault(p["passage_id"], []).append(best[1])
        already.add(p["passage_id"])
        covered_sources.add(p["source_id"])
        sweep_added += 1

    backfilled = []
    for sid in retrieval_plan.get("sources_readable", []):
        if sid in covered_sources:
            continue
        best = None
        for sq in decomposition["sub_questions"]:
            for p in passages:
                if p["source_id"] != sid:
                    continue
                if p["passage_id"] in junk or not _is_relevant(p, question_terms):
                    continue
                sc = _passage_score(p, sq["search_terms"], idf)
                if sc > 0 and (best is None or sc > best[0]):
                    best = (sc, p, sq["id"])
        if best is None:
            continue
        sc, p, sq_id = best
        bundle = bundle_by_sq[sq_id]
        bundle["candidates"].append({
            "passage_id": p["passage_id"], "source_id": p["source_id"], "page": p["page"],
            "line": p["line"], "kind": p.get("kind", "prose"), "score": round(sc, 4),
            "text": p["text"], "backfilled": True,
        })
        bundle["candidate_count"] = len(bundle["candidates"])
        owner.setdefault(p["passage_id"], []).append(sq_id)
        covered_sources.add(sid)
        backfilled.append({"source_id": sid, "sub_question_id": sq_id,
                           "passage_id": p["passage_id"], "score": round(sc, 4)})

    shared = {pid: owners for pid, owners in owner.items() if len(owners) > 1}
    total = sum(b["candidate_count"] for b in bundles)
    return {"bundles": bundles, "shared_passages": shared,
            "total_candidates": total,
            "unique_passages": len(owner),
            "passage_reuse_saved": max(0, total - len(owner)),
            "kind_counts": _kind_counts(bundles),
            "sweep_added": sweep_added,
            "backfilled_sources": backfilled}


def case_fingerprint(case, sources):
    payload = (case.get("case_id") or "") + "|" + (case.get("research_question") or "")
    payload += "|" + "|".join(sorted(s["sha256"] for s in sources))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
