#!/usr/bin/env python3
"""Integrated comparison: source ledger, six-axis gate, evidence cards.

Each card keeps a verbatim quote. Synthesis runs only inside a comparable
subset. A card whose quote is missing from the source is rejected.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

FIELDS = [
    "research_object",
    "data_source",
    "method",
    "conditions",
    "task",
    "metric",
    "units",
    "material",
    "pollutant",
    "budget",
    "main_conclusion",
    "limitations",
]
AXES = ["task", "metric", "units", "material", "pollutant", "budget"]
LABELS = {
    "research_object": ["Research object", "研究对象"],
    "data_source": ["Data source", "Dataset", "数据来源"],
    "method": ["Method", "方法"],
    "conditions": ["Conditions", "实验条件"],
    "task": ["Task", "任务"],
    "metric": ["Metric", "指标"],
    "units": ["Units", "单位"],
    "material": ["Material", "材料"],
    "pollutant": ["Pollutant", "Dye", "污染物"],
    "budget": ["Budget", "预算"],
    "main_conclusion": ["Main conclusion", "Conclusion", "主要结论"],
    "limitations": ["Limitations", "Limitation", "局限性"],
}
SKIP = {"case.json", "task.md", "comparison-workorder.json"}
TEXT = {".txt", ".md", ".text"}
UNREPORTED = {"unreported", "not reported", "n/a", "unknown", "未报告"}


def save(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def optional_json(root: Path, name: str) -> Any:
    if (root / name).is_file():
        return read_json(root / name)
    hits = sorted(root.rglob(name))
    return read_json(hits[0]) if hits else None


def extract_pdf(path: Path, work: Path) -> tuple[str, str]:
    target = work / "pdf-text" / (path.name + ".txt")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), str(target)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "", "pdf_parse_failed"
    if proc.returncode != 0 or not target.is_file():
        return "", "pdf_parse_failed"
    return target.read_text(encoding="utf-8", errors="replace"), "ok"


def load_text(path: Path, work: Path) -> tuple[str, str]:
    if path.suffix.lower() == ".pdf":
        return extract_pdf(path, work)
    try:
        return path.read_text(encoding="utf-8"), "ok"
    except UnicodeDecodeError:
        return "", "unreadable"


def paras_of(text: str, rel: str) -> list[dict[str, Any]]:
    items = []
    chunk = []
    line0 = 1
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            if chunk:
                items.append(
                    {
                        "paragraph_id": "S%02d" % (len(items) + 1),
                        "text": "\n".join(chunk).strip(),
                        "locator": "%s:%d" % (rel, line0),
                    }
                )
                chunk = []
            line0 = n + 1
        else:
            if not chunk:
                line0 = n
            chunk.append(line)
    if chunk:
        items.append(
            {
                "paragraph_id": "S%02d" % (len(items) + 1),
                "text": "\n".join(chunk).strip(),
                "locator": "%s:%d" % (rel, line0),
            }
        )
    return items


def under(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def find_file(root: Path, raw: str) -> Path | None:
    p = Path(raw)
    cands = [p] if p.is_absolute() else []
    cands += [root / p, root / p.name]
    for c in cands:
        if c.is_file():
            return c
    return None


def list_docs(root: Path, order: dict[str, Any] | None) -> list[dict[str, Any]]:
    found = []
    listed = (order or {}).get("documents") or []
    for item in listed:
        if isinstance(item, str):
            sid, raw = Path(item).stem, item
        else:
            sid = str(item.get("source_document_id") or item.get("id") or "doc")
            raw = item.get("path") or item.get("file")
        path = find_file(root, str(raw)) if raw else None
        if path:
            found.append({"source_document_id": sid, "path": path})
    if found:
        return found
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name not in SKIP and path.suffix.lower() in TEXT | {".pdf"}:
            found.append({"source_document_id": path.stem, "path": path})
    return found


def field_cell(paragraphs: list[dict[str, Any]], field: str) -> dict[str, Any]:
    rx = re.compile(r"(?im)^\s*(?:%s)\s*[:：]\s*(.+)$" % "|".join(re.escape(x) for x in LABELS[field]))
    for para in paragraphs:
        m = rx.search(para["text"])
        if not m:
            continue
        value = m.group(1).strip()
        quote = para["text"]
        if value.lower() in UNREPORTED:
            return {"value": None, "status": "unreported", "quote": quote, "paragraph_id": para["paragraph_id"], "locator": para["locator"]}
        if value not in quote:
            return {"value": None, "status": "rejected", "quote": quote, "paragraph_id": para["paragraph_id"], "locator": para["locator"], "note": "value not in quote"}
        return {"value": value, "status": "reported", "quote": quote, "paragraph_id": para["paragraph_id"], "locator": para["locator"]}
    return {"value": None, "status": "unreported", "quote": None, "paragraph_id": None, "locator": None}


def canon(value: Any) -> str | None:
    if value is None:
        return None
    return re.sub(r"\s+", " ", str(value).strip().lower()) or None


def subset_groups(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[tuple[str, ...], list[str]] = {}
    leftovers = []
    for row in rows:
        keys = []
        ok = True
        for axis in AXES:
            cell = row["fields"][axis]
            if cell["status"] != "reported":
                ok = False
                break
            keys.append(canon(cell["value"]) or "")
        if not ok:
            leftovers.append(row["source_document_id"])
            continue
        buckets.setdefault(tuple(keys), []).append(row["source_document_id"])
    groups = []
    for key, ids in buckets.items():
        groups.append(
            {
                "axes": dict(zip(AXES, key)),
                "source_document_ids": ids,
                "comparable": len(ids) >= 2,
            }
        )
    if leftovers:
        groups.append({"axes": {}, "source_document_ids": leftovers, "comparable": False, "reason": "unreported axis"})
    return groups


def audit_card(card: dict[str, Any], corpus: dict[str, str]) -> dict[str, Any]:
    text = corpus.get(card["source_document_id"], "")
    quote = card.get("quote") or ""
    value = card.get("value")
    ok_quote = bool(quote) and quote in text
    ok_value = value is None or (isinstance(value, str) and value in quote)
    card = dict(card)
    card["audit"] = "accepted" if ok_quote and ok_value else "rejected"
    if card["audit"] == "rejected":
        card["audit_note"] = "quote missing from source or value missing from quote"
    return card


def required_keys(case: dict[str, Any] | None, order: dict[str, Any] | None) -> list[str]:
    keys = []
    for src in (case, order):
        if not isinstance(src, dict):
            continue
        oc = src.get("output_contract")
        if isinstance(oc, dict):
            req = oc.get("required")
            keys.extend(req if isinstance(req, list) else [k for k in oc if k != "required"])
        elif isinstance(oc, list):
            keys.extend(oc)
    uniq = []
    for key in keys:
        if key not in uniq and key != "output_contract":
            uniq.append(str(key))
    return uniq


def run(case_path: Path, root: Path, work: Path, output: Path) -> int:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    case = read_json(case_path) if case_path.is_file() else optional_json(root, "case.json") or {}
    order = optional_json(root, "comparison-workorder.json") or {}
    docs = list_docs(root, order if isinstance(order, dict) else {})
    rows = []
    sources = []
    corpus_text = {}
    unread = []
    for doc in docs:
        text, st = load_text(doc["path"], work)
        rel = under(root, doc["path"])
        paragraphs = paras_of(text, rel) if text else []
        if st != "ok":
            unread.append(doc["source_document_id"])
        fields = {field: field_cell(paragraphs, field) for field in FIELDS}
        rows.append({"source_document_id": doc["source_document_id"], "fields": fields, "relpath": rel})
        sources.append({"source_document_id": doc["source_document_id"], "path": rel, "parse_status": st})
        corpus_text[doc["source_document_id"]] = text

    matrix = []
    cards = []
    rejected = []
    for field in FIELDS:
        cells = []
        for row in rows:
            cell = dict(row["fields"][field])
            cell["source_document_id"] = row["source_document_id"]
            cell["field"] = field
            audited = audit_card(cell, corpus_text) if cell.get("quote") else cell
            if audited.get("audit") == "rejected":
                rejected.append(audited)
                audited["status"] = "rejected"
                audited["value"] = None
            cells.append(audited)
            if audited.get("status") == "reported":
                cards.append(
                    {
                        "card_id": "%s:%s" % (row["source_document_id"], field),
                        "source_document_id": row["source_document_id"],
                        "field": field,
                        "value": audited.get("value"),
                        "quote": audited.get("quote"),
                        "paragraph_id": audited.get("paragraph_id"),
                        "locator": audited.get("locator"),
                        "audit": audited.get("audit", "accepted"),
                    }
                )
        matrix.append({"field": field, "cells": cells})

    groups = subset_groups(rows)
    synthesis_groups = []
    for group in groups:
        if not group.get("comparable"):
            synthesis_groups.append({**group, "synthesis": None, "note": "subset is not comparable; values retained separately"})
            continue
        members = []
        for sid in group["source_document_ids"]:
            row = next(r for r in rows if r["source_document_id"] == sid)
            members.append(
                {
                    "source_document_id": sid,
                    "conclusion": row["fields"]["main_conclusion"].get("value"),
                    "paragraph_id": row["fields"]["main_conclusion"].get("paragraph_id"),
                    "quote": row["fields"]["main_conclusion"].get("quote"),
                }
            )
        synthesis_groups.append({**group, "synthesis": {"members": members, "pooled_across_groups": False}})

    conflicts = []
    for i, left in enumerate(rows):
        for right in rows[i + 1 :]:
            diffs = []
            missing = []
            for axis in AXES:
                a, b = left["fields"][axis], right["fields"][axis]
                if a["status"] != "reported" or b["status"] != "reported":
                    missing.append(axis)
                elif canon(a["value"]) != canon(b["value"]):
                    diffs.append(axis)
            if diffs or missing:
                conflicts.append(
                    {
                        "pair": [left["source_document_id"], right["source_document_id"]],
                        "differing_axes": diffs,
                        "unreported_axes": missing,
                        "left_conclusion": left["fields"]["main_conclusion"],
                        "right_conclusion": right["fields"]["main_conclusion"],
                        "explanation": "difference attributed to " + ", ".join(diffs or missing),
                    }
                )

    n = len(rows)
    if n < 2:
        status, reason = "undetermined", "fewer than two documents"
    elif unread or rejected:
        status, reason = "partial", "parse failure or rejected cards remain"
    elif any(not g.get("comparable") for g in groups):
        status, reason = "partial", "some documents sit outside a comparable subset; they were not pooled"
    else:
        status, reason = "success", "ledger, gate, cards, and subset synthesis completed"

    payload = {
        "case_id": str((case or {}).get("case_id") or (order or {}).get("case_id") or "unspecified"),
        "status": status,
        "status_reason": reason,
        "comparison_matrix": matrix,
        "comparability": {"groups": groups, "axes": AXES},
        "evidence_cards": cards,
        "conflicts": conflicts,
        "synthesis": {"groups": synthesis_groups, "pooled_unlike": False},
        "reading_result": {"documents": sources, "fields": FIELDS},
        "evidence": cards,
        "sources": sources,
        "uncertainty": rejected
        + [
            {"source_document_id": row["source_document_id"], "field": field, "status": row["fields"][field]["status"]}
            for row in rows
            for field in FIELDS
            if row["fields"][field]["status"] != "reported"
        ],
        "change_records": [],
        "limits": [
            "Unlike subsets are not pooled.",
            "A card is kept only when its quote is present in the source document.",
        ],
        "audit": {"accepted_cards": len(cards), "rejected_cards": len(rejected)},
    }
    contract = {}
    for key in required_keys(case if isinstance(case, dict) else {}, order if isinstance(order, dict) else {}):
        if key not in payload:
            payload[key] = {"status": "draft", "note": "not determined from materials"}
        contract[key] = payload[key]
    payload["output_contract"] = contract
    save(output / "result.json", payload)
    save(output / "evidence_cards.json", {"cards": cards, "rejected": rejected})
    save(work / "groups.json", groups)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()
    return run(Path(args.case), Path(args.input_root), Path(args.work), Path(args.output))


if __name__ == "__main__":
    sys.exit(main())
