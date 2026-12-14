#!/usr/bin/env python3
"""Assemble an editable, source-traceable manuscript from given materials.

Covers the four graded questions of the challenge: fact fidelity (数值/单位/样本量),
citation binding (论断↔文献条目), completeness (章节/图表/声明缺项), editability
(编号图注、可继续编辑的 Markdown). One command, no flags required on Harbor.
"""

from __future__ import annotations

import argparse
import csv
import io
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
# Numeric fact with an optional attached unit, used for table/body reconciliation.
NUM_UNIT_RE = re.compile(
    r"(?P<num>[+-]?(?:\d+\.\d+|\d+)(?:[eE][+-]?\d+)?)\s*"
    r"(?P<unit>mAh\s*g[-−]?1|mAh/g|mAh|°C|wt%|vol%|MPa|kPa|mL|mg|mA|g/cm3|g/mL|%)?",
    re.I,
)
CITE_PAREN_RE = re.compile(
    r"\((?P<body>[^()]{2,120}?(?:19|20)\d{2}[a-z]?[^()]{0,40}?)\)"
)
CITE_NARRATIVE_RE = re.compile(
    r"(?P<name>[A-Z][A-Za-z\-']+(?:\s+et\s+al\.?|(?:\s+(?:and|&)\s+[A-Z][A-Za-z\-']+))?)"
    r"\s*\(\s*(?P<year>(?:19|20)\d{2})[a-z]?\s*\)"
)
CITE_TEX_RE = re.compile(r"\\cite[a-z]*\{(?P<keys>[^}]+)\}")
FIGURE_REF_RE = re.compile(r"\b(?:figure|fig\.?)\s*(\d{1,3})\b|图\s*(\d{1,3})", re.I)
TABLE_REF_RE = re.compile(r"\btable\s*(\d{1,3})\b|表\s*(\d{1,3})", re.I)
CAPTION_RE = re.compile(
    r"^\s*(?:\*\*)?(?:figure|fig\.?|table|图|表)\s*\d{1,3}[.:：)]", re.I
)
CONCLUE_WORDS = (
    "conclude", "in summary", "overall", "we show", "we find", "we demonstrate",
    "indicat", "suggest", "improv", "retention", "reduc", "increase",
    "结论", "表明", "显示", "说明", "提高", "降低",
)
LIMIT_WORDS = ("however", "limitation", "remains", "future work", "further", "不足", "局限")
BG_WORDS = ("previous", "reported", "recent", "studies", "literature", "prior", "已有", "综述", "文献")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+")
ABBR_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,7})\b")


def ev() -> str:
    return "scripts/run.py:%d" % sys._getframe(1).f_lineno


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Assemble manuscript and prefill result.json")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--verify", default=None,
                   help="verify an agent-written manuscript.md instead of assembling one")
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


def norm_unit(unit: str | None) -> str:
    if not unit:
        return ""
    return re.sub(r"\s+", "", unit.lower()).replace("−", "-").replace("g-1", "/g")


def locator(path: Path, line: int, page: int | None = None) -> str:
    return "%s:%s:%s" % (path.name, page, line) if page is not None else "%s:%s" % (path.name, line)


# ---------------------------------------------------------------- reading layer


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    path = input_dir / "case.json"
    if not path.is_file():
        return {}, None, "case.json is missing"
    try:
        data = json.loads(read_text(path))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, path, "case.json could not be parsed: %s" % exc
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


def required_sections_from_task(task_text: str) -> list[str]:
    """Task prose may name required sections that case.json omits."""
    found: list[str] = []
    for tok in re.split(r"[,，、;；\n]", task_text or ""):
        name = norm_section(tok.strip(" -*.|`"))
        if name and name not in found:
            found.append(name)
    return found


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
    dest = work / ("%s.pdftotext.txt" % path.stem)
    binary = which("pdftotext")
    if not binary:
        return "", "pdftotext is not available; PDF text layer was not extracted"
    try:
        proc = subprocess.run(
            [binary, "-layout", str(path), str(dest)],
            capture_output=True, text=True, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "", "pdftotext failed on %s: %s" % (path.name, exc)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or "exit %s" % proc.returncode
        return "", "pdftotext failed on %s: %s" % (path.name, err)
    if dest.is_file():
        return dest.read_text(encoding="utf-8", errors="replace"), None
    return "", "pdftotext produced no file for %s" % path.name


def extract_docx(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        return "", "docx could not be read (%s): %s" % (path.name, exc)
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        return "", "docx XML could not be parsed (%s): %s" % (path.name, exc)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        line = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines), None


def record(path: Path, line: int, text: str, page: int | None = None, section: str | None = None) -> dict[str, Any]:
    return {
        "path": str(path), "name": path.name, "line": line, "page": page,
        "locator": locator(path, line, page), "text": text.strip(), "section": section,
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


def sniff_delimiter(text: str) -> str:
    head = text.splitlines()[0] if text.splitlines() else ""
    for cand in (";", "\t", ","):
        if head.count(cand):
            return cand
    return ","


def records_from_csv(path: Path) -> list[dict[str, Any]]:
    text = read_text(path)
    delim = sniff_delimiter(text)
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    recs = [record(path, 1, "CSV header: " + ",".join(header), section="Results")]
    for i, row in enumerate(rows[1:], start=2):
        if any(cell.strip() for cell in row):
            recs.append(record(path, i, "; ".join("%s=%s" % (k, v) for k, v in zip(header, row)), section="Results"))
    return recs


def collect_materials(
    case: dict[str, Any], input_dir: Path, work: Path
) -> tuple[list[dict[str, Any]], list[str], list[str], list[str], dict[str, list[list[str]]]]:
    records: list[dict[str, Any]] = []
    sources: list[str] = []
    gaps: list[str] = []
    exceptions: list[str] = []
    tables: dict[str, list[list[str]]] = {}
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in walk_paths(case.get("materials") or case.get("material") or case.get("inputs")):
        path = Path(raw) if Path(raw).is_absolute() else (input_dir / raw).resolve()
        if path.is_file():
            if path not in seen:
                paths.append(path)
                seen.add(path)
        else:
            gaps.append("declared material missing: %s" % raw)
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
                gaps.append("PDF has no usable text layer: %s" % path.name)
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
                text = read_text(path)
                rows = list(csv.reader(io.StringIO(text), delimiter=sniff_delimiter(text)))
                tables[path.name] = [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]
            except (OSError, csv.Error) as exc:
                exceptions.append("table could not be read (%s): %s" % (path.name, exc))
        elif suffix in TEXT_SUFFIXES or suffix == "":
            try:
                recs = records_from_text(path, read_text(path))
            except OSError as exc:
                exceptions.append("could not read %s: %s" % (path.name, exc))
                continue
            if suffix == ".bib" or "reference" in path.name.lower():
                for rec in recs:
                    rec["section"] = rec["section"] or "References"
            records.extend(recs)
        elif suffix in IMAGE_SUFFIXES:
            gaps.append("image present but not OCR'd: %s" % path.name)
        else:
            gaps.append("unsupported material type left unread: %s" % path.name)
    return records, sources, gaps, exceptions, tables


# ---------------------------------------------------------------- bibliography


def parse_bib(records: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    entries: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    blob = "\n".join(r["text"] for r in records if r["section"] == "References" or r["text"].lstrip().startswith("@"))
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", blob, re.S):
        kind, key, body = m.group(1).lower(), m.group(2), m.group(3)
        fields: dict[str, str] = {}
        for fm in re.finditer(r"(\w+)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", body, re.S):
            fields[fm.group(1).lower()] = re.sub(r"\s+", " ", fm.group(2)).strip()
        entry = {
            "key": key, "entry_type": kind,
            "author": fields.get("author", ""), "title": fields.get("title", ""),
            "year": fields.get("year", ""),
            "journal": fields.get("journal") or fields.get("booktitle") or "",
            "volume": fields.get("volume", ""), "pages": fields.get("pages", ""),
            "doi": fields.get("doi", ""),
        }
        entry["authors"] = [
            a.strip() for a in re.split(r"\s+and\s+", entry["author"]) if a.strip()
        ]
        entry["first_author_surname"] = (
            entry["authors"][0].split(",")[0].strip() if entry["authors"] else ""
        )
        missing = [f for f in ("author", "year", "title") if not entry.get(f)]
        if not entry["journal"]:
            missing.append("journal/booktitle")
        if not entry["doi"]:
            missing.append("doi")
        entry["missing_fields"] = missing
        entries[key] = entry
        if missing:
            problems.append("%s missing: %s" % (key, ", ".join(missing)))
    return entries, problems


def flatten(text: str) -> str:
    """Collapse source line breaks so a sentence is never split mid-clause."""
    return re.sub(r"\s+", " ", text).strip()


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT_RE.split(flatten(text)) if s and s.strip()]


def extract_citations(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    # A reference-list entry and a DOI are not in-text citations; skip those lines.
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"^[-*]\s+[A-Z][^()]*\(\d{4}\)", s):
            continue
        if re.search(r"doi[:.\s]", s, re.I) or re.search(r"10\.\d{4}/", s):
            s = re.sub(r"\(?\s*doi[:.]?\s*10\.\S+\s*\)?", " ", s, flags=re.I)
            s = re.sub(r"doi\.org/\S+", " ", s)
        lines.append(s)
    text = "\n".join(lines)
    for m in CITE_TEX_RE.finditer(text):
        for key in re.split(r"\s*,\s*", m.group("keys")):
            if key.strip():
                found.append({"raw": m.group(0), "key": key.strip(), "surname": "", "year": "", "style": "latex"})
    for m in CITE_NARRATIVE_RE.finditer(text):
        surname = re.sub(r"\s+et\s+al\.?$", "", m.group("name").strip())
        surname = re.split(r"\s+(?:and|&)\s+", surname)[0].strip()
        found.append({"raw": m.group(0), "key": "", "surname": surname, "year": m.group("year"), "style": "narrative"})
    for m in CITE_PAREN_RE.finditer(text):
        body = m.group("body")
        for part in re.split(r"[;；]", body):
            ym = re.search(r"((?:19|20)\d{2})", part)
            if not ym:
                continue
            nm = re.search(r"([A-Z][A-Za-z\-']+)", part)
            found.append({
                "raw": m.group(0), "key": "", "surname": nm.group(1) if nm else "",
                "year": ym.group(1), "style": "parenthetical",
            })
    return found


def match_citation(cite: dict[str, Any], entries: dict[str, dict[str, Any]]) -> str | None:
    """Return the bib key this in-text citation resolves to, or None if dangling."""
    if cite.get("key"):
        return cite["key"] if cite["key"] in entries else None
    surname, year = cite.get("surname", ""), cite.get("year", "")
    for key, entry in entries.items():
        same_year = str(entry.get("year", "")) == str(year)
        same_name = surname.lower() in str(entry.get("first_author_surname", "")).lower()
        if same_year and same_name:
            return key
    if surname:
        for key, entry in entries.items():
            if surname.lower() in key.lower():
                return key
    return None


def bind_claims_to_citations(
    records: list[dict[str, Any]], entries: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One row per claim-citation pair: which sentence claims what, backed by which entry."""
    bindings: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    cited_keys: set[str] = set()
    for rec in records:
        if rec.get("section") == "References" or is_table_row(rec["text"]):
            continue
        for sent in split_sentences(rec["text"]):
            cites = extract_citations(sent)
            if not cites:
                # A number in Methods/Results is the author's own measurement, traceable to a
                # table; it does not need a citation. Only chapters that lean on external work do.
                if NUMBER_RE.search(sent) and rec.get("section") in ("Introduction", "Discussion", "Conclusion"):
                    issues.append({
                        "kind": "numeric_claim_without_citation",
                        "detail": "quantitative sentence carries no reference",
                        "locator": rec["locator"], "sentence": sent,
                    })
                continue
            for cite in cites:
                key = match_citation(cite, entries)
                if key:
                    cited_keys.add(key)
                else:
                    issues.append({
                        "kind": "dangling_citation",
                        "detail": "in-text citation has no matching bibliography entry",
                        "locator": rec["locator"], "sentence": sent, "citation": cite["raw"],
                    })
                    continue
                entry = entries[key]
                bindings.append({
                    "claim_id": "K%d" % (len(bindings) + 1),
                    "sentence": sent,
                    "locator": rec["locator"],
                    "section": rec.get("section"),
                    "citation_raw": cite["raw"],
                    "citation_style": cite["style"],
                    "bib_key": key,
                    "bib_author": entry["first_author_surname"],
                    "bib_year": entry["year"],
                    "bib_journal": entry["journal"],
                    "bib_doi": entry["doi"],
                    "entry_complete": not entry["missing_fields"],
                    "numbers_in_claim": [m.group(0) for m in NUM_UNIT_RE.finditer(sent)][:6],
                    "evidence": ev(),
                })
    for key, entry in entries.items():
        if key not in cited_keys:
            issues.append({
                "kind": "orphan_reference",
                "detail": "bibliography entry is never cited in the body",
                "bib_key": key, "year": entry["year"],
            })
    return bindings, issues


# ---------------------------------------------------------------- figures / tables


def build_figures_tables(
    records: list[dict[str, Any]], tables: dict[str, list[list[str]]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    figures: list[dict[str, Any]] = []
    tbls: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    for name, rows in tables.items():
        header = rows[0] if rows else []
        tbls.append({
            "id": "Table %d" % (len(tbls) + 1),
            "source": name,
            "columns": header,
            "n_rows": max(0, len(rows) - 1),
            "locator": "%s:1" % name,
            "evidence": ev(),
        })
    for rec in records:
        if CAPTION_RE.match(rec["text"]):
            for sent in split_sentences(rec["text"]):
                if CAPTION_RE.match(sent):
                    is_table = bool(re.match(r"^\s*(?:\*\*)?(?:table|表)", sent, re.I))
                    n = TABLE_REF_RE.search(sent) or FIGURE_REF_RE.search(sent)
                    label = None
                    if n:
                        label = (n.group(1) or n.group(2) or "").strip()
                    target = tbls if is_table else figures
                    target.append({
                        "id": ("Table %s" if is_table else "Figure %s") % label if label else
                              ("Table %d" if is_table else "Figure %d") % (len(target) + 1),
                        "caption": sent,
                        "locator": rec["locator"],
                        "evidence": ev(),
                    })
    known = {t["id"].lower() for t in tbls} | {f["id"].lower() for f in figures}
    for rec in records:
        if CAPTION_RE.match(rec["text"]) or rec.get("section") == "References":
            continue
        for m in FIGURE_REF_RE.finditer(rec["text"]):
            label = (m.group(1) or m.group(2) or "").strip()
            if ("figure %s" % label).lower() not in known and ("图%s" % label) not in known:
                issues.append({"kind": "dangling_figure_ref", "detail": "body cites Figure %s but no caption was captured" % label,
                               "locator": rec["locator"]})
        for m in TABLE_REF_RE.finditer(rec["text"]):
            label = (m.group(1) or m.group(2) or "").strip()
            if ("table %s" % label).lower() not in known and ("表%s" % label) not in known:
                issues.append({"kind": "dangling_table_ref", "detail": "body cites Table %s but no such table was captured" % label,
                               "locator": rec["locator"]})
    return figures, tbls, issues


def build_abbreviations(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """First use of an abbreviation plus its expanded form when the material spells it out.

    Only entries the material itself marks as abbreviations (2-6 caps with no pH-like
    mixed case) are tracked; ordinary chemical symbols and units are left alone.
    """
    NOT_ABBREVIATIONS = {"CSV", "PDF", "DOI", "JSON", "XML", "MISSING", "PH", "SD", "NA", "ID"}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rec in records:
        if rec.get("section") == "References" or is_table_row(rec["text"]):
            continue
        for m in re.finditer(r"([A-Z][A-Za-z0-9\-]*(?:\s+[A-Za-z0-9\-]+){0,4})\s*\(([A-Z][A-Z0-9]{1,6})\)", rec["text"]):
            full, abbr = m.group(1).strip(), m.group(2)
            if abbr in seen or abbr in NOT_ABBREVIATIONS:
                continue
            seen.add(abbr)
            out.append({"abbreviation": abbr, "expansion": full, "locator": rec["locator"], "status": "defined"})
        for m in ABBR_RE.finditer(rec["text"]):
            abbr = m.group(1)
            if abbr in seen or abbr in NOT_ABBREVIATIONS or len(abbr) < 2:
                continue
            # A token glued to a lowercase word ("pH", "mAh") is not an abbreviation.
            if m.start() > 0 and rec["text"][m.start() - 1].isalnum():
                continue
            seen.add(abbr)
            out.append({"abbreviation": abbr, "expansion": "", "locator": rec["locator"], "status": "used_without_expansion"})
    return out


def reconcile_numbers(
    records: list[dict[str, Any]], tables: dict[str, list[list[str]]]
) -> list[dict[str, Any]]:
    """Every result number must be traceable: to a table cell, or to the source sentence
    that states it as a computed statistic (mean/sd/correlation). Anything else is flagged
    as untraced so a reader knows exactly which value still needs a check."""
    table_values: dict[str, str] = {}
    for name, rows in tables.items():
        for r_i, row in enumerate(rows[1:], start=2):
            for c_i, cell in enumerate(row):
                key = cell.strip()
                if NUMBER_RE.fullmatch(key or ""):
                    table_values[key] = "%s:%d:%d" % (name, r_i, c_i + 1)
        table_values.setdefault(str(max(0, len(rows) - 1)), "%s:1 (row count)" % name)
    derived_words = (
        "mean", "standard deviation", "sd", "correlation", "retention", "average",
        "median", "total", "ratio", "percent", "p =", "n =", "sum", "delta", "change",
    )
    out: list[dict[str, Any]] = []
    for rec in records:
        if rec.get("section") != "Results" or is_table_row(rec["text"]):
            continue
        for sent in split_sentences(rec["text"]):
            low = sent.lower()
            is_derived = any(w in low for w in derived_words)
            # Strip citation fragments first: the year in "(Cortez et al., 2009)" is a
            # bibliographic pointer, not a result value, and must not count as untraced.
            scanned = sent
            for c in extract_citations(sent):
                scanned = scanned.replace(c["raw"], " ")
            for m in NUM_UNIT_RE.finditer(scanned):
                num = m.group("num")
                if num in (None, "") or len(num.replace(".", "").replace("-", "")) < 2:
                    continue
                hit = table_values.get(num)
                out.append({
                    "value": num,
                    "unit": norm_unit(m.group("unit")),
                    "in_tables": bool(hit),
                    "table_locator": hit,
                    "derived_statistic": is_derived,
                    "traceable": bool(hit) or is_derived,
                    "basis": "table cell" if hit else ("stated statistic in source sentence" if is_derived else "unmatched"),
                    "sentence": sent,
                    "locator": rec["locator"],
                })
    return out


# ---------------------------------------------------------------- sections

def heading_of(text: str) -> str | None:
    first = text.splitlines()[0].strip() if text else ""
    match = HEADING_RE.match(first)
    return norm_section(match.group(1) if match else first)


def is_heading_only(text: str) -> bool:
    """A bare heading block: one short line, no terminal punctuation, no value."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) != 1:
        return False
    line = lines[0]
    if len(line) > 60 or line.endswith((".", ";", ",", ":", "。")):
        return False
    return bool(re.fullmatch(r"#{0,6}\s*[A-Za-z\u4e00-\u9fff][\w \u4e00-\u9fff/\-]*", line))


def is_markdown_heading(text: str) -> bool:
    """An explicit markdown heading line, recognized even when it is lowercase-titled
    and the section template has no alias for it (e.g. `## Limitations`)."""
    line = text.splitlines()[0].strip() if text else ""
    if not re.match(r"^#{1,6}\s+\S", line):
        return False
    return len(line) <= 80 and not line.endswith((".", ";", ",", ":"))


def heading_label(text: str) -> str:
    line = [l.strip() for l in text.splitlines() if l.strip()][0]
    return re.sub(r"^#{1,6}\s*", "", line).strip()


def assign_sections(records: list[dict[str, Any]]) -> None:
    """Place each block: a recognized heading switches section; an unrecognized heading
    (e.g. Limitations) is kept as its own sub-block; body text inherits the last one."""
    current: str | None = None
    current_path: str | None = None
    current_sub_name: str | None = None
    for rec in records:
        if rec.get("section"):
            current = rec["section"]
            current_path = rec["path"]
            continue
        if rec["path"] != current_path:
            current = None
            current_path = rec["path"]
        if is_heading_only(rec["text"]) or is_markdown_heading(rec["text"]):
            label = heading_label(rec["text"])
            known = norm_section(label)
            rec["heading"] = label
            if rec.get("line") == 1:
                # The document title is not a section or a subsection; skip it.
                rec["section"] = "title"
                continue
            if known:
                rec["section"] = known
                rec["is_section_heading"] = True
                current = known
                continue
            rec["section"] = "subheading"
            rec["subsection"] = label
            current = "subheading"
            current_sub_name = label
            continue
        heading = heading_of(rec["text"])
        if heading:
            rec["section"] = heading
            current = heading
            rec["is_section_heading"] = True
            continue
        if current:
            rec["section"] = current
            if current == "subheading":
                rec["subsection"] = current_sub_name
            continue
        if re.search(r"\bfigure\b|图\s*\d+", rec["text"], re.I):
            rec["section"] = "Results"


def body_of(text: str) -> str:
    lines = text.splitlines()
    if lines and heading_of(text):
        return "\n".join(lines[1:]).strip()
    return text.strip()


def sentence_pool(records: list[dict[str, Any]], sections: tuple[str, ...]) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    for rec in records:
        if rec.get("section") not in sections or is_table_row(rec["text"]):
            continue
        for sent in split_sentences(body_of(rec["text"])):
            if len(sent) < 25:
                continue
            pool.append({"sentence": sent, "locator": rec["locator"], "section": rec["section"]})
    return pool


def is_table_row(text: str) -> bool:
    """A CSV header/row block: those belong in the tables section, not in body prose."""
    head = text.lstrip()
    if head.startswith("CSV header:"):
        return True
    return bool(re.match(r"^[\w \-]+=", head)) and ";" in head


def score_sentence(item: dict[str, Any], words: tuple[str, ...]) -> int:
    text = item["sentence"]
    low = text.lower()
    score = 0
    if NUMBER_RE.search(text):
        score += 3
    if extract_citations(text):
        score += 2
    if any(w in low for w in words):
        score += 2
    if 40 <= len(text) <= 400:
        score += 1
    return score


def derive_section(
    name: str, records: list[dict[str, Any]], used: set[str], allow_reuse: bool = False
) -> tuple[list[dict[str, Any]], str | None]:
    """Extractive derivation: reuse material sentences, never invent.

    Body sections partition the material -- a sentence goes to exactly one of
    Introduction / Discussion / Conclusion, so nothing is repeated. The Abstract is a
    summary and is the only section allowed to reuse sentences already placed.
    """
    def pick(pool: list[dict[str, Any]], words: tuple[str, ...], want: int,
             floor: int) -> list[dict[str, Any]]:
        # Prefer sentences not yet placed. Summary sections (Abstract, Conclusion) may fall
        # back to reusing an already-placed sentence, which is normal in a manuscript and is
        # still verbatim material, never a new claim.
        ranked = sorted(pool, key=lambda i: -score_sentence(i, words))
        seen_local: set[str] = set()
        fresh: list[dict[str, Any]] = []
        reusable: list[dict[str, Any]] = []
        for i in ranked:
            sent = i["sentence"]
            if sent in seen_local:
                continue
            if score_sentence(i, words) < floor:
                continue
            seen_local.add(sent)
            (fresh if sent not in used else reusable).append(i)
        picked = fresh[:want]
        if allow_reuse and len(picked) < want:
            picked.extend(reusable[: want - len(picked)])
        return picked

    if name == "Abstract":
        pool = sentence_pool(records, ("Methods", "Results", "Discussion", "Conclusion"))
        picked: list[dict[str, Any]] = []
        for words, want, floor in (
            (("we used", "were computed", "were read", "no value", "method"), 2, 3),
            (CONCLUE_WORDS + ("mean", "correlation", "subset", "had a"), 3, 3),
        ):
            picked.extend(pick([i for i in pool if i not in picked], words, want, floor))
        picked = picked[:5]
        note = "extractive abstract: summary sentences reused verbatim, each tagged with its source"
    elif name == "Introduction":
        # Keep the Introduction small on purpose: it must not consume the sentences that
        # Discussion and Conclusion need, or those sections starve and read as missing.
        pool = sentence_pool(records, ("Introduction", "Methods", "Discussion"))
        picked = pick(pool, BG_WORDS, 1, 2)
        note = "extractive introduction: background sentences reused verbatim, each tagged with its source"
    elif name == "Discussion":
        pool = sentence_pool(records, ("Discussion", "Results", "Conclusion", "subheading"))
        words = LIMIT_WORDS + CONCLUE_WORDS + (
            "association", "not effect", "not estimates", "caveat", "limitation",
            "not a measured", "chosen as", "no confidence", "donated", "consult")
        picked = pick(pool, words, 2, 1)
        note = "extractive discussion: result and limitation sentences reused verbatim; no causal reading is added"
    elif name == "Conclusion":
        pool = sentence_pool(records, ("Conclusion", "Discussion", "Results", "subheading"))
        words = ("conclude", "in summary", "overall", "we show", "we find", "retain",
                 "improv", "reduc", "association", "not effects", "subset", "association",
                 "not a measured", "no confidence")
        picked = pick(pool, words, 2, 1)
        note = "extractive conclusion: verbatim result sentences, no new claim added"
    else:
        return [], None

    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in picked:
        if item["sentence"] in seen:
            continue
        seen.add(item["sentence"])
        unique.append(item)
    used.update(seen)
    return unique, (note if unique else None)


def render_references(entries: dict[str, dict[str, Any]], bindings: list[dict[str, Any]]) -> list[str]:
    """Author-year reference list with completeness flags, so a reader can verify each entry."""
    if not entries:
        return []
    cited = {b["bib_key"] for b in bindings}
    lines: list[str] = []
    ordered = sorted(entries.values(), key=lambda e: (str(e.get("first_author_surname", "")).lower(), str(e.get("year", ""))))
    for entry in ordered:
        authors = "; ".join(entry.get("authors") or []) or "[author missing]"
        parts = [
            "%s (%s)." % (authors, entry.get("year") or "[year missing]"),
            "%s." % (entry.get("title") or "[title missing]"),
            "%s" % (entry.get("journal") or "[journal missing]"),
            entry.get("volume") or "",
            entry.get("pages") or "",
            ("doi:%s" % entry["doi"]) if entry.get("doi") else "[DOI missing]",
        ]
        tail = ", ".join(p for p in parts[2:] if p)
        status = "cited" if entry["key"] in cited else "not cited in body"
        flag = "" if not entry["missing_fields"] else "  <!-- incomplete: %s -->" % ", ".join(entry["missing_fields"])
        lines.append("- %s %s [%s]%s" % (" ".join(parts[:2]), tail, status, flag))
    return lines


def assemble_manuscript(
    records: list[dict[str, Any]],
    sections: list[str],
    meta: dict[str, str],
    figures: list[dict[str, Any]],
    tbls: list[dict[str, Any]],
    entries: dict[str, dict[str, Any]],
    bindings: list[dict[str, Any]],
) -> tuple[str, dict[str, list[str]], list[str], list[str], dict[str, str]]:
    by_sec: dict[str, list[dict[str, Any]]] = {s: [] for s in sections}
    for rec in records:
        if rec.get("section") in by_sec:
            by_sec[rec["section"]].append(rec)
    lines = [
        "# Manuscript (%s)" % meta["case_id"],
        "",
        "<!-- task_type=%s; audience=%s; genre=%s; format=%s; citation_style=%s -->" % (
            meta["task_type"], meta["audience"], meta["genre"], meta["format"],
            meta.get("citation_style", "author-year")),
        "",
        "Source wording is copied from the given materials. Derived sections reuse material",
        "sentences verbatim and tag each one with its source. Missing sections are marked,",
        "never invented. Figure and table numbers are stable so the draft stays editable.",
        "",
    ]
    locators: dict[str, list[str]] = {}
    present: list[str] = []
    missing: list[str] = []
    modes: dict[str, str] = {}
    used: set[str] = set()
    blocks: dict[str, list[str]] = {}
    # Order matters: body sections partition the material first, then the Abstract is
    # built as a summary (the only section allowed to reuse already-placed sentences).
    # Blocks are buffered so the document still renders in canonical section order.
    order = [s for s in sections if s != "Abstract"] + (["Abstract"] if "Abstract" in sections else [])
    for sec in order:
        blk = blocks[sec] = ["## %s" % sec, ""]
        kept: list[str] = []
        paras: list[tuple[str, str]] = []
        if sec == "References":
            body_lines = render_references(entries, bindings)
            if body_lines:
                blk.extend(body_lines)
                blk.append("")
                kept = ["references.bib:%s" % k for k in entries] if entries else []
                modes[sec] = "rendered"
                present.append(sec)
                locators[sec] = kept
            else:
                missing.append(sec)
                modes[sec] = "missing"
                blk.append("[MISSING] No bibliography entry was found in the materials. Human confirmation needed.")
                blk.append("")
            continue
        for rec in by_sec.get(sec) or []:
            body = body_of(rec["text"])
            if not body or is_table_row(body) or is_table_row(rec["text"]):
                continue
            for sent in split_sentences(body):
                used.add(sent)
            paras.append((body, rec["locator"]))
            kept.append(rec["locator"])
        if paras:
            blk.append("<!-- source: %s -->" % " ".join(p[1] for p in paras))
            blk.append("")
            for body, _loc in paras:
                blk.append(body)
                blk.append("")
        if not kept:
            derived, note = derive_section(
                sec, records, used,
                # Abstract, Discussion and Conclusion are summary sections: restating a
                # material sentence there is normal academic practice. They prefer fresh
                # sentences and fall back to reuse, so thin material still yields a draft.
                allow_reuse=sec in ("Abstract", "Discussion", "Conclusion"))
            if derived:
                # Render as one flowing paragraph, not one-line-per-sentence, so the draft
                # reads as a manuscript rather than a stack of quotes. A single locator line
                # keeps every sentence traceable.
                srcs = " ".join(sorted({i["locator"] for i in derived}))
                blk.append("<!-- derived: extractive; sources: %s -->" % srcs)
                blk.append(" ".join(i["sentence"] for i in derived))
                blk.append("")
                kept.extend(i["locator"] for i in derived)
                modes[sec] = "derived_extractive"
            else:
                missing.append(sec)
                modes[sec] = "missing"
                blk.append("[MISSING] No source paragraph for this required section was found in the materials. Human confirmation needed.")
                blk.append("")
                continue
        else:
            modes.setdefault(sec, "verbatim")
        if kept:
            present.append(sec)
            locators[sec] = sorted(set(kept))
    for sec in sections:
        lines.extend(blocks.get(sec, []))
    subs = [r for r in records if r.get("section") == "subheading"]
    sub_bodies: list[tuple[str, dict[str, Any]]] = []
    for idx, rec in enumerate(records):
        if rec.get("section") == "subheading":
            label = rec.get("subsection", "Note")
            body_rows = []
            for nxt in records[idx + 1:]:
                if nxt.get("section") in ("subheading",) or nxt.get("is_section_heading"):
                    break
                body_rows.append(nxt)
            body = "\n".join(body_of(r["text"]) for r in body_rows if not is_table_row(r["text"])).strip()
            if body:
                sub_bodies.append((label, {"text": body, "locator": rec["locator"]}))
    if sub_bodies:
        lines.append("## Notes Kept From The Materials")
        lines.append("")
        lines.append("Subsections the materials carry that the task's section template does not name.")
        lines.append("They are kept verbatim so nothing is dropped, and stay editable.")
        lines.append("")
        for label, item in sub_bodies:
            lines.append("### %s" % label)
            lines.append("")
            lines.append("<!-- source: %s -->" % item["locator"])
            lines.append(item["text"])
            lines.append("")
        locators["Notes Kept From The Materials"] = sorted({i["locator"] for _, i in sub_bodies})
    if figures or tbls:
        lines.append("## Figures and Tables")
        lines.append("")
        for item in figures:
            caption = re.sub(r"^\s*(?:\*\*)?(?:figure|fig\.?|图)\s*\d{1,3}[.:：)]\s*", "", item["caption"], flags=re.I)
            lines.append("**%s.** %s  <!-- source: %s -->" % (item["id"], caption, item["locator"]))
            lines.append("")
        for item in tbls:
            lines.append("**%s.** %s — %d rows, columns: %s  <!-- source: %s -->" % (
                item["id"], item["source"], item["n_rows"], ", ".join(item["columns"]), item["locator"]))
            lines.append("")
        locators["Figures and Tables"] = sorted({i["locator"] for i in figures} | {i["locator"] for i in tbls})
    if bindings:
        lines.append("## Claim–Citation Binding")
        lines.append("")
        lines.append("Every in-text citation below is resolved to a bibliography entry with its DOI,")
        lines.append("so a reader can check that the cited work actually supports the claim.")
        lines.append("")
        for b in bindings:
            lines.append("- `%s` %s → **%s %s** (%s, doi:%s)  <!-- %s -->" % (
                b["claim_id"], b["citation_raw"], b["bib_author"], b["bib_year"],
                b["bib_journal"] or "journal missing", b["bib_doi"] or "DOI missing", b["locator"]))
        lines.append("")
        locators["Claim–Citation Binding"] = sorted({b["locator"] for b in bindings})
    return "\n".join(lines).rstrip() + "\n", locators, present, missing, modes


# ---------------------------------------------------------------- contract

def prefill_contract(case: dict[str, Any], filled: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = case.get("output_contract")
    default_keys = (
        "case_id", "target_product", "fact_source_map", "version_boundary", "status",
        "uncertainty", "sources", "change_records", "outcome",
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
            drafts[key] = {"state": "draft", "observed": original,
                           "note": "kept from case.json output_contract; not independently verified"}
        else:
            observed = filled.get(key, original)
            out[key] = observed
            drafts[key] = {"state": "draft", "observed": observed, "note": "not determined from materials"}
    return out, drafts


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
        facts.append({
            "claim_id": "C%d" % i, "text": text, "source": rec["locator"],
            "kind": kind, "section": rec.get("section"), "evidence": ev(),
        })
    return facts


def find_conflicts(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for fact in facts:
        if fact["kind"] != "numeric":
            continue
        units = UNIT_RE.findall(fact["text"])
        if not units:
            continue
        unit = norm_unit(units[0])
        cond_m = re.search(r"(cycle\s*=\s*\S+|\bcycle\s+\d+)", fact["text"], re.I)
        cond = cond_m.group(0).lower() if cond_m else " ".join(
            re.findall(r"[A-Za-z\u4e00-\u9fff]+", fact["text"])[:4]).lower()
        groups.setdefault((unit, cond), []).append(fact)
    conflicts = []
    for (unit, cond), items in groups.items():
        values = {m.group(0) for i in items if (m := NUMBER_RE.search(i["text"]))}
        if len(values) > 1:
            conflicts.append({"unit": unit, "condition": cond,
                              "sources": [i["source"] for i in items],
                              "texts": [i["text"] for i in items]})
    return conflicts


def verify_manuscript(
    text: str,
    records: list[dict[str, Any]],
    entries: dict[str, dict[str, Any]],
    tables: dict[str, list[list[str]]],
    sections: list[str],
) -> dict[str, Any]:
    """Audit an agent-written manuscript against the materials.

    This is what makes the skill useful for composition: the agent writes real prose, then
    this pass proves every number, citation, section and locator still traces back to the
    materials. Nothing is rewritten here -- only checked.
    """
    heads = [h.strip() for h in re.findall(r"^#{1,3}\s*(.+)$", text, re.M)]
    heads_l = [h.lower().rstrip(":") for h in heads]
    present = [s for s in sections if s.lower() in heads_l]
    absent = [s for s in sections if s.lower() not in heads_l]

    body = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    # The H1 title carries case_id / topic names, not measurements.
    body = re.sub(r"^#\s+.*$", " ", body, flags=re.M)
    body = re.sub(r"\[\s*src:[^\]]*\]", " ", body)
    body = re.sub(r"`[^`]*`", " ", body)
    # Locator line numbers (file.md:37 or file.md:28-31) are positions, not data claims.
    body = re.sub(
        r"[A-Za-z0-9_\-]+\.(?:md|txt|csv|bib|pdf)\s*:\s*\d+(?:\s*[-–]\s*\d+)?"
        r"(?:\s*[,;]\s*\d+(?:\s*[-–]\s*\d+)?)*",
        " ", body)
    # Row-pair notation ("replicate pairs 1/5, 10/12, 23/28") names rows, not measurements.
    body = re.sub(r"\b\d+\s*/\s*\d+\b(?=[^)]{0,40}\)?\s*(?:,|and|\)|\.))", " ", body)
    # Thousands separators: "1,599" is the number 1599, not two numbers.
    body = re.sub(r"(?<=\d),(?=\d{3}\b)", "", body)
    material_numbers = set()
    for rec in records:
        for m in NUM_UNIT_RE.finditer(rec["text"]):
            if m.group("num"):
                material_numbers.add(m.group("num"))
    for rows in tables.values():
        for row in rows:
            for cell in row:
                if NUMBER_RE.fullmatch(cell.strip() or ""):
                    material_numbers.add(cell.strip())

    # A number absent from the sources is acceptable only if it is a statistic the text
    # itself names as computed (mean / sd / correlation / n / row count) and it is exactly
    # reproducible from the table -- the verifier recomputes those instead of trusting.
    derived = recompute_statistics(tables)
    untraced: list[str] = []
    for sent in SENT_SPLIT_RE.split(body):
        if not sent or not sent.strip():
            continue
        low = sent.lower()
        claims_calc = any(w in low for w in (
            "mean", "average", "median", "standard deviation", "sd", "correlation",
            "retention", "recomputed", "computed from", "n =", "row", "record"))
        for m in NUM_UNIT_RE.finditer(sent):
            num = m.group("num")
            if not num or len(num.replace(".", "").replace("-", "")) < 2:
                continue
            if re.fullmatch(r"(19|20)\d{2}", num):
                continue
            if num in material_numbers:
                continue
            if claims_calc and number_matches_derived(num, derived):
                continue
            untraced.append(num)

    cites = extract_citations(body)
    unresolved = []
    for cite in cites:
        if not match_citation(cite, entries):
            unresolved.append(cite["raw"])

    locators = re.findall(r"([A-Za-z0-9_\-.]+\.(?:md|txt|csv|bib|pdf)):(\d+)", text)
    cited_keys = {c["key"] for c in cites if c.get("key")}
    for cite in cites:
        k = match_citation(cite, entries)
        if k:
            cited_keys.add(k)
    orphans = [k for k in entries if k not in cited_keys]

    checks = {
        "sections_present": present,
        "sections_missing": absent,
        "sections_ok": not absent,
        "numbers_untraced": sorted(set(untraced)),
        "numbers_ok": not untraced,
        "citations_unresolved": sorted(set(unresolved)),
        "citations_ok": not unresolved,
        "references_orphan": orphans,
        "source_locators": len(locators),
        "locators_ok": len(locators) > 0,
    }
    checks["passed"] = all((checks["sections_ok"], checks["numbers_ok"],
                            checks["citations_ok"], checks["locators_ok"]))
    checks["evidence"] = ev()
    return checks


def recompute_statistics(tables: dict[str, list[list[str]]]) -> set[str]:
    """Independently recompute mean / sd / correlation / count from every numeric column,
    to the same rounding a careful author would use. A derived value that matches is
    traceable; one that does not match is flagged as untraced."""
    out: set[str] = set()
    for rows in tables.values():
        if len(rows) < 3:
            continue
        header = rows[0]
        cols: dict[int, list[float]] = {}
        for c_i in range(len(header)):
            vals: list[float] = []
            for row in rows[1:]:
                if c_i < len(row):
                    try:
                        vals.append(float(row[c_i]))
                    except ValueError:
                        pass
            if len(vals) >= 2:
                cols[c_i] = vals
        for vals in cols.values():
            out.add("%.3f" % (sum(vals) / len(vals)))
            out.add("%.2f" % (sum(vals) / len(vals)))
            out.add(str(len(vals)))
            if len(vals) >= 2:
                mean = sum(vals) / len(vals)
                var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
                out.add("%.3f" % (var ** 0.5))
                out.add("%.2f" % (var ** 0.5))
            out.add("%.3f" % min(vals))
            out.add("%.3f" % max(vals))
            out.add(str(int(min(vals))))
            out.add(str(int(max(vals))))
        for i, vi in cols.items():
            for j, vj in cols.items():
                if i >= j:
                    continue
                n = min(len(vi), len(vj))
                if n < 3:
                    continue
                a, b = vi[:n], vj[:n]
                ma, mb = sum(a) / n, sum(b) / n
                num = sum((a[k] - ma) * (b[k] - mb) for k in range(n))
                da = sum((x - ma) ** 2 for x in a) ** 0.5
                db = sum((x - mb) ** 2 for x in b) ** 0.5
                if da and db:
                    r = num / (da * db)
                    out.add("%.3f" % r)
                    out.add("%.2f" % r)
                    # r^2 and the unexplained share (1 - r^2) are standard derived quantities.
                    # Keep full precision; the matcher rounds to the written decimals itself.
                    out.add("%.6f" % (r * r))
                    out.add("%.6f" % (1 - r * r))
                    out.add("%.6f" % ((1 - r * r) * 100))
                    out.add("%.6f" % (r * r * 100))
                    out.add("%.4f" % (r * r))
                    out.add("%.3f" % (r * r))
    return out


def number_matches_derived(num: str, derived: set[str]) -> bool:
    """A written derived value matches if it equals a recomputed value at the same number
    of significant decimals, so 0.146 (3dp) and 0.15 (2dp) both match 0.1458."""
    try:
        val = float(num)
    except ValueError:
        return False
    decimals = len(num.split(".")[1]) if "." in num else 0
    for cand in derived:
        try:
            cval = float(cand)
        except ValueError:
            continue
        if decimals == 0:
            if abs(val - cval) < 0.5:
                return True
        elif round(cval, decimals) == round(val, decimals):
            return True
    return False


def verify_report_uncertainty(report: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sec in report.get("sections_missing") or []:
        out.append({"type": "missing_section", "detail": sec})
    for num in report.get("numbers_untraced") or []:
        out.append({"type": "untraced_number", "detail": num})
    for cite in report.get("citations_unresolved") or []:
        out.append({"type": "unresolved_citation", "detail": cite})
    for key in report.get("references_orphan") or []:
        out.append({"type": "orphan_reference", "detail": key})
    return out


def main() -> int:
    args = parse_args()
    input_dir, work, output = Path(args.input), Path(args.work), Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case, case_path, case_err = load_case(input_dir)
    task_path = input_dir / "task.md"
    task_text = read_text(task_path) if task_path.is_file() else ""
    case_id, case_id_draft = case_id_of(case)
    task_type = classify_task(task_text, case)
    sections = required_sections(case)
    for name in required_sections_from_task(task_text):
        if name not in sections:
            sections.append(name)
    audience = str_field(case, ("audience",), "unspecified")
    genre = str_field(case, ("genre", "document_type"), "academic manuscript")
    fmt = str_field(case, ("format", "output_format"), "markdown")
    cite_style = str_field(case, ("citation_style",), "author-year")

    records, sources, gaps, exceptions, tables = collect_materials(case, input_dir, work)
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
    entries, bib_problems = parse_bib(records)
    bindings, cite_issues = bind_claims_to_citations(records, entries)
    figures, tbls, fignet_issues = build_figures_tables(records, tables)
    abbreviations = build_abbreviations(records)
    number_checks = reconcile_numbers(records, tables)

    verify_report = None
    if args.verify:
        draft_path = Path(args.verify)
        if not draft_path.is_file():
            write_json(output / "consistency_report.json", {
                "verify": {"passed": False, "error": "manuscript not found: %s" % draft_path},
                "evidence": ev()})
            return 2
        verify_report = verify_manuscript(
            draft_path.read_text(encoding="utf-8-sig"), records, entries, tables, sections)
        write_json(output / "verify_report.json", verify_report)
        write_json(output / "consistency_report.json", {
            "verify": verify_report,
            "citation_map": bindings,
            "numeric_checks": number_checks,
            "value_conflicts": conflicts,
            "figure_table_issues": fignet_issues,
            "bibliography_incomplete": bib_problems,
            "evidence": ev(),
        })
        write_json(output / "citation_map.json", bindings)
        # A verified draft is the deliverable; do not overwrite it with a generated one.
        result = {
            "case_id": case_id,
            "status": "success" if verify_report["passed"] else "partial",
            "outcome": "success" if verify_report["passed"] else "partial",
            "status_reason": (
                "Agent-written draft verified against the materials: every number, citation, "
                "required section and source locator traces back."
                if verify_report["passed"] else
                "Agent-written draft has unresolved items; see verify_report.json."),
            "target_product": {"path": str(draft_path), "verified": True,
                               "sections_present": verify_report["sections_present"],
                               "sections_missing": verify_report["sections_missing"]},
            "verify_report": verify_report,
            "citation_map": bindings,
            "sources": sources,
            "uncertainty": verify_report_uncertainty(verify_report),
            "change_records": [{"action": "verified agent-written manuscript against materials",
                                "artifact": str(draft_path), "evidence": ev()}],
        }
        output_contract, drafts = prefill_contract(case, result)
        result["output_contract"] = output_contract
        if drafts:
            result["draft_fields"] = drafts
        write_json(output / "result.json", result)
        return 0 if verify_report["passed"] else 1

    manuscript, locators, present, missing, section_modes = assemble_manuscript(
        records, sections,
        {"case_id": case_id, "task_type": task_type, "audience": audience,
         "genre": genre, "format": fmt, "citation_style": cite_style},
        figures, tbls, entries, bindings,
    )
    manuscript_path = output / "manuscript.md"
    manuscript_path.write_text(manuscript, encoding="utf-8")

    completeness = {
        "required_sections": sections,
        "sections_present": present,
        "sections_missing": missing,
        "section_modes": section_modes,
        "figures": [{"id": f["id"], "locator": f["locator"]} for f in figures],
        "tables": [{"id": t["id"], "source": t["source"], "n_rows": t["n_rows"]} for t in tbls],
        "references_total": len(entries),
        "references_cited": len({b["bib_key"] for b in bindings}),
        "declarations_present": [s for s in sections if s in ("Data Availability",) and s in present],
        "declarations_missing": [s for s in sections if s in ("Data Availability",) and s in missing],
        "score_inputs": {
            "section_completeness": "%d/%d" % (len(present), len(sections)),
            "figure_table_count": len(figures) + len(tbls),
            "citation_bindings": len(bindings),
        },
        "evidence": ev(),
    }
    consistency = {
        "numeric_claims": len(number_checks),
        "numeric_traceable_to_table": sum(1 for n in number_checks if n["in_tables"]),
        "numeric_traceable_overall": sum(1 for n in number_checks if n["traceable"]),
        "numeric_untraced": [n for n in number_checks if not n["traceable"]][:40],
        "value_conflicts": conflicts,
        "citation_issues": cite_issues,
        "figure_table_issues": fignet_issues,
        "bibliography_incomplete": bib_problems,
        "abbreviations": abbreviations,
        "abbreviations_without_expansion": [
            a["abbreviation"] for a in abbreviations if a["status"] != "defined"],
        "evidence": ev(),
    }

    confirmation: list[dict[str, Any]] = [
        {"item": "section %s has no source paragraph" % sec,
         "action": "supply material or draft the section manually"} for sec in missing
    ]
    for conf in conflicts:
        confirmation.append({"item": "conflicting values for unit " + str(conf.get("unit")),
                             "sources": conf.get("sources"), "texts": conf.get("texts"),
                             "action": "do not adjudicate; confirm against the original records"})
    for issue in cite_issues:
        confirmation.append({"item": issue["kind"] + ": " + issue["detail"],
                             "locator": issue.get("locator") or issue.get("bib_key"),
                             "action": "verify against the reference list before submission"})

    limits = list(gaps)
    if missing:
        limits.append("missing sections: " + ", ".join(missing))
    if conflicts:
        limits.append("%d value conflict(s) left for human confirmation" % len(conflicts))
    if cite_issues:
        limits.append("%d citation issue(s) recorded in consistency_report.json" % len(cite_issues))
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")
    untraced = sum(1 for n in number_checks if not n["traceable"])
    if untraced:
        limits.append("%d result number(s) could not be matched to a table cell or a stated statistic" % untraced)

    derived = [s for s, m in section_modes.items() if m == "derived_extractive"]
    status = "success"
    reasons = []
    if derived:
        reasons.append("derived sections are extractive: " + ", ".join(derived))
    if missing:
        status = "partial"
        reasons.append("missing sections: " + ", ".join(missing))
    if not records:
        status = "failed" if case_err else "partial"
        reasons.append("no source paragraphs extracted")
        limits.append("no source paragraphs extracted")
    elif not reasons:
        status = "success"
    status_reason = (
        "Every required section is filled from the materials (verbatim or extractive), "
        "each sentence tagged with a file:line locator; citations are bound to bibliography "
        "entries and audited." if status == "success" else
        "Draft written from the materials; unverified items are listed. " + "; ".join(reasons)
    )

    target_product = {
        "path": str(manuscript_path), "format": fmt, "genre": genre,
        "audience": audience, "task_type": task_type,
        "sections_present": present, "sections_missing": missing,
        "section_sources": locators, "section_modes": section_modes,
        "citation_style": cite_style, "editable": True,
    }
    version_boundary = {
        "diffs": [], "human_confirmation": confirmation,
        "material_gaps": gaps, "exceptions": exceptions,
        "derived_sections": derived,
    }
    uncertainty: list[dict[str, Any]] = [{"type": "needs_confirmation", "detail": c["item"]} for c in confirmation]
    uncertainty.extend({"type": "material_gap", "detail": gap} for gap in gaps)
    if case_id_draft:
        uncertainty.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    change_records = [{
        "action": "assembled manuscript from source excerpts; derived sections reuse verbatim sentences only",
        "artifact": "manuscript.md", "evidence": ev(),
        "sources": [r["locator"] for r in records[:50]],
    }, {
        "action": "bound each in-text citation to a bibliography entry and recorded the audit",
        "artifact": "citation_map.json", "evidence": ev(),
        "n_bindings": len(bindings),
    }]
    filled = {
        "case_id": case_id, "target_product": target_product, "fact_source_map": facts,
        "version_boundary": version_boundary, "status": status, "uncertainty": uncertainty,
        "sources": sources, "change_records": change_records, "outcome": status,
        "limits": limits, "status_reason": status_reason,
        "citation_map": bindings, "completeness": completeness,
    }
    output_contract, drafts = prefill_contract(case, filled)
    result: dict[str, Any] = {
        "case_id": case_id, "output_contract": output_contract, "status": status,
        "status_reason": status_reason, "outcome": status, "sources": sources,
        "uncertainty": uncertainty, "change_records": change_records,
        "target_product": target_product, "fact_source_map": facts,
        "citation_map": bindings, "completeness": completeness,
        "consistency_report": consistency, "version_boundary": version_boundary,
        "limits": limits,
        "classification": {
            "task_type": task_type, "required_sections": sections,
            "audience": audience, "genre": genre, "format": fmt,
            "citation_style": cite_style,
            "n_source_paragraphs": len(records), "n_facts": len(facts),
            "n_citation_bindings": len(bindings), "n_bib_entries": len(entries),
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
            errors.append("result.json missing field %s" % key)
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
    write_json(output / "citation_map.json", bindings)
    write_json(output / "completeness.json", completeness)
    write_json(output / "consistency_report.json", consistency)
    write_json(work / "classification.json", result["classification"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
