"""Case reading and axis profiling for the novelty dossier.

Axes are filled only from what the case says. An axis with no evidence is
`unknown`; it is never guessed from the other axes, because a guess here becomes
a novelty claim.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata

AXES = ("task", "method", "data", "evaluation", "conclusion")

AXIS_ALIASES = {
    "task": ("task", "problem", "objective", "goal", "setting"),
    "method": ("method", "approach", "model", "architecture", "technique",
               "algorithm", "mechanism"),
    "data": ("data", "dataset", "datasets", "corpus", "benchmark", "sample",
             "domain_data"),
    "evaluation": ("evaluation", "metric", "metrics", "protocol", "baseline",
                   "comparison", "measure"),
    "conclusion": ("conclusion", "finding", "findings", "result", "claim",
                   "insight", "takeaway"),
}

STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "is", "are", "was", "were", "be", "we", "our", "this", "that", "it", "as",
    "at", "from", "will", "can", "not", "than", "then", "which", "while",
    "using", "based", "into", "over", "under", "between", "within",
}

LIB_ALIASES = {
    "case_id": ("case_id", "caseId", "id", "case", "name"),
    "research_question": ("research_question", "question", "topic", "objective",
                          "aim", "title"),
    "output_contract": ("output_contract", "contract", "expected_outputs",
                        "required_fields"),
    "idea": ("idea", "proposal", "research_idea", "contribution_set", "hypothesis",
             "proposed_work", "approach_proposal"),
    "prior_works": ("prior_works", "prior_work", "related_work", "related_works",
                    "baselines", "comparisons", "literature", "works"),
    "contributions": ("contributions", "claims", "innovations", "increments",
                      "novelty_claims", "deliverables"),
}


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk(item)


def find_key(envelope, role):
    wanted = {alias.lower() for alias in LIB_ALIASES[role]}
    for node in _walk(envelope):
        for key, value in node.items():
            if key.lower() in wanted and value not in (None, "", [], {}):
                return value
    return None


def read_case(input_dir):
    path = os.path.join(input_dir, "case.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_task(input_dir):
    path = os.path.join(input_dir, "task.md")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def contract_keys(envelope, fallback):
    declared = find_key(envelope, "output_contract")
    keys = []
    if isinstance(declared, list):
        keys = [str(k) for k in declared if isinstance(k, (str, int))]
    elif isinstance(declared, dict):
        keys = [str(k) for k in declared.keys()]
    if not keys:
        return list(fallback)
    for key in fallback:
        if key not in keys:
            keys.append(key)
    return keys


# ------------------------------------------------------------------ text ------

def normalise(text):
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    for bad, good in (("\ufb01", "fi"), ("\ufb02", "fl"), ("\ufb00", "ff")):
        text = text.replace(bad, good)
    return re.sub(r"\s+", " ", text).strip()


def stem(word):
    for suffix in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def terms(text):
    return {stem(w) for w in re.findall(r"[a-z][a-z0-9\-]{2,}", normalise(text).lower())
            if w not in STOP}


def phrase(text):
    """A short canonical form of an axis value, for equality-ish comparison."""
    words = [w for w in re.findall(r"[a-z][a-z0-9\-]{2,}", normalise(text).lower())
             if w not in STOP]
    return " ".join(sorted({stem(w) for w in words}))


# ---------------------------------------------------------------- profiling ---

def _axis_value(record, axis):
    if not isinstance(record, dict):
        return None
    wanted = {a.lower() for a in AXIS_ALIASES[axis]}
    lowered = {str(k).lower(): v for k, v in record.items()}
    for key in wanted:
        if key in lowered:
            value = lowered[key]
            if isinstance(value, (str, int, float)) and str(value).strip():
                return str(value).strip()
            if isinstance(value, list) and value:
                return "; ".join(str(v) for v in value)
            if isinstance(value, dict) and value:
                return "; ".join("%s=%s" % (k, v) for k, v in value.items())
    return None


def _mine_axes(record, text):
    """Fill an axis from free text only when the text names the axis."""
    filled = {}
    low = normalise(text).lower()
    if not low:
        return filled
    for axis in AXES:
        for cue in AXIS_ALIASES[axis]:
            pattern = r"\b%s\b[^.;:\n]{0,120}" % re.escape(cue)
            match = re.search(pattern, low)
            if match:
                filled[axis] = match.group(0)
                break
    return filled


def profile(record):
    """Five axes plus source: declared, mined, or unknown."""
    if isinstance(record, str):
        record = {"title": record}
    record = record or {}
    text = ""
    for key in ("abstract", "summary", "text", "description", "note"):
        if isinstance(record.get(key), str):
            text = record[key]
            break
    if not text:
        text = " ".join(str(v) for v in record.values() if isinstance(v, str))
    mined = _mine_axes(record, text)

    axes, origin = {}, {}
    for axis in AXES:
        value = _axis_value(record, axis)
        if value:
            axes[axis] = normalise(value)
            origin[axis] = "declared"
        elif axis in mined:
            axes[axis] = normalise(mined[axis])
            origin[axis] = "mined"
        else:
            axes[axis] = None
            origin[axis] = "unknown"
    return {
        "title": normalise(str(record.get("title") or record.get("name")
                                or record.get("id") or "")),
        "year": record.get("year"),
        "axes": axes,
        "origin": origin,
        "terms": {axis: sorted(terms(axes[axis])) for axis in AXES if axes[axis]},
        "coverage": sum(1 for axis in AXES if axes[axis]),
    }


def work_id(record, index):
    if isinstance(record, dict):
        for key in ("id", "work_id", "cite_key", "key"):
            if record.get(key):
                return str(record[key])
    return "W%d" % index


def load_works(envelope):
    raw = find_key(envelope, "prior_works")
    works = []
    if isinstance(raw, list):
        for index, item in enumerate(raw, start=1):
            prof = profile(item)
            prof["work_id"] = work_id(item, index)
            works.append(prof)
    elif isinstance(raw, dict):
        for index, (key, item) in enumerate(raw.items(), start=1):
            prof = profile(item)
            prof["work_id"] = str(key) or "W%d" % index
            works.append(prof)
    return works


def load_contribution_raw(envelope):
    raw = find_key(envelope, "contributions")
    items = []
    if isinstance(raw, list):
        for index, item in enumerate(raw, start=1):
            if isinstance(item, str):
                items.append({"contribution_id": "C%d" % index, "text": item,
                              "declared_type": None})
            elif isinstance(item, dict):
                text = item.get("text") or item.get("claim") or item.get("statement") \
                    or item.get("contribution")
                if not text:
                    continue
                items.append({
                    "contribution_id": str(item.get("id") or "C%d" % index),
                    "text": str(text),
                    "declared_type": item.get("type") or item.get("increment_type"),
                    "claimed_axis": item.get("axis"),
                    "prior_work": item.get("prior_work") or item.get("against"),
                })
    elif isinstance(raw, dict):
        for index, (key, value) in enumerate(raw.items(), start=1):
            if isinstance(value, str) and value.strip():
                items.append({"contribution_id": str(key) or "C%d" % index,
                              "text": value, "declared_type": None})
    return items


def idea_profile(envelope):
    idea = find_key(envelope, "idea")
    if isinstance(idea, str):
        prof = profile({"summary": idea})
    else:
        prof = profile(idea or {})
    if prof["coverage"] == 0:
        question = find_key(envelope, "research_question")
        if isinstance(question, str) and question.strip():
            prof = profile({"summary": question})
    return prof
