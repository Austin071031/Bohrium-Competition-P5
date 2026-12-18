#!/usr/bin/env python3
"""Sentence-level source admission gate for academic writing.

Default mode builds an editable manuscript from the supplied research materials.
Every sentence enters the manuscript only after an explicit decision (admit / hold).
Draft numbers, citations and causal wording that the materials do not contain are
held out and recorded. Required sections with no admitted material are filled by
reusing material sentences verbatim (marked as extractive) or marked [MISSING].

--verify audits an agent-written manuscript against the same materials and writes
verify_report.json. No number is invented, no conflict is resolved by guessing, and
no mean/standard deviation/correlation is presented as a source fact unless it can
be recomputed from the supplied tables.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

DEFAULT_SECTIONS = [
    "Abstract", "Introduction", "Methods", "Results",
    "Discussion", "Conclusion", "References", "Data Availability",
]
ALIASES = {
    "abstract": "Abstract", "summary": "Abstract", "摘要": "Abstract",
    "introduction": "Introduction", "intro": "Introduction", "background": "Introduction", "引言": "Introduction",
    "methods": "Methods", "method": "Methods", "materials and methods": "Methods",
    "materials & methods": "Methods", "methodology": "Methods", "experimental": "Methods",
    "experimental section": "Methods", "方法": "Methods", "材料与方法": "Methods",
    "results": "Results", "result": "Results", "findings": "Results", "结果": "Results", "实验结果": "Results",
    "discussion": "Discussion", "讨论": "Discussion",
    "conclusion": "Conclusion", "conclusions": "Conclusion", "结论": "Conclusion",
    "references": "References", "reference": "References", "bibliography": "References", "参考文献": "References",
    "data availability": "Data Availability", "data availability statement": "Data Availability",
    "data statement": "Data Availability", "数据可得性": "Data Availability",
    "数据可得性声明": "Data Availability", "数据可用性": "Data Availability",
}
TEXT_SUFFIXES = {".md", ".txt", ".csv", ".tsv", ".bib", ".ris", ".jsonl", ".yaml", ".yml", ".tex", ".r", ".py"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".webp", ".bmp", ".svg"}
SKIP_NAMES = {"case.json", "task.md"}
HEADING_MD_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
CAPTION_RE = re.compile(r"^\s*(?:\*\*)?(?:figure|fig\.?|table|图|表)\s*(\d{1,3})[.:：)\-]\s*(.*)$", re.I)
FIG_REF_RE = re.compile(r"\b(?:figure|fig\.?)\s*(\d{1,3})\b|图\s*(\d{1,3})", re.I)
TABLE_REF_RE = re.compile(r"\btable\s*(\d{1,3})\b|表\s*(\d{1,3})", re.I)
NUM_RE = re.compile(r"(?<![\w.])[-−+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.])")
BARE_INT_RE = re.compile(r"^[-−+]?\d+$")
UNIT_RE = re.compile(
    r"(mAh\s*g[-−]?1|mAh/g|\bmAh\b|°C|℃|wt%|vol%|%|mg|mL|mm|cm|nm|mV|kPa|MPa|rpm|Hz|mol/L|mol|\bM\b|"
    r"\b[hCsVg]\b|n\s*=\s*\d+|p\s*[<=>]\s*0?\.\d+|r\s*=|r²|r2|SD|CI|ppm|μM|µM|μm|µm)",
    re.I,
)
CAUSAL_RE = re.compile(
    r"\b(because|caused|causes|leads?\s+to|led\s+to|results?\s+in|due\s+to|responsible\s+for|"
    r"drives?|attribut(?:e|ed|es)\s+to|as\s+a\s+result\s+of)\b|导致|因为|由于|引起",
    re.I,
)
ABBREV = {
    "et al.", "e.g.", "i.e.", "fig.", "figs.", "eq.", "eqs.", "vs.", "dr.", "mr.", "ms.",
    "prof.", "no.", "ref.", "refs.", "approx.", "p.", "pp.", "vol.", "sec.", "st.", "al.",
    "table", "tab.", "sect.", "ca.",
}
PAREN_CITE_RE = re.compile(r"\(([^()]*?(?:19|20)\d{2}[a-z]?[^()]*?)\)")
PAREN_ITEM_RE = re.compile(
    r"([A-Z][A-Za-z\-']+)(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][A-Za-z\-']+)?,?\s*((?:19|20)\d{2})[a-z]?"
)
NARRATIVE_CITE_RE = re.compile(
    r"\b([A-Z][A-Za-z\-']+)(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][A-Za-z\-']+)?\s*\(((?:19|20)\d{2})[a-z]?\)"
)
LATEX_CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}")
LOCATOR_RE = re.compile(r"\b[\w./\-]+\.(?:md|txt|csv|tsv|pdf|docx|bib|tex|json)\s*:\s*[\w\-–—]+(?:\s*:\s*[\w\-–—]+)?", re.I)
DOI_RE = re.compile(r"(?:doi:\s*|https?://doi\.org/)?10\.\d{4,9}/[^\s,;)\]]+", re.I)
URL_RE = re.compile(r"https?://\S+", re.I)


# --------------------------------------------------------------------------- utility

def read_text(path: Path) -> str:
    data = path.read_bytes()
    if b"\x00" in data:
        raise ValueError("binary file")
    return data.decode("utf-8-sig", errors="replace")


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def norm_key(text: str) -> str:
    return norm_ws(text).lower().rstrip(":：")


def is_year(token: str) -> bool:
    return bool(re.fullmatch(r"(?:19|20)\d{2}", token.lstrip("+−-")))


def rel_locator(input_dir: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(input_dir.resolve()))
    except ValueError:
        return path.name


def make_locator(rel: str, line: int | None = None, page: int | None = None) -> str:
    if page is not None and line is not None:
        return f"{rel}:p{page}:L{line}"
    if page is not None:
        return f"{rel}:p{page}"
    if line is not None:
        return f"{rel}:L{line}"
    return rel


# --------------------------------------------------------------------------- case parsing

def load_case(input_dir: Path) -> tuple[dict[str, Any], str]:
    for name in ("case.json", "input/case.json"):
        path = input_dir / name
        if path.is_file() and not path.is_symlink():
            try:
                data = json.loads(read_text(path))
                if isinstance(data, dict):
                    return data, str(path)
            except Exception:
                return {}, str(path)
    return {}, ""


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()
    return "unknown"


def required_sections(case: dict[str, Any], task: str) -> list[str]:
    raw = case.get("required_sections") or case.get("sections")
    found: list[str] = []
    if isinstance(raw, list):
        for item in raw:
            name = canonical_section(str(item)) or str(item).strip()
            if name and name not in found:
                found.append(name)
    if not found:
        for line in task.splitlines():
            low = line.lower()
            if "必需章节" in line or "required section" in low or "required sections" in low:
                tail = re.split(r"[:：]", line, maxsplit=1)[-1]
                for part in re.split(r"[,，、;；]", tail):
                    name = canonical_section(part.strip(" -*`."))
                    if name and name not in found:
                        found.append(name)
    return found or list(DEFAULT_SECTIONS)


def canonical_section(name: str) -> str:
    key = norm_key(name)
    key = re.sub(r"^[0-9ivx]+(?:[.)]\s*|\s+)", "", key).strip()
    key = key.strip(" -*`#")
    return ALIASES.get(key, "")


def match_section_heading(line: str, sections: list[str]) -> str:
    """Return canonical required-section name if this line is a heading for it."""
    stripped = line.strip()
    if not stripped:
        return ""
    md = HEADING_MD_RE.match(stripped)
    text = md.group(2) if md else stripped
    text = re.sub(r"^[0-9ivx]+(?:[.)]\s*|\s+)", "", text.strip(), flags=re.I).strip(" :：")
    if len(text) > 90 and not md:
        return ""
    if not md and (text.endswith((".", ";", ",", "。")) or len(text.split()) > 12):
        return ""
    key = norm_key(text)
    if not key:
        return ""
    for sec in sections:
        if key == norm_key(sec):
            return sec
    alias = ALIASES.get(key)
    if alias:
        for sec in sections:
            if norm_key(sec) == norm_key(alias):
                return sec
    return ""


def infer_section(sentence: str, sections: list[str]) -> str:
    """Infer a required section for unheaded material using conservative cues."""
    if not sentence.strip():
        return ""
    low = sentence.lower()
    scores: dict[str, int] = {}

    def add(sec: str, pts: int) -> None:
        for s in sections:
            if norm_key(s) == norm_key(sec):
                scores[s] = scores.get(s, 0) + pts

    if any(k in low for k in ("data availability", "raw data", "raw cycling", "dataset", "repository", "stored at", "available at", "data are available", "data can be obtained", "数据可得", "数据可用")):
        add("Data Availability", 8)
    if any(k in low for k in ("was prepared", "were prepared", "was synthesized", "were synthesized", "assembled", "cycled", "heated", "mixed", "coated", "protocol", "participants", "we used", "was performed", "were performed", "measured using", "recorded using", "methods", "sample preparation", "实验方法", "制备", "测量")):
        add("Methods", 4)
    if any(k in low for k in ("table ", "figure ", "fig. ", "mean ", "average ", "standard deviation", "correlation", "retention", "capacity was", "result", "observed", "found that", "showed that", "n = ", "p <", "p =", "结果", "表明")):
        add("Results", 4)
    if re.search(r"\b\d+(?:\.\d+)?\s*(?:%|mAh|°C|mg|mL|mm|nm|M|Hz|MPa|kPa)\b", sentence):
        add("Results", 1)
    if any(k in low for k in ("we conclude", "in conclusion", "in summary", "overall", "these results suggest", "this study shows", "we show", "we report", "结论", "总之")):
        add("Conclusion", 5)
        add("Discussion", 2)
    if any(k in low for k in ("limitation", "future work", "further studies", "caveat", "remains unclear", "should be interpreted", "discussion", "association", "not evidence of causation", "局限", "讨论")):
        add("Discussion", 5)
    if any(k in low for k in ("previous studies", "prior work", "recent studies", "literature", "background", "has been reported", "have been reported", "introduction", "已有研究", "背景")):
        add("Introduction", 4)
    if not scores:
        return ""
    best = max(scores, key=lambda k: scores[k])
    if scores[best] < 2:
        return ""
    # Never infer Abstract from a single source sentence; abstracts are derived later.
    if norm_key(best) == "abstract":
        return ""
    return best


# --------------------------------------------------------------------------- sentence splitting

def split_sentences(text: str) -> list[tuple[int, str]]:
    """Split text into (start_offset, sentence) pairs, respecting common abbreviations."""
    text = norm_ws(text)
    if not text:
        return []
    bounds: list[int] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ".!?。！？":
            j = i + 1
            while j < n and text[j] in "\"'”’)]}】』":
                j += 1
            if ch == ".":
                prev = text[max(0, i - 12):i + 1].lower()
                if any(prev.endswith(ab) for ab in ABBREV):
                    i = j
                    continue
                # decimal point or ellipsis
                if i + 1 < n and text[i + 1].isdigit():
                    i += 1
                    continue
            if j >= n or text[j].isspace():
                k = j
                while k < n and text[k].isspace():
                    k += 1
                if k >= n or text[k].isupper() or text[k].isdigit() or ord(text[k]) > 0x2E7F or text[k] in "\"'“‘([{\"'":
                    bounds.append(j)
                    i = j
                    continue
            i = j
            continue
        i += 1
    if not bounds or bounds[-1] < n:
        bounds.append(n)
    out: list[tuple[int, str]] = []
    start = 0
    for end in bounds:
        seg = text[start:end].strip()
        if seg:
            lead = len(text[start:end]) - len(text[start:end].lstrip())
            out.append((start + lead, seg))
        start = end
    return out


def flatten_with_lines(lines: list[tuple[int, str]]) -> tuple[str, list[int]]:
    chars: list[str] = []
    linemap: list[int] = []
    for ln, raw in lines:
        piece = raw.strip()
        if not piece:
            continue
        if chars:
            chars.append(" ")
            linemap.append(ln)
        for ch in piece:
            chars.append(ch)
            linemap.append(ln)
    return "".join(chars), linemap


# --------------------------------------------------------------------------- citations & bibliography

def parse_bib(text: str, rel: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for match in re.finditer(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", text):
        kind = match.group(1).lower()
        key = match.group(2).strip()
        open_at = text.find("{", match.start())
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
        raw = text[match.start():end]
        line = text.count("\n", 0, match.start()) + 1
        body = raw[match.end() - match.start():-1] if raw.endswith("}") else ""
        fields = parse_bib_fields(body)
        author = fields.get("author", "")
        authors = [a.strip() for a in re.split(r"\s+and\s+", author) if a.strip()]
        surnames: list[str] = []
        for person in authors:
            if "," in person:
                surnames.append(person.split(",")[0].strip())
            elif person.split():
                surnames.append(person.split()[-1])
        entry = {
            "key": key, "type": kind,
            "author": author, "authors": authors, "surnames": [s for s in surnames if s],
            "first_author_surname": surnames[0] if surnames else "",
            "year": fields.get("year") or fields.get("date", "")[:4],
            "title": fields.get("title", ""),
            "journal": fields.get("journal") or fields.get("booktitle") or "",
            "volume": fields.get("volume", ""),
            "number": fields.get("number", ""),
            "pages": fields.get("pages", ""),
            "doi": fields.get("doi", ""),
            "url": fields.get("url", ""),
            "publisher": fields.get("publisher", ""),
            "locator": make_locator(rel, line=line),
        }
        missing = [f for f in ("author", "year", "title") if not entry.get(f)]
        if not entry["journal"]:
            missing.append("journal/booktitle")
        if not entry["doi"]:
            missing.append("doi")
        entry["missing_fields"] = missing
        entries.append(entry)
    return entries


def parse_bib_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    i = 0
    n = len(body)
    while i < n:
        m = re.search(r"([A-Za-z][A-Za-z0-9_\-]*)\s*=\s*", body[i:])
        if not m:
            break
        key = m.group(1).lower()
        pos = i + m.end()
        if pos >= n:
            break
        if body[pos] == "{":
            depth = 0
            j = pos
            while j < n:
                if body[j] == "{":
                    depth += 1
                elif body[j] == "}":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            value = body[pos + 1:j - 1]
            i = j
        elif body[pos] == '"':
            j = pos + 1
            while j < n and body[j] != '"':
                j += 1
            value = body[pos + 1:j]
            i = min(n, j + 1)
        else:
            j = pos
            while j < n and body[j] not in ",\n":
                j += 1
            value = body[pos:j]
            i = j
        fields[key] = norm_ws(value)
        comma = body.find(",", i)
        i = comma + 1 if comma != -1 else n
    return fields


def parse_ris(text: str, rel: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, list[str]] = {}
    start_line = 1
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("TY  -"):
            current = {"TY": [line[6:].strip()]}
            start_line = i
        elif line.startswith("ER  -"):
            if current:
                authors = current.get("AU", []) + current.get("A1", [])
                year = ""
                for d in current.get("PY", []) + current.get("DA", []):
                    m = re.search(r"(?:19|20)\d{2}", d)
                    if m:
                        year = m.group(0)
                        break
                key = current.get("ID", ["ris%d" % (len(entries) + 1)])[0]
                entry = {
                    "key": key, "type": current.get("TY", ["JOUR"])[0].lower(),
                    "author": "; ".join(authors), "authors": authors,
                    "surnames": [a.split(",")[0].strip() if "," in a else (a.split()[-1] if a.split() else "") for a in authors],
                    "first_author_surname": (authors[0].split(",")[0].strip() if authors and "," in authors[0] else (authors[0].split()[-1] if authors and authors[0].split() else "")),
                    "year": year, "title": (current.get("TI") or current.get("T1") or [""])[0],
                    "journal": (current.get("JO") or current.get("JF") or current.get("T2") or [""])[0],
                    "volume": (current.get("VL") or [""])[0], "number": (current.get("IS") or [""])[0],
                    "pages": (current.get("SP") or [""])[0] + (("-" + current["EP"][0]) if current.get("EP") else ""),
                    "doi": (current.get("DO") or [""])[0], "url": (current.get("UR") or [""])[0],
                    "publisher": (current.get("PB") or [""])[0],
                    "locator": make_locator(rel, line=start_line),
                }
                entry["missing_fields"] = [f for f in ("author", "year", "title") if not entry.get(f)]
                entries.append(entry)
            current = {}
        elif len(line) >= 6 and line[2:6] == "  - ":
            tag = line[:2]
            current.setdefault(tag, []).append(line[6:].strip())
    return entries


def extract_citations(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for m in LATEX_CITE_RE.finditer(text):
        for key in re.split(r"\s*,\s*", m.group(1)):
            if key.strip():
                found.append({"raw": m.group(0), "key": key.strip(), "surname": "", "year": "", "style": "latex"})
    for m in NARRATIVE_CITE_RE.finditer(text):
        name = re.sub(r"\s+et\s+al\.?$", "", m.group(1).strip())
        name = re.split(r"\s+(?:and|&)\s+", name)[0].strip()
        found.append({"raw": m.group(0), "key": "", "surname": name, "year": m.group(2), "style": "narrative"})
    for m in PAREN_CITE_RE.finditer(text):
        group = m.group(1)
        for part in re.split(r"[;；]", group):
            im = PAREN_ITEM_RE.search(part.strip())
            if im:
                found.append({"raw": m.group(0), "key": "", "surname": im.group(1), "year": im.group(2), "style": "parenthetical"})
    # de-duplicate overlapping matches
    uniq: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in found:
        sig = (item["raw"], item["surname"], item["year"])
        if sig not in seen:
            seen.add(sig)
            uniq.append(item)
    return uniq


def resolve_citation(cite: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not entries:
        return None
    if cite.get("key"):
        for e in entries:
            if e["key"] == cite["key"]:
                return e
        return None
    surname = (cite.get("surname") or "").lower()
    year = str(cite.get("year") or "")
    if not surname or not year:
        return None
    for e in entries:
        if str(e.get("year", "")) != year:
            continue
        names = [s.lower() for s in e.get("surnames", [])]
        if surname in names or surname == e.get("first_author_surname", "").lower() or surname in e["key"].lower():
            return e
    return None


def strip_citation_fragments(text: str) -> str:
    out = text
    for c in extract_citations(text):
        out = out.replace(c["raw"], " ")
    out = DOI_RE.sub(" ", out)
    out = URL_RE.sub(" ", out)
    out = LOCATOR_RE.sub(" ", out)
    out = re.sub(r"\b(?:figure|fig\.?|table|eq\.?|equation|section|sect\.|appendix)\s*\d{1,3}\b", " ", out, flags=re.I)
    out = re.sub(r"(?:图|表|式)\s*\d{1,3}", " ", out)
    out = re.sub(r"\b\d+\s*:\s*\d+(?:\s*:\s*\d+)*\b", " ", out)  # ratios such as 8:1:1
    return out


# --------------------------------------------------------------------------- reading materials

def discover_materials(case: dict[str, Any], input_dir: Path) -> tuple[list[Path], list[str]]:
    found: list[Path] = []
    gaps: list[str] = []
    seen: set[Path] = set()

    def add(raw: str) -> None:
        path = Path(raw)
        if not path.is_absolute():
            path = input_dir / raw
        try:
            path = path.resolve()
        except OSError:
            return
        if path.is_file() and not path.is_symlink() and path not in seen:
            seen.add(path)
            found.append(path)
        elif not path.exists():
            gaps.append(f"declared material missing: {raw}")

    listed = case.get("materials") or case.get("material_files") or case.get("inputs") or []
    if isinstance(listed, list):
        for item in listed:
            if isinstance(item, str):
                add(item)
            elif isinstance(item, dict):
                for key in ("path", "file", "name", "source"):
                    if isinstance(item.get(key), str):
                        add(item[key])
    root = input_dir / "materials"
    if root.is_dir() and not root.is_symlink():
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                rp = path.resolve()
                if rp not in seen:
                    seen.add(rp)
                    found.append(rp)
    for name in ("draft.md", "draft.txt", "figure_caption.pdf"):
        path = input_dir / name
        if path.is_file() and not path.is_symlink():
            rp = path.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(rp)
    # Include any other regular input file except metadata files and hidden files.
    for path in sorted(input_dir.iterdir()):
        if path.name.startswith(".") or path.name in SKIP_NAMES:
            continue
        if path.is_file() and not path.is_symlink():
            rp = path.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(rp)
    return found, gaps


def pdf_text(path: Path) -> str:
    tool = shutil.which("pdftotext")
    if not tool:
        raise RuntimeError("pdftotext is not installed")
    proc = subprocess.run([tool, "-layout", str(path), "-"], check=False, capture_output=True, timeout=45)
    if proc.returncode != 0:
        raise RuntimeError("pdftotext failed")
    return proc.stdout.decode("utf-8", errors="replace")


def docx_content(path: Path) -> tuple[str, list[dict[str, Any]]]:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    lines: list[str] = []
    tables: list[dict[str, Any]] = []
    body = root.find(ns + "body")
    if body is None:
        body = root
    for child in list(body):
        if child.tag == ns + "p":
            style = ""
            for sub in child.iter(ns + "pStyle"):
                style = sub.attrib.get(ns + "val", "")
                break
            text = "".join(node.text or "" for node in child.iter(ns + "t")).strip()
            if not text:
                continue
            if style.lower().startswith("heading") or style.startswith("标题"):
                level = re.sub(r"\D", "", style) or "1"
                lines.append("#" * max(1, min(6, int(level or 1))) + " " + text)
            else:
                lines.append(text)
            lines.append("")
        elif child.tag == ns + "tbl":
            rows: list[list[str]] = []
            for tr in child.findall(".//" + ns + "tr"):
                cells = []
                for tc in tr.findall(ns + "tc"):
                    cells.append(" ".join("".join(t.text or "" for t in p.iter(ns + "t")).strip() for p in tc.findall(".//" + ns + "p")).strip())
                if any(cells):
                    rows.append(cells)
            if rows:
                tables.append({"rows": rows, "locator": "docx-table-%d" % (len(tables) + 1)})
    return "\n".join(lines), tables


def parse_text_blocks(text: str, rel: str, kind: str, sections: list[str], from_draft: bool,
                      page: int | None = None, base_line: int = 1) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """Split text into prose blocks and whole-line captions. Returns (blocks, captions, has_heading)."""
    blocks: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    buf: list[tuple[int, str]] = []
    current = ""
    subsection = ""
    has_heading = False

    def flush() -> None:
        nonlocal buf
        if buf:
            blocks.append({
                "kind": "prose", "file": rel, "lines": list(buf), "text": "\n".join(t for _, t in buf),
                "section_hint": current, "subsection": subsection, "from_draft": from_draft,
                "page": page, "locator": make_locator(rel, line=buf[0][0], page=page),
            })
            buf = []

    for offset, line in enumerate(text.splitlines()):
        ln = base_line + offset
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        # Whole-line figure/table caption.
        cap = CAPTION_RE.match(stripped)
        if cap:
            flush()
            is_table = bool(re.match(r"^\s*(?:\*\*)?(?:table|表)", stripped, re.I))
            captions.append({
                "kind": "caption", "file": rel, "label_type": "table" if is_table else "figure",
                "number": cap.group(1), "text": stripped,
                "section_hint": current, "locator": make_locator(rel, line=ln, page=page),
                "from_draft": from_draft,
            })
            continue
        # Markdown heading or recognized plain heading.
        sec = match_section_heading(stripped, sections)
        md = HEADING_MD_RE.match(stripped)
        if sec:
            flush()
            current = sec
            subsection = ""
            has_heading = True
            continue
        if md:
            flush()
            label = md.group(2).strip()
            if offset == 0 and len(label) < 120:
                # document title, not a section heading
                continue
            subsection = label
            continue
        buf.append((ln, line))
    flush()
    return blocks, captions, has_heading


def parse_csv_table(path: Path, rel: str, input_dir: Path) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    text = read_text(path)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None, []
    counts = {sep: lines[0].count(sep) for sep in (",", ";", "\t")}
    delimiter = max(counts, key=lambda sep: counts[sep]) if max(counts.values()) else ","
    try:
        rows = list(csv.reader(lines, delimiter=delimiter))
    except csv.Error:
        return None, []
    rows = [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]
    if not rows:
        return None, []
    header = rows[0]
    obj_rows = []
    for i, r in enumerate(rows[1:], start=2):
        obj_rows.append({header[j]: (r[j] if j < len(r) else "") for j in range(len(header))} | {"_line": i})
    table = {"kind": "table", "file": rel, "path": str(path), "header": header, "rows": obj_rows,
             "locator": make_locator(rel, line=1), "row_count": len(obj_rows)}
    conflicts: list[dict[str, Any]] = []
    if header:
        id_col = header[0]
        grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for row in obj_rows:
            ident = row.get(id_col, "")
            for col, value in row.items():
                if col in (id_col, "_line") or value is None:
                    continue
                if NUM_RE.fullmatch(str(value).strip()):
                    grouped.setdefault((ident, col), []).append(
                        {"value": str(value).strip(), "locator": make_locator(rel, line=row["_line"]), "path": str(path)}
                    )
        for (ident, col), items in grouped.items():
            values = sorted({it["value"] for it in items})
            if len(values) > 1:
                conflicts.append({"id": ident, "column": col, "items": items, "values": values,
                                  "file": rel, "locator": items[0]["locator"]})
    return table, conflicts


# --------------------------------------------------------------------------- numerical helpers

def format_variants(value: float) -> set[str]:
    if not math.isfinite(value):
        return set()
    out: set[str] = set()
    for digits in range(0, 5):
        s = f"{value:.{digits}f}"
        out.add(s)
        out.add(s.lstrip("0") if s.startswith("0.") else s)
        out.add(s.replace("-", "−"))
    out.add(str(value))
    return {x for x in out if x not in ("", "-", "−")}


def recompute_stats(tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for table in tables:
        header = table.get("header") or []
        rows = table.get("rows") or []
        cols: dict[str, list[float]] = {}
        for col in header:
            vals = []
            for row in rows:
                try:
                    vals.append(float(str(row.get(col, "")).replace("−", "-")))
                except (TypeError, ValueError):
                    pass
            if len(vals) == len(rows) and len(vals) >= 2:
                cols[col] = vals
        for col, vals in cols.items():
            n = len(vals)
            mean = sum(vals) / n
            var = sum((x - mean) ** 2 for x in vals) / (n - 1) if n > 1 else 0.0
            sd = math.sqrt(var)
            stats = {"n": n, "mean": mean, "sd": sd, "min": min(vals), "max": max(vals)}
            for name, val in stats.items():
                findings.append({"source": table["file"], "column": col, "statistic": name,
                                 "value": val, "variants": sorted(format_variants(val))})
        names = list(cols)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = cols[names[i]], cols[names[j]]
                if len(a) != len(b) or len(a) < 3:
                    continue
                ma, mb = sum(a) / len(a), sum(b) / len(b)
                da = math.sqrt(sum((x - ma) ** 2 for x in a))
                db = math.sqrt(sum((y - mb) ** 2 for y in b))
                if da == 0 or db == 0:
                    continue
                r = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (da * db)
                findings.append({"source": table["file"], "columns": [names[i], names[j]], "statistic": "pearson_r",
                                 "value": r, "variants": sorted(format_variants(r))})
                findings.append({"source": table["file"], "columns": [names[i], names[j]], "statistic": "r_squared",
                                 "value": r * r, "variants": sorted(format_variants(r * r))})
    return findings


# --------------------------------------------------------------------------- build pipeline

def collect_materials(input_dir: Path) -> dict[str, Any]:
    case, _ = load_case(input_dir)
    gaps: list[str] = []
    exceptions: list[str] = []
    sources: list[str] = []
    prose: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    bibs: list[dict[str, Any]] = []
    if not case:
        gaps.append("case.json is missing or could not be read")
    task_path = input_dir / "task.md"
    try:
        task = read_text(task_path) if task_path.is_file() and not task_path.is_symlink() else ""
    except Exception as exc:
        task = ""
        exceptions.append(f"task.md was not read ({exc})")
    if not task:
        gaps.append("task.md is missing or empty")
    else:
        sources.append(str(task_path))
        # The task statement is instructions, not manuscript content; keep it out of spans.
    case_path = input_dir / "case.json"
    if case_path.is_file() and not case_path.is_symlink():
        sources.append(str(case_path))
    sections = required_sections(case, task)
    draft_path: Path | None = None
    paths, found_gaps = discover_materials(case, input_dir)
    gaps.extend(found_gaps)
    for path in paths:
        sources.append(str(path))
        rel = rel_locator(input_dir, path)
        is_draft = path.name.lower() in {"draft.md", "draft.txt"}
        if is_draft:
            draft_path = path
        suffix = path.suffix.lower()
        try:
            if suffix in IMAGE_SUFFIXES:
                gaps.append(f"image present but not OCR-read: {rel}")
                continue
            if suffix == ".pdf":
                try:
                    text = pdf_text(path)
                except Exception as exc:
                    gaps.append(f"PDF has no usable text layer: {rel} ({exc})")
                    exceptions.append(f"{rel} was not read ({exc})")
                    continue
                exceptions.append(f"{rel} text is from pdftotext; no pre-extracted answer layer was used")
                pages = text.split("\f")
                for pno, page_text in enumerate(pages, 1):
                    if not page_text.strip():
                        continue
                    blocks, caps, _ = parse_text_blocks(page_text, rel, "pdf", sections, is_draft, page=pno, base_line=1)
                    prose.extend(blocks)
                    captions.extend(caps)
                continue
            if suffix == ".docx":
                try:
                    text, doc_tables = docx_content(path)
                except Exception as exc:
                    gaps.append(f"DOCX could not be read: {rel} ({exc})")
                    exceptions.append(f"{rel} was not read ({exc})")
                    continue
                blocks, caps, _ = parse_text_blocks(text, rel, "docx", sections, is_draft)
                prose.extend(blocks)
                captions.extend(caps)
                for idx, dt in enumerate(doc_tables):
                    header, rows = dt["rows"][0], dt["rows"][1:]
                    obj_rows = [({header[j]: (r[j] if j < len(r) else "") for j in range(len(header))} | {"_line": idx}) for r in rows]
                    tables.append({"kind": "table", "file": rel, "path": str(path), "header": header,
                                   "rows": obj_rows, "locator": make_locator(rel, line=dt.get("locator")) if False else f"{rel}#table{idx+1}",
                                   "row_count": len(obj_rows)})
                try:
                    with zipfile.ZipFile(path) as zf:
                        if any(n.startswith("word/media/") for n in zf.namelist()):
                            gaps.append(f"embedded DOCX image present but not OCR-read: {rel}")
                except Exception:
                    pass
                continue
            if suffix in {".csv", ".tsv"}:
                table, found_conflicts = parse_csv_table(path, rel, input_dir)
                if table:
                    tables.append(table)
                    conflicts.extend(found_conflicts)
                else:
                    gaps.append(f"table could not be read or is empty: {rel}")
                continue
            if suffix in {".bib"} or (suffix in TEXT_SUFFIXES and read_text(path).lstrip().startswith("@")):
                bibs.extend(parse_bib(read_text(path), rel))
                continue
            if suffix == ".ris":
                bibs.extend(parse_ris(read_text(path), rel))
                continue
            if suffix in TEXT_SUFFIXES or suffix == "":
                text = read_text(path)
                if suffix == ".json":
                    # JSON material: keep as a readable text block only if it is not a configuration file.
                    try:
                        json.loads(text)
                    except Exception:
                        pass
                blocks, caps, has_heading = parse_text_blocks(text, rel, suffix.lstrip(".") or "text", sections, is_draft)
                # If a file has no recognized headings, mark spans for section inference.
                if not has_heading:
                    for b in blocks:
                        b["infer_section"] = True
                prose.extend(blocks)
                captions.extend(caps)
                continue
            gaps.append(f"unsupported material type left unread: {rel}")
        except Exception as exc:
            gaps.append(f"{rel} could not be read ({exc})")
            exceptions.append(f"{rel} was not read ({exc})")
    # Sort tables by file name for stable numbering.
    tables.sort(key=lambda t: (t.get("file", ""), t.get("locator", "")))
    return {
        "case": case, "task": task, "sections": sections, "sources": sources, "gaps": gaps,
        "exceptions": exceptions, "prose": prose, "captions": captions, "tables": tables,
        "conflicts": conflicts, "bibs": bibs, "draft_path": str(draft_path) if draft_path else "",
    }


def assign_captions_and_tables(material: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    figures: list[dict[str, Any]] = []
    table_caps: dict[int, dict[str, Any]] = {}
    for cap in material["captions"]:
        cid = f"{'Table' if cap['label_type'] == 'table' else 'Figure'} {cap['number']}"
        item = {"id": cid, "type": cap["label_type"], "text": cap["text"], "locator": cap["locator"],
                "from_draft": cap.get("from_draft", False)}
        if cap["label_type"] == "table":
            try:
                table_caps[int(cap["number"])] = item
            except ValueError:
                pass
        else:
            figures.append(item)
    tables = material["tables"]
    for idx, table in enumerate(tables, 1):
        cap = table_caps.get(idx)
        if cap:
            table["id"] = cap["id"]
            table["caption"] = cap["text"]
            table["caption_locator"] = cap["locator"]
        else:
            table["id"] = f"Table {idx}"
    # Keep figure numbering stable; use caption number when present.
    for idx, fig in enumerate(figures, 1):
        if not fig["id"]:
            fig["id"] = f"Figure {idx}"
    return figures, tables


def derive_section(name: str, admitted_sentences: list[dict[str, Any]], sections: list[str]) -> tuple[list[dict[str, Any]], str]:
    """Extractively derive a missing required section from admitted material sentences."""
    nk = norm_key(name)
    allowed_sections = {
        "abstract": {"methods", "results", "discussion", "conclusion"},
        "introduction": {"introduction", "notes", "discussion", "methods"},
        "discussion": {"discussion", "results", "conclusion", "notes"},
        "conclusion": {"conclusion", "discussion", "results", "notes"},
        "methods": {"methods", "notes"},
        "results": {"results", "notes"},
    }.get(nk)
    pool = [s for s in admitted_sentences if s["text"] and s.get("action") == "admit"]
    if allowed_sections is not None:
        filtered = [s for s in pool if norm_key(s.get("section_hint") or "") in allowed_sections or not s.get("section_hint")]
        if filtered:
            pool = filtered
    if not pool:
        return [], ""

    def score(s: dict[str, Any], words: tuple[str, ...]) -> int:
        text = s["text"]
        low = text.lower()
        val = 0
        if NUM_RE.search(strip_citation_fragments(text)):
            val += 2
        if extract_citations(text):
            val += 1
        if any(w in low for w in words):
            val += 3
        if any(w in low for w in ("capacity", "retention", "mean", "prepared", "heated", "assembled", "measured", "table", "figure")):
            val += 2
        if any(w in low for w in ("synthetic example", "this file is", "notes describe", "only cited", "fixture", "not a formal")):
            val -= 4
        if 35 <= len(text) <= 420:
            val += 1
        return val

    def pick(words: tuple[str, ...], want: int) -> list[dict[str, Any]]:
        ranked = sorted(pool, key=lambda s: -score(s, words))
        out: list[dict[str, Any]] = []
        seen_text: set[str] = set()
        for s in ranked:
            txt = norm_ws(s["text"]).lower()
            if txt in seen_text:
                continue
            seen_text.add(txt)
            if score(s, words) < 3:
                continue
            out.append(s)
            if len(out) >= want:
                break
        return out

    if nk == "abstract":
        words = ("we used", "were prepared", "were measured", "was measured", "method", "result",
                 "we found", "we show", "conclude", "retention", "mean", "association", "correlation")
        picked = pick(words, 4)
        note = "extractive abstract: admitted material sentences reused verbatim"
    elif nk == "introduction":
        words = ("previous", "reported", "recent", "studies", "literature", "background", "protocol", "known", "here", "motivat")
        picked = pick(words, 2)
        note = "extractive introduction: admitted material sentences reused verbatim"
    elif nk == "discussion":
        words = ("however", "limitation", "future", "suggest", "indicate", "association", "not evidence", "caveat",
                 "remains", "interpret", "result", "observed", "trend")
        picked = pick(words, 3)
        note = "extractive discussion: admitted material sentences reused verbatim; no causal claim added"
    elif nk == "conclusion":
        words = ("conclude", "in summary", "overall", "we show", "we find", "we report", "retain", "improve", "reduce", "association", "trend")
        picked = pick(words, 2)
        note = "extractive conclusion: admitted material sentences reused verbatim"
    elif nk == "methods":
        words = ("prepared", "synthesized", "measured", "assembled", "cycled", "heated", "mixed", "protocol", "used")
        picked = pick(words, 3)
        note = "extractive methods: admitted material sentences reused verbatim"
    elif nk == "results":
        words = ("table", "figure", "mean", "result", "observed", "found", "showed", "capacity", "correlation", "retention")
        picked = pick(words, 3)
        note = "extractive results: admitted material sentences reused verbatim"
    else:
        return [], ""
    return picked, (note if picked else "")


def render_references(entries: list[dict[str, Any]], cited_keys: set[str]) -> list[str]:
    if not entries:
        return []
    ordered = sorted(entries, key=lambda e: (e.get("first_author_surname", "").lower(), str(e.get("year", "")), e.get("key", "")))
    lines: list[str] = []
    for e in ordered:
        authors = "; ".join(e.get("authors") or []) or "[author missing]"
        parts = [
            f"{authors} ({e.get('year') or '[year missing]'}).",
            f"{e.get('title') or '[title missing]'}.",
        ]
        journal = e.get("journal") or "[journal missing]"
        vol = e.get("volume") or ""
        num = e.get("number") or ""
        pages = e.get("pages") or ""
        tail = journal
        if vol:
            tail += f", {vol}"
        if num:
            tail += f"({num})"
        if pages:
            tail += f", {pages}"
        parts.append(tail + ".")
        if e.get("doi"):
            parts.append(f"doi:{e['doi']}")
        else:
            parts.append("[DOI missing]")
        status = "cited" if e["key"] in cited_keys else "not cited in body"
        flag = "" if not e.get("missing_fields") else f"  <!-- incomplete: {', '.join(e['missing_fields'])} -->"
        lines.append(f"- [{status}] " + " ".join(parts) + f" <!-- key: {e['key']}; source: {e['locator']} -->{flag}")
    return lines


def build(input_dir: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    material = collect_materials(input_dir)
    case = material["case"]
    sections = material["sections"]
    gaps = material["gaps"]
    exceptions = material["exceptions"]
    figures, tables = assign_captions_and_tables(material)
    bibs = material["bibs"]
    conflicts = material["conflicts"]

    # ---- sentence spans
    sentences: list[dict[str, Any]] = []
    sid = 0
    for block in material["prose"]:
        text, linemap = flatten_with_lines(block["lines"])
        parts = split_sentences(text)
        if not parts and text.strip():
            parts = [(0, text.strip())]
        for start, sent in parts:
            sid += 1
            line = linemap[start] if linemap and start < len(linemap) else block["lines"][0][0]
            loc = make_locator(block["file"], line=line, page=block.get("page"))
            section = block.get("section_hint") or ""
            if not section and block.get("infer_section"):
                section = infer_section(sent, sections)
            sentences.append({
                "id": f"S{sid}", "para_id": f"P{len(sentences) + 1}" if False else f"P{block.get('locator', '')}:{block['file']}",
                "text": sent, "locator": loc, "file": block["file"], "line": line,
                "section_hint": section, "subsection": block.get("subsection", ""),
                "from_draft": block["from_draft"], "page": block.get("page"),
                "kind": "sentence",
            })
        # keep paragraph identity stable per block
        if sentences:
            for s in sentences[-len(parts):] if parts else []:
                s["para_id"] = f"P{block['file']}:{block['lines'][0][0]}"

    # ---- allowed numeric facts
    allowed_numbers: dict[str, list[str]] = {}
    source_sentences: set[str] = set()
    source_numeric_rows: list[dict[str, Any]] = []

    def allow(token: str, basis: str) -> None:
        token = token.replace("−", "-").strip()
        if not token:
            return
        allowed_numbers.setdefault(token, [])
        if basis not in allowed_numbers[token]:
            allowed_numbers[token].append(basis)

    for s in sentences:
        if s["from_draft"]:
            continue
        source_sentences.add(norm_ws(s["text"]).lower())
        cleaned = strip_citation_fragments(s["text"])
        for m in NUM_RE.finditer(cleaned):
            tok = m.group(0).replace("−", "-")
            allow(tok, f"source:{s['locator']}")
            source_numeric_rows.append({"value": tok, "locator": s["locator"], "basis": "source sentence", "text": s["text"]})
    for table in tables:
        for row in table.get("rows", []):
            for col, val in row.items():
                if col == "_line":
                    continue
                if NUM_RE.fullmatch(str(val).strip()):
                    tok = str(val).strip().replace("−", "-")
                    allow(tok, f"table cell:{table['locator']}")
    derived_findings = recompute_stats(tables)
    for finding in derived_findings:
        for variant in finding["variants"]:
            allow(variant, f"recomputed {finding['statistic']} from {finding['source']}")

    # ---- citation resolution helpers
    cited_keys: set[str] = set()
    citation_records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    conflict_values = {item["value"] for conf in conflicts for item in conf["items"]}

    def check_citations(sentence: dict[str, Any]) -> tuple[bool, str, list[str]]:
        cites = extract_citations(sentence["text"])
        keys: list[str] = []
        for cite in cites:
            entry = resolve_citation(cite, bibs)
            if entry:
                keys.append(entry["key"])
                cited_keys.add(entry["key"])
                citation_records.append({
                    "sentence_id": sentence["id"], "locator": sentence["locator"],
                    "raw": cite["raw"], "style": cite["style"], "bib_key": entry["key"],
                    "author": entry.get("first_author_surname", ""), "year": entry.get("year", ""),
                    "doi": entry.get("doi", ""),
                })
            else:
                label = cite.get("key") or f"{cite.get('surname', '')} {cite.get('year', '')}".strip()
                issues.append({"kind": "dangling_citation", "detail": label, "sentence_id": sentence["id"],
                               "locator": sentence["locator"], "sentence": sentence["text"]})
                return False, f"citation {label} is not in the local bibliography", keys
        return True, "", keys

    def conflict_hit(text: str) -> str:
        for conf in conflicts:
            bits = [bit for bit in re.split(r"[_\W]+", conf["column"]) if len(bit) >= 3]
            for item in conf["items"]:
                if item["value"] not in text:
                    continue
                if (conf["id"] and conf["id"] in text) or any(bit.lower() in text.lower() for bit in bits):
                    return f"{conf['id']} {conf['column']}"
        return ""

    def decide(s: dict[str, Any]) -> None:
        text = s["text"]
        s["citations"] = []
        hit = conflict_hit(text)
        if hit:
            s["action"] = "hold"
            s["reason"] = f"value is in an unresolved conflict ({hit})"
            return
        ok, who, keys = check_citations(s)
        s["citations"] = keys
        if not ok:
            s["action"] = "hold"
            s["reason"] = who
            return
        if s["from_draft"]:
            cleaned = strip_citation_fragments(text)
            unknown = []
            for m in NUM_RE.finditer(cleaned):
                tok = m.group(0).replace("−", "-")
                if tok not in allowed_numbers:
                    unknown.append(tok)
            if unknown:
                s["action"] = "hold"
                s["reason"] = "draft number is not in the sources: " + ", ".join(dict.fromkeys(unknown))
                return
            if CAUSAL_RE.search(text) and norm_ws(text).lower() not in source_sentences:
                # Allow exact source sentence substring (whitespace-normalized).
                if not any(norm_ws(text).lower() in src for src in source_sentences):
                    s["action"] = "hold"
                    s["reason"] = "draft adds a causal claim that is not a source sentence"
                    return
            if norm_ws(text).lower() in source_sentences:
                s["action"] = "admit"
                s["reason"] = "draft sentence matches a source sentence; numbers and citations sourced"
            else:
                s["action"] = "admit"
                s["reason"] = "draft sentence kept; numbers and citations are sourced"
        else:
            s["action"] = "admit"
            s["reason"] = "source sentence admitted verbatim"

    for s in sentences:
        decide(s)

    # ---- de-duplicate identical admitted sentences, preferring non-draft spans
    chosen: dict[tuple[str, str], dict[str, Any]] = {}
    for s in sentences:
        if s["action"] != "admit":
            continue
        key = (s.get("section_hint") or "", norm_ws(s["text"]).lower())
        prev = chosen.get(key)
        if prev is None:
            chosen[key] = s
        elif prev["from_draft"] and not s["from_draft"]:
            prev["action"] = "deduplicate"
            prev["reason"] = "same sentence admitted from another span"
            chosen[key] = s
        else:
            s["action"] = "deduplicate"
            s["reason"] = "same sentence admitted from another span"

    # ---- assemble sections
    by_section: dict[str, list[dict[str, Any]]] = {sec: [] for sec in sections}
    leftovers: list[dict[str, Any]] = []
    for s in sentences:
        if s["action"] != "admit":
            continue
        sec = s.get("section_hint") or ""
        if sec in by_section:
            by_section[sec].append(s)
        else:
            leftovers.append(s)

    # Set of all admitted sentences for derived sections.
    admitted = [s for s in sentences if s["action"] == "admit"]
    globals()["_USED_SENTENCE_IDS"] = {s["id"] for s in admitted}
    modes: dict[str, str] = {}
    derived_sentences: list[dict[str, Any]] = []
    missing: list[str] = []
    present: list[str] = []
    section_lines: dict[str, list[str]] = {}

    # Avoid duplicate derived usage across sections by tracking local picks.
    used_derived: set[str] = set()
    for sec in sections:
        blk = [f"## {sec}", ""]
        kept_here = by_section.get(sec, [])
        # tables belong in Results (or in a separate block if Results is absent)
        if norm_key(sec) == "results" and tables:
            for table in tables:
                if table.get("caption"):
                    blk.append(f"**{table['id']}.** {re.sub(r'^\\s*(?:\\*\\*)?(?:table|表)\\s*\\d+[.:：)\\-]\\s*', '', table['caption'], flags=re.I)}")
                    blk.append("")
                blk.append("| " + " | ".join(table["header"]) + " |")
                blk.append("| " + " | ".join("---" for _ in table["header"]) + " |")
                for row in table.get("rows", []):
                    blk.append("| " + " | ".join(str(row.get(col, "")) for col in table["header"]) + " |")
                blk.append("")
                blk.append(f"<!-- source: {table['locator']} -->")
                blk.append("")
            for conf in conflicts:
                quoted = "; ".join(f"{it['value']} ({it['locator']})" for it in conf["items"])
                blk.append(f"[CONFLICT] {conf['id']} {conf['column']}: {quoted}. Neither value was selected.")
                blk.append("")
        if norm_key(sec) == "references":
            refs = render_references(bibs, cited_keys)
            if refs:
                blk.extend(refs)
                blk.append("")
                present.append(sec)
                modes[sec] = "rendered"
            else:
                blk.append("[MISSING] No bibliography entry was found in the materials. Human confirmation needed.")
                blk.append("")
                missing.append(sec)
                modes[sec] = "missing"
            section_lines[sec] = blk
            continue
        # paragraphs of admitted sentences
        para_order: list[str] = []
        para_map: dict[str, list[dict[str, Any]]] = {}
        for s in kept_here:
            pid = s["para_id"]
            if pid not in para_map:
                para_map[pid] = []
                para_order.append(pid)
            para_map[pid].append(s)
        if kept_here:
            for pid in para_order:
                group = para_map[pid]
                locs = sorted({s["locator"] for s in group})
                blk.append("<!-- sources: " + " ".join(locs) + " -->")
                blk.append(" ".join(f"{s['text']} <!-- {s['id']} -->" for s in group))
                blk.append("")
            present.append(sec)
            modes[sec] = "admitted" if norm_key(sec) != "results" or not tables else "admitted+table"
        elif norm_key(sec) == "results" and tables:
            present.append(sec)
            modes[sec] = "table"
        else:
            # Try extractive derivation for summary/body sections that have material.
            if norm_key(sec) in {"abstract", "introduction", "discussion", "conclusion", "methods", "results"}:
                picked, note = derive_section(sec, admitted, sections)
                allow_reuse = norm_key(sec) in {"abstract", "discussion", "conclusion"}
                picked = [p for p in picked if p["id"] not in used_derived or allow_reuse]
                if picked:
                    for p in picked:
                        used_derived.add(p["id"])
                        if not any(d["sentence_id"] == p["id"] and d["section"] == sec for d in derived_sentences):
                            derived_sentences.append({"section": sec, "sentence_id": p["id"], "text": p["text"],
                                                      "locator": p["locator"], "reason": note})
                    blk.append("<!-- derived extractive summary; sources: " + " ".join(sorted({p['locator'] for p in picked})) + " -->")
                    blk.append(" ".join(f"{p['text']} <!-- derived:{sec} -->" for p in picked))
                    blk.append("")
                    present.append(sec)
                    modes[sec] = "derived_extractive"
                else:
                    blk.append("[MISSING] No admitted source sentence for this required section. Human confirmation needed.")
                    blk.append("")
                    missing.append(sec)
                    modes[sec] = "missing"
            else:
                blk.append("[MISSING] No admitted source sentence for this required section. Human confirmation needed.")
                blk.append("")
                missing.append(sec)
                modes[sec] = "missing"
        section_lines[sec] = blk

    # ---- figure/table appendices
    extra: list[str] = []
    if figures:
        extra.extend(["## Figures and Tables", ""])
        for fig in figures:
            cap_text = re.sub(r"^\s*(?:\*\*)?(?:figure|fig\.?|图)\s*\d{1,3}[.:：)\-]\s*", "", fig["text"], flags=re.I)
            extra.append(f"**{fig['id']}.** {cap_text}  <!-- source: {fig['locator']} -->")
            extra.append("")
        if tables:
            extra.append("Tables are rendered in the Results section." if "Results" in sections else "")
            extra.append("")
    if tables and "Results" not in sections:
        extra.extend(["## Tables", ""])
        for table in tables:
            if table.get("caption"):
                extra.append(f"**{table['id']}.** {table['caption']}")
                extra.append("")
            extra.append("| " + " | ".join(table["header"]) + " |")
            extra.append("| " + " | ".join("---" for _ in table["header"]) + " |")
            for row in table.get("rows", []):
                extra.append("| " + " | ".join(str(row.get(col, "")) for col in table["header"]) + " |")
            extra.append("")
            extra.append(f"<!-- source: {table['locator']} -->")
            extra.append("")

    # ---- evidence map and change notes
    fact_sentence_ids: set[str] = set()
    for s in sentences:
        if s["action"] != "admit":
            continue
        cleaned = strip_citation_fragments(s["text"])
        if NUM_RE.search(cleaned) or extract_citations(s["text"]) or s["from_draft"]:
            fact_sentence_ids.add(s["id"])
    for d in derived_sentences:
        fact_sentence_ids.add(d["sentence_id"])
    if fact_sentence_ids:
        extra.extend(["## Evidence Map", "", "| ID | Section | Status | Locator | Note |", "| --- | --- | --- | --- | --- |"])
        seen_rows: set[str] = set()
        for s in sentences:
            if s["id"] not in fact_sentence_ids and s["action"] != "hold":
                continue
            if s["id"] in seen_rows:
                continue
            seen_rows.add(s["id"])
            status = "admitted" if s["action"] == "admit" else "held"
            note = s.get("reason", "")
            if s.get("citations"):
                note = (note + "; " if note else "") + "cite:" + ",".join(s["citations"])
            sec = s.get("section_hint") or "Notes"
            text_preview = norm_ws(s["text"]).replace("|", "\\|")[:160]
            extra.append(f"| {s['id']} | {sec} | {status} | {s['locator']} | {note} |")
        for d in derived_sentences:
            text_preview = ""
            extra.append(f"| derived:{d['section']} | {d['section']} | derived-extractive | {d['locator']} | {d['reason']} |")
        extra.append("")
    holds = [s for s in sentences if s["action"] == "hold"]
    if holds or derived_sentences or conflicts or missing or gaps:
        extra.extend(["## Source & Change Notes", ""])
        if holds:
            extra.append(f"- Held {len(holds)} sentence(s) out of the manuscript (see Evidence Map).")
        if derived_sentences:
            extra.append(f"- Derived {len(derived_sentences)} required section(s) extractively from admitted material sentences; no new facts added.")
        if conflicts:
            extra.append(f"- {len(conflicts)} conflicting measurement(s) left unresolved and quoted with [CONFLICT].")
        if missing:
            extra.append("- Missing required sections: " + ", ".join(missing))
        if gaps:
            for gap in gaps:
                extra.append(f"- Material note: {gap}")
        extra.append("")

    manuscript_lines = [f"# Manuscript ({case_id_of(case)})", ""]
    manuscript_lines.extend(["<!-- Sentence-level source admission gate. Every admitted sentence carries a source locator. Held sentences are listed in the Evidence Map. -->", ""])
    for sec in sections:
        manuscript_lines.extend(section_lines.get(sec, []))
    manuscript_lines.extend(extra)
    manuscript = "\n".join(manuscript_lines).rstrip() + "\n"
    (output / "manuscript.md").write_text(manuscript, encoding="utf-8")

    # ---- ledger / maps / result
    ledger = []
    for s in sentences:
        ledger.append({
            "id": s["id"], "action": s["action"], "reason": s.get("reason", ""),
            "locator": s["locator"], "section": s.get("section_hint") or "",
            "from_draft": s["from_draft"], "text": s["text"], "citations": s.get("citations", []),
        })
    (output / "admission_ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    citation_map = {
        "entries": bibs,
        "bindings": citation_records,
        "cited_keys": sorted(cited_keys),
        "orphan_keys": sorted({e["key"] for e in bibs} - cited_keys),
        "issues": [i for i in issues if i.get("kind") in {"dangling_citation", "orphan_reference"}],
    }
    for e in bibs:
        if e["key"] not in cited_keys:
            citation_map["issues"].append({"kind": "orphan_reference", "detail": e["key"], "locator": e["locator"]})
    (output / "citation_map.json").write_text(json.dumps(citation_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    completeness = {
        "required_sections": sections,
        "sections_present": present,
        "sections_missing": missing,
        "section_modes": modes,
        "tables": [{"id": t["id"], "source": t["file"], "columns": t["header"], "rows": t["row_count"]} for t in tables],
        "figures": [{"id": f["id"], "locator": f["locator"], "caption": f["text"]} for f in figures],
        "bibliography_entries": len(bibs),
        "cited_references": len(cited_keys),
        "derived_sentences": derived_sentences,
    }
    (output / "completeness.json").write_text(json.dumps(completeness, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    dangling_refs: list[dict[str, Any]] = []
    known_figs = {f["id"].lower() for f in figures}
    known_tabs = {t["id"].lower() for t in tables}
    for s in sentences:
        if s["action"] != "admit":
            continue
        for m in FIG_REF_RE.finditer(s["text"]):
            label = m.group(1) or m.group(2)
            if f"figure {label}".lower() not in known_figs and f"图{label}" not in known_figs:
                dangling_refs.append({"kind": "dangling_figure_ref", "detail": f"Figure {label}", "locator": s["locator"]})
        for m in TABLE_REF_RE.finditer(s["text"]):
            label = m.group(1) or m.group(2)
            if f"table {label}".lower() not in known_tabs and f"表{label}" not in known_tabs:
                dangling_refs.append({"kind": "dangling_table_ref", "detail": f"Table {label}", "locator": s["locator"]})

    consistency = {
        "tables": [{"id": t["id"], "source": t["file"], "rows": t["row_count"], "columns": t["header"]} for t in tables],
        "conflicts": conflicts,
        "recomputed_statistics": derived_findings,
        "dangling_references": dangling_refs,
        "incomplete_bibliography": [{"key": e["key"], "missing_fields": e["missing_fields"]} for e in bibs if e.get("missing_fields")],
    }
    (output / "consistency_report.json").write_text(json.dumps(consistency, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    facts = []
    for s in sentences:
        if s["action"] != "admit":
            continue
        cleaned = strip_citation_fragments(s["text"])
        has_num = bool(NUM_RE.search(cleaned))
        cites = extract_citations(s["text"])
        if not has_num and not cites and not s["from_draft"]:
            continue
        kind = "numeric" if has_num else ("citation" if cites else "draft_sentence")
        facts.append({
            "claim_id": s["id"], "section": s.get("section_hint") or "", "locator": s["locator"],
            "text": s["text"], "kind": kind, "source": s["locator"],
            "citations": s.get("citations", []), "reason": s.get("reason", ""),
        })
    for d in derived_sentences:
        facts.append({"claim_id": f"derived:{d['section']}", "section": d["section"], "locator": d["locator"],
                      "text": d["text"], "kind": "derived_extractive", "source": d["locator"],
                      "citations": extract_citations(d["text"]), "reason": d["reason"]})

    uncertainty: list[dict[str, Any]] = []
    for s in holds:
        uncertainty.append({"type": "held", "detail": f"{s['locator']}: {s['reason']}", "sentence_id": s["id"], "text": s["text"]})
    for conf in conflicts:
        uncertainty.append({"type": "conflict", "detail": f"{conf['file']} {conf['id']} {conf['column']} = {conf['values']}"})
    for gap in gaps:
        uncertainty.append({"type": "material_gap", "detail": gap})
    for exc in exceptions:
        uncertainty.append({"type": "exception", "detail": exc})
    for issue in citation_map["issues"]:
        uncertainty.append({"type": issue["kind"], "detail": issue.get("detail", ""), "locator": issue.get("locator", "")})
    for dr in dangling_refs:
        uncertainty.append({"type": dr["kind"], "detail": dr["detail"], "locator": dr["locator"]})

    change_records = [
        {"id": s["id"], "action": s["action"], "reason": s.get("reason", ""),
         "locator": s["locator"], "section": s.get("section_hint") or "",
         "from_draft": s["from_draft"], "text": s["text"]}
        for s in sentences
    ]
    for d in derived_sentences:
        change_records.append({"id": f"derived:{d['section']}", "action": "derived_extractive",
                               "reason": d["reason"], "locator": d["locator"], "section": d["section"],
                               "text": d["text"]})

    limits: list[str] = []
    if missing:
        limits.append("missing required sections: " + ", ".join(missing))
    if conflicts:
        limits.append(f"{len(conflicts)} conflicting measurement(s) left unresolved")
    if holds:
        limits.append(f"{len(holds)} sentence(s) held out of the manuscript")
    if gaps:
        limits.extend(gaps)
    status = "partial" if (missing or conflicts or gaps or not admitted) else "success"

    target = {
        "path": "manuscript.md",
        "format": str(case.get("format") or "markdown"),
        "sections_present": present,
        "sections_missing": missing,
        "section_modes": modes,
        "tables": [{"id": t["id"], "source": t["file"], "rows": t["row_count"]} for t in tables],
        "figures": [{"id": f["id"], "source": f["locator"]} for f in figures],
    }
    boundary = {
        "human_confirmation": [s.get("reason", "") for s in holds[:50]],
        "material_gaps": gaps,
        "exceptions": exceptions,
        "conflicts": conflicts,
        "held_count": len(holds),
    }
    filled = {
        "case_id": case_id_of(case),
        "target_product": target,
        "deliverable": target,
        "fact_source_map": facts,
        "preserved_facts": [f for f in facts if f["kind"] != "derived_extractive"],
        "evidence_map": [{"id": s["id"], "locator": s["locator"], "section": s.get("section_hint") or "", "action": s["action"]} for s in sentences],
        "version_boundary": boundary,
        "change_log": change_records,
        "change_records": change_records,
        "status": status,
        "outcome": status,
        "uncertainty": uncertainty,
        "sources": material["sources"],
        "citation_map": citation_map,
        "completeness": completeness,
        "consistency_report": consistency,
        "derived_sections": derived_sentences,
    }
    contract = prefill(case.get("output_contract"), filled)
    result = {
        "case_id": case_id_of(case),
        "output_contract": contract,
        "status": status,
        "outcome": status,
        "status_reason": "Sentence-level admission gate wrote an editable manuscript; every admitted sentence has a source locator; held sentences and conflicts stay out of the chosen wording.",
        "sources": material["sources"],
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits,
        "target_product": target,
        "fact_source_map": facts,
        "version_boundary": boundary,
        "citation_map": citation_map,
        "completeness": completeness,
        "consistency_report": consistency,
        "derived_sections": derived_sentences,
    }
    for key, value in contract.items():
        result.setdefault(key, value)
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "fact_source_map.json").write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "evidence_map.json").write_text(
        json.dumps([{"id": s["id"], "section": s.get("section_hint") or "", "action": s["action"],
                     "locator": s["locator"], "reason": s.get("reason", ""), "text": s["text"],
                     "citations": s.get("citations", [])} for s in sentences],
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Self-audit of the generated manuscript.
    verify_result = verify_manuscript(manuscript, material, case)
    (output / "verify_report.json").write_text(json.dumps(verify_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def prefill(raw: Any, filled: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict) or not raw:
        keys = list(filled)
    elif isinstance(raw.get("fields"), list):
        keys = [str(x) for x in raw["fields"]]
    elif isinstance(raw.get("required"), list):
        keys = [str(x) for x in raw["required"]]
    else:
        keys = [str(k) for k in raw if k not in {"fields", "required", "optional"}]
    out: dict[str, Any] = {}
    for key in keys:
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
        else:
            out[key] = filled.get(key, raw.get(key, "") if isinstance(raw, dict) else "")
    return out


# --------------------------------------------------------------------------- verification

def verify_manuscript(text: str, material: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    sections = material["sections"]
    bibs = material["bibs"]
    conflicts = material["conflicts"]
    tables = material["tables"]
    figures = material["figures"] if "figures" in material else []

    heads = []
    section_text: dict[str, list[str]] = {}
    current_head = ""
    for line in text.splitlines():
        m = re.match(r"^#{1,3}\s*(.+?)\s*$", line.strip())
        if m:
            current_head = norm_key(m.group(1))
            heads.append(m.group(1).strip())
            section_text.setdefault(current_head, [])
        elif current_head:
            section_text[current_head].append(line)
    present = []
    missing = []
    for sec in sections:
        if any(norm_key(h) == norm_key(sec) for h in heads):
            present.append(sec)
        else:
            missing.append(sec)

    # Allowed numbers from material.
    allowed: set[str] = set()
    source_sentences: set[str] = set()
    for block in material["prose"]:
        if block.get("from_draft"):
            continue
        t, _ = flatten_with_lines(block["lines"])
        for _, sent in split_sentences(t):
            source_sentences.add(norm_ws(sent).lower())
            cleaned = strip_citation_fragments(sent)
            for m in NUM_RE.finditer(cleaned):
                allowed.add(m.group(0).replace("−", "-"))
    for table in tables:
        for row in table.get("rows", []):
            for col, val in row.items():
                if col == "_line":
                    continue
                if NUM_RE.fullmatch(str(val).strip()):
                    allowed.add(str(val).strip().replace("−", "-"))
    derived_findings = recompute_stats(tables)
    for f in derived_findings:
        for v in f["variants"]:
            allowed.add(v)

    body = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    body = re.sub(r"^#\s+.*$", " ", body, flags=re.M)
    body = re.sub(r"\[src:[^\]]*\]", " ", body)
    body = re.sub(r"`[^`]*`", " ", body)
    body = LOCATOR_RE.sub(" ", body)
    body = DOI_RE.sub(" ", body)
    body = URL_RE.sub(" ", body)
    issues: list[dict[str, Any]] = []
    for sec in missing:
        issues.append({"kind": "missing_section", "detail": sec})
    for sec in present:
        raw_body = "\n".join(section_text.get(norm_key(sec), []))
        clean_body = re.sub(r"<!--.*?-->", " ", raw_body, flags=re.S).strip()
        if not clean_body or "[MISSING]" in clean_body:
            issues.append({"kind": "missing_section_content", "detail": sec})
    # Only check sentences in body sections; skip Evidence Map / Source notes tables (handled separately).
    skip_sections = {"evidence map", "source & change notes", "figures and tables", "tables", "notes", "references"}
    current_sec = ""
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            current_sec = norm_key(stripped[3:])
            continue
        if not stripped or current_sec in skip_sections or stripped.startswith("|"):
            continue
        # split the line into sentences
        for _, sent in split_sentences(stripped):
            if not sent:
                continue
            # unresolved citations
            for cite in extract_citations(sent):
                if resolve_citation(cite, bibs) is None:
                    label = cite.get("key") or f"{cite.get('surname', '')} {cite.get('year', '')}".strip()
                    issues.append({"kind": "dangling_citation", "detail": label, "sentence": sent})
            cleaned = strip_citation_fragments(sent)
            for m in NUM_RE.finditer(cleaned):
                tok = m.group(0).replace("−", "-")
                if tok not in allowed:
                    issues.append({"kind": "unsourced_number", "detail": tok, "sentence": sent})
            if CAUSAL_RE.search(sent) and norm_ws(sent).lower() not in source_sentences:
                if not any(norm_ws(sent).lower() in src for src in source_sentences):
                    issues.append({"kind": "causal_claim_not_in_source", "detail": "sentence carries causal wording", "sentence": sent})
            for conf in conflicts:
                if any(it["value"] in sent for it in conf["items"]) and conf["id"] and conf["id"] in sent:
                    # A conflict quotation in the manuscript should be in a [CONFLICT] line; flag unmarked uses.
                    if "[CONFLICT]" not in sent and "CONFLICT" not in sent:
                        issues.append({"kind": "unmarked_conflict_use", "detail": f"{conf['id']} {conf['column']}", "sentence": sent})
    # de-duplicate identical issues
    uniq = []
    seen = set()
    for it in issues:
        sig = (it.get("kind"), it.get("detail"), it.get("sentence"))
        if sig not in seen:
            seen.add(sig)
            uniq.append(it)
    counts: dict[str, int] = {}
    for it in uniq:
        counts[it["kind"]] = counts.get(it["kind"], 0) + 1
    return {
        "passed": not uniq,
        "checked_sections_present": present,
        "checked_sections_missing": missing,
        "issue_counts": counts,
        "issues": uniq[:200],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sentence-level source admission gate for academic manuscripts")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--verify", default=None, help="audit a manuscript file against the materials instead of building one")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    if args.verify:
        path = Path(args.verify)
        if not path.is_file():
            print(f"ERROR: manuscript not found: {path}")
            return 2
        material = collect_materials(input_dir)
        figures, tables = assign_captions_and_tables(material)
        material["figures"] = figures
        material["tables"] = tables
        report = verify_manuscript(read_text(path), material, material["case"])
        output.mkdir(parents=True, exist_ok=True)
        report["checked_file"] = str(path)
        (output / "verify_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PASS" if report["passed"] else "FAIL", "issues:", report["issue_counts"])
        return 0 if report["passed"] else 1
    result = build(input_dir, work, output)
    print(result["status"], result["case_id"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
