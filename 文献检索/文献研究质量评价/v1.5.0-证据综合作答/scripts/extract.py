#!/usr/bin/env python3
"""Extract page/line/section-indexed text from PDF, Markdown and plain text.

The extractor is the only place that talks to files. Every quote the grader
emits is anchored to a locator {file, page, line, section, table} produced
here, so a second reader can reopen the original document at the same spot.

No network access. PDFs are read with the system ``pdftotext`` binary; a PDF
without a text layer yields zero pages of text and is reported, not guessed.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

CANONICAL_SECTIONS = (
    "title",
    "abstract",
    "introduction",
    "methods",
    "results",
    "discussion",
    "conclusion",
    "references",
    "acknowledgments",
    "body",
)

_HEADER = re.compile(
    r"^\s{0,4}(?:#{1,6}\s+)?(?:\d+(?:\.\d+){0,3}[.)\s]+)?"
    r"(abstract|summary|introduction|background|aims?|objectives?|"
    r"materials and methods|patients and methods|subjects and methods|"
    r"methods?|methodology|study design|design|participants|subjects|"
    r"statistical analysis|statistics|outcomes?|endpoints?|"
    r"results?|findings?|"
    r"discussion|conclusions?|"
    r"references|bibliography|"
    r"acknowledg\w*|funding|conflict\w* of interest|"
    r"摘要|引言|背景|目的|方法|材料与方法|对象与方法|研究方法|统计学分析|"
    r"结果|讨论|结论|参考文献|致谢|基金)\b",
    re.I,
)

_CANON = {
    "abstract": "abstract",
    "summary": "abstract",
    "摘要": "abstract",
    "introduction": "introduction",
    "background": "introduction",
    "aim": "introduction",
    "aims": "introduction",
    "objective": "introduction",
    "objectives": "introduction",
    "引言": "introduction",
    "背景": "introduction",
    "目的": "introduction",
    "materials and methods": "methods",
    "patients and methods": "methods",
    "subjects and methods": "methods",
    "method": "methods",
    "methods": "methods",
    "methodology": "methods",
    "study design": "methods",
    "participants": "methods",
    "subjects": "methods",
    "statistical analysis": "methods",
    "statistics": "methods",
    "outcome": "methods",
    "outcomes": "methods",
    "endpoint": "methods",
    "endpoints": "methods",
    "方法": "methods",
    "材料与方法": "methods",
    "对象与方法": "methods",
    "研究方法": "methods",
    "统计学分析": "methods",
    "result": "results",
    "results": "results",
    "finding": "results",
    "findings": "results",
    "结果": "results",
    "discussion": "discussion",
    "讨论": "discussion",
    "conclusion": "conclusion",
    "conclusions": "conclusion",
    "结论": "conclusion",
    "references": "references",
    "bibliography": "references",
    "参考文献": "references",
    "acknowledgement": "acknowledgments",
    "acknowledgements": "acknowledgments",
    "acknowledgment": "acknowledgments",
    "acknowledgments": "acknowledgments",
    "funding": "acknowledgments",
    "conflict of interest": "acknowledgments",
    "conflicts of interest": "acknowledgments",
    "致谢": "acknowledgments",
    "基金": "acknowledgments",
    "title": "title",
}

_TABLE_CAPTION = re.compile(r"^\s*(table|表)\s*(\d+[a-z]?)", re.I)


@dataclass
class DocLine:
    page: int
    line: int
    section: str
    text: str
    table: str | None = None


@dataclass
class Document:
    doc_id: str
    path: str
    suffix: str
    text: str
    pages: list[str]
    lines: list[DocLine] = field(default_factory=list)
    sections_seen: set[str] = field(default_factory=set)
    extract_error: str | None = None

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def locator(self, ln: DocLine) -> dict:
        loc = {
            "file": self.doc_id,
            "page": ln.page,
            "line": ln.line,
            "section": ln.section,
        }
        if ln.table:
            loc["table"] = ln.table
        return loc


def _pdftotext(path: Path) -> tuple[str, str | None]:
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return "", "pdftotext_missing"
    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"pdftotext_exit_{proc.returncode}"
        return (proc.stdout or ""), err
    return proc.stdout or "", None


def _section_of(line: str, current: str) -> str:
    raw = line.strip()
    if not raw or len(raw) > 90:
        return current
    match = _HEADER.match(raw)
    if not match:
        return current
    keyword = match.group(1).lower()
    # "96 participants were enrolled." must not become a Participants header:
    # people-count lines start with a bare number; real headers do not.
    if keyword in ("participants", "subjects") and re.match(r"^\d", raw):
        return current
    if keyword in ("participants", "subjects"):
        rest = raw[match.end():].strip(" :：.-—")
        if rest:
            return current
        return "methods"
    rest = raw[match.end():].strip(" :：.-—")
    if len(rest) > 40:
        return current
    return _CANON.get(keyword, _CANON.get(match.group(1), current))


def _index(text: str, pages: list[str], doc: Document) -> None:
    """Walk pages; assign (page, line, section, table) to every content line."""
    section = "body"
    current_table: str | None = None
    seen_header = False
    title_marked = False
    for page_no, page_text in enumerate(pages, start=1):
        for line_no, raw in enumerate(page_text.splitlines(), start=1):
            stripped = raw.strip()
            if not stripped:
                current_table = None
                continue
            caption = _TABLE_CAPTION.match(stripped)
            new_section = _section_of(raw, section)
            if new_section != section:
                section = new_section
                seen_header = True
                doc.sections_seen.add(section)
                current_table = None
                continue
            if not seen_header and not title_marked and section == "body":
                # the first content line before any header is the title block;
                # it is abstract-level evidence, never methods-level
                doc.sections_seen.add("title")
                doc.lines.append(DocLine(page_no, line_no, "title", stripped, current_table))
                title_marked = True
                continue
            if caption:
                current_table = f"Table {caption.group(2)}"
                doc.lines.append(
                    DocLine(page_no, line_no, section, stripped, current_table)
                )
                continue
            if section in ("references", "acknowledgments"):
                continue
            doc.lines.append(DocLine(page_no, line_no, section, stripped, current_table))


def load_document(path: Path, doc_id: str | None = None) -> Document:
    """Read one file into a Document. Never raises; errors land on the record."""
    doc_id = doc_id or path.name
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text, err = _pdftotext(path)
    else:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            err = None
        except Exception as exc:  # noqa: BLE001
            text, err = "", f"{type(exc).__name__}: {exc}"
    pages = [p for p in text.split("\f")]
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    if not pages:
        pages = [""]
    if suffix != ".pdf":
        pages = [text] if text.strip() else pages
    doc = Document(doc_id=doc_id, path=str(path), suffix=suffix, text=text, pages=pages, extract_error=err)
    _index(text, pages, doc)
    return doc


def normalize(text: str) -> str:
    """Whitespace/quote/dash folding used by every quote comparison."""
    out = text.replace("’", "'").replace("‘", "'")
    out = out.replace("“", '"').replace("”", '"')
    out = out.replace("–", "-").replace("—", "-").replace("−", "-")
    out = re.sub(r"\s+", " ", out)
    return out.strip()


def page_text(doc: Document, page: int) -> str:
    if 1 <= page <= len(doc.pages):
        return doc.pages[page - 1]
    return ""


def find_quote(doc: Document, quote: str, page: int | None = None) -> bool:
    """True when the normalized quote appears in the document (or the page)."""
    needle = normalize(quote)
    if not needle:
        return False
    if page is not None:
        return needle in normalize(page_text(doc, page))
    return needle in normalize(doc.text)
