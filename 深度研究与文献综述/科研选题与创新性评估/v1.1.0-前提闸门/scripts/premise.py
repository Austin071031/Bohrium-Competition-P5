"""Premise extraction: turn a proposal and its constraints into checkable claims.

A premise is checkable when the plan commits to something the material could
confirm or contradict: a quantity, a named dataset, a time window, a compute
budget, a permission, a person-role. Prose that commits to nothing is not a
premise and is not invented into one.
"""
from __future__ import annotations

import os
import re

from common import content_tokens, find_key, normalise
KIND_CUES = {
    "data": ("dataset", "datasets", "corpus", "corpora", "samples", "records",
             "annotations", "labels", "cohort", "database", "data availability",
             "we will collect", "we will obtain", "publicly available"),
    "compute": ("gpu", "gpus", "a100", "h100", "v100", "tpu", "cpu-hours",
                "gpu-hours", "compute budget", "flops", "node-hours",
                "training runs", "cluster"),
    "time": ("within", "months", "weeks", "days", "by the end of", "deadline",
             "time window", "timeline", "semester", "quarter"),
    "personnel": ("we will hire", "team of", "staff", "annotators", "students",
                  "postdoc", "personnel", "fte", "headcount"),
    "access": ("permission", "access to", "license", "licence", "irb", "ethics",
               "approval", "agreement", "nda", "restricted"),
    "instrument": ("instrument", "microscope", "sequencer", "sensor", "beamline",
                   "wet lab", "apparatus", "calibration"),
}

QUANTITY = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|k|m|bn|million|billion|gpu|gpus|hours?|"
    r"days?|weeks?|months?|years?|samples?|records?|papers?|datasets?|"
    r"annotators?|participants?|subjects?|cores?|tb|gb)\b", re.I)

COMMIT = re.compile(
    r"\b(we will|we plan to|we intend to|we expect to|this study will|"
    r"the project will|requires?|relies on|depends on|assumes?|given that|"
    r"provided that|using|based on|within|we use|we adopt)\b", re.I)


def _kind_of(text):
    low = text.lower()
    best, best_hits = None, 0
    for kind, cues in KIND_CUES.items():
        hits = sum(1 for cue in cues if cue in low)
        if hits > best_hits:
            best, best_hits = kind, hits
    return best or "other"


def _split_sentences(text):
    text = normalise(text)
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\u4e00-\u9fff])", text)
    return [p.strip() for p in parts if p.strip()]


def _proposal_text(envelope):
    value = find_key(envelope, "proposal")
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        chunks = []
        for key in ("text", "title", "summary", "statement", "description", "aim"):
            if isinstance(value.get(key), str):
                chunks.append(value[key])
        if not chunks:
            for item in value.values():
                if isinstance(item, str):
                    chunks.append(item)
        return " ".join(chunks)
    if isinstance(value, list):
        return " ".join(str(v) for v in value if isinstance(v, str))
    return ""


def declared_premises(envelope):
    """Premises the case states outright, keeping the case's own id and kind."""
    raw = find_key(envelope, "premises")
    out = []
    if not isinstance(raw, list):
        return out
    for idx, item in enumerate(raw, start=1):
        if isinstance(item, str):
            out.append({"premise_id": "P%d" % idx, "text": item,
                        "kind": _kind_of(item), "origin": "declared"})
        elif isinstance(item, dict):
            text = item.get("text") or item.get("statement") or item.get("premise")
            if not text:
                continue
            record = {
                "premise_id": str(item.get("id") or item.get("premise_id") or "P%d" % idx),
                "text": str(text),
                "kind": str(item.get("kind") or item.get("type") or _kind_of(text)),
                "origin": "declared",
            }
            quote = item.get("quote") or item.get("evidence_quote")
            if quote:
                record["declared_quote"] = {
                    "quote": str(quote),
                    "source_id": os.path.basename(str(item.get("source") or "")),
                    "page": item.get("page") or 1,
                }
            out.append(record)
    return out


def constraint_premises(envelope):
    """Constraints are premises too: the plan needs each one to hold."""
    raw = find_key(envelope, "constraints")
    out = []
    if isinstance(raw, dict):
        for key, value in raw.items():
            text = value if isinstance(value, str) else ", ".join(
                str(v) for v in value) if isinstance(value, list) else str(value)
            if not text.strip():
                continue
            out.append({"premise_id": "K-%s" % key, "text": text.strip(),
                        "kind": _kind_of("%s %s" % (key, text)),
                        "origin": "constraint", "declared_key": key})
    elif isinstance(raw, list):
        for idx, item in enumerate(raw, start=1):
            text = item if isinstance(item, str) else str(
                (item or {}).get("text") or (item or {}).get("value") or "")
            if not text.strip():
                continue
            out.append({"premise_id": "K%d" % idx, "text": text.strip(),
                        "kind": _kind_of(text), "origin": "constraint"})
    return out


def proposal_premises(envelope, limit=12):
    """Checkable sentences lifted from the proposal text itself."""
    out = []
    for idx, sentence in enumerate(_split_sentences(_proposal_text(envelope)), start=1):
        committed = bool(COMMIT.search(sentence)) or bool(QUANTITY.search(sentence))
        if not committed:
            continue
        if len(sentence.split()) < 5:
            continue
        out.append({
            "premise_id": "A%d" % idx,
            "text": sentence,
            "kind": _kind_of(sentence),
            "origin": "proposal",
            "quantities": [q.group(0) for q in QUANTITY.finditer(sentence)],
        })
        if len(out) >= limit:
            break
    return out


def dump_premises(work_dir, premises):
    """Keep the extracted premise set on disk so the run can be re-checked."""
    import json
    import os
    path = os.path.join(work_dir, "premises.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(premises, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def extract(envelope):
    premises = declared_premises(envelope)
    seen = {normalise(p["text"]).lower() for p in premises}
    for block in (constraint_premises(envelope), proposal_premises(envelope)):
        for item in block:
            key = normalise(item["text"]).lower()
            if key in seen:
                continue
            seen.add(key)
            premises.append(item)
    for item in premises:
        item["tokens"] = sorted(content_tokens(item["text"]))
    return premises
