#!/usr/bin/env python3
"""Process gate: test six comparability axes before any synthesis.

Focus: quality control. Papers are comparable only when task, metric,
units, material, pollutant, and budget all match. Unlike dyes or datasets
are never pooled. Conflicts are attributed to the axes that differ.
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

AXES = ["task", "metric", "units", "material", "pollutant", "budget"]
SKIP = {"case.json", "task.md", "comparison-workorder.json"}
TEXT_EXT = {".txt", ".md", ".text", ".html"}
AXIS_LABELS = {
    "task": ["Task", "任务"],
    "metric": ["Metric", "指标", "Evaluation metric"],
    "units": ["Units", "单位", "Unit"],
    "material": ["Material", "材料"],
    "pollutant": ["Pollutant", "污染物", "Dye"],
    "budget": ["Budget", "预算"],
}
CONCLUSION_LABELS = ["Main conclusion", "Conclusion", "主要结论"]
UNREPORTED = {"unreported", "not reported", "n/a", "unknown", "未报告"}


def dump(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def find_named(root: Path, name: str) -> Any:
    direct = root / name
    if direct.is_file():
        return load(direct)
    hits = sorted(root.rglob(name))
    return load(hits[0]) if hits else None


def pdf_to_text(path: Path, work: Path) -> tuple[str, str]:
    dest = work / "pdf" / (path.stem + ".txt")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), str(dest)],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return "", "pdf_parse_failed:" + type(exc).__name__
    if proc.returncode != 0 or not dest.exists():
        return "", "pdf_parse_failed"
    return dest.read_text(encoding="utf-8", errors="replace"), "ok"


def read_text(path: Path, work: Path) -> tuple[str, str]:
    if path.suffix.lower() == ".pdf":
        return pdf_to_text(path, work)
    try:
        return path.read_text(encoding="utf-8"), "ok"
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace"), "ok"


def paragraphs(text: str, rel: str) -> list[dict[str, Any]]:
    out = []
    buf = []
    start = 1
    for i, line in enumerate(text.splitlines(), start=1):
        if line.strip() == "":
            if buf:
                body = "\n".join(buf).strip()
                out.append({"paragraph_id": "P%02d" % (len(out) + 1), "text": body, "locator": "%s:%d" % (rel, start)})
                buf = []
            start = i + 1
        else:
            if not buf:
                start = i
            buf.append(line)
    if buf:
        body = "\n".join(buf).strip()
        out.append({"paragraph_id": "P%02d" % (len(out) + 1), "text": body, "locator": "%s:%d" % (rel, start)})
    return out


def relpath(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def locate(root: Path, raw: str) -> Path | None:
    cand = Path(raw)
    for opt in ([cand] if cand.is_absolute() else []) + [root / cand, root / cand.name]:
        if opt.is_file():
            return opt
    return None


def documents(root: Path, workorder: dict[str, Any] | None) -> list[dict[str, Any]]:
    docs = []
    listed = (workorder or {}).get("documents") or []
    if listed:
        for item in listed:
            if isinstance(item, str):
                sid, raw = Path(item).stem, item
            else:
                sid = item.get("source_document_id") or item.get("id") or "doc"
                raw = item.get("path") or item.get("file")
            path = locate(root, str(raw)) if raw else None
            if path:
                docs.append({"source_document_id": str(sid), "path": path})
        return docs
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name not in SKIP and path.suffix.lower() in TEXT_EXT | {".pdf"}:
            docs.append({"source_document_id": path.stem, "path": path})
    return docs


def grab(paras: list[dict[str, Any]], labels: list[str]) -> dict[str, Any]:
    rx = re.compile(r"(?im)^\s*(?:%s)\s*[:：]\s*(.+)$" % "|".join(re.escape(x) for x in labels))
    for para in paras:
        match = rx.search(para["text"])
        if not match:
            continue
        value = match.group(1).strip()
        if value.lower() in UNREPORTED:
            return {"value": None, "status": "unreported", "paragraph_id": para["paragraph_id"], "locator": para["locator"], "quote": para["text"]}
        return {"value": value, "status": "reported", "paragraph_id": para["paragraph_id"], "locator": para["locator"], "quote": para["text"]}
    return {"value": None, "status": "unreported", "paragraph_id": None, "locator": None, "quote": None}


def norm(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value).strip().lower())
    return text or None


def axis_report(rows: list[dict[str, Any]], axis: str) -> dict[str, Any]:
    groups: dict[str, list[str]] = {}
    missing = []
    for row in rows:
        cell = row["axes"][axis]
        if cell["status"] != "reported":
            missing.append(row["source_document_id"])
            continue
        key = norm(cell["value"]) or "empty"
        groups.setdefault(key, []).append(row["source_document_id"])
    if missing and not groups:
        verdict = "unreported"
    elif len(groups) > 1 or missing:
        verdict = "noncomparable" if len(groups) > 1 else "unreported"
        if len(groups) == 1 and missing:
            verdict = "comparable_subset"
    elif len(groups) == 1:
        verdict = "comparable"
    else:
        verdict = "insufficient"
    return {
        "verdict": verdict,
        "groups": [{"value": k, "source_document_ids": v} for k, v in groups.items()],
        "unreported_source_document_ids": missing,
    }


def pair_gate(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    diffs = []
    missing = []
    for axis in AXES:
        a, b = left["axes"][axis], right["axes"][axis]
        if a["status"] != "reported" or b["status"] != "reported":
            missing.append(axis)
        elif norm(a["value"]) != norm(b["value"]):
            diffs.append(axis)
    if diffs:
        verdict = "noncomparable"
    elif missing:
        verdict = "unreported"
    else:
        verdict = "comparable"
    return {
        "left": left["source_document_id"],
        "right": right["source_document_id"],
        "verdict": verdict,
        "differing_axes": diffs,
        "unreported_axes": missing,
    }


def polarity(text: str | None) -> str:
    if not text:
        return "unknown"
    low = text.lower()
    if any(w in low for w in ("did not", "no removal", "ineffective", "failed")):
        return "negative"
    if any(w in low for w in ("removed", "reached", "increased", "effective")):
        return "positive"
    return "unknown"


def contract_fields(case: dict[str, Any] | None, workorder: dict[str, Any] | None) -> list[str]:
    keys = []
    for src in (case, workorder):
        if not isinstance(src, dict):
            continue
        oc = src.get("output_contract")
        if isinstance(oc, dict):
            req = oc.get("required")
            keys.extend(req if isinstance(req, list) else [k for k in oc if k != "required"])
        elif isinstance(oc, list):
            keys.extend(oc)
    out = []
    for key in keys:
        if key not in out and key != "output_contract":
            out.append(str(key))
    return out


def run(case_path: Path, root: Path, work: Path, output: Path) -> int:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    case = load(case_path) if case_path.is_file() else find_named(root, "case.json") or {}
    workorder = find_named(root, "comparison-workorder.json") or {}
    docs = documents(root, workorder if isinstance(workorder, dict) else {})
    rows = []
    sources = []
    unread = []
    for doc in docs:
        text, status = read_text(doc["path"], work)
        rel = relpath(root, doc["path"])
        paras = paragraphs(text, rel) if text else []
        if status != "ok":
            unread.append(doc["source_document_id"])
        axes = {axis: grab(paras, AXIS_LABELS[axis]) for axis in AXES}
        conclusion = grab(paras, CONCLUSION_LABELS)
        rows.append(
            {
                "source_document_id": doc["source_document_id"],
                "axes": axes,
                "conclusion": conclusion,
                "polarity": polarity(conclusion.get("value")),
            }
        )
        sources.append({"source_document_id": doc["source_document_id"], "path": rel, "parse_status": status})

    comparability = {axis: axis_report(rows, axis) for axis in AXES}
    pairs = []
    for i, left in enumerate(rows):
        for right in rows[i + 1 :]:
            pairs.append(pair_gate(left, right))

    comparable_pairs = [p for p in pairs if p["verdict"] == "comparable"]
    blocked_pairs = [p for p in pairs if p["verdict"] != "comparable"]
    synthesis = {
        "performed": False,
        "reason": "quantitative synthesis is blocked until every pair is comparable on all six axes",
        "comparable_pairs": comparable_pairs,
        "blocked_pairs": blocked_pairs,
        "pooled_values": [],
    }
    if rows and pairs and not blocked_pairs:
        values = []
        for row in rows:
            metric = row["axes"]["metric"]
            values.append(
                {
                    "source_document_id": row["source_document_id"],
                    "metric": metric.get("value"),
                    "conclusion": row["conclusion"].get("value"),
                    "paragraph_id": row["conclusion"].get("paragraph_id"),
                }
            )
        synthesis = {
            "performed": True,
            "reason": "all six axes match across the corpus",
            "comparable_pairs": comparable_pairs,
            "blocked_pairs": [],
            "pooled_values": values,
        }

    conflicts = []
    for pair in pairs:
        left = next(r for r in rows if r["source_document_id"] == pair["left"])
        right = next(r for r in rows if r["source_document_id"] == pair["right"])
        if left["polarity"] != right["polarity"] and "unknown" not in {left["polarity"], right["polarity"]}:
            conflicts.append(
                {
                    "pair": [pair["left"], pair["right"]],
                    "kind": "direction_conflict",
                    "attribution": pair["differing_axes"] or pair["unreported_axes"] or ["unattributed"],
                    "left_conclusion": left["conclusion"],
                    "right_conclusion": right["conclusion"],
                }
            )
        elif pair["verdict"] != "comparable":
            conflicts.append(
                {
                    "pair": [pair["left"], pair["right"]],
                    "kind": "noncomparable_conditions",
                    "attribution": pair["differing_axes"] or pair["unreported_axes"],
                    "note": "numbers from these papers are retained and not pooled",
                }
            )

    n = len(rows)
    if n < 2:
        status, reason = "undetermined", "fewer than two documents"
    elif unread:
        status, reason = "partial", "parse failure: " + ", ".join(unread)
    elif blocked_pairs:
        status, reason = "partial", "some pairs are noncomparable or unreported; synthesis was not run on the full set"
    else:
        status, reason = "success", "all pairs passed the six-axis gate"

    payload = {
        "case_id": str((case or {}).get("case_id") or (workorder or {}).get("case_id") or "unspecified"),
        "status": status,
        "status_reason": reason,
        "comparability": comparability,
        "pair_gates": pairs,
        "synthesis": synthesis,
        "conflicts": conflicts,
        "reading_result": {"documents": sources, "axes": AXES},
        "evidence": [
            {
                "source_document_id": row["source_document_id"],
                "axis": axis,
                "paragraph_id": row["axes"][axis].get("paragraph_id"),
                "locator": row["axes"][axis].get("locator"),
                "quote": row["axes"][axis].get("quote"),
            }
            for row in rows
            for axis in AXES
            if row["axes"][axis].get("quote")
        ],
        "sources": sources,
        "uncertainty": [
            {"source_document_id": row["source_document_id"], "axis": axis, "status": row["axes"][axis]["status"]}
            for row in rows
            for axis in AXES
            if row["axes"][axis]["status"] != "reported"
        ],
        "change_records": [],
        "limits": [
            "Unlike dyes, metrics, or budgets are retained and not pooled.",
            "A conflict is attributed to differing or unreported axes when those axes are known.",
        ],
        "comparison_matrix": [
            {
                "field": axis,
                "cells": [
                    {
                        "source_document_id": row["source_document_id"],
                        "value": row["axes"][axis].get("value"),
                        "paragraph_id": row["axes"][axis].get("paragraph_id"),
                        "status": row["axes"][axis]["status"],
                    }
                    for row in rows
                ],
            }
            for axis in AXES
        ],
    }
    contract = {}
    for key in contract_fields(case if isinstance(case, dict) else {}, workorder if isinstance(workorder, dict) else {}):
        if key not in payload:
            payload[key] = {"status": "draft", "note": "not determined from materials"}
        contract[key] = payload[key]
    payload["output_contract"] = contract
    dump(output / "result.json", payload)
    dump(output / "gate_report.json", {"pairs": pairs, "synthesis": synthesis, "conflicts": conflicts})
    dump(work / "gate_report.json", {"pairs": pairs})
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
