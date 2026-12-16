#!/usr/bin/env python3
"""Admit source spans into a manuscript. Numbers enter only from sourced measurements.

This is an upstream gate, not a post-hoc statistics or DOI audit.
No mean, standard deviation, or correlation is computed. Conflicting values are quoted, not chosen.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

UNIT_RE = re.compile(
    r"(mAh/g|mAh\s*g-1|°C|wt%|%|mg|mL|mm|cm|nm|mV|kPa|MPa|rpm|Hz|mol|\bM\b|\b[hCsVg]\b)",
    re.I,
)
NUM_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
PAREN_RE = re.compile(r"\(([^()]*?(?:19|20)\d{2}[^()]*?)\)")
PAREN_ITEM_RE = re.compile(
    r"([A-Z][A-Za-z\-']+)(?:\s+et\s+al\.|\s+and\s+[A-Z][A-Za-z\-']+)?,?\s*((?:19|20)\d{2})"
)
NARRATIVE_RE = re.compile(
    r"\b([A-Z][A-Za-z\-']+)(?:\s+et\s+al\.|\s+and\s+[A-Z][A-Za-z\-']+)?\s*\(((?:19|20)\d{2})\)"
)
LATEX_CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}")
LABEL_RE = re.compile(
    r"\b(table|fig(?:ure)?|eq(?:uation)?|section|sect|scheme|chart|ref|appendix)\.?\s*$",
    re.I,
)
CAUSAL_RE = re.compile(r"\b(because|caused|causes|leads to|due to)\b|导致|因为", re.I)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".webp", ".bmp"}
ALIASES = {
    "method": "Methods",
    "方法": "Methods",
    "result": "Results",
    "结果": "Results",
    "discussion": "Discussion",
    "讨论": "Discussion",
    "abstract": "Abstract",
    "摘要": "Abstract",
    "introduction": "Introduction",
    "引言": "Introduction",
    "conclusion": "Conclusion",
    "结论": "Conclusion",
    "reference": "References",
    "参考文献": "References",
    "data availability": "Data Availability",
    "数据": "Data Availability",
}


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if b"\x00" in data:
        raise ValueError("binary")
    return data.decode("utf-8", errors="replace")


def is_year(token: str) -> bool:
    return bool(re.fullmatch(r"(?:19|20)\d{2}", token))


def numbers(text: str) -> list[str]:
    return NUM_RE.findall(text)


def rel_locator(input_dir: Path, path: Path, line: int) -> str:
    try:
        rel = path.resolve().relative_to(input_dir.resolve())
    except ValueError:
        rel = path.name
    return f"{rel}:{line}"


def load_case(input_dir: Path) -> tuple[dict[str, Any], str]:
    for name in ("case.json", "input/case.json"):
        path = input_dir / name
        if path.is_file() and not path.is_symlink():
            return json.loads(read_text(path)), str(path)
    return {}, ""


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return "unknown"


def required_sections(case: dict[str, Any], task: str) -> list[str]:
    raw = case.get("required_sections") or case.get("sections")
    if isinstance(raw, list) and raw:
        return [str(x) for x in raw]
    for line in task.splitlines():
        if "必需章节" in line or "required section" in line.lower():
            tail = line.split("：", 1)[-1].split(":", 1)[-1]
            parts = [p.strip(" .") for p in re.split(r"[,，、]", tail) if p.strip(" .")]
            if len(parts) >= 2:
                return parts
    return [
        "Abstract",
        "Introduction",
        "Methods",
        "Results",
        "Discussion",
        "Conclusion",
        "References",
        "Data Availability",
    ]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def match_section(heading: str, sections: list[str]) -> str:
    h = norm(heading)
    for sec in sections:
        s = norm(sec)
        if h == s or s in h or h in s:
            return sec
    for key, target in ALIASES.items():
        if key in h:
            for sec in sections:
                if norm(sec) == norm(target) or key in norm(sec):
                    return sec
    return ""


def exact_section(line: str, sections: list[str]) -> str:
    h = norm(line).rstrip(":：").strip()
    if not h or len(h) > 60:
        return ""
    for sec in sections:
        if h == norm(sec):
            return sec
    for key, target in ALIASES.items():
        if h == norm(key):
            for sec in sections:
                if norm(sec) == norm(target):
                    return sec
    return ""


def material_paths(case: dict[str, Any], input_dir: Path) -> list[Path]:
    found: list[Path] = []
    listed = case.get("materials") or case.get("material_files") or []
    if isinstance(listed, list):
        for item in listed:
            path = input_dir / str(item)
            if path.is_file() and not path.is_symlink():
                found.append(path)
    root = input_dir / "materials"
    if root.is_dir() and not root.is_symlink():
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink() and path not in found:
                found.append(path)
    draft = input_dir / "draft.md"
    if draft.is_file() and not draft.is_symlink() and draft not in found:
        found.append(draft)
    return found


def pdf_text(path: Path) -> str:
    tool = shutil.which("pdftotext")
    if not tool:
        raise RuntimeError("pdftotext is not installed")
    proc = subprocess.run(
        [tool, "-layout", str(path), "-"],
        check=False,
        capture_output=True,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError("pdftotext failed")
    return proc.stdout.decode("utf-8", errors="replace")


def docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    lines: list[str] = []
    for para in root.iter():
        if not para.tag.endswith("}p"):
            continue
        style = ""
        for child in para:
            if child.tag.endswith("}pPr"):
                for sub in child:
                    if sub.tag.endswith("}pStyle"):
                        style = sub.attrib.get(
                            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", ""
                        )
        text = "".join(node.text or "" for node in para.iter() if node.tag.endswith("}t"))
        if style.lower().startswith("heading") or style.startswith("标题"):
            level = re.sub(r"\D", "", style) or "1"
            lines.append("#" * max(1, min(6, int(level or 1))) + " " + text.strip())
        else:
            lines.append(text)
    return "\n".join(lines)


def file_text(path: Path) -> tuple[str, str]:
    ext = path.suffix.lower()
    if ext in IMAGE_EXT:
        raise ValueError("image")
    if ext == ".pdf":
        return pdf_text(path), "pdf"
    if ext == ".docx":
        return docx_text(path), "docx"
    return read_text(path), ext.lstrip(".") or "text"


def section_blocks(text: str, sections: list[str]) -> list[tuple[int, str, str]]:
    """Split text into (start_line, paragraph, section) blocks. Heading lines never swallow body text."""
    blocks: list[tuple[int, str, str]] = []
    buf: list[str] = []
    start = 1
    current = ""

    def flush() -> None:
        nonlocal buf
        if buf:
            blocks.append((start, "\n".join(buf).strip(), current))
            buf = []

    for i, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        heading = HEADING_RE.match(stripped)
        if heading:
            flush()
            current = match_section(heading.group(2), sections)
            continue
        plain = exact_section(stripped, sections) if stripped and not stripped.startswith("#") else ""
        if plain:
            flush()
            current = plain
            continue
        if stripped:
            if not buf:
                start = i
            buf.append(line)
        else:
            flush()
    flush()
    return blocks


def parse_bib(text: str) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for match in re.finditer(r"@\w+\s*\{", text):
        start = match.start()
        open_at = text.find("{", start)
        depth = 0
        end = len(text)
        for i in range(open_at, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        raw = text[start:end]
        head = re.match(r"@\w+\s*\{\s*([^,]+),", raw)
        if not head:
            continue
        key = head.group(1).strip()
        body = raw[head.end():-1] if raw.endswith("}") else raw[head.end():]
        am = re.search(r"author\s*=\s*[{\"](.+?)[}\"]", body, re.I | re.S)
        ym = re.search(r"(?:year|date)\s*=\s*[{\"]?\s*((?:19|20)\d{2})", body, re.I)
        author = am.group(1).replace("\n", " ").strip() if am else ""
        year = ym.group(1) if ym else ""
        names: list[str] = []
        for person in re.split(r"\s+and\s+", author):
            person = person.strip()
            if not person:
                continue
            names.append(person.split(",")[0].strip() if "," in person else (person.split()[-1] if person.split() else ""))
        entries.append({"key": key, "author": author, "year": year, "names": names, "raw": raw.strip()})
    return entries


def cite_ok(text: str, bibs: list[dict[str, str]]) -> tuple[bool, str]:
    keys = {entry["key"] for entry in bibs}
    refs: list[tuple[str, str]] = []
    for group in PAREN_RE.findall(text):
        for part in re.split(r"[;；]", group):
            match = PAREN_ITEM_RE.search(part.strip())
            if match:
                refs.append((match.group(1), match.group(2)))
    refs.extend(NARRATIVE_RE.findall(text))
    for key_list in LATEX_CITE_RE.findall(text):
        for key in key_list.split(","):
            key = key.strip()
            if key and key not in keys:
                return False, key
    for name, year in refs:
        if any(name in (entry["names"] or []) and entry["year"] == year for entry in bibs):
            continue
        return False, f"{name} {year}"
    return True, ""


def has_unit(sentence: str, token: str) -> bool:
    for match in NUM_RE.finditer(sentence):
        if match.group(0) != token:
            continue
        start, end = match.start(), match.end()
        window = sentence[max(0, start - 16) : end + 20]
        if UNIT_RE.search(window):
            return True
        if LABEL_RE.search(sentence[max(0, start - 14) : start]):
            return True
        if re.match(r"\s*:\s*\d", sentence[end:]) or re.search(r"\d\s*:\s*$", sentence[:start]):
            return True
    return False


def csv_rows(path: Path, input_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    text = read_text(path)
    sample = text.splitlines()[0] if text.splitlines() else ""
    counts = {sep: sample.count(sep) for sep in (",", ";", "\t")}
    delimiter = max(counts, key=lambda sep: counts[sep]) if max(counts.values()) else ","
    rows = list(csv.DictReader(text.splitlines(), delimiter=delimiter))
    if not rows:
        return [], []
    id_col = next(iter(rows[0]))
    grouped: dict[tuple[str, str], list[dict[str, str]]] = {}
    spans = []
    for i, row in enumerate(rows, 2):
        locator = rel_locator(input_dir, path, i)
        spans.append({"kind": "table_row", "section_hint": "Results", "locator": locator, "text": json.dumps(row, ensure_ascii=False), "row": row, "path": str(path)})
        ident = (row.get(id_col) or "").strip()
        for col, value in row.items():
            if col == id_col or value is None:
                continue
            value = str(value).strip()
            if not NUM_RE.fullmatch(value):
                continue
            grouped.setdefault((ident, col), []).append({"value": value, "locator": locator})
    conflicts = []
    for (ident, col), items in grouped.items():
        values = sorted({item["value"] for item in items})
        if len(values) > 1:
            conflicts.append({"id": ident, "column": col, "items": items, "values": values})
    return spans, conflicts


def build(input_dir: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    gaps: list[str] = []
    exceptions: list[str] = []
    try:
        case, case_path = load_case(input_dir)
    except Exception as exc:
        case, case_path = {}, ""
        gaps.append(f"case.json could not be read ({exc})")
        exceptions.append(f"case.json was not read ({exc})")
    task_path = input_dir / "task.md"
    try:
        task = read_text(task_path) if task_path.is_file() and not task_path.is_symlink() else ""
    except Exception as exc:
        task = ""
        exceptions.append(f"task.md was not read ({exc})")
    sections = required_sections(case, task)
    if not case and not exceptions:
        gaps.append("case.json is missing")
    if not task:
        gaps.append("task.md is missing or empty")

    bibs: list[dict[str, str]] = []
    source_sentences: list[str] = []
    spans: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    sources: list[str] = []
    if case_path:
        sources.append(case_path)
    if task_path.is_file():
        sources.append(str(task_path))

    draft_path = ""
    for path in material_paths(case, input_dir):
        sources.append(str(path))
        if path.name.lower() in {"draft.md", "draft.txt"}:
            draft_path = str(path)
        try:
            text, kind = file_text(path)
        except Exception as exc:
            gaps.append(f"{path.name}: {exc}")
            exceptions.append(f"{path.name} was not read ({exc})")
            continue
        if kind == "pdf":
            exceptions.append(f"{path.name} text is from pdftotext; no pre-extracted answer layer was used")
        if path.suffix.lower() == ".bib" or text.lstrip().startswith("@"):
            bibs.extend(parse_bib(text))
            spans.append({"kind": "bibliography", "section_hint": "References", "locator": rel_locator(input_dir, path, 1), "text": text.strip(), "path": str(path)})
            continue
        if path.suffix.lower() == ".csv":
            rows, found = csv_rows(path, input_dir)
            spans.extend(rows)
            conflicts.extend(found)
            continue
        for line_no, block, section_hint in section_blocks(text, sections):
            if path.name.lower() not in {"draft.md", "draft.txt"}:
                source_sentences.append(block)
            spans.append(
                {
                    "kind": "prose",
                    "section_hint": section_hint,
                    "locator": rel_locator(input_dir, path, line_no),
                    "text": block,
                    "path": str(path),
                    "from_draft": str(path) == draft_path,
                }
            )

    conflict_values = {item["value"] for conf in conflicts for item in conf["items"]}
    measurement_values = set(conflict_values)
    for span in spans:
        if span["kind"] == "table_row":
            for value in span["row"].values():
                if NUM_RE.fullmatch(str(value).strip()):
                    measurement_values.add(str(value).strip())
        elif span["kind"] == "prose" and not span.get("from_draft"):
            for token in numbers(span["text"]):
                if not is_year(token) and has_unit(span["text"], token):
                    measurement_values.add(token)

    def conflict_hit(text: str) -> str:
        for conf in conflicts:
            bits = [bit for bit in re.split(r"[_\W]+", conf["column"]) if len(bit) >= 3]
            for item in conf["items"]:
                if item["value"] not in numbers(text):
                    continue
                if (conf["id"] and conf["id"] in text) or any(bit.lower() in text.lower() for bit in bits):
                    return f"{conf['id']} {conf['column']}"
        return ""

    ledger: list[dict[str, Any]] = []

    def decide(span: dict[str, Any]) -> None:
        text = span["text"]
        if span["kind"] == "bibliography":
            span["action"] = "admit"
            span["reason"] = "bibliography copied verbatim"
            ledger.append({"action": "admit", "reason": span["reason"], "locator": span["locator"]})
            return
        if span["kind"] == "table_row":
            span["action"] = "admit"
            span["reason"] = "table cell transcribed; no statistic computed"
            ledger.append({"action": "admit", "reason": span["reason"], "locator": span["locator"]})
            return
        hit = conflict_hit(text)
        if hit:
            span["action"] = "hold"
            span["reason"] = f"value is in an unresolved conflict ({hit})"
            ledger.append({"action": "hold", "reason": span["reason"], "locator": span["locator"], "text": text})
            return
        ok, who = cite_ok(text, bibs)
        if not ok:
            span["action"] = "hold"
            span["reason"] = f"citation {who} is not in the local bibliography"
            ledger.append({"action": "hold", "reason": span["reason"], "locator": span["locator"], "text": text})
            return
        bare = [token for token in numbers(text) if not is_year(token) and not has_unit(text, token) and token not in measurement_values]
        if bare:
            span["action"] = "hold"
            span["reason"] = "number has no unit and is not a sourced measurement: " + ", ".join(bare)
            ledger.append({"action": "hold", "reason": span["reason"], "locator": span["locator"], "text": text})
            return
        if span.get("from_draft"):
            unknown = [token for token in numbers(text) if not is_year(token) and token not in measurement_values]
            if unknown:
                span["action"] = "hold"
                span["reason"] = "draft number is not in the sources: " + ", ".join(unknown)
                ledger.append({"action": "hold", "reason": span["reason"], "locator": span["locator"], "text": text})
                return
            if CAUSAL_RE.search(text) and text not in source_sentences:
                span["action"] = "hold"
                span["reason"] = "draft adds a causal claim that is not a source sentence"
                ledger.append({"action": "hold", "reason": span["reason"], "locator": span["locator"], "text": text})
                return
            span["action"] = "admit"
            span["reason"] = "draft sentence kept; its numbers are sourced"
        else:
            span["action"] = "admit"
            span["reason"] = "source span admitted verbatim"
        ledger.append({"action": "admit", "reason": span["reason"], "locator": span["locator"]})

    for span in spans:
        decide(span)

    by_section: dict[str, list[dict[str, Any]]] = {sec: [] for sec in sections}
    leftovers: list[dict[str, Any]] = []
    for span in spans:
        if span.get("action") != "admit" or span["kind"] == "table_row":
            continue
        sec = span.get("section_hint") or ""
        if sec in by_section:
            by_section[sec].append(span)
        else:
            leftovers.append(span)

    lines = [
        f"# Manuscript ({case_id_of(case)})",
        "",
    ]
    present, missing = [], []
    for sec in sections:
        lines.extend([f"## {sec}", ""])
        kept = by_section[sec]
        table_here = sec == match_section("Results", sections) or norm(sec) in {"results", "结果"}
        if table_here:
            rows = [span for span in spans if span["kind"] == "table_row"]
            if rows:
                groups: list[tuple[str, list[dict[str, Any]]]] = []
                for span in rows:
                    for path_key, group in groups:
                        if path_key == span["path"]:
                            group.append(span)
                            break
                    else:
                        groups.append((span["path"], [span]))
                for _, group in groups:
                    header: list[str] = []
                    for span in group:
                        for col in span["row"]:
                            if col not in header:
                                header.append(col)
                    lines.append("| " + " | ".join(header) + " |")
                    lines.append("| " + " | ".join("---" for _ in header) + " |")
                    for span in group:
                        lines.append("| " + " | ".join(str(span["row"].get(col, "")) for col in header) + " |")
                    lines.append("")
                    for span in group:
                        lines.append(f"<!-- source: {span['locator']} -->")
                    lines.append("")
            for conf in conflicts:
                quoted = "; ".join(f"{item['value']} ({item['locator']})" for item in conf["items"])
                lines.append(f"[CONFLICT] {conf['id']} {conf['column']}: {quoted}. Neither value was selected.")
                lines.append("")
        if kept:
            for span in kept:
                lines.append(f"<!-- source: {span['locator']} -->")
                lines.append(span["text"])
                lines.append("")
            present.append(sec)
        elif table_here and any(span["kind"] == "table_row" for span in spans):
            present.append(sec)
        else:
            missing.append(sec)
            lines.append("[MISSING] No admitted source span for this required section. Human confirmation needed.")
            lines.append("")
    if leftovers:
        lines.extend(["## Notes", ""])
        for span in leftovers:
            lines.append(f"<!-- source: {span['locator']} -->")
            lines.append(span["text"])
            lines.append("")
        gaps.append("some admitted spans matched no required section and were left in Notes")

    manuscript = "\n".join(lines).rstrip() + "\n"
    manuscript_path = output / "manuscript.md"
    manuscript_path.write_text(manuscript, encoding="utf-8")
    (output / "admission_ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    holds = [row for row in ledger if row["action"] == "hold"]
    limits = list(gaps)
    if missing:
        limits.append("missing sections: " + ", ".join(missing))
    if conflicts:
        limits.append(f"{len(conflicts)} conflicting measurement(s) left unresolved")
    if holds:
        limits.append(f"{len(holds)} span(s) held out of the manuscript")
    status = "partial" if limits or not present else "success"
    if not spans:
        status = "partial"
        limits.append("no source span was read")
    case_id = case_id_of(case)
    uncertainty = [{"type": "held", "detail": f"{row['locator']}: {row['reason']}"} for row in holds]
    uncertainty.extend({"type": "material_gap", "detail": gap} for gap in gaps)
    uncertainty.extend({"type": "conflict", "detail": f"{conf['id']} {conf['column']} = {conf['values']}"} for conf in conflicts)
    change_records = [
        {"action": row["action"], "reason": row["reason"], "locator": row["locator"]}
        for row in ledger
    ]
    facts = [
        {"locator": span["locator"], "text": span["text"][:240], "reason": span.get("reason")}
        for span in spans
        if span.get("action") == "admit"
    ]
    target = {
        "path": "manuscript.md",
        "format": str(case.get("format") or "markdown"),
        "sections_present": present,
        "sections_missing": missing,
    }
    boundary = {"human_confirmation": [row["reason"] for row in holds], "material_gaps": gaps, "exceptions": exceptions, "conflicts": conflicts}
    filled = {
        "case_id": case_id,
        "target_product": target,
        "deliverable": target,
        "fact_source_map": facts,
        "preserved_facts": facts,
        "evidence_map": [{"locator": span["locator"], "section": span.get("section_hint") or ""} for span in spans if span.get("action") == "admit"],
        "version_boundary": boundary,
        "change_log": change_records,
        "change_records": change_records,
        "status": status,
        "outcome": status,
        "uncertainty": uncertainty,
        "sources": sources,
    }
    contract = prefill(case.get("output_contract"), filled)
    result = {
        "case_id": case_id,
        "output_contract": contract,
        "status": status,
        "outcome": status,
        "status_reason": "Admission gate wrote an editable draft. Held spans and conflicts stay out of the chosen wording.",
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits,
        "target_product": target,
        "fact_source_map": facts,
        "version_boundary": boundary,
    }
    for key, value in contract.items():
        result.setdefault(key, value)
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def prefill(raw: Any, filled: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict) or not raw:
        keys = list(filled)
    elif isinstance(raw.get("fields"), list):
        keys = [str(x) for x in raw["fields"]]
    elif isinstance(raw.get("required"), list):
        keys = [str(x) for x in raw["required"]]
    else:
        keys = [str(k) for k in raw.keys()]
    out: dict[str, Any] = {}
    for key in keys:
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
        else:
            out[key] = filled.get(key, "")
    return out


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Admit sourced spans into a manuscript")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = build(Path(args.input), Path(args.work), Path(args.output))
    print(result["status"], result["case_id"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
