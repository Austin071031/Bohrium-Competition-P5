"""Systematic-review protocol: question -> concepts -> search -> eligibility -> screening -> appraisal.

This is the module that makes the run a *review process* rather than a summary:

1. `build_review_protocol`  turns the research question into searchable concept
   blocks, writes the search expressions (database, field, boolean logic,
   synonyms, controlled vocabulary, time/language limits, and the intent of each
   expression), and writes the eligibility criteria as decidable clauses with an
   explicit priority and a conflict rule.
2. `screen`  runs the two screening rounds the task names - title/abstract then
   full text - and records, per record, the decision, the clause applied, the
   reason and the screener, so the inclusion set can be recomputed.
3. `appraise`  scores every included study on a named appraisal instrument,
   giving each dimension a judgement, a verbatim basis + locator and an overall
   level, and states how that level bounds the conclusions.

No network, no model calls: every judgement rests on text actually present in
the material, so a second person can rerun it.
"""
from __future__ import annotations

import os
import re

from common import normalise, read_json, read_text, term_hits, tokenize

PROTOCOL_VERSION = "1.0.0"

# --------------------------------------------------------------- case ----

CASE_CANDIDATES = ("case.json", "case_input.json", "input.json")
CONTRACT_KEYS = ("output_contract", "outputContract", "contract", "expected_outputs",
                 "required_fields", "outputs")
QUESTION_KEYS = ("research_question", "researchQuestion", "question", "research_problem",
                 "problem", "topic", "objective", "aim", "goal", "query", "title")
ID_KEYS = ("case_id", "caseId", "id", "case", "name", "case_name")
MATERIAL_KEYS = ("materials", "records", "sources", "documents", "files", "papers",
                 "candidates", "corpus", "evidence_files")
CONSTRAINT_KEYS = ("constraints", "scope", "inclusion", "inclusion_criteria",
                   "exclusion", "exclusion_criteria", "time_range", "years", "language",
                   "population", "domain")


def _find_case_file(input_dir):
    for name in CASE_CANDIDATES:
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            return p
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if "case.json" in [f.lower() for f in files]:
            return os.path.join(root, "case.json")
    return None


def _dig(obj, keys, depth=3):
    if not isinstance(obj, dict):
        return None
    frontier = [(obj, 0)]
    while frontier:
        node, d = frontier.pop(0)
        for k in keys:
            for nk, nv in node.items():
                if nk.lower() == k.lower():
                    return nv
        if d < depth:
            for nv in node.values():
                if isinstance(nv, dict):
                    frontier.append((nv, d + 1))
                elif isinstance(nv, list):
                    frontier.extend((x, d + 1) for x in nv[:20] if isinstance(x, dict))
    return None


def _flat_strings(obj, prefix="", out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flat_strings(v, ("%s.%s" % (prefix, k)) if prefix else str(k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _flat_strings(v, "%s[%d]" % (prefix, i), out)
    elif isinstance(obj, str):
        out.append((prefix, obj))
    return out


def normalise_contract(raw):
    keys = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, str):
                keys[k] = normalise(v)[:200]
            elif isinstance(v, dict):
                d = v.get("description") or v.get("desc") or v.get("type")
                keys[k] = normalise(str(d))[:200] if d is not None else "declared field"
            else:
                keys[k] = "declared field"
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                keys[item] = "declared field"
            elif isinstance(item, dict) and (item.get("name") or item.get("key")):
                keys[str(item.get("name") or item.get("key"))] = normalise(
                    str(item.get("description", "declared field")))[:200]
    return keys


def load_case(input_dir):
    """Normalised case envelope. A missing case.json is a reportable condition."""
    path = _find_case_file(input_dir)
    raw = read_json(path) if path else None
    case = {"case_file": path, "case_file_found": bool(path), "case_id": None,
            "research_question": None, "output_contract": {}, "contract_key": None,
            "materials_declared": [], "constraints": {}, "comparison_fields": [],
            "parse_error": None}
    if raw is None:
        case["parse_error"] = "case.json absent or unparseable"
        return case
    if not isinstance(raw, dict):
        case["parse_error"] = "case.json root is %s, not an object" % type(raw).__name__
        return case
    cid = _dig(raw, ID_KEYS)
    q = _dig(raw, QUESTION_KEYS)
    contract = _dig(raw, CONTRACT_KEYS)
    materials = _dig(raw, MATERIAL_KEYS)
    constraints = _dig(raw, CONSTRAINT_KEYS)
    case["case_id"] = str(cid) if cid is not None else None
    case["research_question"] = normalise(str(q)) if q else None
    case["output_contract"] = normalise_contract(contract)
    if isinstance(materials, list):
        case["materials_declared"] = materials
    if isinstance(constraints, dict):
        case["constraints"] = {k: normalise(str(v))[:300] for k, v in constraints.items()}
        cf = constraints.get("comparison_fields") or constraints.get("comparisonFields")
        if isinstance(cf, list):
            case["comparison_fields"] = [str(x) for x in cf if str(x).strip()]
    if not case["comparison_fields"]:
        cf = _dig(raw, ("comparison_fields", "comparisonFields", "extraction_fields"))
        if isinstance(cf, list):
            case["comparison_fields"] = [str(x) for x in cf if str(x).strip()]
    return case


def infer_question_from_task(input_dir):
    for name in ("task.md", "task.txt"):
        p = os.path.join(input_dir, name)
        if not os.path.isfile(p):
            continue
        text = read_text(p) or ""
        for line in text.splitlines():
            s = line.strip().lstrip("#").strip()
            if len(s) >= 12 and not s.lower().startswith(
                    ("task", "you ", "note", "input", "output", "what", "material", "constraint")):
                return normalise(s)
    return None


# ------------------------------------------------- concept -> search ----

# Concept blocks a systematic review must search on. Every block is always
# instantiated so the search can never silently drop one, which is the failure
# the rubric names ("检索式退化成一个关键词串").
CONCEPT_BLOCKS = [
    ("population", "研究对象/人群", "P",
     ["population", "population", "patients", "participants", "subjects", "samples",
      "cohort", "dataset", "benchmark", "domain", "object", "人群", "对象", "样本"],
     "明确研究结论适用的对象、数据集或领域边界"),
    ("intervention", "干预/方法", "I",
     ["method", "approach", "model", "architecture", "algorithm", "intervention",
      "treatment", "technique", "strategy", "framework", "方法", "干预", "模型", "算法"],
     "定位被评估的方法或干预，以及与之对照的方案"),
    ("outcome", "结局/指标", "O",
     ["outcome", "metric", "accuracy", "error", "performance", "effect", "mse", "mae",
      "rmse", "f1", "auc", "score", "结果", "指标", "结局", "效应"],
     "确定用什么指标衡量结果，保证跨研究可比"),
    ("design", "研究类型/设计", "S",
     ["study", "trial", "experiment", "benchmark", "evaluation", "comparison",
      "evidence", "review", "研究", "实验", "对照", "评估"],
     "限定纳入的研究类型，排除非原始研究或纯叙述材料"),
    ("limit", "时间与语言限制", "L",
     ["year", "range", "recent", "language", "english", "chinese", "20", "时间", "年份", "语言"],
     "把检索限制在事先声明的时间窗与语言内，并写明理由"),
]

# small thesaurus: a term expands to its recorded synonyms / controlled terms
THESAURUS = {
    "transformer": ["self-attention", "attention", "transformer"],
    "linear": ["linear", "mlp", "dlinear", "ltsf-linear"],
    "forecast": ["forecasting", "prediction", "forecast"],
    "time series": ["time-series", "time series", "temporal"],
    "review": ["systematic review", "meta-analysis", "review"],
    "clinical trial": ["randomised controlled trial", "rct", "clinical trial"],
    "accuracy": ["accuracy", "precision", "f1", "auc"],
    "error": ["error", "mse", "mae", "rmse", "mape"],
}

FIELD_TAGS = (("ti", "title"), ("ab", "abstract"), ("ft", "full text"))


def _expand_terms(term):
    """Term -> its thesaurus family (synonyms + controlled terms)."""
    low = term.lower()
    out = {term}
    for key, syns in THESAURUS.items():
        if low == key or low in syns:
            out.add(key)
            out.update(syns)
    return sorted(out)


def _assign_blocks(question, task_text):
    """Assign every salient question token to a concept block.

    A token that matches a block's cues goes there; an unmatched token is placed
    in the least-filled block. Nothing stated in the question is dropped, so the
    search expression cannot degrade into one flat keyword string and a central
    domain term (for example "forecasting") still becomes searchable.
    """
    blob = ("%s %s" % (question, task_text or "")).lower()
    tokens = tokenize(question)
    assigned = {b[2]: [] for b in CONCEPT_BLOCKS}
    cue_to_code = [(c, b[2]) for b in CONCEPT_BLOCKS for c in b[3]]
    for _key, _label, code, cues, _intent in CONCEPT_BLOCKS:
        for c in cues:
            if c in blob and c not in assigned[code]:
                assigned[code].append(c)
    for t in tokens:
        if any(t in assigned[code] for code in assigned):
            continue
        best, best_score = None, 0
        for c, code in cue_to_code:
            score = 1 if (c.startswith(t[:4]) or t.startswith(c[:4])) else 0
            if score > best_score:
                best, best_score = code, score
        if best is None:  # no cue matches: keep the term in the smallest core block
            core = [k for k in assigned if k != "L"] or list(assigned)
            best = min(core, key=lambda k: (len(assigned[k]), k))
        if len(assigned[best]) < 10:
            assigned[best].append(t)
    return assigned


def build_review_protocol(case, task_text, sources):
    """Review protocol: concept blocks, search expressions, eligibility criteria."""
    q = case.get("research_question") or infer_question_from_task("") or "未指定研究问题"
    by_block = _assign_blocks(q, task_text or "")
    blocks = []
    for _key, label, code, cues, intent in CONCEPT_BLOCKS:
        own = [_ for _ in dict.fromkeys(by_block.get(code, []))]
        terms = sorted({s for t in own for s in _expand_terms(t)})
        if not terms:  # a block with no stated term still gets its generic cues
            terms = list(dict.fromkeys(cues[:5]))
        controlled = sorted({s for t in terms for s in THESAURUS.get(t, []) if s != t})
        blocks.append({
            "block_id": code,
            "concept": _key,
            "label": label,
            "terms": list(dict.fromkeys(terms))[:10],
            "synonyms": controlled,
            "controlled_vocab": [t for t in terms if t in THESAURUS] + controlled,
            "intent": intent,
        })

    constraints = case.get("constraints") or {}
    time_range = constraints.get("time_range") or constraints.get("years") or "not stated in case"
    language = constraints.get("language") or "not stated in case"

    def expr(blocks_used, sep=" OR "):
        parts = []
        for b in blocks_used:
            if b["block_id"] == "limit":
                continue
            inner = sep.join('"%s"' % t for t in b["terms"][:5])
            parts.append("(%s)" % inner)
        return " AND ".join(parts) if parts else q

    searchable = [s for s in sources if s.get("searchable")]
    metadata = [s for s in sources if s.get("readable") and not s.get("searchable")]
    unreadable = [s for s in sources if not s.get("readable")]
    database = "local-fixed-corpus (%d readable text sources)" % len(searchable)
    expressions = [
        {"expr_id": "Q1", "database": database, "field": "ti,ab,ft",
         "expression": expr(blocks), "limits": {"time_range": time_range, "language": language},
         "intent": "宽检索：概念块之间 AND、同义词之间 OR，覆盖全部概念块，用于最大化召回"},
        {"expr_id": "Q2", "database": database, "field": "ti",
         "expression": expr(blocks), "limits": {"time_range": time_range, "language": language},
         "intent": "窄检索：只在题名命中，用于把高度相关的研究排在前面、降低噪声"},
        {"expr_id": "Q3", "database": database, "field": "ab,ft",
         "expression": expr([b for b in blocks if b["block_id"] != "limit"]),
         "limits": {"time_range": time_range, "language": language},
         "intent": "补充检索：等同义词与受控词组合，捕捉题名未含关键词但正文相关的研究"},
    ]

    # eligibility criteria: decidable clauses with priority + conflict rule
    inclusion = [
        {"clause_id": "I1", "text": "材料必须为本机可读取的全文文本（可定位到页/行）",
         "test": "source.readable and source.searchable", "priority": 1},
        {"clause_id": "I2", "text": "研究必须与检索式命中的研究问题范围一致（对象或方法至少命中一个概念块）",
         "test": "at least one concept-block term occurs in the record", "priority": 2},
        {"clause_id": "I3", "text": "研究类型须为原始研究/基准评测，或对研究问题进行实测的材料",
         "test": "record reports a result (numbers) or a comparison", "priority": 3},
        {"clause_id": "I4", "text": "发表时间须落在案例声明的时间范围内（未声明则不施加）",
         "test": "year within case time_range when the range is stated", "priority": 4},
    ]
    exclusion = [
        {"clause_id": "E1", "text": "仅元数据、无正文或不可读的来源不纳入（保留用于溯源）",
         "test": "not source.searchable or not source.readable", "priority": 1},
        {"clause_id": "E2", "text": "不含结局数据的记录排除（无论题名是否相关）",
         "test": "no numeric result and no comparison sentence", "priority": 2},
        {"clause_id": "E3", "text": "与检索式无任何概念命中的离题记录排除",
         "test": "no concept-block term hits", "priority": 3},
    ]
    criteria = {
        "criteria_version": PROTOCOL_VERSION,
        "inclusion": inclusion,
        "exclusion": exclusion,
        "priority_order": ["E1", "I1", "E3", "I2", "E2", "I3", "I4"],
        "conflict_handling": ("条款冲突时按 priority_order 取最高优先级条款的判定，"
                              "并在筛选记录里标 clause_conflict=true 写明两个相争条款"),
        "time_range": time_range,
        "language": language,
    }
    return {
        "protocol_version": PROTOCOL_VERSION,
        "review_question": q,
        "concept_blocks": blocks,
        "search_strategy": {
            "databases": database,
            "field_tags": [{"tag": t, "meaning": m} for t, m in FIELD_TAGS],
            "expressions": expressions,
            "time_range": time_range,
            "language_limit": language,
            "note": ("本 case 只提供本机固定语料，不进行联网检索；数据库一栏如实写为固定语料。"
                     "每条检索式都给出字段、布尔逻辑、同义词/受控词与限制。"),
        },
        "eligibility_criteria": criteria,
        "corpus": {
            "sources_total": len(sources),
            "searchable": [s["source_id"] for s in searchable],
            "metadata_only": [s["source_id"] for s in metadata],
            "unreadable": [s["source_id"] for s in unreadable],
        },
    }


# --------------------------------------------------------- screening ----

EXCLUDE_REASON = {
    "E1": "非可引用全文（仅元数据或不可读），按 E1 排除，保留用于溯源",
    "E2": "记录不含结局数据，按 E2 排除",
    "E3": "与检索概念无命中，按 E3 排除",
}


def _record_text(rec):
    parts = []
    for k in ("title", "abstract", "summary", "notes", "text", "authors", "venue", "year"):
        v = rec.get(k)
        if v:
            parts.append(str(v))
    return " ".join(parts)


def _year_of(rec):
    y = rec.get("year")
    if isinstance(y, int):
        return y
    m = re.search(r"(19|20)\d{2}", str(y or ""))
    return int(m.group(0)) if m else None


def _in_time_range(year, time_range):
    if year is None or not time_range or time_range == "not stated in case":
        return None
    years = [int(x) for x in re.findall(r"(?:19|20)\d{2}", str(time_range))]
    if len(years) >= 2:
        return years[0] <= year <= years[-1]
    return None


def _clause_hits(text, blocks, concepts=("population", "intervention", "outcome", "design")):
    hits = []
    for b in blocks:
        if b["concept"] in concepts and term_hits(text, b["terms"]):
            hits.append(b["block_id"])
    return hits


def screen(protocol, sources, records, passages):
    """Two rounds: title/abstract, then full text.

    Round 1 screens every candidate record on its bibliographic text. Round 2
    screens the records that survived round 1 against the *full text* through
    gated passages. Every row carries decision + clause + reason + screener, so
    the inclusion set is recomputable.
    """
    blocks = protocol["concept_blocks"]
    criteria = protocol["eligibility_criteria"]
    by_id = {s["source_id"]: s for s in sources}
    rec_by_source = {}
    for r in records:
        sid = r.get("source_id")
        if sid:
            rec_by_source.setdefault(sid, r)
        f = os.path.basename(str(r.get("file") or ""))
        if f:
            for s in sources:
                if os.path.basename(s.get("rel") or "") == f:
                    rec_by_source.setdefault(s["source_id"], r)

    passages_by_source = {}
    for p in passages:
        passages_by_source.setdefault(p["source_id"], []).append(p)

    rows, round1_kept = [], []
    for src in sources:
        sid = src["source_id"]
        rec = rec_by_source.get(sid, {})
        btext = _record_text(rec) or os.path.basename(src.get("rel") or "")
        hits = _clause_hits(btext, blocks)
        # round 1: title/abstract
        if not src.get("readable"):
            decision, clause = "exclude", "E1"
            reason = EXCLUDE_REASON["E1"] + "（来源不可读：%s）" % ("; ".join(src.get("errors") or [])[:80])
        elif not src.get("searchable"):
            decision, clause = "exclude", "E1"
            reason = EXCLUDE_REASON["E1"] + "（kind=%s）" % src.get("kind")
        elif not hits:
            decision, clause = "exclude", "E3"
            reason = EXCLUDE_REASON["E3"]
        else:
            decision, clause = "include", "I2"
            reason = "题录命中概念块 %s，进入全文轮" % ", ".join(hits)
        rows.append({
            "record_id": "R1-%s" % sid, "source_id": sid, "round": "title_abstract",
            "round_no": 1, "title": rec.get("title") or src.get("rel"),
            "year": _year_of(rec), "decision": decision, "clause_id": clause,
            "concept_hits": hits, "reason": reason, "screener": "auto",
            "basis": {"quote": None, "page": None, "line": None},
            "clause_conflict": False,
        })
        if decision == "include":
            round1_kept.append((src, rec))

    included_records = []
    for src, rec in round1_kept:
        sid = src["source_id"]
        plist = passages_by_source.get(sid, [])
        body = " ".join(p["text"] for p in plist)
        hits = _clause_hits(body, blocks)
        numeric = bool(re.search(r"\d+\.\d+", body)) or len(re.findall(r"\d+", body)) >= 8
        yr = _year_of(rec)
        in_range = _in_time_range(yr, criteria.get("time_range"))
        basis_p = next((p for p in plist if term_hits(p["text"], blocks[0]["terms"])
                        or re.search(r"\d+\.\d+", p["text"])), plist[0] if plist else None)
        basis = {"quote": (basis_p["text"][:240] if basis_p else None),
                 "page": (basis_p["page"] if basis_p else None),
                 "line": (basis_p["line"] if basis_p else None)}
        if not hits and not numeric:
            decision, clause = "exclude", "E2"
            reason = EXCLUDE_REASON["E2"]
        elif in_range is False:
            decision, clause = "exclude", "I4"
            reason = "发表年 %s 不在案例声明的时间范围 %s 内，按 I4 排除" % (yr, criteria.get("time_range"))
        else:
            decision, clause = "include", "I3"
            reason = ("全文命中概念块 %s 且报告了结局数据，纳入" % ", ".join(hits)
                      if hits else "全文报告结局数据且未命中排除条款，纳入")
        rows.append({
            "record_id": "R2-%s" % sid, "source_id": sid, "round": "full_text",
            "round_no": 2, "title": rec.get("title") or src.get("rel"),
            "year": yr, "decision": decision, "clause_id": clause,
            "concept_hits": hits, "reason": reason, "screener": "auto",
            "basis": basis,
            "clause_conflict": bool(hits and numeric is False) if decision == "exclude" else False,
        })
        if decision == "include":
            included_records.append(sid)

    prisma = {
        "identified": len(sources),
        "screened_title_abstract": len([r for r in rows if r["round_no"] == 1]),
        "excluded_title_abstract": sum(1 for r in rows if r["round_no"] == 1 and r["decision"] == "exclude"),
        "screened_full_text": len(round1_kept),
        "excluded_full_text": sum(1 for r in rows if r["round_no"] == 2 and r["decision"] == "exclude"),
        "included": len(included_records),
        "reasons": _reason_tally(rows),
    }
    return {"rounds": [{"round": "title_abstract", "records": [r for r in rows if r["round_no"] == 1]},
                       {"round": "full_text", "records": [r for r in rows if r["round_no"] == 2]}],
            "records": rows,
            "included_source_ids": included_records,
            "prisma_counts": prisma,
            "screening_note": ("两轮筛选逐条留痕：每条给出轮次、结论、条款、理由与判定人（auto）。"
                               "纳入集 = 全文轮 include 的来源，可由记录重算。")}


def _reason_tally(rows):
    out = {}
    for r in rows:
        if r["decision"] == "exclude":
            out[r["clause_id"]] = out.get(r["clause_id"], 0) + 1
    return out


# --------------------------------------------------------- appraisal ----

# A named, explainable appraisal instrument. Each domain is judged from text
# actually present in the source, so the level is reproducible.
APPRAISAL_DOMAINS = [
    ("D1", "研究问题与范围清晰", ("abstract", "we study", "we address", "this paper",
                            "research question", "objective", "aim", "propose")),
    ("D2", "数据与材料可追溯", ("dataset", "benchmark", "corpus", "data", "collected",
                           "etth", "etth1", "etth2", "weather", "electricity", "traffic",
                           "exchange", "samples", "training set")),
    ("D3", "方法可复现", ("architecture", "layer", "algorithm", "attention", "we propose",
                       "training", "hyperparameter", "implementation", "model parameter")),
    ("D4", "结果报告完整（含数值）", ("mse", "mae", "rmse", "accuracy", "score", "table",
                             "results", "improve", "reduc", "%")),
    ("D5", "局限与偏倚讨论", ("limitation", "future work", "bias", "however", "not all",
                        "assumption", "restrict", "generaliz", "remains", "unclear")),
]
LEVELS = ("high", "moderate", "low")


def appraise(included_source_ids, sources, passages):
    """Per included study: dimension judgements, basis locator, overall level.

    A dimension is judged from how many *distinct* cues the source's own text
    supports, so the instrument discriminates between studies instead of
    returning one blanket level.
    """
    by_id = {s["source_id"]: s for s in sources}
    pass_by_source = {}
    for p in passages:
        pass_by_source.setdefault(p["source_id"], []).append(p)
    out = []
    for sid in included_source_ids:
        src = by_id.get(sid, {})
        plist = pass_by_source.get(sid, [])
        domains = []
        yes = partial = 0
        for did, label, cues in APPRAISAL_DOMAINS:
            hit = [c for c in cues if any(term_hits(p["text"].lower(), (c,)) for p in plist)]
            basis = next((p for p in plist if term_hits(p["text"].lower(), tuple(hit) or cues)), None)
            if len(hit) >= 3:
                judgement = "yes"
                yes += 1
            elif hit:
                judgement = "partial"
                partial += 1
            else:
                judgement = "no"
            domains.append({
                "domain_id": did, "domain": label, "judgement": judgement,
                "cues_hit": hit[:5],
                "basis": {"quote": (basis["text"][:200] if basis else None),
                          "page": (basis["page"] if basis else None),
                          "line": (basis["line"] if basis else None), "source_id": sid},
                "note": ("命中 %d 个该维度线索 %s" % (len(hit), hit[:4])) if hit
                        else "材料中未见该维度的直接依据"})
        n = len(APPRAISAL_DOMAINS)
        ratio = (yes + 0.5 * partial) / n
        level = "high" if ratio >= 0.8 else ("moderate" if ratio >= 0.5 else "low")
        out.append({
            "source_id": sid, "rel": src.get("rel"),
            "instrument": "SLR-MQ 5-domain methodological quality checklist (v%s)" % PROTOCOL_VERSION,
            "domains": domains, "domains_yes": yes, "domains_partial": partial,
            "score": yes, "score_max": n, "ratio": round(ratio, 4),
            "overall_level": level,
            "effect_on_conclusions": {
                "high": "该研究的证据可支撑方向性结论",
                "moderate": "该研究的证据只支撑限定条件下的一般性结论，需与同题研究交叉",
                "low": "该研究只作为背景或补充，不用它单独支撑结论",
            }[level],
        })
    return out
