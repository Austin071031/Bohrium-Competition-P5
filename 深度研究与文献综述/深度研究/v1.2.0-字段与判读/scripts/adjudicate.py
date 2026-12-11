"""Adjudication: turn locatable candidate passages into evidence items.

Two sources of judgement feed one evidence list, monotonically:

* the agent writes `judgments/*.json` after reading candidates in context
  (preferred: it can read across lines and decide stance);
* `auto_adjudicate` fills every sub-question the agent did not cover, so a
  missing or malformed judgement file degrades to a smaller honest result
  instead of an empty one.

Automated items never overwrite an agent item for the same (source, quote) or a
sub-question the agent already answered.
"""
from __future__ import annotations

import os
import re

from common import clip, normalise, read_json, term_hits, tokenize

POS = ("outperform", "better", "superior", "improv", "gain", "gains", "achiev", "surpass",
       "state-of-the-art", "sota", "reduc", "enhanc", "advance", "strong", "consistent")
NEG = ("however", "contrary", "not", "fail", "fails", "failed", "failure", "worse", "worst",
       "inferior", "challeng", "criticiz", "question", "cast", "cannot", "no significant",
       "unnecessar", "simpl", "ineffect", "hard to", "difficult", "degrad", "prone",
       "erode", "erodes", "eroded", "eroding", "erosion",
       "undermin", "rarely", "yet")
STANCES = ("supports", "challenges", "qualifies", "quantitative", "neutral")
CONTRAST = ("however", "contrary", "but", "yet", "in contrast", "on the other hand",
            "nevertheless", "instead", "although", "though", "whereas", "rather than",
            "challenge", "question whether", "cast doubt", "fail", "fails", "failure",
            "cannot", "criticiz")

# claim-direction vocabulary: which family is credited before the comparison verb
COMPARE_VERB = ("outperform", "better than", "worse than", "superior to", "inferior to",
                "surpass", "exceed", "achiev", "reduc", "improv", "best performance",
                "best accuracy", "state-of-the-art", "sota", "beats", "beat")
FAMILY_TF = ("transformer", "self-attention", "attention", "informer", "autoformer",
             "fedformer", "patchtst", "etsformer", "timesnet", "reformer", "performer")
FAMILY_NONTF = ("linear", "mlp", "dlinear", "ltsf-linear", "n-hits", "nhits", "n-beats",
                "nbeats", "interpolation", "tcn", "statistical", "classical method",
                "exponential smoothing")


def _direction(text):
    """Direction of a comparison claim relative to Transformer superiority.

    Returns 'supports' when the credited family is the Transformer family,
    'challenges' when a non-Transformer family is credited ahead of the
    comparison verb, and None when the sentence does not credit either.
    """
    low = text.lower()
    pos = None
    for w in COMPARE_VERB:
        if not term_hits(low, (w,)):
            continue
        i = low.find(w.split()[0])
        if i >= 0 and (pos is None or i < pos):
            pos = i
    if pos is None:
        return None
    ctx = low[max(0, pos - 110):pos]
    tf = term_hits(ctx, FAMILY_TF)
    nontf = term_hits(ctx, FAMILY_NONTF)
    if tf > nontf:
        return "supports"
    if nontf > tf:
        return "challenges"
    return None


def _polarity(text):
    """Direction of the sentence's own claim.

    A contrastive reversal ('However, a simple linear model outperforms the
    transformer') is a challenge, not a mixed stance: the positive word belongs
    to the claim being contradicted. When the sentence credits a family ahead of
    a comparison verb, that credit decides the direction.

    Cue matching is word-aware, so `cast` no longer fires inside `forecast`.
    """
    p = term_hits(text, POS)
    n = term_hits(text, NEG)
    direction = _direction(text)
    if direction:
        return direction, p, n
    contrast = term_hits(text, CONTRAST)
    if contrast and (n or p):
        return "challenges", p, n
    if p and n:
        return "qualifies", p, n
    if n:
        return "challenges", p, n
    if p:
        return "supports", p, n
    return "neutral", p, n


def _claim_of(text):
    """The sentence that carries the comparison, clipped for readability."""
    parts = re.split(r"(?<=[.!?])\s+", text or "")
    if not parts:
        return clip(text, 200)
    best = max(parts, key=lambda x: term_hits(x, POS + NEG))
    return clip(best, 220)


# ------------------------------------------- comparison-field extraction ----
NUM = re.compile(r"\d+(?:\.\d+)?\s*%?")
ACRONYM = re.compile(r"\b([A-Z][A-Za-z]{1,9})\b")
DIRECTION_WORDS = (("lower", "lower"), ("higher", "higher"), ("decrease", "decrease"),
                   ("decreased", "decrease"), ("reduction", "decrease"), ("reduce", "decrease"),
                   ("increase", "increase"), ("increased", "increase"), ("improve", "improve"),
                   ("improved", "improve"), ("improvement", "improve"), ("better", "better"),
                   ("worse", "worse"), ("outperform", "better"), ("surpass", "better"))
HORIZON_CUE = re.compile(r"\b(?:horizon|horizons|steps?|look-?back|predict[- ]?\d+)\b", re.I)


def _norm_field(name):
    return re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_")


METRIC_ACRONYMS = ("MSE", "MAE", "RMSE", "MAPE", "sMAPE", "MSIS", "OWA", "MASE",
                   "F1", "AUC", "CRPS", "HbA1c", "A1c")
BASELINE_STOP = {"the", "a", "an", "this", "that", "these", "those", "its", "their", "our",
                 "which", "what", "any", "all", "each", "existing", "previous", "prior",
                 "baseline", "baselines", "model", "models", "method", "methods", "others",
                 "them", "both", "other", "such", "same", "previous methods"}
# a direction word only counts when it is anchored to a measured quantity
DIRECTION_PATTERNS = (
    (re.compile(r"\b(?:error|errors|mae|mse|rmse|loss|mape)\b[^.]{0,24}?\b(?:lower|reduced|decreas|smaller)\b", re.I), "lower"),
    (re.compile(r"\b(?:error|errors|mae|mse|rmse|loss|mape)\b[^.]{0,24}?\b(?:higher|increased|larger|worse)\b", re.I), "higher"),
    (re.compile(r"\b(?:accuracy|f1|auc|performance)\b[^.]{0,24}?\b(?:higher|improved|better)\b", re.I), "higher"),
    (re.compile(r"\b(?:reduce|reduces|reduced|reduction|decrease|decreases|decreased)\b[^.]{0,20}?\b(?:error|errors|mae|mse|rmse|loss|mape)\b", re.I), "lower"),
    (re.compile(r"\b(?:increase|increases|increased)\b[^.]{0,20}?\b(?:accuracy|f1|auc)\b", re.I), "higher"),
)


def _metric_of(text):
    for a in METRIC_ACRONYMS:
        if term_hits(text, (a,)):
            return a
    return None


def _horizon_of(text):
    """Only an output horizon stated next to a horizon word.

    `input-96-predict-336` must yield 336, never 96, so the predict/horizon
    forms are tried first and a bare number is never accepted.
    """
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
    cand = m.group(1)
    return None if cand.lower() in BASELINE_STOP else cand


def _baseline_of(text):
    m = re.search(r"\b(?:than|versus|vs\.?|compared (?:with|to))\s+([A-Z][A-Za-z0-9\-]{2,})", text)
    if not m:
        return None
    cand = m.group(1)
    return None if cand.lower() in BASELINE_STOP else cand


def derive_comparison_fields(text, stance, declared):
    """Extraction that prefers null over a guess.

    A value is filled only when the sentence states it in a form that cannot be
    read another way: a metric acronym, a percentage value, an output horizon
    next to a horizon word, a dataset named next to "dataset/benchmark", a
    capitalised baseline right after than/versus/compared with, and a direction
    word anchored to a measured quantity. Everything else stays null - a wrong
    non-null value is worse than an empty slot, because it fabricates a
    comparison the material never made.
    """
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
                    declared_fields=None):
    """Deterministic stance pass over the candidate bundles.

    Each item also carries the case-declared comparison fields, filled only
    where the sentence actually states them.
    """
    declared_fields = declared_fields or []
    index = {p["passage_id"]: p for p in passages}
    by_id = {s["source_id"]: s for s in sources}
    items = []
    for bundle in candidates["bundles"]:
        kept = 0
        for cand in bundle["candidates"]:
            p = index.get(cand["passage_id"])
            if p is None:
                continue
            kind = p.get("kind", "prose")
            if kind in ("caption", "table"):
                # a caption/table is quotable scope or numbers, not an argued claim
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
                "sub_question_id": bundle["sub_question_id"],
                "aspect": bundle["aspect"],
                "source_id": p["source_id"],
                "source_rel": src.get("rel"),
                "page": p["page"],
                "line": p["line"],
                "quote": p["text"],
                "claim": _claim_of(p["text"]),
                "stance": stance,
                "kind": kind,
                "polarity_hits": {"positive": ppos, "negative": nneg},
                "has_numeric": bool(re.search(r"\d+(\.\d+)?", p["text"])),
                "confidence": "medium" if stance in ("supports", "challenges") else "low",
                "scope": "single passage, single source; read in context before reuse",
                "comparison_fields": cf,
                "comparison_fields_status": cf_status,
                "comparison_fields_missing": cf_missing,
                "exclusion_reason": None,
                "origin": "auto",
            })
            kept += 1
            if kept >= max(min_per_sq, 14):
                break
    return items


# ------------------------------------------------- agent judgement input ----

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
    """Read judgments/*.json. Malformed files are reported, never fatal."""
    jdir = os.path.join(work_dir, JUDGMENT_DIRNAME)
    evidence, conclusions, conflicts, gaps, problems, files = [], [], [], [], [], []
    if not os.path.isdir(jdir):
        return {"evidence": evidence, "conclusions": conclusions, "conflicts": conflicts,
                "gaps": gaps, "problems": [{"issue": "no judgements directory",
                                            "path": jdir}], "files": files,
                "loaded": False}
    for name in sorted(os.listdir(jdir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(jdir, name)
        obj = read_json(path)
        files.append(name)
        if obj is None:
            problems.append({"issue": "unparseable judgement file", "path": path})
            continue
        blocks = obj if isinstance(obj, list) else [obj]
        for block in blocks:
            if not isinstance(block, dict):
                problems.append({"issue": "judgement block is not an object", "path": path})
                continue
            sq = block.get("sub_question_id") or block.get("sub_question") or block.get("sq")
            for raw in _as_list(block, "evidence", "evidence_items", "items", "findings"):
                if not isinstance(raw, dict):
                    continue
                quote = raw.get("quote") or raw.get("verbatim") or raw.get("text")
                if not quote:
                    problems.append({"issue": "evidence item without a quote", "path": path,
                                     "source_id": raw.get("source_id")})
                    continue
                evidence.append({
                    "evidence_id": "A%04d" % (len(evidence) + 1),
                    "sub_question_id": raw.get("sub_question_id") or sq,
                    "aspect": raw.get("aspect"),
                    "source_id": raw.get("source_id") or raw.get("source"),
                    "source_rel": raw.get("source_rel") or raw.get("file") or raw.get("path"),
                    "page": raw.get("page"),
                    "line": raw.get("line"),
                    "quote": normalise(str(quote)),
                    "claim": normalise(str(raw.get("claim") or raw.get("statement") or "")) or None,
                    "stance": str(raw.get("stance") or raw.get("judgement") or "neutral").lower(),
                    "has_numeric": bool(re.search(r"\d", str(quote))),
                    "confidence": str(raw.get("confidence") or "medium").lower(),
                    "scope": normalise(str(raw.get("scope") or raw.get("applicability") or "")) or None,
                    "comparison_fields": raw.get("comparison_fields") if isinstance(
                        raw.get("comparison_fields"), dict) else None,
                    "exclusion_reason": normalise(str(
                        raw.get("exclusion_reason") or raw.get("exclusion") or "")) or None,
                    "origin": "agent",
                })
            for raw in _as_list(block, "conclusions", "synthesis", "answers"):
                if isinstance(raw, dict) and (raw.get("statement") or raw.get("conclusion")):
                    conclusions.append({
                        "statement": normalise(str(raw.get("statement") or raw.get("conclusion"))),
                        "sub_question_id": raw.get("sub_question_id") or sq,
                        "evidence_ids": raw.get("evidence_ids") or raw.get("evidence") or [],
                        "confidence": str(raw.get("confidence") or "medium").lower(),
                        "scope": normalise(str(raw.get("scope") or "")) or None,
                        "caveats": raw.get("caveats") or [],
                        "origin": "agent",
                    })
            for raw in _as_list(block, "conflicts", "conflict_evidence"):
                if isinstance(raw, dict):
                    conflicts.append({
                        "topic": normalise(str(raw.get("topic") or raw.get("claim") or "")),
                        "side_a": raw.get("side_a") or raw.get("supporting") or [],
                        "side_b": raw.get("side_b") or raw.get("challenging") or [],
                        "strength_note": normalise(str(raw.get("strength_note") or raw.get("note") or "")),
                        "scope_note": normalise(str(raw.get("scope_note") or raw.get("scope") or "")),
                        "origin": "agent",
                    })
            for raw in _as_list(block, "gaps", "research_gaps"):
                if isinstance(raw, dict) and (raw.get("gap") or raw.get("statement")):
                    gaps.append({
                        "gap": normalise(str(raw.get("gap") or raw.get("statement"))),
                        "basis": normalise(str(raw.get("basis") or raw.get("evidence_basis") or "")),
                        "kind": raw.get("kind") or "evidence_gap",
                        "origin": "agent",
                    })
                elif isinstance(raw, str):
                    gaps.append({"gap": normalise(raw), "basis": "", "kind": "evidence_gap",
                                 "origin": "agent"})
    return {"evidence": evidence, "conclusions": conclusions, "conflicts": conflicts,
            "gaps": gaps, "problems": problems, "files": files, "loaded": bool(evidence or conclusions)}


def _basis_of(text, field, value):
    """The literal phrase a derived value came from, so it is auditable.

    Direction labels are normalised (for example 'reduced' -> 'lower'), so the
    value itself need not appear in the quote; the basis phrase must.
    """
    key = _norm_field(field)
    if key in ("direction", "sign", "effect_direction"):
        # any direction-bearing phrase is an acceptable basis for a direction
        # label: the label is normalised, the phrase is what the sentence says
        for pat, _v in DIRECTION_PATTERNS:
            m = pat.search(text or "")
            if m:
                return m.group(0)
        return None
    return value


def finalise_fields(evidence, declared_fields):
    """Guarantee every evidence item carries the case-declared comparison fields.

    An agent value always wins -- including an explicit null, which means the
    agent read the sentence and found the field unstated, so it is NOT
    re-derived. Derivation only fills keys the agent did not mention. Anything
    still absent is recorded as missing rather than invented. Also replaces the
    constant inclusion reason with a row-specific admission record.
    """
    declared_fields = declared_fields or []
    for item in evidence:
        agent_cf = item.get("comparison_fields") if isinstance(item.get("comparison_fields"), dict) else {}
        derived, _status, _missing = derive_comparison_fields(
            item.get("quote") or "", item.get("stance") or "neutral", declared_fields)
        merged, from_agent = {}, 0
        for name in declared_fields:
            if name in agent_cf:                      # explicit, including null
                merged[name] = agent_cf[name]
                if agent_cf[name] is not None:
                    from_agent += 1
            elif derived.get(name) is not None:
                merged[name] = derived[name]
            else:
                merged[name] = None
        merged.update({k: v for k, v in agent_cf.items() if k not in declared_fields})
        _quote = item.get("quote") or ""
        _qlow = _quote.lower()
        rejected = {}
        for name in declared_fields:
            val = merged.get(name)
            if val is None:
                continue
            if _norm_field(name) in ("direction", "sign", "effect_direction"):
                # direction is a label: accept it if the sentence carries any
                # direction-bearing phrase, otherwise drop it
                if not any(pat.search(_quote) for pat, _v in DIRECTION_PATTERNS):
                    rejected[name] = str(val)
                    merged[name] = None
            elif normalise(str(val)).lower() not in _qlow:
                # a value the sentence does not contain is a fabricated comparison
                rejected[name] = str(val)
                merged[name] = None
        if rejected:
            item["comparison_fields_rejected"] = rejected
        item["comparison_fields_basis"] = {
            k: _basis_of(item.get("quote") or "", k, merged[k])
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
            "admitted: verbatim quote in %s p%s; sub-question %s%s; kind=%s; source=%s"
            % (item.get("source_id"), item.get("page"), item.get("sub_question_id") or "-",
               (" (%s)" % item["aspect"]) if item.get("aspect") else "",
               item.get("kind") or "prose", item.get("origin") or "auto"))
        item["exclusion_reason"] = item.get("exclusion_reason") or None
    return evidence


def merge(agent, auto):
    """Agent items win; auto items fill uncovered sub-questions and new passages.

    Dedup is per (source, quote, sub-question): one passage may legitimately
    answer two sub-questions, and that is shown rather than hidden.
    """
    out = list(agent["evidence"])
    seen = {(e.get("source_id"), normalise(e.get("quote") or ""), e.get("sub_question_id"))
            for e in out}
    for item in auto:
        key = (item.get("source_id"), normalise(item.get("quote") or ""), item.get("sub_question_id"))
        if key in seen:
            continue
        # dedup by (source, quote, sub-question) only: a thorough agent must not
        # silence the deterministic breadth, which is what carries recall
        out.append(item)
        seen.add(key)
    for i, item in enumerate(out, 1):
        if not item.get("evidence_id"):
            item["evidence_id"] = "E%04d" % i
    return out
