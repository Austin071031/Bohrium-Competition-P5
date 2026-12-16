#!/usr/bin/env python3
"""Evidence-anchored discussion revision (stdlib only, no network).

Reads /input (case.json or input.json plus materials/), builds a clause-level
disposition ledger against the research record and editorial requirements,
performs bounded deletion of defensive clauses/sentences, verifies that every
protected fact/limit/negative result/recommendation survives, and writes
/app/output/discussion.md and /app/output/result.json following the v0.6
output contract.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

from revision import (
    build_changes,
    build_evidence,
    content_tokens,
    fabricated_numbers,
    normalize_output,
    numerals,
    parse_blocks,
    protected_spans,
    revise_text,
    span_survives,
    split_sentences,
    verify_revision,
)

CONTRACT_FIELDS = ("case_id", "result", "evidence", "changes", "status", "uncertainties")
SKIP_SUFFIX = {".py", ".pyc", ".zip", ".docx", ".pdf"}

MANUSCRIPT_HINTS = ("original", "discussion", "manuscript", "draft", "paper", "正文", "原稿", "讨论", "成稿")
RECORD_HINTS = ("evidence", "record", "protocol", "study", "数据", "证据", "记录")
EDITORIAL_HINTS = ("requirement", "editorial", "editor", "guideline", "rubric", "编辑", "要求")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evidence-anchored revision of a scientific discussion")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_case(input_dir: Path) -> Tuple[Dict[str, Any], Optional[Path], List[str]]:
    notes: List[str] = []
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                data = json.loads(read_text(path))
            except json.JSONDecodeError as exc:
                notes.append("%s is not valid JSON: %s" % (name, exc))
                return {}, path, notes
            if isinstance(data, dict):
                return data, path, notes
            notes.append("%s root is %s, expected object" % (name, type(data).__name__))
            return {}, path, notes
    notes.append("no case.json or input.json under the input directory")
    return {}, None, notes


def case_id_of(case: Dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return "unknown"


def resolve_path(input_dir: Path, raw: str) -> Optional[Path]:
    cand = Path(raw)
    options = [cand, input_dir / raw, input_dir / "materials" / raw]
    for path in options:
        if path.is_file():
            return path
    return None


def extract_docx(path: Path) -> Tuple[str, Optional[str]]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        return "", "%s: %s" % (path.name, exc)
    root = ET.fromstring(xml)
    w_p = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
    w_t = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
    lines: List[str] = []
    for para in root.iter(w_p):
        line = "".join(t.text or "" for t in para.iter(w_t)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines), None


def extract_pdf(path: Path, work: Path) -> Tuple[str, Optional[str]]:
    import shutil
    import subprocess

    bin_path = shutil.which("pdftotext")
    if not bin_path:
        return "", "%s: pdftotext not available" % path.name
    out = work / (path.stem + ".pdftotext.txt")
    try:
        subprocess.run([bin_path, "-layout", str(path), str(out)], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        return "", "%s: pdftotext failed: %s" % (path.name, exc)
    if out.is_file():
        return read_text(out), None
    return "", "%s: pdftotext wrote no text" % path.name


def load_file_text(path: Path, work: Path) -> Tuple[str, Optional[str]]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".pdf":
        return extract_pdf(path, work)
    if suffix == ".json":
        try:
            data = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            return "", "%s: %s" % (path.name, exc)
        if isinstance(data, str):
            return data, None
        if isinstance(data, dict):
            for key in ("text", "manuscript", "discussion", "draft", "content"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    return val, None
        return json.dumps(data, ensure_ascii=False, indent=2), None
    return read_text(path), None


def role_by_name(rel: str, is_declared: bool) -> str:
    name = Path(rel).name.lower()
    if any(token in name for token in EDITORIAL_HINTS):
        return "editorial"
    if any(token in name for token in MANUSCRIPT_HINTS):
        return "manuscript"
    if any(token in name for token in RECORD_HINTS):
        return "record"
    return "record" if is_declared else "other"


def collect_materials(
    case: Dict[str, Any], input_dir: Path, work: Path
) -> Tuple[Dict[str, List[Dict[str, str]]], List[str]]:
    notes: List[str] = []
    buckets: Dict[str, List[Dict[str, str]]] = {
        "manuscript": [], "record": [], "editorial": [], "other": [],
    }
    seen: set = set()
    declared_ids: Dict[Path, str] = {}

    def add(path: Path, rel_id: str, role: str) -> None:
        resolved = path.resolve()
        if resolved in seen or not path.is_file():
            return
        if path.suffix.lower() in SKIP_SUFFIX or path.name.startswith("."):
            return
        text, err = load_file_text(path, work)
        if err:
            notes.append(err)
        seen.add(resolved)
        buckets[role].append({"path": str(path), "rel": rel_id, "text": text or ""})

    declared = case.get("materials") or case.get("files") or case.get("inputs") or []
    if isinstance(declared, list):
        for raw in declared:
            if not isinstance(raw, str):
                continue
            path = resolve_path(input_dir, raw)
            if path:
                declared_ids[path.resolve()] = raw
                add(path, raw, role_by_name(raw, True))

    for root in (input_dir, input_dir / "materials"):
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name in {"case.json", "input.json", "task.md"}:
                continue
            if any(part in {"output.sample", "outputs", "__pycache__"} for part in path.parts):
                continue
            if path.resolve() in declared_ids:
                continue
            try:
                rel = str(path.relative_to(input_dir))
            except ValueError:
                rel = path.name
            add(path, rel, role_by_name(rel, False))

    # Direct in-case text fields / explicit role keys.
    for key, role in (
        ("manuscript", "manuscript"), ("draft", "manuscript"), ("discussion", "manuscript"),
        ("original", "manuscript"), ("research_record", "record"),
        ("evidence", "record"), ("record", "record"),
        ("editorial_requirements", "editorial"), ("editorial", "editorial"),
        ("requirements", "editorial"),
    ):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            path = resolve_path(input_dir, val)
            if path:
                add(path, val, role)
            elif role == "manuscript" and "\n" in val:
                buckets["manuscript"].append({"path": "", "rel": "case.json:" + key, "text": val})
    return buckets, notes


def main() -> int:
    args = parse_args()
    input_dir: Path = args.input
    work: Path = args.work
    output: Path = args.output
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    uncertainties: List[str] = []
    case, case_path, load_notes = load_case(input_dir)
    for note in load_notes:
        uncertainties.append("input: " + note)
    case_id = case_id_of(case)

    buckets, collect_notes = collect_materials(case, input_dir, work)
    for note in collect_notes:
        uncertainties.append("materials: " + note)

    manuscripts = [b for b in buckets["manuscript"] if b["text"].strip()]
    records = [b for b in buckets["record"] if b["text"].strip()]
    editorials = [b for b in buckets["editorial"] if b["text"].strip()]

    revised = ""
    ledger: List[Dict[str, Any]] = []
    unresolved: List[str] = []
    code = "success"
    reason = ""
    source_text = ""
    source_id = "original.txt"
    record_text = ""
    record_id = ""
    original_text_for_check = ""

    if not manuscripts:
        code = "failed"
        reason = "No manuscript/discussion text was found under case.json materials or /input/materials."
        uncertainties.append(reason)
    else:
        if len(manuscripts) > 1:
            uncertainties.append(
                "multiple manuscript candidates; used " + manuscripts[0]["rel"]
            )
        source = manuscripts[0]
        source_text = source["text"]
        source_id = source["rel"]
        original_text_for_check = source_text
        if not records:
            uncertainties.append("no research record material (evidence/record) was found; ground test used editorial text only")
        else:
            record = records[0]
            record_text = record["text"]
            record_id = record["rel"]
            if len(records) > 1:
                record_text = "\n\n".join(b["text"] for b in records)
                record_id = records[0]["rel"]
        editorial_text = "\n\n".join(b["text"] for b in editorials)
        revised, ledger, unresolved = revise_text(source_text, record_text, editorial_text, bool(records))
        revised = normalize_output(revised)
        if not revised.strip():
            revised = normalize_output(source_text)
            unresolved.append("every sentence matched a defensive trigger; returned the original to avoid an empty manuscript")
        if unresolved:
            code = "partial"
            reason = "; ".join(unresolved)
            uncertainties.extend(unresolved)

    if source_text:
        issues = verify_revision(revised, ledger, original_text_for_check, record_text)
        for issue in issues:
            uncertainties.append("verification: " + issue)
        if issues and code == "success":
            code = "partial"
            reason = "; ".join(issues)

    evidence = (
        build_evidence(revised, record_text, record_id, source_text, source_id)
        if source_text else []
    )
    changes = (
        build_changes(ledger, revised, source_id, record_id)
        if source_text else []
    )

    payload: Dict[str, Any] = {
        "case_id": case_id,
        "result": {"text": revised},
        "evidence": evidence,
        "changes": changes,
        "status": {"code": code, "reason": reason},
        "uncertainties": uncertainties,
    }

    contract = case.get("output_contract")
    mirror: Dict[str, Any] = {}
    if isinstance(contract, dict) and contract:
        for key in contract:
            if key in payload:
                mirror[key] = payload[key]
            else:
                mirror[key] = None
    else:
        for key in CONTRACT_FIELDS:
            mirror[key] = payload[key]
    payload["output_contract"] = mirror

    write_json(work / "ledger.json", {
        "case_id": case_id,
        "manuscript": source_id,
        "record": record_id,
        "sentences": ledger,
        "unresolved": unresolved,
    })

    (output / "discussion.md").write_text(revised, encoding="utf-8")
    write_json(output / "result.json", payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
