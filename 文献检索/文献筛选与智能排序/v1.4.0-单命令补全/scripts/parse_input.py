#!/usr/bin/env python3
"""Input discovery and record extraction.

Finds case.json / task.md / material files (JSON/JSONL/CSV), extracts candidate
records with their exact JSON pointer (so quotes can be located and verified),
and records interface / record errors without ever interrupting the run.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from normalize import (
    ABSTRACT_KEYS,
    AUTHOR_KEYS,
    DOI_KEYS,
    TITLE_KEYS,
    read_text_with_encoding,
    record_field,
)

RECORD_LIST_KEYS = (
    "candidates",
    "candidate_set",
    "records",
    "papers",
    "articles",
    "items",
    "documents",
    "search_results",
    "screening_set",
    "hits",
    "results",
    "候选",
    "候选文献",
    "文献",
    "检索结果",
)
# Answer-like keys are ignored (never used as labels).
ANSWER_KEYS = {
    "gold_label",
    "gold_decision",
    "expected_decision",
    "expected_rank",
    "official_rank",
    "whiteboard",
    "answer",
    "gold",
}
PATH_SUFFIXES = (".json", ".jsonl", ".md", ".txt", ".csv", ".tsv", ".pdf", ".xml", ".html")


def looks_like_path(s: str) -> bool:
    if not s or len(s) > 512 or "\n" in s:
        return False
    lower = s.lower()
    if lower.endswith(PATH_SUFFIXES):
        return True
    return "/" in s or s.startswith("./")


def iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)


def resolve(raw: str, roots: list[Path]) -> Path | None:
    cand = Path(raw)
    if cand.is_absolute() and cand.is_file():
        return cand.resolve()
    for root in roots:
        found = (root / raw).resolve()
        if found.is_file():
            return found
    # also try under materials/
    for root in roots:
        found = (root / "materials" / raw).resolve()
        if found.is_file():
            return found
    return None


def discover_json_files(case: dict[str, Any], case_path: Path, input_root: Path) -> list[Path]:
    roots = [input_root, case_path.parent, Path.cwd()]
    found: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path | None) -> None:
        if path is None or not path.is_file():
            return
        path = path.resolve()
        if path in seen or path.name in {"case.json", "task.md"}:
            return
        seen.add(path)
        found.append(path)

    # 1. paths named anywhere inside case.json / materials dicts
    for raw in iter_strings(case):
        if looks_like_path(raw):
            add(resolve(raw, roots))
    # 2. materials dict / list values that are objects pointing at files or direct files
    mat = case.get("materials")
    if isinstance(mat, dict):
        for v in mat.values():
            if isinstance(v, str) and looks_like_path(v):
                add(resolve(v, roots))
    # 3. fallback scan of the input root
    if not found:
        for pattern in ("*.json", "*.jsonl", "*.csv", "*.tsv"):
            for path in sorted(input_root.rglob(pattern)):
                if path.name == "case.json":
                    continue
                add(path)
    return found


def _is_record(obj: Any) -> bool:
    if not isinstance(obj, dict):
        return False
    title = record_field(obj, *TITLE_KEYS)
    abstract = record_field(obj, *ABSTRACT_KEYS)
    doi = record_field(obj, *DOI_KEYS)
    authors = record_field(obj, *AUTHOR_KEYS)
    return bool(title) or bool(doi) or bool(abstract) or bool(authors)


def strip_answers(obj: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in obj.items() if k not in ANSWER_KEYS}


def _pointer_push(pointer: str, key: str | int) -> str:
    if isinstance(key, int):
        return f"{pointer}[{key}]"
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
        return f"{pointer}.{key}" if pointer else key
    return f"{pointer}[{json.dumps(key, ensure_ascii=False)}]" if pointer else f"[{json.dumps(key, ensure_ascii=False)}]"


def find_records_in(
    obj: Any,
    source: Path,
    pointer: str = "",
    out: list[dict[str, Any]] | None = None,
    seen_keys: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Recursively walk obj; a dict that looks like a candidate record is kept with its pointer."""
    if out is None:
        out = []
    if seen_keys is None:
        seen_keys = set()
    if isinstance(obj, list):
        for i, item in enumerate(obj):
            find_records_in(item, source, _pointer_push(pointer, i), out, seen_keys)
        return out
    if not isinstance(obj, dict):
        return out
    if _is_record(obj):
        key = json.dumps({k: obj.get(k) for k in ("title", "doi", "id", "record_id")}, ensure_ascii=False, sort_keys=True)
        if key in seen_keys:
            return out
        seen_keys.add(key)
        rec = strip_answers(obj)
        rec["_source_path"] = str(source)
        rec["_source_pointer"] = pointer or "$"
        out.append(rec)
        return out
    for k, v in obj.items():
        if k in ANSWER_KEYS:
            continue
        find_records_in(v, source, _pointer_push(pointer, k), out, seen_keys)
    return out


def _locate_record_line(lines: list[str], rec: dict[str, Any]) -> int | None:
    for key in ("id", "record_id", "uid", "local_id", "paper_id"):
        val = rec.get(key)
        if val not in (None, ""):
            needle = str(val)
            for i, line in enumerate(lines, start=1):
                if needle in line:
                    return i
            break
    for key in ("doi", "title", "摘要"):
        val = rec.get(key)
        if val in (None, ""):
            continue
        needle = str(val)
        if len(needle) < 12:
            continue
        for i, line in enumerate(lines, start=1):
            if needle in line:
                return i
    return None


def _load_jsonl(path: Path, sources: list[dict[str, Any]], errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        text, note = read_text_with_encoding(path)
    except OSError as exc:
        errors.append({"path": str(path), "kind": "interface", "detail": str(exc)})
        return records
    if note:
        errors.append({"path": str(path), "kind": "interface", "detail": note})
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        for rec in find_records_in(obj, path, f"line[{i}]"):
            rec["_source_line"] = i
            records.append(rec)
    sources.append({"path": str(path), "locator": str(path), "kind": "jsonl", "n": len(records)})
    return records


def _load_csv(path: Path, sources: list[dict[str, Any]], errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        text, note = read_text_with_encoding(path)
    except OSError as exc:
        errors.append({"path": str(path), "kind": "interface", "detail": str(exc)})
        return records
    if note:
        errors.append({"path": str(path), "kind": "interface", "detail": note})
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except Exception as exc:  # noqa: BLE001
        errors.append({"path": str(path), "kind": "interface", "detail": f"csv parse: {exc}"})
        return records
    for i, row in enumerate(rows, start=2):
        rec = {k.strip(): v for k, v in row.items() if k}
        if rec and _is_record(rec):
            rec["_source_path"] = str(path)
            rec["_source_pointer"] = f"csv_row[{i}]"
            rec["_source_line"] = i
            records.append(rec)
        elif rec:
            errors.append({"path": str(path), "kind": "record", "doc_id": f"csv-row-{i}", "detail": "row missing title/abstract/doi/authors"})
    sources.append({"path": str(path), "locator": str(path), "kind": "csv", "n": len(records)})
    return records


def _load_json(path: Path, sources: list[dict[str, Any]], errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        text, note = read_text_with_encoding(path)
    except OSError as exc:
        errors.append({"path": str(path), "kind": "interface", "detail": str(exc)})
        return records
    if note:
        errors.append({"path": str(path), "kind": "interface", "detail": note})
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        errors.append({"path": str(path), "kind": "interface", "detail": f"invalid json: {exc}"})
        return records
    for rec in find_records_in(obj, path):
        rec["_source_line"] = None
        if rec["_source_pointer"] != "$":
            pass
        records.append(rec)
    # best-effort line hints for humans
    lines = text.splitlines()
    for rec in records:
        rec["_source_line"] = _locate_record_line(lines, rec)
    sources.append({"path": str(path), "locator": str(path), "kind": "json", "n": len(records)})
    return records


def load_records(
    files: list[Path],
    case: dict[str, Any],
    case_path: Path,
    errors: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    for path in files:
        if path.suffix.lower() == ".jsonl":
            records.extend(_load_jsonl(path, sources, errors))
        elif path.suffix.lower() in (".csv", ".tsv"):
            records.extend(_load_csv(path, sources, errors))
        elif path.suffix.lower() == ".json":
            records.extend(_load_json(path, sources, errors))
        else:
            try:
                read_text_with_encoding(path)
                sources.append({"path": str(path), "locator": str(path), "kind": "other", "n": 0})
            except OSError as exc:
                errors.append({"path": str(path), "kind": "interface", "detail": str(exc)})

    # records embedded directly in case.json (only when nothing else was found)
    embedded = find_records_in(case, case_path)
    # Remove any duplicates found both embedded and via files.
    seen_file = {(r.get("_source_path"), r.get("_source_pointer")) for r in records}
    for rec in embedded:
        if (rec.get("_source_path"), rec.get("_source_pointer")) in seen_file:
            continue
        records.append(rec)
        sources.append({"path": str(case_path), "locator": f"{case_path}#{rec.get('_source_pointer')}", "kind": "embedded", "note": "records embedded in case.json"})
    return records, sources


def record_error_scan(records: list[dict[str, Any]], errors: list[dict[str, Any]]) -> None:
    """Detect damaged records (missing title and no identifier/doi) up front."""
    for rec in records:
        title = record_field(rec, *TITLE_KEYS)
        doi = record_field(rec, *DOI_KEYS)
        rid = record_field(rec, "id", "record_id", "uid", "local_id", "paper_id", "编号")
        if not title and not doi and not rid:
            errors.append(
                {
                    "path": str(rec.get("_source_path")),
                    "kind": "record",
                    "doc_id": f"record-{rec.get('_index')}",
                    "detail": "missing title and no resolvable identifier/DOI",
                }
            )
            rec["_record_error"] = True


def open_case(input_root: Path, case_override: Path | None = None) -> tuple[dict[str, Any], Path | None]:
    case_path = case_override or (input_root / "case.json")
    if case_path is None or not case_path.is_file():
        return {}, None
    try:
        text, note = read_text_with_encoding(case_path)
        case = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"_parse_error": f"invalid json: {exc}"}, case_path
    except OSError as exc:
        return {"_parse_error": str(exc)}, case_path
    if not isinstance(case, dict):
        return {"_raw": case, "_parse_error": "case.json root is not an object"}, case_path
    return case, case_path


def rel_locator(path: Path, input_root: Path) -> str:
    try:
        rel = path.resolve().relative_to(input_root.resolve())
        return rel.as_posix()
    except ValueError:
        return path.as_posix()