#!/usr/bin/env python3
"""Upstream field ledger: every reported cell is a verbatim source span.

Focus: data authenticity. A value is kept only when it already appears in
the cited paragraph of the labeled document. Missing fields stay unreported.
Unlike papers are not pooled.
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

SKILL_ROOT = Path(__file__).resolve().parents[1]
DICT_PATH = SKILL_ROOT / "references" / "field-dictionary.json"
SKIP_NAMES = {"case.json", "task.md", "comparison-workorder.json"}
TEXT_SUFFIXES = {".txt", ".md", ".text", ".html"}
DEFAULT_FIELDS = [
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
UNREPORTED = {
    "unreported",
    "not reported",
    "not stated",
    "n/a",
    "na",
    "none",
    "unknown",
    "未报告",
    "未给出",
}


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_optional_json(root: Path, name: str) -> Any:
    path = root / name
    if path.is_file():
        return load_json(path)
    hits = sorted(root.rglob(name))
    return load_json(hits[0]) if hits else None


def load_dictionary() -> dict[str, Any]:
    if DICT_PATH.is_file():
        data = load_json(DICT_PATH)
        if isinstance(data, dict):
            return data
    return {"fields": {}, "comparability_axes": ["task", "metric", "units", "material", "pollutant", "budget"]}


def pdf_text(path: Path, work: Path) -> tuple[str, str]:
    out = work / "pdf-text" / (path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    binary = "pdftotext"
    try:
        proc = subprocess.run(
            [binary, "-layout", "-enc", "UTF-8", str(path), str(out)],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return "", "pdf_parse_failed:" + type(exc).__name__
    if proc.returncode != 0 or not out.exists():
        return "", "pdf_parse_failed"
    return out.read_text(encoding="utf-8", errors="replace"), "pdf-text"


def read_document(path: Path, work: Path) -> tuple[str, str]:
    if path.suffix.lower() == ".pdf":
        return pdf_text(path, work)
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=enc), "text"
        except UnicodeDecodeError:
            continue
    return "", "unreadable"


def split_paragraphs(text: str, relpath: str) -> list[dict[str, Any]]:
    paragraphs: list[dict[str, Any]] = []
    buf: list[tuple[int, str]] = []

    def flush() -> None:
        if not buf:
            return
        start = buf[0][0]
        body = "\n".join(line for _, line in buf).strip()
        buf.clear()
        if not body:
            return
        paragraphs.append(
            {
                "paragraph_id": "p%d" % (len(paragraphs) + 1),
                "text": body,
                "start_line": start,
                "locator": "%s:%d" % (relpath, start),
            }
        )

    for idx, line in enumerate(text.splitlines(), start=1):
        if line.strip() == "":
            flush()
        else:
            buf.append((idx, line))
    flush()
    return paragraphs


def rel_under(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def resolve_path(root: Path, raw: str) -> Path | None:
    cand = Path(raw)
    options = [cand] if cand.is_absolute() else []
    options.extend([root / cand, root / cand.name])
    for opt in options:
        if opt.is_file():
            return opt
    return None


def collect_docs(root: Path, workorder: dict[str, Any] | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    seen: set[Path] = set()
    listed = []
    if isinstance(workorder, dict):
        listed = workorder.get("documents") or workorder.get("corpus") or []
    if isinstance(listed, list):
        for item in listed:
            if isinstance(item, str):
                source_id, raw = Path(item).stem, item
            elif isinstance(item, dict):
                source_id = item.get("source_document_id") or item.get("id")
                raw = item.get("path") or item.get("file") or item.get("source")
            else:
                continue
            if not raw:
                changes.append({"action": "missing_document_path", "source_document_id": source_id})
                continue
            path = resolve_path(root, str(raw))
            if path is None:
                changes.append({"action": "missing_material", "source_document_id": source_id, "path": str(raw)})
                continue
            if not source_id:
                source_id = path.stem
            docs.append({"source_document_id": str(source_id), "path": path})
            seen.add(path.resolve())
    if not docs:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name in SKIP_NAMES:
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES | {".pdf"}:
                continue
            if path.resolve() in seen:
                continue
            docs.append({"source_document_id": path.stem, "path": path})
            changes.append({"action": "discovered_document", "source_document_id": path.stem, "path": rel_under(root, path)})
    return docs, changes


def labels_for(field: str, dictionary: dict[str, Any]) -> list[str]:
    entry = (dictionary.get("fields") or {}).get(field) or {}
    labels = list(entry.get("labels") or [])
    pretty = field.replace("_", " ")
    for extra in (field, pretty, pretty.title()):
        if extra not in labels:
            labels.append(extra)
    return labels


def labeled_value(text: str, labels: list[str]) -> str | None:
    pattern = r"(?im)^\s*(?:#{1,6}\s*)?(?:%s)\s*[:：]\s*(.+)$" % "|".join(re.escape(x) for x in labels)
    match = re.search(pattern, text)
    if not match:
        return None
    return match.group(1).strip()


def extract_cell(paragraphs: list[dict[str, Any]], field: str, dictionary: dict[str, Any]) -> dict[str, Any]:
    labels = labels_for(field, dictionary)
    for para in paragraphs:
        value = labeled_value(para["text"], labels)
        if value is None:
            continue
        if value.lower() in UNREPORTED:
            return {
                "value": None,
                "quote": para["text"],
                "paragraph_id": para["paragraph_id"],
                "locator": para["locator"],
                "status": "unreported",
                "note": "source marks this field as unreported",
            }
        if value not in para["text"]:
            return {
                "value": None,
                "quote": para["text"],
                "paragraph_id": para["paragraph_id"],
                "locator": para["locator"],
                "status": "rejected",
                "note": "extracted span is not a substring of the cited paragraph",
            }
        companions = {}
        for extra in ("units", "metric", "data_source"):
            if extra == field:
                continue
            extra_val = labeled_value(para["text"], labels_for(extra, dictionary))
            if extra_val:
                companions[extra] = extra_val
        cell = {
            "value": value,
            "quote": para["text"],
            "paragraph_id": para["paragraph_id"],
            "locator": para["locator"],
            "status": "reported",
        }
        if companions:
            cell["companions"] = companions
        return cell
    return {
        "value": None,
        "quote": None,
        "paragraph_id": None,
        "locator": None,
        "status": "unreported",
        "note": "no labeled span found in this document",
    }


def contract_keys(case: dict[str, Any] | None, workorder: dict[str, Any] | None) -> list[str]:
    keys: list[str] = []
    for src in (case, workorder):
        if not isinstance(src, dict):
            continue
        oc = src.get("output_contract")
        if isinstance(oc, dict):
            required = oc.get("required")
            if isinstance(required, list):
                keys.extend(str(x) for x in required)
            else:
                keys.extend(str(k) for k in oc.keys() if k != "required")
        elif isinstance(oc, list):
            keys.extend(str(x) for x in oc)
    seen = []
    for key in keys:
        if key not in seen and key != "output_contract":
            seen.append(key)
    return seen


def case_id_of(case: dict[str, Any] | None, workorder: dict[str, Any] | None) -> str:
    for src in (case, workorder):
        if isinstance(src, dict) and src.get("case_id"):
            return str(src["case_id"])
    return "unspecified"


def prefill(payload: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    contract = {}
    for key in keys:
        if key in payload:
            contract[key] = payload[key]
        else:
            payload[key] = {
                "status": "draft",
                "note": "field present in output_contract but not determined from materials",
            }
            contract[key] = payload[key]
    payload["output_contract"] = contract
    return payload


def run(case_path: Path, input_root: Path, work: Path, output: Path) -> int:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    case = load_json(case_path) if case_path.is_file() else load_optional_json(input_root, "case.json")
    if not isinstance(case, dict):
        case = {}
    workorder = load_optional_json(input_root, "comparison-workorder.json")
    if not isinstance(workorder, dict):
        workorder = {}
    dictionary = load_dictionary()
    fields = list(workorder.get("common_fields") or dictionary.get("fields") or DEFAULT_FIELDS)
    if fields and isinstance(fields[0], dict):
        fields = DEFAULT_FIELDS
    docs, changes = collect_docs(input_root, workorder)
    loaded = []
    sources = []
    unread = []
    for doc in docs:
        text, kind = read_document(doc["path"], work)
        rel = rel_under(input_root, doc["path"])
        paragraphs = split_paragraphs(text, rel) if text else []
        status = "ok" if text else kind
        if status != "ok":
            unread.append(doc["source_document_id"])
        loaded.append(
            {
                "source_document_id": doc["source_document_id"],
                "relpath": rel,
                "status": status,
                "paragraphs": paragraphs,
            }
        )
        sources.append(
            {
                "source_document_id": doc["source_document_id"],
                "path": rel,
                "parse_status": status,
                "paragraph_count": len(paragraphs),
            }
        )
        write_json(work / (doc["source_document_id"] + ".paragraphs.json"), paragraphs)

    matrix = []
    evidence = []
    uncertainty = []
    for field in fields:
        cells = []
        for doc in loaded:
            cell = extract_cell(doc["paragraphs"], field, dictionary)
            cell["source_document_id"] = doc["source_document_id"]
            cells.append(cell)
            if cell["status"] == "reported":
                evidence.append(
                    {
                        "field": field,
                        "source_document_id": doc["source_document_id"],
                        "paragraph_id": cell["paragraph_id"],
                        "locator": cell["locator"],
                        "quote": cell["quote"],
                    }
                )
            else:
                uncertainty.append(
                    {
                        "field": field,
                        "source_document_id": doc["source_document_id"],
                        "status": cell["status"],
                        "note": cell.get("note"),
                    }
                )
        matrix.append({"field": field, "cells": cells})

    n_docs = len(loaded)
    if n_docs < 2:
        status = "undetermined"
        reason = "fewer than two documents; a single-paper summary does not satisfy multi-document comparison"
    elif unread:
        status = "partial"
        reason = "one or more documents could not be parsed: " + ", ".join(unread)
    elif uncertainty:
        status = "partial"
        reason = "some common fields are unreported or rejected; missing values were not invented"
    else:
        status = "success"
        reason = "every common field was copied from a labeled source paragraph"

    payload = {
        "case_id": case_id_of(case, workorder),
        "status": status,
        "status_reason": reason,
        "comparison_matrix": matrix,
        "reading_result": {"documents": sources, "fields": fields},
        "evidence": evidence,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": [
            "Cells are copied only from labeled spans that already exist in the cited paragraph.",
            "This skill does not pool unlike datasets or dyes and does not run quantitative synthesis.",
        ],
        "synthesis": {
            "performed": False,
            "reason": "upstream ledger records source cells only; pooling is out of scope",
        },
    }
    payload = prefill(payload, contract_keys(case, workorder))
    write_json(output / "result.json", payload)
    write_json(output / "field_ledger.json", {"fields": fields, "matrix": matrix, "evidence": evidence})
    write_json(work / "field_ledger.json", {"fields": fields, "matrix": matrix})
    return 0 if status != "undetermined" or n_docs == 0 else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default=os.environ.get("CASE_PATH", "/input/case.json"))
    parser.add_argument("--input-root", default=os.environ.get("INPUT_DIR", "/input"))
    parser.add_argument("--work", default=os.environ.get("WORK_DIR", "/app/work"))
    parser.add_argument("--output", default=os.environ.get("OUTPUT_DIR", "/app/output"))
    args = parser.parse_args()
    return run(Path(args.case), Path(args.input_root), Path(args.work), Path(args.output))


if __name__ == "__main__":
    sys.exit(main())
