#!/usr/bin/env python3
"""Assemble an editable manuscript from given materials and prefill result.json."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from shutil import which
from typing import Any

DEFAULT_SECTIONS = [
    "Abstract",
    "Introduction",
    "Methods",
    "Results",
    "Discussion",
    "Conclusion",
    "References",
    "Data Availability",
]
ALIASES = {
    "abstract": "Abstract",
    "summary": "Abstract",
    "摘要": "Abstract",
    "introduction": "Introduction",
    "intro": "Introduction",
    "background": "Introduction",
    "引言": "Introduction",
    "methods": "Methods",
    "method": "Methods",
    "materials and methods": "Methods",
    "experimental": "Methods",
    "experiment": "Methods",
    "方法": "Methods",
    "材料与方法": "Methods",
    "results": "Results",
    "result": "Results",
    "findings": "Results",
    "结果": "Results",
    "实验结果": "Results",
    "discussion": "Discussion",
    "讨论": "Discussion",
    "conclusion": "Conclusion",
    "conclusions": "Conclusion",
    "结论": "Conclusion",
    "references": "References",
    "bibliography": "References",
    "参考文献": "References",
    "data availability": "Data Availability",
    "data availability statement": "Data Availability",
    "数据可得性": "Data Availability",
    "数据可得性声明": "Data Availability",
    "数据可用性": "Data Availability",
}
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".tsv", ".json", ".jsonl", ".bib", ".ris", ".yaml", ".yml"}
SKIP_NAMES = {"case.json", "task.md"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp"}
HEADING_RE = re.compile(
    r"^\s{0,3}(?:#{1,6}\s+|(?:[0-9]+|[IVX]+)[.)]\s+)?([^\n:]{1,80}?)\s*:?\s*$",
    re.I,
)
NUMBER_RE = re.compile(r"[+-]?(?:\d+\.\d+|\d+)(?:[eE][+-]?\d+)?")
UNIT_RE = re.compile(
    r"(mAh\s*g[-−]?1|mAh/g|\bmAh\b|°C|wt%|vol%|\bMPa\b|\bkPa\b|\bmL\b|\bmg\b|\bmA\b|n\s*=\s*\d+|0\.\d+\s*C|C-rate)",
    re.I,
)


def ev() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Assemble manuscript and prefill result.json")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm_section(name: str) -> str | None:
    key = re.sub(r"\s+", " ", name).strip().lower()
    key = re.sub(r"^[0-9ivx]+[.)]\s*", "", key)
    return ALIASES.get(key)


def locator(path: Path, line: int, page: int | None = None) -> str:
    return f"{path.name}:{page}:{line}" if page is not None else f"{path.name}:{line}"


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    path = input_dir / "case.json"
    if not path.is_file():
        return {}, None, "case.json is missing"
    try:
        data = json.loads(read_text(path))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, path, f"case.json could not be parsed: {exc}"
    if not isinstance(data, dict):
        return {}, path, "case.json is not an object"
    return data, path, None


def case_id_of(case: dict[str, Any]) -> tuple[str, bool]:
    for key in ("case_id", "id", "caseId"):
        if case.get(key) not in (None, ""):
            return str(case[key]), False
    return "unknown", True


def str_field(case: dict[str, Any], keys: tuple[str, ...], default: str) -> str:
    for key in keys:
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return default


def required_sections(case: dict[str, Any]) -> list[str]:
    raw = case.get("required_sections") or case.get("sections")
    found: list[str] = []
    if isinstance(raw, list):
        for item in raw:
            name = norm_section(str(item)) or str(item).strip()
            if name and name not in found:
                found.append(name)
    return found or list(DEFAULT_SECTIONS)


def classify_task(task_text: str, case: dict[str, Any]) -> str:
    given = case.get("task_type") or case.get("action")
    if isinstance(given, str) and given.strip():
        return given.strip().lower()
    text = (task_text or "").lower()
    if any(k in text for k in ("revise", "改写")):
        return "revise"
    if any(k in text for k in ("format", "格式")):
        return "format"
    if any(k in text for k in ("structure", "结构化")):
        return "structure"
    return "generate"


def walk_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        out: list[str] = []
        for key in ("path", "file", "pdf", "docx", "document", "materials", "files", "items", "artifacts"):
            out.extend(walk_paths(value.get(key)))
        return out
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(walk_paths(item))
        return out
    return []


def extract_pdf(path: Path, work: Path) -> tuple[str, str | None]:
    dest = work / f"{path.stem}.pdftotext.txt"
    binary = which("pdftotext")
    if not binary:
        return "", "pdftotext is not available; PDF text layer was not extracted"
    try:
        proc = subprocess.run(
            [binary, "-layout", str(path), str(dest)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "", f"pdftotext failed on {path.name}: {exc}"
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        return "", f"pdftotext failed on {path.name}: {err}"
    if dest.is_file():
        return dest.read_text(encoding="utf-8", errors="replace"), None
    return "", f"pdftotext produced no file for {path.name}"


def extract_docx(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        return "", f"docx could not be read ({path.name}): {exc}"
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        return "", f"docx XML could not be parsed ({path.name}): {exc}"
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        line = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines), None


def record(path: Path, line: int, text: str, page: int | None = None, section: str | None = None) -> dict[str, Any]:
    return {
        "path": str(path),
        "name": path.name,
        "line": line,
        "page": page,
        "locator": locator(path, line, page),
        "text": text.strip(),
        "section": section,
    }


def records_from_text(path: Path, text: str, page: int | None = None, section: str | None = None) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    buf: list[str] = []
    start = 1
    def flush() -> None:
        if buf:
            recs.append(record(path, start, "\n".join(buf), page, section))
    for i, line in enumerate(text.splitlines(), start=1):
        if line.strip():
            if not buf:
                start = i
            buf.append(line.rstrip())
        else:
            flush()
            buf = []
    flush()
    return recs


def records_from_csv(path: Path) -> list[dict[str, Any]]:
    rows = list(csv.reader(read_text(path).splitlines()))
    if not rows:
        return []
    header = rows[0]
    recs = [record(path, 1, "CSV header: " + ",".join(header), section="Results")]
    for i, row in enumerate(rows[1:], start=2):
        if any(cell.strip() for cell in row):
            recs.append(record(path, i, "; ".join(f"{k}={v}" for k, v in zip(header, row)), section="Results"))
    return recs


def collect_materials(
    case: dict[str, Any], input_dir: Path, work: Path
) -> tuple[list[dict[str, Any]], list[str], list[str], list[str]]:
    records: list[dict[str, Any]] = []
    sources: list[str] = []
    gaps: list[str] = []
    exceptions: list[str] = []
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in walk_paths(case.get("materials") or case.get("material") or case.get("inputs")):
        path = Path(raw) if Path(raw).is_absolute() else (input_dir / raw).resolve()
        if path.is_file():
            if path not in seen:
                paths.append(path)
                seen.add(path)
        else:
            gaps.append(f"declared material missing: {raw}")
    if not paths:
        paths = [p for p in sorted(input_dir.rglob("*")) if p.is_file() and p.name not in SKIP_NAMES]
    work.mkdir(parents=True, exist_ok=True)
    for path in paths:
        sources.append(str(path))
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            text, err = extract_pdf(path, work)
            if err:
                exceptions.append(err)
            if not text.strip():
                gaps.append(f"PDF has no usable text layer: {path.name}")
                continue
            for page_i, page_text in enumerate(text.split("\f"), start=1):
                if page_text.strip():
                    records.extend(records_from_text(path, page_text, page=page_i))
        elif suffix == ".docx":
            text, err = extract_docx(path)
            if err:
                exceptions.append(err)
            else:
                records.extend(records_from_text(path, text))
        elif suffix in {".csv", ".tsv"}:
            try:
                records.extend(records_from_csv(path))
            except (OSError, csv.Error) as exc:
                exceptions.append(f"table could not be read ({path.name}): {exc}")
        elif suffix in TEXT_SUFFIXES or suffix == "":
            try:
                recs = records_from_text(path, read_text(path))
            except OSError as exc:
                exceptions.append(f"could not read {path.name}: {exc}")
                continue
            if suffix == ".bib" or "reference" in path.name.lower():
                for rec in recs:
                    rec["section"] = rec["section"] or "References"
            records.extend(recs)
        elif suffix in IMAGE_SUFFIXES:
            gaps.append(f"image present but not OCR'd: {path.name}")
        else:
            gaps.append(f"unsupported material type left unread: {path.name}")
    return records, sources, gaps, exceptions


def heading_of(text: str) -> str | None:
    first = text.splitlines()[0].strip() if text else ""
    match = HEADING_RE.match(first)
    return norm_section(match.group(1) if match else first)


def assign_sections(records: list[dict[str, Any]]) -> None:
    current: str | None = None
    current_path: str | None = None
    for rec in records:
        if rec.get("section"):
            current = rec["section"]
            current_path = rec["path"]
            continue
        if rec["path"] != current_path:
            current = None
            current_path = rec["path"]
        heading = heading_of(rec["text"])
        if heading:
            rec["section"] = heading
            current = heading
            continue
        if current:
            rec["section"] = current
            continue
        # Figure captions without a section heading go into Results.
        if re.search(r"\bfigure\b|图\s*\d+", rec["text"], re.I):
            rec["section"] = "Results"


def body_of(text: str) -> str:
    lines = text.splitlines()
    if lines and heading_of(text):
        return "\n".join(lines[1:]).strip()
    return text.strip()


def extract_facts(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    for i, rec in enumerate(records, start=1):
        text = rec["text"]
        if text.lstrip().startswith("@") or re.search(r"\bdoi\s*[:=]", text, re.I):
            kind = "reference"
        elif NUMBER_RE.search(text):
            kind = "numeric"
        elif re.search(r"\bfigure\b|图\s*\d+", text, re.I):
            kind = "caption"
        else:
            continue
        facts.append(
            {
                "claim_id": f"C{i}",
                "text": text,
                "source": rec["locator"],
                "kind": kind,
                "section": rec.get("section"),
                "evidence": ev(),
            }
        )
    return facts


def find_conflicts(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for fact in facts:
        if fact["kind"] != "numeric":
            continue
        units = UNIT_RE.findall(fact["text"])
        if not units:
            continue
        unit = re.sub(r"\s+", "", units[0].lower())
        # Different cycles or row keys are different conditions, not conflicts.
        cond_m = re.search(r"(cycle\s*=\s*\S+|\bcycle\s+\d+)", fact["text"], re.I)
        if cond_m:
            cond = cond_m.group(0).lower()
        else:
            cond = " ".join(re.findall(r"[A-Za-z\u4e00-\u9fff]+", fact["text"])[:4]).lower()
        groups.setdefault((unit, cond), []).append(fact)
    conflicts = []
    for (unit, cond), items in groups.items():
        values = {m.group(0) for i in items if (m := NUMBER_RE.search(i["text"]))}
        if len(values) > 1:
            conflicts.append(
                {
                    "unit": unit,
                    "condition": cond,
                    "sources": [i["source"] for i in items],
                    "texts": [i["text"] for i in items],
                }
            )
    return conflicts


def assemble_manuscript(
    records: list[dict[str, Any]],
    sections: list[str],
    meta: dict[str, str],
) -> tuple[str, dict[str, list[str]], list[str], list[str]]:
    by_sec: dict[str, list[dict[str, Any]]] = {s: [] for s in sections}
    for rec in records:
        if rec.get("section") in by_sec:
            by_sec[rec["section"]].append(rec)
    lines = [
        f"# Manuscript ({meta['case_id']})",
        "",
        "<!-- task_type={task_type}; audience={audience}; genre={genre}; format={format} -->".format(**meta),
        "",
        "Source wording is copied from the given materials. Missing required sections are marked and not invented.",
        "",
    ]
    locators: dict[str, list[str]] = {}
    present: list[str] = []
    missing: list[str] = []
    for sec in sections:
        lines.append(f"## {sec}")
        lines.append("")
        kept: list[str] = []
        for rec in by_sec.get(sec) or []:
            body = body_of(rec["text"])
            if not body:
                continue
            lines.append(f"<!-- source: {rec['locator']} -->")
            lines.append(body)
            lines.append("")
            kept.append(rec["locator"])
        if kept:
            present.append(sec)
            locators[sec] = kept
        else:
            missing.append(sec)
            lines.append("[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n", locators, present, missing


def prefill_contract(case: dict[str, Any], filled: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = case.get("output_contract")
    default_keys = (
        "case_id",
        "target_product",
        "fact_source_map",
        "version_boundary",
        "status",
        "uncertainty",
        "sources",
        "change_records",
        "outcome",
    )
    if not isinstance(raw, dict) or not raw:
        return {k: filled.get(k) for k in default_keys}, {}
    if isinstance(raw.get("fields"), list):
        keys = [str(x) for x in raw["fields"]]
    elif isinstance(raw.get("required"), list):
        keys = [str(x) for x in raw["required"]]
    else:
        keys = [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    out: dict[str, Any] = {}
    drafts: dict[str, Any] = {}
    for key in keys:
        original = raw.get(key) if key in raw else None
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
        elif original not in (None, "", [], {}):
            out[key] = original
            drafts[key] = {
                "state": "draft",
                "observed": original,
                "note": "kept from case.json output_contract; not independently verified",
            }
        else:
            observed = filled.get(key, original)
            out[key] = observed
            drafts[key] = {"state": "draft", "observed": observed, "note": "not determined from materials"}
    return out, drafts


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case, case_path, case_err = load_case(input_dir)
    task_path = input_dir / "task.md"
    task_text = read_text(task_path) if task_path.is_file() else ""
    case_id, case_id_draft = case_id_of(case)
    task_type = classify_task(task_text, case)
    sections = required_sections(case)
    audience = str_field(case, ("audience",), "unspecified")
    genre = str_field(case, ("genre", "document_type"), "academic manuscript")
    fmt = str_field(case, ("format", "output_format"), "markdown")

    records, sources, gaps, exceptions = collect_materials(case, input_dir, work)
    if task_path.is_file():
        sources = [str(task_path)] + sources
    if case_path:
        sources = [str(case_path)] + sources
    if case_err:
        gaps.append(case_err)
    if not task_text:
        gaps.append("task.md is missing or empty")

    assign_sections(records)
    facts = extract_facts(records)
    conflicts = find_conflicts(facts)
    manuscript, locators, present, missing = assemble_manuscript(
        records,
        sections,
        {"case_id": case_id, "task_type": task_type, "audience": audience, "genre": genre, "format": fmt},
    )
    manuscript_path = output / "manuscript.md"
    manuscript_path.write_text(manuscript, encoding="utf-8")

    confirmation: list[dict[str, Any]] = [
        {"item": f"section {sec} has no source paragraph", "action": "supply material or draft the section manually"}
        for sec in missing
    ]
    for conf in conflicts:
        confirmation.append(
            {
                "item": "conflicting values for unit " + str(conf.get("unit")),
                "sources": conf.get("sources"),
                "texts": conf.get("texts"),
                "action": "do not adjudicate; confirm against the original records",
            }
        )

    limits = list(gaps)
    if missing:
        limits.append("missing sections: " + ", ".join(missing))
    if conflicts:
        limits.append(f"{len(conflicts)} value conflict(s) left for human confirmation")
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")

    status = "partial"
    status_reason = "Skeleton assembled a source-tagged draft; missing sections and unchecked claims remain."
    if not records:
        status = "failed" if case_err else "partial"
        status_reason = "No usable source paragraphs were extracted; result.json still written."
        limits.append("no source paragraphs extracted")

    target_product = {
        "path": str(manuscript_path),
        "format": fmt,
        "genre": genre,
        "audience": audience,
        "task_type": task_type,
        "sections_present": present,
        "sections_missing": missing,
        "section_sources": locators,
    }
    version_boundary = {
        "diffs": [],
        "human_confirmation": confirmation,
        "material_gaps": gaps,
        "exceptions": exceptions,
    }
    uncertainty: list[dict[str, Any]] = [{"type": "needs_confirmation", "detail": item} for item in confirmation]
    uncertainty.extend({"type": "material_gap", "detail": gap} for gap in gaps)
    if case_id_draft:
        uncertainty.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    change_records = [
        {
            "action": "assembled manuscript from source excerpts without adding material-external facts",
            "artifact": "manuscript.md",
            "evidence": ev(),
            "sources": [r["locator"] for r in records[:50]],
        }
    ]
    filled = {
        "case_id": case_id,
        "target_product": target_product,
        "fact_source_map": facts,
        "version_boundary": version_boundary,
        "status": status,
        "uncertainty": uncertainty,
        "sources": sources,
        "change_records": change_records,
        "outcome": status,
        "limits": limits,
        "status_reason": status_reason,
    }
    output_contract, drafts = prefill_contract(case, filled)
    result: dict[str, Any] = {
        "case_id": case_id,
        "output_contract": output_contract,
        "status": status,
        "status_reason": status_reason,
        "outcome": status,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "target_product": target_product,
        "fact_source_map": facts,
        "version_boundary": version_boundary,
        "limits": limits,
        "classification": {
            "task_type": task_type,
            "required_sections": sections,
            "audience": audience,
            "genre": genre,
            "format": fmt,
            "n_source_paragraphs": len(records),
            "n_facts": len(facts),
            "evidence": ev(),
        },
    }
    if drafts:
        result["draft_fields"] = drafts
    for key, value in output_contract.items():
        result.setdefault(key, value)

    errors: list[str] = []
    if not manuscript_path.is_file() or manuscript_path.stat().st_size == 0:
        errors.append("manuscript.md was not written")
    for key in ("case_id", "output_contract", "status", "sources", "uncertainty"):
        if key not in result:
            errors.append(f"result.json missing field {key}")
    if not present:
        errors.append("no required section received any source paragraph")
    if missing:
        errors.append("sections missing from materials: " + ", ".join(missing))
    if errors:
        if result["status"] == "success":
            result["status"] = "partial"
            result["outcome"] = "partial"
        result["status_reason"] = (result.get("status_reason") or "") + " Delivery: " + "; ".join(errors)
        result["limits"] = list(result.get("limits") or []) + errors
        oc = result.get("output_contract")
        if isinstance(oc, dict) and "status" in oc:
            oc["status"] = result["status"]

    write_json(output / "result.json", result)
    write_json(output / "fact_source_map.json", facts)
    write_json(work / "classification.json", result["classification"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
