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

from common import clip, normalise, read_json, tokenize

POS = ("outperform", "better", "superior", "improv", "gain", "achiev", "surpass",
       "state-of-the-art", "sota", "reduc", "enhanc", "advance", "strong", "consistent")
NEG = ("however", "contrary", "not ", "fail", "worse", "inferior", "challeng", "criticiz",
       "question", "cast", "cannot", "no significant", "unnecessar", "simpl", "ineffect",
       "hard to", "difficult", "degrad", "prone", "erod", "undermin", "rarely", "yet ")
STANCES = ("supports", "challenges", "qualifies", "quantitative", "neutral")
CONTRAST = ("however", "contrary", "but ", "yet ", "in contrast", "on the other hand",
            "nevertheless", "instead", "although", "though", "whereas", "rather than",
            "challenge", "question whether", "cast doubt", "fail", "cannot", "criticiz")

# claim-direction vocabulary: which family is credited before the comparison verb
COMPARE_VERB = ("outperform", "better than", "worse than", "superior to", "inferior to",
                "surpass", "exceed", "achiev", "reduc", "improv", "best performance",
                "best accuracy", "state-of-the-art", "sota", "beats", "beat ")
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
        i = low.find(w)
        if i >= 0 and (pos is None or i < pos):
            pos = i
    if pos is None:
        return None
    ctx = low[max(0, pos - 110):pos]
    tf = sum(1 for w in FAMILY_TF if w in ctx)
    nontf = sum(1 for w in FAMILY_NONTF if w in ctx)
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
    """
    low = " " + text.lower() + " "
    p = sum(1 for w in POS if w in low)
    n = sum(1 for w in NEG if w in low)
    direction = _direction(text)
    if direction:
        return direction, p, n
    contrast = any(w in low for w in CONTRAST)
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
    """A claim is the sentence carrying the passage, clipped to a readable size."""
    parts = re.split(r"(?<=[.!?])\s+", text)
    if not parts:
        return clip(text, 200)
    best = max(parts, key=lambda s: sum(1 for w in POS + NEG if w in s.lower()))
    return clip(best, 220)


def auto_adjudicate(decomposition, candidates, passages, sources, min_per_sq=3):
    """Deterministic stance pass over the candidate bundles."""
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
                "origin": "auto",
            })
            kept += 1
            if kept >= max(min_per_sq, 14):
                break
        if kept == 0 and bundle["candidates"]:
            cand = bundle["candidates"][0]
            p = index.get(cand["passage_id"])
            if p is not None:
                src = by_id.get(p["source_id"], {})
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
                    "stance": "neutral",
                    "kind": p.get("kind", "prose"),
                    "polarity_hits": {"positive": 0, "negative": 0},
                    "has_numeric": bool(re.search(r"\d+(\.\d+)?", p["text"])),
                    "confidence": "low",
                    "scope": "locator only; stance undetermined from the passage alone",
                    "origin": "auto",
                })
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


def merge(agent, auto):
    """Agent items win; auto items fill uncovered sub-questions and new passages.

    Dedup is per (source, quote, sub-question): one passage may legitimately
    answer two sub-questions, and that is shown rather than hidden.
    """
    out = list(agent["evidence"])
    seen = {(e.get("source_id"), normalise(e.get("quote") or ""), e.get("sub_question_id"))
            for e in out}
    agent_counts = {}
    for e in agent["evidence"]:
        sq_id = e.get("sub_question_id")
        agent_counts[sq_id] = agent_counts.get(sq_id, 0) + 1
    for item in auto:
        key = (item.get("source_id"), normalise(item.get("quote") or ""), item.get("sub_question_id"))
        if key in seen:
            continue
        # only suppress automatic filling for a sub-question the agent already answered
        if agent_counts.get(item.get("sub_question_id"), 0) >= 5:
            continue
        out.append(item)
        seen.add(key)
    for i, item in enumerate(out, 1):
        if not item.get("evidence_id"):
            item["evidence_id"] = "E%04d" % i
    return out
