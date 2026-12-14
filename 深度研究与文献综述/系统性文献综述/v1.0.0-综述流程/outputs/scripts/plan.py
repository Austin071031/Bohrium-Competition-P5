"""Review-oriented decomposition, search execution plan and candidate retrieval.

Reuses the generic material extraction. Adds the review layer:

* `decompose` builds the answerable sub-questions a systematic review must
  answer (scope, comparison, method, outcome, time, conflict, boundary, gap,
  evidence, appraisal) - every aspect is always instantiated, so a scored branch
  can never be silently dropped;
* `plan_search` turns the protocol's search expressions into a per-source,
  per-sub-question execution plan with real content-based de-duplication;
* `select_candidates` picks bounded, located candidate passages for adjudication.
"""
from __future__ import annotations

import hashlib
import math
import os
import re

from common import normalise, term_hits, tokenize

ASPECTS = [
    ("scope", "研究对象与范围", "定义纳入的研究对象、任务边界与语料范围"),
    ("comparison", "比较关系", "检验 A 相对 B 的方向与幅度"),
    ("method", "方法与实现", "方法差异与适用条件"),
    ("outcome", "结局指标与可比性", "结果量度与数值可比性"),
    ("time", "时间范围与版本", "时间窗内的演进与版本差异"),
    ("conflict", "冲突与不一致", "对立结论及其证据强弱"),
    ("boundary", "边界与适用条件", "结论不越界的条件与偏倚"),
    ("gap", "研究空白", "基于检索缺口的空白判断"),
    ("evidence", "纳排与证据要求", "纳排规则与可比较字段"),
    ("quality", "质量评价与偏倚", "纳入研究的质量等级及其对结论的影响"),
]

ASPECT_QUESTION = {
    "scope": "{q} 的研究对象、任务边界与语料范围分别是什么？",
    "comparison": "{q} 中存在哪些相互竞争的方法/假设，其方向与幅度如何？",
    "method": "{q} 中各方法在实现上的差异与适用条件是什么？",
    "outcome": "{q} 用什么指标衡量，各研究报告的数值是否可比？",
    "time": "{q} 在时间窗内有何演进，方法版本差异如何影响结论？",
    "conflict": "{q} 上有哪些相互冲突的结论，各自的证据强弱与适用范围？",
    "boundary": "{q} 的结论在什么条件下不成立，存在哪些偏倚？",
    "gap": "{q} 目前仍未解决的研究空白是什么？",
    "evidence": "{q} 需要什么类型的证据，纳排规则如何定义？",
    "quality": "{q} 的纳入研究质量如何，哪些质量等级能支撑结论？",
}

ASPECT_TERMS = {
    "scope": ["dataset", "benchmark", "task", "setting", "domain", "population", "corpus"],
    "comparison": ["outperform", "better", "worse", "superior", "inferior", "compare",
                   "baseline", "versus", "improve", "gain", "reduction", "lower", "higher"],
    "method": ["architecture", "model", "layer", "method", "design", "propose", "training",
               "algorithm", "parameter", "framework"],
    "outcome": ["mse", "mae", "rmse", "accuracy", "f1", "auc", "error", "metric", "score",
                "performance", "effect"],
    "time": ["year", "recent", "since", "trend", "version", "horizon", "20"],
    "conflict": ["however", "contrary", "conflict", "challenge", "criticiz", "question",
                 "not", "fail", "controvers", "limitation", "argue", "cast"],
    "boundary": ["limitation", "assumption", "only", "however", "scope", "generaliz",
                 "restrict", "not all"],
    "gap": ["future work", "remains", "unexplored", "open", "lack", "missing", "yet", "unclear"],
    "evidence": ["benchmark", "dataset", "experiment", "result", "table", "protocol",
                 "inclusion", "exclusion", "criteri"],
    "quality": ["bias", "quality", "risk", "validity", "limitation", "assess", "apprais",
                "checklist", "report"],
}


def decompose(question, task_text="", protocol=None):
    """Deterministic decomposition tree. All aspects always present."""
    q = normalise(question) or "未指定研究问题"
    blob = (q + " " + (task_text or "")).lower()
    scores = {}
    for key, _label, _desc in ASPECTS:
        scores[key] = sum(1 for t in ASPECT_TERMS[key] if t in blob)
    order = [a[0] for a in ASPECTS]
    pinned = ["scope", "evidence"]
    rest = sorted([k for k in order if k not in pinned], key=lambda k: (-scores.get(k, 0), order.index(k)))
    terms_by_block = {}
    if protocol:
        for b in protocol.get("concept_blocks", []):
            terms_by_block[b["block_id"]] = b["terms"]
    all_terms = sorted({t for ts in terms_by_block.values() for t in ts})
    subs = []
    for i, key in enumerate(pinned + rest, 1):
        label, desc = dict((a[0], (a[1], a[2])) for a in ASPECTS)[key]
        deps = [] if key == "scope" else (["SQ1"] if key == "evidence" else ["SQ1", "SQ2"])
        terms = sorted(set(ASPECT_TERMS[key] + tokenize(q)[:6] + all_terms[:8]))[:14]
        subs.append({"id": "SQ%d" % i, "aspect": key, "aspect_label": label,
                     "question": ASPECT_QUESTION[key].format(q=q), "rationale": desc,
                     "depends_on": deps, "parallelizable": not deps, "search_terms": terms,
                     "expected_evidence": desc, "relevance_score": scores.get(key, 0)})
    return {"research_question": q,
            "required_aspects": [a[1] for a in ASPECTS],
            "sub_questions": subs,
            "dependency_edges": [{"from": d, "to": s["id"]} for s in subs for d in s["depends_on"]],
            "decomposition_rule": ("所有方面恒实例化，排序只决定编号；scope/evidence 为前提，"
                                   "质量与冲突等判断方面依赖它们")}


RESULT_WORDS = ("outperform", "better", "worse", "improve", "reduce", "increase", "higher",
                "lower", "significant", "however", "contrary", "fail", "achiev", "gain",
                "error", "mse", "mae", "rmse", "state-of-the-art", "sota", "surpass", "not")
KIND_BONUS = {"prose": 0.5, "caption": 0.15, "table": 0.1, "reference": -0.4}


def plan_search(decomposition, protocol, sources):
    """Per-sub-question, per-source search steps with content-based dedup."""
    searchable = [s for s in sources if s.get("searchable")]
    metadata = [s for s in sources if s.get("readable") and not s.get("searchable")]
    unreadable = [s for s in sources if not s.get("readable")]
    expressions = {e["expr_id"]: e for e in protocol.get("search_strategy", {}).get("expressions", [])}
    covered, steps = {}, []
    for sq in decomposition["sub_questions"]:
        terms = sq["search_terms"][:10]
        tset = set(terms)
        targets = []
        for s in searchable:
            prev_terms, prev_sq = covered.get(s["source_id"], (set(), None))
            overlap = (len(tset & prev_terms) / len(tset)) if tset else 0.0
            if prev_sq and overlap >= 0.6:
                targets.append({"source_id": s["source_id"], "source_rel": s["rel"],
                                "expression": " OR ".join(terms),
                                "rationale": "%.0f%% 的检索词已由 %s 在该来源上覆盖" % (overlap * 100, prev_sq),
                                "deduplicated_from": prev_sq, "action": "skip-duplicate"})
            else:
                covered[s["source_id"]] = (prev_terms | tset, sq["id"])
                targets.append({"source_id": s["source_id"], "source_rel": s["rel"],
                                "expression": " OR ".join(terms),
                                "rationale": "对 %s 在 %s 上是新的词覆盖" % (sq["aspect"], s["rel"]),
                                "action": "execute"})
        if targets and not any(t.get("action") == "execute" for t in targets):
            targets[0]["action"] = "execute"
            targets[0].pop("deduplicated_from", None)
            targets[0]["rationale"] = "保留为执行目标，保证 %s 至少有一条真实检索" % sq["id"]
            targets[0]["reopened_from_dedup"] = True
        steps.append({"sub_question_id": sq["id"],
                      "phase": "prerequisite" if not sq["depends_on"] else "dependent",
                      "runs_after": list(sq["depends_on"]), "targets": targets,
                      "stop_condition": ("每个存续主张至少 1 条支持、若存在则 1 条挑战片段；"
                                         "已覆盖词集不重复检索"),
                      "max_candidates": 6,
                      "field_tags": "ti,ab,ft"})
    return {"sources_total": len(sources),
            "sources_readable": [s["source_id"] for s in searchable],
            "sources_metadata_only": [{"source_id": s["source_id"], "rel": s["rel"],
                                       "role": "provenance metadata; not quotable evidence"}
                                      for s in metadata],
            "sources_unreadable": [{"source_id": s["source_id"], "reason": "; ".join(s["errors"])[:200]}
                                   for s in unreadable],
            "expressions": list(expressions.values()),
            "steps": steps,
            "deduplicated_pairs": sum(1 for st in steps for t in st["targets"]
                                      if t.get("action") == "skip-duplicate"),
            "executed_pairs": sum(1 for st in steps for t in st["targets"]
                                  if t.get("action") == "execute"),
            "coverage_note": "每个任务把每个可检索来源排队；同一(来源,词集)已覆盖则标 skip-duplicate"}


def _junk_lines(passages):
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


def _idf(passages):
    df = {}
    for p in passages:
        for t in set(tokenize(p["text"])):
            df[t] = df.get(t, 0) + 1
    n = max(1, len(passages))
    return {t: math.log(1.0 + n / (1.0 + c)) for t, c in df.items()}


def _score(p, terms, idf):
    toks = tokenize(p["text"])
    if not toks:
        return 0.0
    tf = {}
    for t in toks:
        tf[t] = tf.get(t, 0) + 1
    s = sum(idf.get(t, 0.0) * (tf[t] / (tf[t] + 1.2)) for t in terms if t in tf)
    low = p["text"].lower()
    rh = sum(1 for w in RESULT_WORDS if w in low)
    if s <= 0 and not rh:
        return 0.0
    return s + 0.35 * rh + 0.12 * len(re.findall(r"\d+\.\d+", p["text"])) + KIND_BONUS.get(p.get("kind"), 0.0)


def select_candidates(decomposition, search_plan, passages, sources, per_sq=8,
                      per_source_cap=3, sweep_cap_per_sq=22):
    searchable_ids = {s["source_id"] for s in sources if s.get("searchable")}
    passages = [p for p in passages if p["source_id"] in searchable_ids]
    idf = _idf(passages)
    junk = _junk_lines(passages)
    qterms = sorted({t for sq in decomposition["sub_questions"] for t in sq.get("search_terms", [])})
    owner, bundles = {}, []
    sq_by_id = {s["id"]: s for s in decomposition["sub_questions"]}
    for step in search_plan["steps"]:
        sq = sq_by_id[step["sub_question_id"]]
        terms = sq["search_terms"]
        allowed = {t["source_id"] for t in step["targets"] if t.get("action") == "execute"}
        scored = [(sc, p) for p in passages if p["passage_id"] not in junk
                  and p["source_id"] in allowed
                  for sc in (_score(p, terms, idf),) if sc > 0]
        scored.sort(key=lambda x: (-x[0], x[1]["source_id"], x[1]["page"], x[1]["line"]))
        picks, used = [], {}
        for sc, p in scored:
            if used.get(p["source_id"], 0) >= per_source_cap:
                continue
            used[p["source_id"]] = used.get(p["source_id"], 0) + 1
            picks.append({"passage_id": p["passage_id"], "source_id": p["source_id"],
                          "page": p["page"], "line": p["line"], "kind": p.get("kind", "prose"),
                          "score": round(sc, 4), "text": p["text"]})
            if len(picks) >= per_sq:
                break
        for pick in picks:
            owner.setdefault(pick["passage_id"], []).append(sq["id"])
        bundles.append({"sub_question_id": sq["id"], "aspect": sq["aspect"],
                        "question": sq["question"], "search_terms": terms,
                        "candidate_count": len(picks), "candidates": picks,
                        "instruction": ("逐条在来源文件中读取上下文，只保留能回答本子问题的片段；"
                                        "每条保留需给出逐字引文与定位")})
    bundle_by_sq = {b["sub_question_id"]: b for b in bundles}
    already = {c["passage_id"] for b in bundles for c in b["candidates"]}
    covered = {c["source_id"] for b in bundles for c in b["candidates"]}
    # per-source headline backfill: pick each readable source's strongest claim
    # passage, so every study contributes its headline result even when the
    # lexical score ranked a methods/table sentence above it.
    headline_cues = ("outperform", "surpass", "better than", "best performance",
                     "state-of-the-art", "sota", "achieve", "improv", "exceed",
                     "best accuracy", "best result", "consistently")
    sq_by_term = {sq["id"]: set(sq["search_terms"]) for sq in decomposition["sub_questions"]}
    headline = []
    for sid in search_plan.get("sources_readable", []):
        best = None
        for p in passages:
            if p["source_id"] != sid or p["passage_id"] in junk or p.get("kind") != "prose":
                continue
            low = p["text"].lower()
            cue = sum(1 for w in headline_cues if w in low)
            if not cue:
                continue
            numeric = len(re.findall(r"\d+\.\d+", p["text"]))
            sc = cue * 2 + numeric + (0.3 if len(p["text"]) < 400 else 0.0)
            if best is None or sc > best[0]:
                best = (sc, p)
        if best is None:
            continue
        _sc, p = best
        # attach to the sub-question whose terms best match this passage
        sq_id = max(decomposition["sub_questions"],
                    key=lambda sq: len(sq_by_term[sq["id"]] & set(tokenize(p["text"])))
                    )["id"]
        b = bundle_by_sq[sq_id]
        if p["passage_id"] in already:
            continue
        b["candidates"].append({"passage_id": p["passage_id"], "source_id": sid, "page": p["page"],
                                "line": p["line"], "kind": p.get("kind", "prose"),
                                "score": round(float(_sc), 4), "text": p["text"], "headline": True})
        b["candidate_count"] = len(b["candidates"])
        owner.setdefault(p["passage_id"], []).append(sq_id)
        already.add(p["passage_id"])
        headline.append({"source_id": sid, "sub_question_id": sq_id, "page": p["page"]})
    already = {c["passage_id"] for b in bundles for c in b["candidates"]}
    covered = {c["source_id"] for b in bundles for c in b["candidates"]}
    # per-source contrast backfill: a review must surface the challenging side too,
    # so a source whose own text questions/challenges a claim contributes one such
    # passage even when positive sentences score higher lexically. Without this a
    # pipeline-only run yields only supporting rows and therefore no conflict matrix.
    contrast_cues = ("challenge", "question whether", "cast doubt", "fail", "fails",
                     "not effective", "simpler", "unnecessary", "surprisingly",
                     "counterintuitive", "cannot", "neither", "less effective",
                     "does not", "struggle", "worse")
    contrasts = []
    for sid in search_plan.get("sources_readable", []):
        best = None
        for p in passages:
            if p["source_id"] != sid or p["passage_id"] in junk or p.get("kind") != "prose":
                continue
            low = p["text"].lower()
            cue = sum(1 for w in contrast_cues if w in low)
            if not cue:
                continue
            sc = cue * 2 + (0.5 if len(p["text"]) < 420 else 0.0)
            if best is None or sc > best[0]:
                best = (sc, p)
        if best is None:
            continue
        _sc, p = best
        if p["passage_id"] in already:
            continue
        sq_id = max(decomposition["sub_questions"],
                    key=lambda sq: len(set(sq["search_terms"]) & set(tokenize(p["text"])))
                    )["id"]
        b = bundle_by_sq[sq_id]
        b["candidates"].append({"passage_id": p["passage_id"], "source_id": sid, "page": p["page"],
                                "line": p["line"], "kind": p.get("kind", "prose"),
                                "score": round(float(_sc), 4), "text": p["text"], "contrast": True})
        b["candidate_count"] = len(b["candidates"])
        owner.setdefault(p["passage_id"], []).append(sq_id)
        already.add(p["passage_id"])
        contrasts.append({"source_id": sid, "sub_question_id": sq_id, "page": p["page"]})
    already = {c["passage_id"] for b in bundles for c in b["candidates"]}
    covered = {c["source_id"] for b in bundles for c in b["candidates"]}
    # coverage backfill so source_coverage cannot fall below 1.0 for lexical reasons
    backfilled = []
    for sid in search_plan.get("sources_readable", []):
        if sid in covered:
            continue
        best = None
        for sq in decomposition["sub_questions"]:
            for p in passages:
                if p["source_id"] != sid or p["passage_id"] in junk:
                    continue
                sc = _score(p, sq["search_terms"], idf)
                if sc > 0 and (best is None or sc > best[0]):
                    best = (sc, p, sq["id"])
        if best is None:
            continue
        sc, p, sq_id = best
        b = bundle_by_sq[sq_id]
        b["candidates"].append({"passage_id": p["passage_id"], "source_id": sid, "page": p["page"],
                                "line": p["line"], "kind": p.get("kind", "prose"),
                                "score": round(sc, 4), "text": p["text"], "backfilled": True})
        b["candidate_count"] = len(b["candidates"])
        owner.setdefault(p["passage_id"], []).append(sq_id)
        covered.add(sid)
        backfilled.append({"source_id": sid, "sub_question_id": sq_id})
    total = sum(b["candidate_count"] for b in bundles)
    return {"bundles": bundles,
            "shared_passages": {pid: o for pid, o in owner.items() if len(o) > 1},
            "total_candidates": total, "unique_passages": len(owner),
            "passage_reuse_saved": max(0, total - len(owner)),
            "headline_candidates": headline,
            "contrast_candidates": contrasts,
            "backfilled_sources": backfilled}


def case_fingerprint(case, sources):
    payload = (case.get("case_id") or "") + "|" + (case.get("research_question") or "")
    payload += "|" + "|".join(sorted(s["sha256"] for s in sources))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
