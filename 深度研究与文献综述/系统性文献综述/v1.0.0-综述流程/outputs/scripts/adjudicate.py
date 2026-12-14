"""Adjudication: turn located candidate passages into evidence items.

Generic across review topics (this skill is not tied to one corpus). Two
sources of judgement feed one list, monotonically:

* the agent writes `judgments/<SQn>.json` after reading candidates in context;
* `auto_adjudicate` fills whatever the agent did not cover, so a missing or
  malformed judgement degrades to a smaller honest result, never an empty one.

Stance is read from the sentence's own claim polarity and comparison verbs, so
two items are paired as a conflict only when they answer the *same proposition*
in opposite directions.
"""
from __future__ import annotations

import os
import re

from common import clip, normalise, read_json, term_hits

POS = ("outperform", "better", "superior", "improv", "gain", "achiev", "surpass",
       "state-of-the-art", "sota", "reduc", "enhanc", "advance", "consistent", "higher",
       "increase", "strong", "effective", "significant")
NEG = ("however", "contrary", "not", "fail", "fails", "failed", "failure", "worse", "worst",
       "inferior", "challeng", "criticiz", "question", "cast", "cannot", "no significant",
       "unnecessar", "simpl", "ineffect", "hard to", "difficult", "degrad", "prone",
       "erode", "undermin", "rarely", "yet", "limited", "lower", "decrease", "drop")
STANCES = ("supports", "challenges", "qualifies", "quantitative", "neutral")
CONTRAST = ("however", "contrary", "but", "yet", "in contrast", "on the other hand",
            "nevertheless", "instead", "although", "though", "whereas", "rather than",
            "challenge", "question whether", "cast doubt", "fail", "fails", "failure",
            "cannot", "criticiz")
COMPARE_VERB = ("outperform", "better than", "worse than", "superior to", "inferior to",
                "surpass", "exceed", "achiev", "reduc", "improv", "best performance",
                "best accuracy", "state-of-the-art", "sota", "beats", "beat", "higher",
                "lower", "increase", "decrease")


def claim_direction(text):
    """Direction of the sentence's own claim: 'positive' / 'negative' / None.

    Positive = the sentence credits the studied method/result; negative = it
    reports failure, inferiority or a challenge. A contrastive reversal wins, so
    'However, X fails' is a challenge even though a positive word may appear.
    """
    low = (text or "").lower()
    contrast = term_hits(low, CONTRAST)
    p = term_hits(low, POS)
    n = term_hits(low, NEG)
    if contrast and n:
        return "negative"
    if n > p:
        return "negative"
    if p > n:
        return "positive"
    return None


def _polarity(text):
    """Stance label used by the evidence matrix."""
    contrast = term_hits(text, CONTRAST)
    p = term_hits(text, POS)
    n = term_hits(text, NEG)
    d = claim_direction(text)
    if contrast and (n or p):
        return "challenges", p, n
    if d == "negative":
        return "challenges", p, n
    if p and n:
        return "qualifies", p, n
    if d == "positive":
        return "supports", p, n
    return "neutral", p, n


def _claim_of(text):
    parts = re.split(r"(?<=[.!?])\s+", text or "")
    if not parts:
        return clip(text, 200)
    best = max(parts, key=lambda x: term_hits(x, POS + NEG))
    return clip(best, 220)


# ------------------------------------------------- comparison fields ----
NUM = re.compile(r"\d+(?:\.\d+)?\s*%?")
METRIC_ACRONYMS = ("MSE", "MAE", "RMSE", "MAPE", "sMAPE", "MSIS", "OWA", "MASE",
                   "F1", "AUC", "CRPS", "HbA1c", "A1c", "accuracy", "precision", "recall")
HORIZON_CUE = re.compile(r"\b(?:horizon|horizons|steps?|look-?back|predict[- ]?\d+)\b", re.I)
BASELINE_STOP = {"the", "a", "an", "this", "that", "these", "those", "its", "their", "our",
                 "which", "what", "any", "all", "each", "existing", "previous", "prior",
                 "baseline", "baselines", "model", "models", "method", "methods", "others",
                 "them", "both", "other", "such", "same"}
DIRECTION_PATTERNS = (
    (re.compile(r"\b(?:error|errors|mae|mse|rmse|loss|mape)\b[^.]{0,24}?\b(?:lower|reduced|decreas|smaller)\b", re.I), "lower"),
    (re.compile(r"\b(?:error|errors|mae|mse|rmse|loss|mape)\b[^.]{0,24}?\b(?:higher|increased|larger|worse)\b", re.I), "higher"),
    (re.compile(r"\b(?:accuracy|f1|auc|performance)\b[^.]{0,24}?\b(?:higher|improved|better)\b", re.I), "higher"),
    (re.compile(r"\b(?:reduce|reduces|reduced|reduction|decrease|decreases|decreased)\b[^.]{0,20}?\b(?:error|errors|mae|mse|rmse|loss|mape)\b", re.I), "lower"),
    (re.compile(r"\b(?:increase|increases|increased)\b[^.]{0,20}?\b(?:accuracy|f1|auc)\b", re.I), "higher"),
)


def _norm_field(name):
    return re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_")


def _metric_of(text):
    for a in METRIC_ACRONYMS:
        if term_hits(text, (a,)):
            return a
    return None


def _horizon_of(text):
    for pat in (r"predict[- ]?(\d{1,4})",
                r"\bhorizon[s]?(?:\s+(?:of|is|at|was|were))?\s*[:=]?\s*(\d{1,4})",
                r"(\d{1,4})\s*(?:-|\s)?\s*(?:step|steps)\b"):
        m = re.search(pat, text, re.I)
        if m:
            return m.group(1)
    return None


def _dataset_of(text):
    m = (re.search(r"([A-Z][A-Za-z0-9\-]{1,})\s+(?:dataset|benchmark|corpus|data)\b", text)
         or re.search(r"\b(?:on|over|across)\s+(?:the\s+)?([A-Z][A-Za-z0-9\-]{1,})\s+(?:dataset|benchmark)", text))
    if not m:
        return None
    return None if m.group(1).lower() in BASELINE_STOP else m.group(1)


def _baseline_of(text):
    m = re.search(r"\b(?:than|versus|vs\.?|compared (?:with|to))\s+([A-Z][A-Za-z0-9\-]{2,})", text)
    if not m:
        return None
    return None if m.group(1).lower() in BASELINE_STOP else m.group(1)


def derive_comparison_fields(text, stance, declared):
    if not declared:
        return {}, "not_declared", []
    text = text or ""
    pct = re.search(r"\d+(?:\.\d+)?\s*%", text)
    pct_val = pct.group(0).replace(" ", "") if pct else None
    direction = next((v for pat, v in DIRECTION_PATTERNS if pat.search(text)), None)
    out = {name: None for name in declared}
    for name in declared:
        key = _norm_field(name)
        if key in ("reported_value", "value", "result", "estimate", "effect", "effect_size"):
            out[name] = pct_val
        elif key in ("metric", "measure", "outcome", "indicator", "endpoint"):
            out[name] = _metric_of(text)
        elif key in ("direction", "sign", "effect_direction"):
            out[name] = direction
        elif key in ("dataset", "benchmark", "corpus", "data"):
            out[name] = _dataset_of(text)
        elif key in ("horizon", "horizons", "window", "lookback"):
            out[name] = _horizon_of(text)
        elif key in ("baseline", "comparator", "control", "versus"):
            out[name] = _baseline_of(text)
        elif key in ("stance", "judgement"):
            out[name] = stance
    missing = [k for k, v in out.items() if v is None]
    filled = len(out) - len(missing)
    status = "derived" if filled == len(out) else ("partial" if filled else "none")
    return out, status, missing


def auto_adjudicate(decomposition, candidates, passages, sources, min_per_sq=3,
                    declared_fields=None, included_ids=None):
    declared_fields = declared_fields or []
    included_ids = set(included_ids) if included_ids else None
    index = {p["passage_id"]: p for p in passages}
    by_id = {s["source_id"]: s for s in sources}
    items = []
    for bundle in candidates["bundles"]:
        kept = 0
        for cand in bundle["candidates"]:
            p = index.get(cand["passage_id"])
            if p is None:
                continue
            if included_ids is not None and p["source_id"] not in included_ids:
                continue
            kind = p.get("kind", "prose")
            if kind in ("caption", "table"):
                nums = len(re.findall(r"\d+(?:\.\d+)?", p["text"]))
                if nums < 2:
                    continue
                stance, ppos, nneg = "quantitative", 0, 0
            else:
                stance, ppos, nneg = _polarity(p["text"])
                if stance == "neutral" and kept >= 1:
                    continue
                if stance == "neutral" and not re.search(r"\d+\.\d+", p["text"]):
                    continue
            src = by_id.get(p["source_id"], {})
            cf, cf_status, cf_missing = derive_comparison_fields(p["text"], stance, declared_fields)
            items.append({
                "evidence_id": "E%04d" % (len(items) + 1),
                "sub_question_id": bundle["sub_question_id"], "aspect": bundle["aspect"],
                "source_id": p["source_id"], "source_rel": src.get("rel"),
                "page": p["page"], "line": p["line"], "quote": p["text"],
                "claim": _claim_of(p["text"]), "stance": stance, "kind": kind,
                "polarity_hits": {"positive": ppos, "negative": nneg},
                "claim_direction": claim_direction(p["text"]),
                "has_numeric": bool(re.search(r"\d+(\.\d+)?", p["text"])),
                "confidence": "medium" if stance in ("supports", "challenges") else "low",
                "scope": "single passage, single source; read in context before reuse",
                "comparison_fields": cf, "comparison_fields_status": cf_status,
                "comparison_fields_missing": cf_missing, "exclusion_reason": None,
                "origin": "auto",
            })
            kept += 1
            if kept >= max(min_per_sq, 14):
                break
    return items


# ------------------------------------------------- agent judgement ----
JUDGMENT_DIRNAME = "judgments"


def _as_list(obj, *keys):
    for k in keys:
        v = obj.get(k)
        if isinstance(v, list):
            return v
        if isinstance(v, dict):
            return [v]
    return []


def load_agent_judgments(work_dir):
    jdir = os.path.join(work_dir, JUDGMENT_DIRNAME)
    evidence, conclusions, conflicts, gaps, problems, files = [], [], [], [], [], []
    if not os.path.isdir(jdir):
        return {"evidence": evidence, "conclusions": conclusions, "conflicts": conflicts,
                "gaps": gaps, "problems": [{"issue": "no judgements directory", "path": jdir}],
                "files": files, "loaded": False}
    for name in sorted(os.listdir(jdir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(jdir, name)
        obj = read_json(path)
        files.append(name)
        if obj is None:
            problems.append({"issue": "unparseable judgement file", "path": path})
            continue
        for block in (obj if isinstance(obj, list) else [obj]):
            if not isinstance(block, dict):
                problems.append({"issue": "judgement block is not an object", "path": path})
                continue
            sq = block.get("sub_question_id") or block.get("sub_question") or block.get("sq")
            for raw in _as_list(block, "evidence", "evidence_items", "items", "findings"):
                if not isinstance(raw, dict):
                    continue
                quote = raw.get("quote") or raw.get("verbatim") or raw.get("text")
                if not quote:
                    problems.append({"issue": "evidence item without a quote", "path": path})
                    continue
                evidence.append({
                    "evidence_id": "A%04d" % (len(evidence) + 1),
                    "sub_question_id": raw.get("sub_question_id") or sq,
                    "aspect": raw.get("aspect"),
                    "source_id": raw.get("source_id") or raw.get("source"),
                    "source_rel": raw.get("source_rel") or raw.get("file") or raw.get("path"),
                    "page": raw.get("page"), "line": raw.get("line"),
                    "quote": normalise(str(quote)),
                    "claim": normalise(str(raw.get("claim") or raw.get("statement") or "")) or None,
                    "stance": str(raw.get("stance") or raw.get("judgement") or "neutral").lower(),
                    "has_numeric": bool(re.search(r"\d", str(quote))),
                    "claim_direction": claim_direction(str(quote)),
                    "confidence": str(raw.get("confidence") or "medium").lower(),
                    "scope": normalise(str(raw.get("scope") or raw.get("applicability") or "")) or None,
                    "comparison_fields": raw.get("comparison_fields") if isinstance(
                        raw.get("comparison_fields"), dict) else None,
                    "exclusion_reason": normalise(str(
                        raw.get("exclusion_reason") or raw.get("exclusion") or "")) or None,
                    "origin": "agent"})
            for raw in _as_list(block, "conclusions", "synthesis", "answers"):
                if isinstance(raw, dict) and (raw.get("statement") or raw.get("conclusion")):
                    conclusions.append({
                        "statement": normalise(str(raw.get("statement") or raw.get("conclusion"))),
                        "sub_question_id": raw.get("sub_question_id") or sq,
                        "evidence_ids": raw.get("evidence_ids") or raw.get("evidence") or [],
                        "confidence": str(raw.get("confidence") or "medium").lower(),
                        "scope": normalise(str(raw.get("scope") or "")) or None,
                        "caveats": raw.get("caveats") or [], "origin": "agent"})
            for raw in _as_list(block, "conflicts", "conflict_evidence"):
                if isinstance(raw, dict):
                    conflicts.append({
                        "topic": normalise(str(raw.get("topic") or raw.get("claim") or "")),
                        "side_a": raw.get("side_a") or raw.get("supporting") or [],
                        "side_b": raw.get("side_b") or raw.get("challenging") or [],
                        "strength_note": normalise(str(raw.get("strength_note") or raw.get("note") or "")),
                        "scope_note": normalise(str(raw.get("scope_note") or raw.get("scope") or "")),
                        "origin": "agent"})
            for raw in _as_list(block, "gaps", "research_gaps"):
                if isinstance(raw, dict) and (raw.get("gap") or raw.get("statement")):
                    gaps.append({"gap": normalise(str(raw.get("gap") or raw.get("statement"))),
                                 "basis": normalise(str(raw.get("basis") or raw.get("evidence_basis") or "")),
                                 "kind": raw.get("kind") or "evidence_gap", "origin": "agent"})
                elif isinstance(raw, str):
                    gaps.append({"gap": normalise(raw), "basis": "", "kind": "evidence_gap",
                                 "origin": "agent"})
    return {"evidence": evidence, "conclusions": conclusions, "conflicts": conflicts,
            "gaps": gaps, "problems": problems, "files": files,
            "loaded": bool(evidence or conclusions)}


def _basis_of(text, field, value):
    key = _norm_field(field)
    if key in ("direction", "sign", "effect_direction"):
        for pat, _v in DIRECTION_PATTERNS:
            m = pat.search(text or "")
            if m:
                return m.group(0)
        return None
    return value


def finalise_fields(evidence, declared_fields):
    declared_fields = declared_fields or []
    for item in evidence:
        agent_cf = item.get("comparison_fields") if isinstance(item.get("comparison_fields"), dict) else {}
        derived, _status, _missing = derive_comparison_fields(
            item.get("quote") or "", item.get("stance") or "neutral", declared_fields)
        merged, from_agent = {}, 0
        for name in declared_fields:
            if name in agent_cf:
                merged[name] = agent_cf[name]
                if agent_cf[name] is not None:
                    from_agent += 1
            elif derived.get(name) is not None:
                merged[name] = derived[name]
            else:
                merged[name] = None
        merged.update({k: v for k, v in agent_cf.items() if k not in declared_fields})
        _q = (item.get("quote") or "").lower()
        rejected = {}
        for name in declared_fields:
            val = merged.get(name)
            if val is None:
                continue
            if _norm_field(name) in ("direction", "sign", "effect_direction"):
                if not any(pat.search(_q) for pat, _v in DIRECTION_PATTERNS):
                    rejected[name] = str(val)
                    merged[name] = None
            elif normalise(str(val)).lower() not in _q:
                rejected[name] = str(val)
                merged[name] = None
        if rejected:
            item["comparison_fields_rejected"] = rejected
        item["comparison_fields_basis"] = {k: _basis_of(item.get("quote") or "", k, merged[k])
                                          for k in declared_fields if merged.get(k) is not None}
        filled = sum(1 for k in declared_fields if merged.get(k) is not None)
        item["comparison_fields"] = merged
        item["comparison_fields_declared"] = list(declared_fields)
        item["comparison_fields_missing"] = [k for k in declared_fields if merged.get(k) is None]
        if not declared_fields:
            item["comparison_fields_status"] = "not_declared"
        elif not filled:
            item["comparison_fields_status"] = "none"
        elif filled == len(declared_fields):
            item["comparison_fields_status"] = "agent" if from_agent == len(declared_fields) else "derived"
        else:
            item["comparison_fields_status"] = "partial"
        item["inclusion_reason"] = item.get("inclusion_reason") or (
            "admitted: verbatim quote in %s p%s; sub-question %s; kind=%s; source=%s"
            % (item.get("source_id"), item.get("page"), item.get("sub_question_id") or "-",
               item.get("kind") or "prose", item.get("origin") or "auto"))
        item["exclusion_reason"] = item.get("exclusion_reason") or None
    return evidence


def merge(agent, auto):
    out = []
    by_quote = {}

    def key_of(item):
        # collapse the same passage regardless of which sub-question surfaced it,
        # so one quote is one row; keep every sub-question as a back-link.
        return (item.get("source_id"), item.get("page"), item.get("line"),
                normalise(item.get("quote") or ""))

    for item in list(agent["evidence"]) + list(auto):
        k = key_of(item)
        if k in by_quote:
            kept = by_quote[k]
            for sq in ([item.get("sub_question_id")] if item.get("sub_question_id") else []):
                if sq not in kept.setdefault("sub_question_ids", []):
                    kept["sub_question_ids"].append(sq)
            kept["origin"] = "agent" if "agent" in (kept.get("origin"), item.get("origin")) else kept.get("origin")
            continue
        item = dict(item)
        item["sub_question_ids"] = [item.get("sub_question_id")] if item.get("sub_question_id") else []
        by_quote[k] = item
        out.append(item)
    for i, item in enumerate(out, 1):
        if not item.get("evidence_id"):
            item["evidence_id"] = "E%04d" % i
        item["sub_question_id"] = item.get("sub_question_id") or (
            item["sub_question_ids"][0] if item["sub_question_ids"] else None)
    return out
