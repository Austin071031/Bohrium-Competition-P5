#!/usr/bin/env python3
"""Input opinion conflict adjudication.

Detects opinions/labels/screening/votes/reviewer_a|b/annotations/decisions.
Same record with >=2 inconsistent labels:
  1. any side offers an exclusion criterion id or quote -> resolve by evidence
  2. labels only -> escalate to human (decision=pending)
  3. a gold/expected/whiteboard side is ignored entirely
"""

from __future__ import annotations

from typing import Any

OPINION_KEYS = ("opinions", "labels", "screening", "screening_labels", "votes", "annotations", "decisions", "标注分歧", "标签", "评审意见", "reviewer_opinions", "conflicting_opinions", "conflict_opinions")
REVIEWER_KEYS = ("reviewer_a", "reviewer_b", "reviewer1", "reviewer2", "rater_a", "rater_b", "annotator_a", "annotator_b", "reviewer_a_label", "reviewer_b_label")
IGNORED_SOURCES = ("gold", "gold_label", "gold_decision", "expected", "expected_decision", "whiteboard", "answer", "official")

LABEL_NORM = {
    "include": "keep", "relevant": "keep", "keep": "keep", "yes": "keep", "relevant_yes": "keep", "保留": "keep",
    "exclude": "exclude", "irrelevant": "exclude", "no": "exclude", "relevant_no": "exclude", "排除": "exclude",
    "pending": "pending", "uncertain": "pending", "maybe": "pending", "待定": "pending", "不确定": "pending",
}

CONFLICT_SEQ = 0


def detect_opinions(rec: dict[str, Any]) -> list[dict[str, Any]]:
    positions: list[dict[str, Any]] = []
    blob_items: list[tuple[str, Any]] = []
    for key in OPINION_KEYS:
        if key in rec and rec[key] not in (None, "", [], {}):
            blob_items.append((key, rec[key]))
    for key in REVIEWER_KEYS:
        if key in rec and rec[key] not in (None, "", [], {}):
            blob_items.append((key, rec[key]))
    for source, val in blob_items:
        if isinstance(val, list):
            for v in val:
                pos = _position_from(source, v)
                if pos:
                    positions.append(pos)
        elif isinstance(val, dict):
            for k, v in val.items():
                pos = _position_from(f"{source}.{k}", v)
                if pos:
                    positions.append(pos)
        else:
            pos = _position_from(source, val)
            if pos:
                positions.append(pos)
    return positions


def _position_from(source: str, val: Any) -> dict[str, Any] | None:
    label = None
    basis = None
    if isinstance(val, dict):
        label = val.get("label") or val.get("decision") or val.get("opinion") or val.get("verdict")
        basis = val.get("basis") or val.get("evidence") or val.get("rule") or val.get("reason")
        if isinstance(basis, (list, dict)):
            basis = str(basis)
    elif isinstance(val, str):
        if "[" in val and "]" in val and ("I" in val or "E" in val):
            label, _, basis = val.partition("[")
            basis = basis.rstrip("]")
        else:
            label = val
    if label is None:
        return None
    s = str(source).lower()
    if any(ign in s for ign in IGNORED_SOURCES):
        return None
    nlabel = LABEL_NORM.get(str(label).strip().lower(), str(label).strip().lower())
    return {"source": source, "label": nlabel, "basis": str(basis).strip() if basis else None}


def adjudicate_conflicts(rec: dict[str, Any]) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Return (conflict_record|None, positions)."""
    global CONFLICT_SEQ
    positions = detect_opinions(rec)
    labels = {p["label"] for p in positions if p["label"] in ("keep", "exclude", "pending")}
    if len(labels) < 2:
        return None, positions

    evidence_side = None
    for p in positions:
        if p["basis"]:
            evidence_side = p
            break
    conflict: dict[str, Any] = {}
    if evidence_side:
        rule = evidence_side["basis"]
        if rule.upper().startswith("E") or "exclude" in rule.lower():
            final = "exclude"
        elif rule.upper().startswith("I"):
            final = "keep"
        else:
            final = "pending"
        resolution = "evidence"
    else:
        rule = None
        final = "pending"
        resolution = "escalated"
    CONFLICT_SEQ += 1
    conflict = {
        "conflict_id": f"C{CONFLICT_SEQ:02d}",
        "doc_id": rec.get("_doc_id", ""),
        "positions": positions,
        "evidence": [p["basis"] for p in positions if p["basis"]],
        "resolution": resolution,
        "rule": rule,
        "final_decision": final,
    }
    return conflict, positions


def label_fixture_note(rec: dict[str, Any]) -> list[str]:
    """Report input-fixture markers carried by the record."""
    flags: list[str] = []
    blob = str(rec).lower()
    if "synthetic_duplicate" in blob or "duplicate_export" in blob or "synthetic duplicate" in blob:
        flags.append("input_fixture_duplicate")
    if "conflicting_opinion" in blob or "conflicting opinions" in blob or "conflict_opinions" in blob:
        flags.append("input_fixture_conflict")
    if "input_fixture" in blob:
        flags.append("input_fixture")
    return flags