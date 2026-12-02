#!/usr/bin/env python3
"""Classify inputs, repair what is bounded, verify delivery, prefill contract, write outputs."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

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
DEFAULT_AXES = ["task", "metric", "units", "material", "pollutant", "budget"]


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_json(path: Path) -> tuple[object | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"{path}: JSON parse error: {exc}"


def load_field_dictionary() -> dict:
    path = skill_root() / "resources" / "field_dictionary.json"
    data, err = load_json(path)
    if err or not isinstance(data, dict):
        return {"fields": {}, "comparability_axes": list(DEFAULT_AXES)}
    return data


def resolve_dirs() -> tuple[Path, Path, Path]:
    return (
        Path(os.environ.get("INPUT_DIR", "/input")),
        Path(os.environ.get("WORK_DIR", "/app/work")),
        Path(os.environ.get("OUTPUT_DIR", "/app/output")),
    )


def classify_inputs(input_dir: Path) -> dict:
    found = {
        "case_path": None,
        "task_path": None,
        "workorder_path": None,
        "other_files": [],
    }
    if not input_dir.exists():
        return found
    for path in sorted(input_dir.rglob("*")):
        if not path.is_file():
            continue
        name = path.name
        if name == "case.json" and found["case_path"] is None:
            found["case_path"] = path
        elif name == "task.md" and found["task_path"] is None:
            found["task_path"] = path
        elif name == "comparison-workorder.json" and found["workorder_path"] is None:
            found["workorder_path"] = path
        else:
            found["other_files"].append(path)
    return found


def read_text_with_repair(path: Path, changes: list[dict]) -> tuple[str, str]:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            text = path.read_text(encoding=enc)
            if enc not in ("utf-8",):
                changes.append(
                    {
                        "action": "encoding_repair",
                        "path": str(path),
                        "encoding": enc,
                    }
                )
            return text, enc
        except UnicodeDecodeError:
            continue
    changes.append({"action": "unreadable_text", "path": str(path)})
    return "", "unknown"


def pdf_to_text(pdf_path: Path, work_dir: Path, changes: list[dict]) -> tuple[str, str]:
    out = work_dir / "pdf-text" / (pdf_path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), str(out)],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        changes.append(
            {
                "action": "pdf_parse_failed",
                "path": str(pdf_path),
                "reason": type(exc).__name__,
            }
        )
        return "", "pdf-failed"
    if proc.returncode != 0 or not out.exists():
        changes.append(
            {
                "action": "pdf_parse_failed",
                "path": str(pdf_path),
                "reason": (proc.stderr or proc.stdout or "pdftotext failed").strip()[:300],
            }
        )
        return "", "pdf-failed"
    text = out.read_text(encoding="utf-8", errors="replace")
    changes.append({"action": "pdf_text_extract", "path": str(pdf_path), "text_path": str(out)})
    return text, "pdf-text"


def split_paragraphs(text: str, relpath: str) -> list[dict]:
    lines = text.splitlines()
    paragraphs: list[dict] = []
    buf: list[tuple[int, str]] = []

    def flush() -> None:
        if not buf:
            return
        start = buf[0][0]
        body = "\n".join(line for _, line in buf).strip()
        if not body:
            buf.clear()
            return
        paragraphs.append(
            {
                "paragraph_id": f"p{len(paragraphs) + 1}",
                "text": body,
                "start_line": start,
                "locator": f"{relpath}:{start}",
            }
        )
        buf.clear()

    for idx, line in enumerate(lines, start=1):
        if line.strip() == "":
            flush()
        else:
            buf.append((idx, line))
    flush()
    return paragraphs


def rel_under(input_dir: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(input_dir.resolve()).as_posix()
    except ValueError:
        return path.name


def resolve_doc_path(input_dir: Path, raw: str) -> Path | None:
    candidate = Path(raw)
    options = []
    if candidate.is_absolute():
        options.append(candidate)
    options.extend(
        [
            input_dir / candidate,
            input_dir / candidate.name,
            Path("/input") / candidate,
        ]
    )
    for opt in options:
        if opt.is_file():
            return opt
    return None


def collect_documents(
    input_dir: Path,
    workorder: dict | None,
    classified: dict,
    changes: list[dict],
) -> list[dict]:
    docs: list[dict] = []
    seen: set[Path] = set()
    listed = []
    if isinstance(workorder, dict):
        listed = workorder.get("documents") or workorder.get("corpus") or []
    if isinstance(listed, list):
        for item in listed:
            if isinstance(item, str):
                source_id, raw_path = None, item
            elif isinstance(item, dict):
                source_id = item.get("source_document_id") or item.get("id")
                raw_path = item.get("path") or item.get("file") or item.get("source")
            else:
                continue
            if not raw_path:
                changes.append(
                    {
                        "action": "missing_document_path",
                        "source_document_id": source_id,
                    }
                )
                continue
            path = resolve_doc_path(input_dir, str(raw_path))
            if path is None:
                changes.append(
                    {
                        "action": "missing_material",
                        "source_document_id": source_id,
                        "path": str(raw_path),
                    }
                )
                continue
            if not source_id:
                source_id = path.stem
                changes.append(
                    {
                        "action": "assigned_source_document_id",
                        "source_document_id": source_id,
                        "path": str(path),
                    }
                )
            docs.append({"source_document_id": str(source_id), "path": path})
            seen.add(path.resolve())

    skip_names = {"case.json", "task.md", "comparison-workorder.json"}
    if not docs:
        for path in classified.get("other_files") or []:
            if path.name in skip_names:
                continue
            if path.suffix.lower() not in {".md", ".txt", ".json", ".pdf", ".html"}:
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            docs.append({"source_document_id": path.stem, "path": path})
            seen.add(resolved)
            changes.append(
                {
                    "action": "discovered_document",
                    "source_document_id": path.stem,
                    "path": str(path),
                }
            )
    return docs


def load_document(
    input_dir: Path,
    work_dir: Path,
    doc: dict,
    changes: list[dict],
) -> dict:
    path: Path = doc["path"]
    rel = rel_under(input_dir, path)
    suffix = path.suffix.lower()
    status = "ok"
    if suffix == ".pdf":
        text, kind = pdf_to_text(path, work_dir, changes)
        if kind == "pdf-failed":
            status = "pdf_parse_failed"
    else:
        text, kind = read_text_with_repair(path, changes)
        if kind == "unknown":
            status = "unreadable"
    paragraphs = split_paragraphs(text, rel) if text else []
    return {
        "source_document_id": doc["source_document_id"],
        "path": path,
        "relpath": rel,
        "status": status,
        "paragraphs": paragraphs,
    }


def labels_for(field: str, dictionary: dict) -> list[str]:
    fields = dictionary.get("fields") or {}
    entry = fields.get(field) or {}
    labels = list(entry.get("labels") or [])
    pretty = field.replace("_", " ")
    for extra in (field, pretty, pretty.title()):
        if extra not in labels:
            labels.append(extra)
    return labels


def extract_field(paragraphs: list[dict], field: str, dictionary: dict) -> dict:
    labels = labels_for(field, dictionary)
    label_re = re.compile(
        r"^\s*(?:#{1,6}\s*)?(?P<label>%s)\s*[:：]\s*(?P<value>\S.*)$" % "|".join(re.escape(x) for x in labels),
        re.IGNORECASE,
    )
    heading_re = re.compile(
        r"^\s*#{1,6}\s*(?P<label>%s)\s*$" % "|".join(re.escape(x) for x in labels),
        re.IGNORECASE,
    )
    for i, para in enumerate(paragraphs):
        first = para["text"].splitlines()[0] if para["text"] else ""
        m = label_re.match(first)
        if m:
            value = m.group("value").strip()
            rest = "\n".join(para["text"].splitlines()[1:]).strip()
            if rest:
                value = (value + " " + rest).strip()
            return cell(value, para, "reported")
        if heading_re.match(first):
            body = "\n".join(para["text"].splitlines()[1:]).strip()
            if not body and i + 1 < len(paragraphs):
                nxt = paragraphs[i + 1]
                return cell(nxt["text"].strip(), nxt, "reported")
            if body:
                return cell(body, para, "reported")
    return {
        "value": None,
        "paragraph_id": None,
        "locator": None,
        "status": "unreported",
        "note": "no labeled value found in this document",
    }


def cell(value: str, para: dict, status: str) -> dict:
    return {
        "value": value,
        "paragraph_id": para["paragraph_id"],
        "locator": para["locator"],
        "status": status,
    }


UNREPORTED_VALUES = {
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


def normalize(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    text = text.replace("％", "%")
    text = re.sub(r"\s+", " ", text)
    text = text.replace("per cent", "percent").replace("percentage", "percent")
    text = text.rstrip(".;,")
    if text in {"%", "pct"}:
        text = "percent"
    return text


def is_unreported_value(value: object) -> bool:
    key = normalize(value)
    return key in UNREPORTED_VALUES if key is not None else False


def build_matrix(loaded: list[dict], fields: list[str], dictionary: dict) -> list[dict]:
    rows = []
    for field in fields:
        cells = []
        for doc in loaded:
            extracted = extract_field(doc["paragraphs"], field, dictionary)
            if extracted.get("status") == "reported" and is_unreported_value(extracted.get("value")):
                extracted = {
                    "value": None,
                    "paragraph_id": extracted["paragraph_id"],
                    "locator": extracted["locator"],
                    "status": "unreported",
                    "note": "source explicitly marks this field as unreported",
                }
            cells.append(
                {
                    "source_document_id": doc["source_document_id"],
                    "value": extracted["value"],
                    "paragraph_id": extracted["paragraph_id"],
                    "locator": extracted["locator"],
                    "status": extracted["status"],
                    **({"note": extracted["note"]} if extracted.get("note") else {}),
                }
            )
        rows.append({"field": field, "cells": cells})
    return rows


def test_comparability(matrix: list[dict], axes: list[str]) -> dict:
    by_field = {row["field"]: row["cells"] for row in matrix}
    report = {}
    for axis in axes:
        cells = by_field.get(axis) or []
        groups: dict[str, list[str]] = {}
        unreported: list[str] = []
        for cell in cells:
            doc_id = cell["source_document_id"]
            if cell.get("status") == "unreported" or cell.get("value") in (None, ""):
                unreported.append(doc_id)
                continue
            key = normalize(cell["value"]) or "unnormalized"
            groups.setdefault(key, []).append(doc_id)
        comparable_groups = [ids for ids in groups.values() if len(ids) >= 2]
        singleton = [ids[0] for ids in groups.values() if len(ids) == 1]
        if len(groups) == 1 and comparable_groups and not unreported:
            verdict = "comparable"
        elif len(groups) == 1 and comparable_groups:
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
            "singleton_source_document_ids": singleton,
            "pool": False,
        }
    return report


def synthesis_blocked(comparability: dict) -> bool:
    for axis, item in comparability.items():
        if item.get("verdict") in {"noncomparable", "unreported", "insufficient"}:
            return True
        if item.get("verdict") == "comparable_subset":
            return True
    return False


def collect_contract(case: dict | None, workorder: dict | None) -> dict:
    contract: dict = {}
    for src in (case, workorder):
        if not isinstance(src, dict):
            continue
        oc = src.get("output_contract")
        if isinstance(oc, dict):
            for key, val in oc.items():
                contract.setdefault(key, val)
        elif isinstance(oc, list):
            for key in oc:
                if isinstance(key, str):
                    contract.setdefault(key, None)
    return contract


def pick_case_id(case: dict | None, workorder: dict | None) -> tuple[str, str]:
    for src in (case, workorder):
        if isinstance(src, dict) and src.get("case_id"):
            return str(src["case_id"]), "reported"
    return "unspecified", "draft"


def prefill(contract: dict, computed: dict) -> dict:
    payload = dict(computed)
    for key, original in contract.items():
        if key not in payload:
            if original in (None, "", {}, []):
                payload[key] = {
                    "status": "draft",
                    "note": "field present in output_contract but not determined from materials",
                }
            else:
                payload[key] = original
                # Keep provided template structure only when we have no measured value.
    output_contract = {}
    for key in list(contract.keys()) + list(computed.keys()):
        if key == "output_contract":
            continue
        if key in payload:
            output_contract[key] = payload[key]
    payload["output_contract"] = output_contract
    return payload


def verify(payload: dict, n_docs: int) -> list[str]:
    problems = []
    if n_docs < 2:
        problems.append("fewer than two documents; a single-paper summary does not satisfy multi-document comparison")
    if not payload.get("case_id"):
        problems.append("case_id missing")
    if not payload.get("comparison_matrix"):
        problems.append("comparison_matrix missing")
    if not payload.get("comparability"):
        problems.append("comparability missing")
    if "output_contract" not in payload:
        problems.append("output_contract missing")
    return problems


def markdown_table(matrix: list[dict], doc_ids: list[str]) -> str:
    header = ["field"] + doc_ids
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * len(header)) + " |"]
    for row in matrix:
        cells_by_id = {c["source_document_id"]: c for c in row["cells"]}
        vals = [row["field"]]
        for doc_id in doc_ids:
            cell = cells_by_id.get(doc_id) or {}
            value = cell.get("value")
            locator = cell.get("locator") or ""
            status = cell.get("status") or ""
            if value is None:
                vals.append(f"{status}")
            else:
                shown = str(value).replace("|", "\\|")
                if locator:
                    shown += f" ({locator})"
                vals.append(shown)
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    input_dir, work_dir, output_dir = resolve_dirs()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    changes: list[dict] = []
    uncertainty: list[dict] = []
    dictionary = load_field_dictionary()
    classified = classify_inputs(input_dir)

    case, case_err = (None, None)
    if classified["case_path"]:
        case, case_err = load_json(classified["case_path"])
        if case_err:
            changes.append({"action": "case_json_unreadable", "detail": case_err})
            case = None
        elif not isinstance(case, dict):
            changes.append({"action": "case_json_not_object"})
            case = None

    workorder, wo_err = (None, None)
    if classified["workorder_path"]:
        workorder, wo_err = load_json(classified["workorder_path"])
        if wo_err:
            changes.append({"action": "workorder_unreadable", "detail": wo_err})
            workorder = None
        elif not isinstance(workorder, dict):
            changes.append({"action": "workorder_not_object"})
            workorder = None

    task_text = ""
    if classified["task_path"]:
        task_text, _ = read_text_with_repair(classified["task_path"], changes)

    fields = list(DEFAULT_FIELDS)
    axes = list(DEFAULT_AXES)
    if isinstance(workorder, dict):
        if isinstance(workorder.get("common_fields"), list) and workorder["common_fields"]:
            fields = [str(x) for x in workorder["common_fields"]]
        if isinstance(workorder.get("comparability_axes"), list) and workorder["comparability_axes"]:
            axes = [str(x) for x in workorder["comparability_axes"]]
    dict_axes = dictionary.get("comparability_axes")
    if not (isinstance(workorder, dict) and workorder.get("comparability_axes")) and isinstance(dict_axes, list) and dict_axes:
        axes = [str(x) for x in dict_axes]

    docs = collect_documents(input_dir, workorder if isinstance(workorder, dict) else None, classified, changes)
    loaded = [load_document(input_dir, work_dir, doc, changes) for doc in docs]
    matrix = build_matrix(loaded, fields, dictionary)
    comparability = test_comparability(matrix, axes)
    blocked = synthesis_blocked(comparability)

    evidence = []
    for row in matrix:
        for cell in row["cells"]:
            if cell.get("locator"):
                evidence.append(
                    {
                        "field": row["field"],
                        "source_document_id": cell["source_document_id"],
                        "paragraph_id": cell.get("paragraph_id"),
                        "locator": cell["locator"],
                        "status": cell.get("status"),
                    }
                )

    sources = []
    for doc in loaded:
        sources.append(
            {
                "source_document_id": doc["source_document_id"],
                "path": doc["relpath"],
                "status": doc["status"],
                "paragraph_count": len(doc["paragraphs"]),
            }
        )
        if doc["status"] != "ok":
            uncertainty.append(
                {
                    "source_document_id": doc["source_document_id"],
                    "issue": doc["status"],
                    "note": "document was not fully readable; extracted values from this file are incomplete",
                }
            )

    for row in matrix:
        for cell in row["cells"]:
            if cell.get("status") == "unreported":
                uncertainty.append(
                    {
                        "field": row["field"],
                        "source_document_id": cell["source_document_id"],
                        "issue": "unreported",
                        "note": cell.get("note") or "value not found",
                    }
                )

    if blocked:
        uncertainty.append(
            {
                "issue": "quantitative_synthesis_withheld",
                "note": "comparability tests are not all comparable; unlike datasets or dyes were not pooled",
            }
        )

    case_id, case_id_status = pick_case_id(case if isinstance(case, dict) else None, workorder if isinstance(workorder, dict) else None)
    if case_id_status == "draft":
        uncertainty.append({"issue": "case_id", "note": "no case_id in case.json or comparison-workorder.json", "status": "draft"})

    limits = []
    if blocked:
        limits.append("No quantitative synthesis: at least one of task, metric, units, material, pollutant, budget is not fully comparable, or a value is unreported.")
    unread = [d["source_document_id"] for d in loaded if d["status"] != "ok"]
    if unread:
        limits.append("Unreadable or failed documents: " + ", ".join(unread))
    missing = [c for c in changes if c.get("action") == "missing_material"]
    if missing:
        limits.append("Missing materials listed in the workorder were not pooled or invented.")
    if len(loaded) < 2:
        limits.append("Fewer than two readable documents were available.")
    limits.append("Only explicitly labeled fields were extracted; unlabeled prose was not inferred.")

    n_unreported = sum(1 for row in matrix for c in row["cells"] if c.get("status") == "unreported")
    if not loaded:
        status = "failed"
        status_reason = "no usable corpus documents"
    elif any(d["status"] != "ok" for d in loaded) or n_unreported or blocked or case_id_status == "draft":
        status = "partial"
        status_reason = "honest partial: some values unreported, not comparable, or documents incomplete"
    else:
        # Even a clean fixture may still be partial if we want... content says success/partial/cannot judge.
        # If all labeled fields present and A/B comparable but C differs, blocked is True -> partial. Good.
        status = "success"
        status_reason = "comparison matrix written; comparability tested; no blocking gaps"

    reading_result = {
        "task": (workorder.get("task") if isinstance(workorder, dict) else None) or (task_text.strip()[:500] if task_text else None),
        "document_count": len(loaded),
        "fields": fields,
        "comparison_matrix": matrix,
        "quantitative_synthesis": None if blocked else {"status": "draft", "note": "not computed by this skeleton"},
    }

    computed = {
        "case_id": case_id,
        "status": status,
        "status_reason": status_reason,
        "reading_result": reading_result,
        "comparison_matrix": matrix,
        "comparability": comparability,
        "evidence": evidence,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": " ".join(limits),
    }

    contract = collect_contract(case if isinstance(case, dict) else None, workorder if isinstance(workorder, dict) else None)
    payload = prefill(contract, computed)
    problems = verify(payload, len(loaded))
    if problems:
        payload["status"] = "failed" if not loaded else payload.get("status") or "partial"
        extra = " Delivery check: " + "; ".join(problems) + "."
        payload["limits"] = (payload.get("limits") or "") + extra
        payload["status_reason"] = (payload.get("status_reason") or "") + extra
        if "output_contract" in payload and isinstance(payload["output_contract"], dict):
            payload["output_contract"]["status"] = payload["status"]
            payload["output_contract"]["limits"] = payload["limits"]
            payload["output_contract"]["status_reason"] = payload.get("status_reason")

    result_path = output_dir / "result.json"
    write_json(result_path, payload)
    (output_dir / "comparison_matrix.md").write_text(
        markdown_table(matrix, [d["source_document_id"] for d in loaded]),
        encoding="utf-8",
    )
    write_json(work_dir / "run_summary.json", {"status": payload.get("status"), "result": str(result_path)})
    if not result_path.is_file():
        print("failed to write result.json", file=sys.stderr)
        return 1
    print(f"wrote {result_path} status={payload.get('status')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
