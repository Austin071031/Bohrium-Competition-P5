#!/usr/bin/env python3
"""Field ledger for real papers: labeled spans first, then headings and cues.

Every reported cell stays a verbatim substring of the cited paragraph, with
source_document_id, paragraph_id, and a locator. After the matrix is filled,
the six official axes are tested. Unlike papers are not pooled.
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
AXES = ["task", "metric", "units", "material", "pollutant", "budget"]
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
HEADING_LINE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*[\.\)]\s+)?[A-Z][A-Z0-9 \-]{2,60}\s*:?\s*$"
)
SENTENCE_SPLIT = re.compile(r"(?<=[\.!?。])\s+|\n+")
FIELD_PATTERNS = {
    "conditions": [
        r"pH\s*[:=]?\s*\d+(?:\.\d+)?",
        r"\d+(?:\.\d+)?\s*(?:°\s*C|oC)\b",
        r"\d+(?:\.\d+)?\s*(?:min|mins|minutes|h|hr|hours)\b",
    ],
    "units": [
        r"mg\s*[·.]\s*g(?:\s*-?1)?",
        r"mg/g",
        r"mg\s*g-1",
        r"mg/L",
        r"mg\s*[·.]\s*l(?:\s*-?1)?",
        r"\bpercent\b",
        r"\d+(?:\.\d+)?\s*%",
    ],
    "budget": [
        r"\d+\s*(?:flasks|replicates|patients|images)\b",
        r"\bsample size\s*[:=]?\s*\d+",
    ],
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
    return {"fields": {}, "comparability_axes": list(AXES)}


def pdf_text(path: Path, work: Path) -> tuple[str, str]:
    out = work / "pdf-text" / (path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), str(out)],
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
    pages = text.split("\f")
    multi_page = len(pages) > 1

    def add_paragraph(buf: list[tuple[int, str]], page: int | None) -> None:
        if not buf:
            return
        start = buf[0][0]
        body = "\n".join(line for _, line in buf).strip()
        if not body:
            return
        locator = "%s:%d" % (relpath, start)
        if page is not None:
            locator = "%s:p%d:%d" % (relpath, page, start)
        paragraphs.append(
            {
                "paragraph_id": "p%d" % (len(paragraphs) + 1),
                "text": body,
                "start_line": start,
                "page": page,
                "locator": locator,
            }
        )

    for page_idx, page_text in enumerate(pages, start=1):
        page = page_idx if multi_page or "\f" in text else None
        buf: list[tuple[int, str]] = []
        line_no = 0
        for raw in page_text.splitlines():
            line_no += 1
            stripped = raw.strip()
            if stripped == "":
                add_paragraph(buf, page)
                buf = []
                continue
            if buf and (HEADING_LINE.match(stripped) or stripped.lower() in {"abstract", "introduction", "conclusion", "conclusions", "references"}):
                add_paragraph(buf, page)
                buf = []
            buf.append((line_no, raw))
        add_paragraph(buf, page)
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


def field_entry(field: str, dictionary: dict[str, Any]) -> dict[str, Any]:
    entry = (dictionary.get("fields") or {}).get(field) or {}
    return entry if isinstance(entry, dict) else {}


def labels_for(field: str, dictionary: dict[str, Any]) -> list[str]:
    entry = field_entry(field, dictionary)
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


def original_slice(text: str, needle: str) -> str | None:
    if not needle:
        return None
    idx = text.lower().find(needle.lower())
    if idx < 0:
        return None
    return text[idx : idx + len(needle)]


def sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENTENCE_SPLIT.split(text) if p.strip()]
    return parts or ([text.strip()] if text.strip() else [])


def heading_match(para: dict[str, Any], headings: list[str]) -> bool:
    first = (para.get("text") or "").splitlines()[0].strip().rstrip(":").lower()
    first = re.sub(r"^\d+(?:\.\d+)*[\.\)]\s+", "", first)
    return any(first == h.lower() or first.startswith(h.lower()) for h in headings)


def cue_match(text: str, cue: str) -> re.Match[str] | None:
    if not cue:
        return None
    if re.search(r"[A-Za-z]", cue):
        pattern = r"(?i)(?<![A-Za-z])" + re.escape(cue) + r"(?![A-Za-z])"
        return re.search(pattern, text)
    idx = text.lower().find(cue.lower())
    if idx < 0:
        return None
    return re.search(re.escape(text[idx : idx + len(cue)]), text)


def cue_span(text: str, cues: list[str]) -> str | None:
    for cue in cues:
        match = cue_match(text, cue)
        if not match:
            continue
        for sent in sentences(text):
            if cue_match(sent, cue) and sent in text:
                return sent
        return text[match.start() : match.end()]
    return None


def pattern_span(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            span = text[match.start() : match.end()]
            if span in text:
                return span
    return None


def companions_from(text: str, field: str, dictionary: dict[str, Any]) -> dict[str, str]:
    companions: dict[str, str] = {}
    for extra in ("units", "metric", "data_source"):
        if extra == field:
            continue
        extra_val = labeled_value(text, labels_for(extra, dictionary))
        if extra_val and extra_val in text:
            companions[extra] = extra_val
            continue
        if extra in FIELD_PATTERNS:
            span = pattern_span(text, FIELD_PATTERNS[extra])
        else:
            span = cue_span(text, list(field_entry(extra, dictionary).get("cues") or []))
        if span and span in text:
            companions[extra] = span
    return companions


def make_cell(value: str, para: dict[str, Any], field: str, dictionary: dict[str, Any], how: str) -> dict[str, Any]:
    cell = {
        "value": value,
        "quote": para["text"],
        "paragraph_id": para["paragraph_id"],
        "locator": para["locator"],
        "status": "reported",
        "extract_pass": how,
    }
    if para.get("page") is not None:
        cell["page"] = para["page"]
    companions = companions_from(para["text"], field, dictionary)
    if companions:
        cell["companions"] = companions
    return cell


def unreported_cell(para: dict[str, Any] | None, note: str) -> dict[str, Any]:
    return {
        "value": None,
        "quote": None if para is None else para["text"],
        "paragraph_id": None if para is None else para["paragraph_id"],
        "locator": None if para is None else para["locator"],
        "status": "unreported",
        "note": note,
    }


def extract_cell(paragraphs: list[dict[str, Any]], field: str, dictionary: dict[str, Any]) -> dict[str, Any]:
    labels = labels_for(field, dictionary)
    entry = field_entry(field, dictionary)
    headings = list(entry.get("headings") or [])
    cues = list(entry.get("cues") or [])

    for para in paragraphs:
        value = labeled_value(para["text"], labels)
        if value is None:
            continue
        if value.lower() in UNREPORTED:
            return unreported_cell(para, "source marks this field as unreported")
        if value not in para["text"]:
            return {
                "value": None,
                "quote": para["text"],
                "paragraph_id": para["paragraph_id"],
                "locator": para["locator"],
                "status": "rejected",
                "note": "extracted span is not a substring of the cited paragraph",
            }
        return make_cell(value, para, field, dictionary, "labeled")

    if headings:
        for idx, para in enumerate(paragraphs):
            if not heading_match(para, headings):
                continue
            body_para = para
            body = "\n".join(para["text"].splitlines()[1:]).strip()
            if not body and idx + 1 < len(paragraphs):
                body_para = paragraphs[idx + 1]
                body = body_para["text"].strip()
            if not body:
                continue
            span = sentences(body)[0] if sentences(body) else body
            if span not in body_para["text"]:
                span = body if body in body_para["text"] else None
            if span:
                return make_cell(span, body_para, field, dictionary, "heading")

    if field in FIELD_PATTERNS:
        ranked = paragraphs
        if field == "units":
            ranked = sorted(
                paragraphs,
                key=lambda para: (
                    0
                    if re.search(r"mg|capacity|efficiency|removal", para["text"], flags=re.IGNORECASE)
                    else 1
                ),
            )
        for para in ranked:
            span = pattern_span(para["text"], FIELD_PATTERNS[field])
            if not span or span not in para["text"]:
                continue
            if field == "units" and span.endswith("%") and not re.search(
                r"capacity|efficiency|removal|accuracy", para["text"], flags=re.IGNORECASE
            ):
                continue
            return make_cell(span, para, field, dictionary, "pattern")

    if cues:
        for para in paragraphs:
            span = cue_span(para["text"], cues)
            if span and span in para["text"]:
                low = span.lower()
                if low in UNREPORTED or "not reported" in low or "unreported" in low:
                    return unreported_cell(para, "source marks this field as unreported")
                if field in {"metric", "budget", "data_source"} and not re.search(r"\d", span):
                    continue
                return make_cell(span, para, field, dictionary, "cue")

    if field == "research_object" and paragraphs:
        title = paragraphs[0]["text"].splitlines()[0].strip()
        if title and title in paragraphs[0]["text"] and len(title) >= 8:
            return make_cell(title, paragraphs[0], field, dictionary, "title")

    return unreported_cell(None, "no labeled, heading, or cue span found in this document")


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


def normalize(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    text = text.replace("％", "%")
    text = re.sub(r"\s+", " ", text)
    return text.rstrip(".;,")


def axis_token(field: str, cell: dict[str, Any], dictionary: dict[str, Any]) -> str | None:
    if cell.get("status") != "reported" or not cell.get("value"):
        return None
    value = str(cell["value"])
    cues = list(field_entry(field, dictionary).get("cues") or [])
    low = value.lower()
    for cue in cues:
        if cue.lower() in low:
            return cue.lower()
    return normalize(value)


def test_comparability(matrix: list[dict[str, Any]], dictionary: dict[str, Any]) -> dict[str, Any]:
    by_field = {row["field"]: row["cells"] for row in matrix}
    report: dict[str, Any] = {}
    for axis in dictionary.get("comparability_axes") or AXES:
        cells = by_field.get(axis) or []
        groups: dict[str, list[str]] = {}
        unreported: list[str] = []
        for cell in cells:
            doc_id = cell["source_document_id"]
            token = axis_token(axis, cell, dictionary)
            if token is None:
                unreported.append(doc_id)
                continue
            groups.setdefault(token, []).append(doc_id)
        if len(groups) == 1 and not unreported and sum(len(v) for v in groups.values()) >= 2:
            verdict = "comparable"
        elif len(groups) == 1 and unreported:
            verdict = "comparable_subset"
        elif len(groups) > 1:
            verdict = "noncomparable"
        elif unreported and not groups:
            verdict = "unreported"
        else:
            verdict = "insufficient"
        report[axis] = {
            "verdict": verdict,
            "groups": [{"value_normalized": k, "source_document_ids": v} for k, v in groups.items()],
            "unreported_source_document_ids": unreported,
            "pool": False,
        }
    return report


def conclusion_conflicts(matrix: list[dict[str, Any]], comparability: dict[str, Any]) -> list[dict[str, Any]]:
    by_field = {row["field"]: row["cells"] for row in matrix}
    conclusions = by_field.get("main_conclusion") or []
    conflicts = []
    for i, left in enumerate(conclusions):
        for right in conclusions[i + 1 :]:
            if left.get("status") != "reported" or right.get("status") != "reported":
                continue
            if normalize(left.get("value")) == normalize(right.get("value")):
                continue
            differing = [
                axis
                for axis, item in comparability.items()
                if item.get("verdict") in {"noncomparable", "unreported", "comparable_subset", "insufficient"}
            ]
            conflicts.append(
                {
                    "source_document_ids": [left["source_document_id"], right["source_document_id"]],
                    "relation": "conflict" if differing else "wording_differs",
                    "differing_axes": differing,
                    "quotes": [
                        {"source_document_id": left["source_document_id"], "paragraph_id": left.get("paragraph_id"), "quote": left.get("quote")},
                        {"source_document_id": right["source_document_id"], "paragraph_id": right.get("paragraph_id"), "quote": right.get("quote")},
                    ],
                }
            )
    return conflicts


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
                        "page": cell.get("page"),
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

    comparability = test_comparability(matrix, dictionary)
    conflicts = conclusion_conflicts(matrix, comparability)
    blocked = any(item.get("verdict") != "comparable" for item in comparability.values())

    n_docs = len(loaded)
    if n_docs < 2:
        status = "undetermined"
        reason = "fewer than two documents; a single-paper summary does not satisfy multi-document comparison"
    elif unread:
        status = "partial"
        reason = "one or more documents could not be parsed: " + ", ".join(unread)
    elif uncertainty or blocked:
        status = "partial"
        reason = "some fields are unreported or the six axes are not fully comparable; values were not invented or pooled"
    else:
        status = "success"
        reason = "every common field was copied from a source paragraph and the six axes matched"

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
        "comparability": comparability,
        "conclusion_conflicts": conflicts,
        "limits": [
            "Cells are copied only from spans that already exist in the cited paragraph.",
            "Labeled lines are preferred; headings and cue sentences are used only when labels are absent.",
            "Unlike datasets or dyes are retained and not pooled.",
        ],
        "synthesis": {
            "performed": False,
            "reason": "quantitative pooling is blocked unless every comparability axis is comparable; this run does not pool",
            "blocked": True,
        },
    }
    payload = prefill(payload, contract_keys(case, workorder))
    write_json(output / "result.json", payload)
    write_json(output / "field_ledger.json", {"fields": fields, "matrix": matrix, "evidence": evidence, "comparability": comparability})
    write_json(work / "field_ledger.json", {"fields": fields, "matrix": matrix})
    return 0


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
