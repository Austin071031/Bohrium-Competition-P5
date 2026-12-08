#!/usr/bin/env python3
"""Mechanical case preparation for citation-fact-audit.

This script extracts text, sentences, citation bindings, numeric triples,
requirements and a stratified review queue.  It deliberately makes no
scientific judgement: every verdict belongs to the reviewing model.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SECTION_ALIASES = {
    "abstract": "abstract", "summary": "abstract", "摘要": "abstract",
    "method": "methods", "methods": "methods", "materials and methods": "methods",
    "方法": "methods", "材料与方法": "methods", "研究方法": "methods",
    "result": "results", "results": "results", "结果": "results",
    "discussion": "discussion", "讨论": "discussion",
    "reference": "references", "references": "references", "参考文献": "references",
    "introduction": "introduction", "引言": "introduction", "前言": "introduction",
    "conclusion": "conclusion", "conclusions": "conclusion", "结论": "conclusion",
}
SECTION_KEYS = ["abstract", "methods", "results", "discussion", "references"]
CATEGORY_RULE = {
    "fact": "A2", "citation_support": "B2", "method": "C1",
    "statistics": "D1", "argument": "E1", "norms": "F3",
}
CATEGORY_NAMES = list(CATEGORY_RULE)
TEXT_EXTS = {".md", ".markdown", ".txt", ".tex", ".html", ".htm", ".csv"}
OTHER_EXTS = {".pdf", ".docx"}
MARKER_RE = re.compile(r"^\s*<!--\s*page\s+(\d+)\s*-->\s*$", re.I)
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\]\)]+", re.I)
CITE_RE = re.compile(r"\[([0-9][0-9,\s\-–]*)\]")
NARRATIVE_RE = re.compile(r"\(([A-Z][A-Za-z'’\-]+)(?:\s+et\s+al\.)?,?\s+(\d{4})\)")
NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def nspace(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
    raw = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|section)>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    raw = raw.replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", raw)


def docx_to_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"(?i)</w:p>", "\n", xml)
    xml = re.sub(r"(?s)<[^>]+>", "", xml)
    return html.unescape(xml)


def pdftotext(path: Path) -> Tuple[str, int, str]:
    if not shutil.which("pdftotext"):
        return "", 0, "pdftotext_missing"
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
        )
    except Exception as exc:  # noqa: BLE001
        return "", 0, "pdftotext_error:%s" % exc.__class__.__name__
    if proc.returncode != 0:
        return "", 0, "pdftotext_rc_%s" % proc.returncode
    text = proc.stdout.decode("utf-8", "replace")
    pages = text.count("\f") + 1 if "\f" in text else 1
    return text, pages, "ok"


def pypdf_text(path: Path) -> Tuple[str, int, str]:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:
        return "", 0, "pypdf_missing"
    try:
        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages:
            chunks.append(page.extract_text() or "")
        return "\n\f\n".join(chunks), len(chunks), "ok"
    except Exception as exc:  # noqa: BLE001
        return "", 0, "pypdf_error:%s" % exc.__class__.__name__


def byte_text(path: Path) -> Tuple[str, int, str]:
    data = path.read_bytes()
    decoded = data.decode("utf-8", "ignore")
    chunks = re.findall(r"[\x20-\x7e\u00a0-\uffff]{20,}", decoded)
    text = "\n".join(chunks)
    # A raw PDF contains object tables, MediaBox strings and operators.  Only
    # accept the byte fallback when it contains several natural-language
    # phrases; otherwise a blank/scanned PDF would acquire fake "text".
    phrases = re.findall(r"[A-Za-z]{3,}(?:\s+[A-Za-z]{3,}){2,}", text)
    if len(phrases) < 3:
        return "", 1, "byte_scan_low_confidence"
    return text, 1, "byte_scan"


def ocr_pdf(path: Path) -> Tuple[str, int, str]:
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return "", 0, "ocr_tools_missing"
    tmp = Path(tempfile.mkdtemp(prefix="audit-ocr-"))
    try:
        proc = subprocess.run(
            ["pdftoppm", "-r", "150", "-png", "-f", "1", "-l", "20", str(path), str(tmp / "page")],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
        )
        if proc.returncode != 0:
            return "", 0, "pdftoppm_error"
        pages = sorted(tmp.glob("page-*.png"))
        chunks = []
        for image in pages:
            run = subprocess.run(
                ["tesseract", str(image), "stdout", "-l", "eng"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90,
            )
            if run.returncode == 0:
                chunks.append(run.stdout.decode("utf-8", "replace"))
        return "\n\f\n".join(chunks), len(chunks), "ok" if chunks else "ocr_empty"
    except Exception as exc:  # noqa: BLE001
        return "", 0, "ocr_error:%s" % exc.__class__.__name__
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def extract_material(path: Path) -> Dict[str, Any]:
    ext = path.suffix.lower()
    notes: List[str] = []
    pages = 1
    if ext == ".pdf":
        text, pages, status = pdftotext(path)
        if not text.strip():
            text2, pages2, status2 = pypdf_text(path)
            if text2.strip():
                text, pages, status = text2, pages2, status2
            else:
                notes.append(status)
                notes.append(status2)
                text, pages, status = byte_text(path)
        ratio = len(nspace(text)) / max(pages, 1)
        if ratio < 200:
            ocr_text, ocr_pages, ocr_status = ocr_pdf(path)
            if ocr_text.strip():
                text, pages = ocr_text, max(ocr_pages, 1)
                ratio = len(nspace(text)) / max(pages, 1)
                notes.append("ocr_used")
            else:
                notes.append("ocr_unavailable_or_empty:" + ocr_status)
        scanned = ratio < 200
        return {"text": text, "pages": pages, "scanned": scanned,
                "text_layer_ratio": round(ratio, 1), "notes": notes,
                "kind": "pdf", "line_map": not scanned}
    if ext == ".docx":
        return {"text": docx_to_text(path), "pages": 1, "scanned": False,
                "text_layer_ratio": 1.0, "notes": [], "kind": "docx", "line_map": True}
    if ext in {".html", ".htm"}:
        return {"text": html_to_text(read_text(path)), "pages": 1, "scanned": False,
                "text_layer_ratio": 1.0, "notes": [], "kind": "html", "line_map": True}
    return {"text": read_text(path), "pages": 1, "scanned": False,
            "text_layer_ratio": 1.0, "notes": [], "kind": ext.lstrip(".") or "text",
            "line_map": True}


def split_pages(text: str, pages: int) -> str:
    if "\f" not in text:
        return text
    chunks = text.split("\f")
    out: List[str] = []
    for index, chunk in enumerate(chunks, 1):
        if index > 1:
            out.append("<!-- page %d -->" % index)
        out.append(chunk)
    return "\n".join(out)


def section_from_heading(raw: str) -> Optional[str]:
    value = re.sub(r"[*_`]", "", raw).strip()
    value = re.sub(r"^(?:\d+(?:\.\d+)*[.)]?|[IVX]+[.)])\s*", "", value)
    value = re.sub(r"\s*[:：]\s*$", "", value)
    key = value.strip().lower()
    return SECTION_ALIASES.get(key)


def classify_claim(text: str) -> str:
    low = text.lower()
    if re.search(r"\bp\s*[=<>]|confidence interval|\bci\b|95%|p\s*值|置信区间", low):
        return "statistical"
    if re.search(r"\bwe (measured|surveyed|randomi[sz]ed|assigned|analysed|analyzed)\b|方法|participants were", low):
        return "method"
    if re.search(r"\b(cause|causal|leads? to|results? in|increases?|decreases?|improves?|reduces?)\b|导致|因果|提高|降低", low):
        return "causal"
    if re.search(r"\b(first|only|best|novel|unprecedented)\b|首次|唯一|最佳|创新", low):
        return "novelty"
    if re.search(r"\b(more|less|higher|lower|greater|compared)\b|高于|低于|相比", low):
        return "comparative"
    if re.search(r"\bshould\b|\bmust\b|\bneed to\b|应当|必须", low):
        return "normative"
    return "descriptive"


def has_citation(text: str) -> bool:
    return bool(CITE_RE.search(text) or NARRATIVE_RE.search(text) or re.search(r"\bet al\.", text, re.I))


def has_number(text: str) -> bool:
    return bool(NUM_RE.search(text))


def make_line_map(text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    page = 1
    for index, line in enumerate(text.split("\n"), 1):
        marker = MARKER_RE.match(line)
        if marker:
            page = int(marker.group(1))
        rows.append({"line": index, "page": page, "text": line})
    if rows and rows[-1]["text"] == "":
        rows.pop()
    return rows


def locator_for(material: Dict[str, Any], line_map: List[Dict[str, Any]], start: int, end: int) -> str:
    page = next((row["page"] for row in line_map if row["line"] == start), 1)
    prefix = material["path"]
    if material.get("pages", 1) > 1 or material.get("kind") == "pdf":
        prefix += ":p%d" % page
    return "%s:L%d-L%d" % (prefix, start, end)


def split_sentences(buffer: str, base_line: int) -> List[Tuple[str, int, int]]:
    if not buffer.strip():
        return []
    # A conservative sentence boundary: terminal punctuation followed by space
    # or a CJK terminator.  Decimal points and reference brackets do not split.
    pattern = re.compile(r"(?<=[.!?。！？])(?:[\"'”’\)\]]*)\s+")
    spans: List[Tuple[int, int]] = []
    start = 0
    for match in pattern.finditer(buffer):
        end = match.end()
        if buffer[start:end].strip():
            spans.append((start, end))
        start = end
    if buffer[start:].strip():
        spans.append((start, len(buffer)))
    out: List[Tuple[str, int, int]] = []
    for start, end in spans:
        chunk = buffer[start:end].strip()
        if len(chunk) < 12:
            continue
        left = buffer.find(chunk, start, end)
        if left < 0:
            left = start
        right = left + len(chunk)
        out.append((chunk, base_line, base_line))
    return out


def extract_claims(material: Dict[str, Any], text: str, line_map: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    claims: List[Dict[str, Any]] = []
    headings: List[Dict[str, Any]] = []
    current_section = "other"
    paragraph: List[Tuple[int, str]] = []
    counter = 0

    def flush() -> None:
        nonlocal paragraph, counter
        if not paragraph:
            return
        parts: List[str] = []
        char_lines: List[int] = []
        for line_no, raw in paragraph:
            value = raw.strip()
            if parts:
                parts.append(" ")
                char_lines.append(line_no)
            parts.append(value)
            char_lines.extend([line_no] * len(value))
        buffer = "".join(parts)
        # Sentence spans are mapped to source lines using char_lines.
        pattern = re.compile(r"(?<=[.!?。！？])(?:[\"'”’\)\]]*)\s+")
        spans: List[Tuple[int, int]] = []
        start = 0
        for match in pattern.finditer(buffer):
            spans.append((start, match.end()))
            start = match.end()
        if start < len(buffer):
            spans.append((start, len(buffer)))
        for start, end in spans:
            quote = buffer[start:end].strip()
            if len(quote) < 12:
                continue
            left = start + (len(buffer[start:end]) - len(buffer[start:end].lstrip()))
            right = left + len(quote)
            sline = char_lines[min(left, len(char_lines) - 1)] if char_lines else paragraph[0][0]
            eline = char_lines[min(max(right - 1, 0), len(char_lines) - 1)] if char_lines else paragraph[-1][0]
            counter += 1
            claims.append({
                "claim_id": "C-%03d" % counter,
                "section": current_section,
                "locator": locator_for(material, line_map, sline, eline),
                "line_start": sline,
                "line_end": eline,
                "quote": quote,
                "has_citation": has_citation(quote),
                "has_number": has_number(quote),
                "claim_type": classify_claim(quote),
                "kind": "sentence",
                "doc": material["path"],
            })
        paragraph = []

    for row in line_map:
        line_no = row["line"]
        raw = row["text"]
        if MARKER_RE.match(raw):
            flush()
            continue
        heading = HEADING_RE.match(raw)
        if heading:
            flush()
            sec = section_from_heading(heading.group(2))
            if sec:
                current_section = sec
            headings.append({"line": line_no, "text": raw.strip(), "section": current_section,
                             "locator": locator_for(material, line_map, line_no, line_no)})
            continue
        stripped = raw.strip()
        if not stripped:
            flush()
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            flush()
            if re.match(r"^\|[\s:\-|]+\|$", stripped):
                continue
            counter += 1
            claims.append({
                "claim_id": "C-%03d" % counter, "section": current_section,
                "locator": locator_for(material, line_map, line_no, line_no),
                "line_start": line_no, "line_end": line_no, "quote": stripped,
                "has_citation": has_citation(stripped), "has_number": has_number(stripped),
                "claim_type": "statistical", "kind": "table_row", "doc": material["path"],
            })
            continue
        if current_section == "references":
            flush()
            continue
        if stripped.startswith("<!--"):
            flush()
            continue
        paragraph.append((line_no, raw))
    flush()
    return claims, headings


def parse_references(material: Dict[str, Any], text: str) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    lines = text.split("\n")
    start: Optional[int] = None
    for index, line in enumerate(lines):
        heading = HEADING_RE.match(line)
        if heading and section_from_heading(heading.group(2)) == "references":
            start = index + 1
            break
    if start is None:
        for index, line in enumerate(lines):
            if re.match(r"^\s*(references|参考文献)\s*$", line, re.I):
                start = index + 1
                break
    if start is None:
        return [], None
    refs: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for offset, line in enumerate(lines[start:], start + 1):
        if not line.strip():
            if current:
                refs.append(current)
                current = None
            continue
        match = re.match(r"^\s*(?:\[(\d+)\]|(\d+)[.)])\s*(.+)$", line)
        if match:
            if current:
                refs.append(current)
            number = int(match.group(1) or match.group(2))
            body = match.group(3).strip()
            doi = DOI_RE.search(body)
            year = re.search(r"\b(19|20)\d{2}\b", body)
            current = {
                "index": number, "ref_id": "ref[%d]" % number, "text": body,
                "line": offset, "doi_or_id": doi.group(0).rstrip(".") if doi else "",
                "year": int(year.group(0)) if year else None,
            }
        elif current:
            current["text"] += " " + line.strip()
    if current:
        refs.append(current)
    refs.sort(key=lambda item: item["index"])
    return refs, start


def bind_citations(claims: List[Dict[str, Any]], refs: List[Dict[str, Any]], materials: List[Dict[str, Any]], texts: Dict[str, str]) -> Dict[str, Any]:
    by_index = {ref["index"]: ref for ref in refs}
    citations: List[Dict[str, Any]] = []
    cited_refs = set()
    for claim in claims:
        raw_markers = CITE_RE.findall(claim["quote"])
        seen: set[str] = set()
        for raw in raw_markers:
            numbers: List[int] = []
            for part in re.split(r",", raw):
                part = part.strip()
                if re.match(r"^\d+\s*[-–]\s*\d+$", part):
                    a, b = re.split(r"\s*[-–]\s*", part)
                    numbers.extend(range(int(a), int(b) + 1))
                elif part.isdigit():
                    numbers.append(int(part))
            for number in numbers:
                marker = "[%d]" % number
                if marker in seen:
                    continue
                seen.add(marker)
                ref = by_index.get(number)
                status = "bound" if ref else "orphan"
                if ref:
                    cited_refs.add(number)
                citations.append({
                    "claim_id": claim["claim_id"], "marker": marker,
                    "ref_ids": [ref["ref_id"]] if ref else [],
                    "status": status,
                })
        for match in NARRATIVE_RE.finditer(claim["quote"]):
            author, year = match.group(1), int(match.group(2))
            matches = [ref for ref in refs if ref.get("year") == year and author.lower() in ref["text"].lower()]
            marker = match.group(0)
            if marker in seen:
                continue
            seen.add(marker)
            if len(matches) == 1:
                cited_refs.add(matches[0]["index"])
                citations.append({"claim_id": claim["claim_id"], "marker": marker,
                                  "ref_ids": [matches[0]["ref_id"]], "status": "bound"})
            elif len(matches) > 1:
                citations.append({"claim_id": claim["claim_id"], "marker": marker,
                                  "ref_ids": [ref["ref_id"] for ref in matches], "status": "ambiguous"})
            else:
                citations.append({"claim_id": claim["claim_id"], "marker": marker,
                                  "ref_ids": [], "status": "orphan"})
    # Local source resolution: DOI first, then first-author surname + year.
    for ref in refs:
        resolved = ""
        needle = (ref.get("doi_or_id") or "").lower()
        for material in materials:
            body = texts.get(material["path"], "").lower()
            if needle and needle in body:
                resolved = material["path"]
                break
        if not resolved:
            first = re.match(r"([A-Z][A-Za-z'’\-]+)", ref["text"])
            if first and ref.get("year"):
                needle = first.group(1).lower()
                for material in materials:
                    if material["path"] == "references":
                        continue
                    body = texts.get(material["path"], "").lower()
                    if needle in body and str(ref["year"]) in body:
                        resolved = material["path"]
                        break
        ref["resolved_path"] = resolved
    return {
        "references": refs,
        "citations": citations,
        "orphan_citations": [item for item in citations if item["status"] == "orphan"],
        "ambiguous": [item for item in citations if item["status"] == "ambiguous"],
        "uncited_references": [ref for ref in refs if ref["index"] not in cited_refs],
    }


def numeric_triples(claims: List[Dict[str, Any]]) -> Dict[str, Any]:
    triples: List[Dict[str, Any]] = []
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for claim in claims:
        text = claim["quote"]
        low = text.lower()
        patterns: List[Tuple[str, str, re.Pattern[str]]] = [
            ("n", "n", re.compile(r"\bn\s*=\s*(\d+)", re.I)),
            ("p", "p", re.compile(r"\bp\s*[=<>]\s*(0?\.\d+|\d+(?:\.\d+)?)", re.I)),
            ("percent", "percent", re.compile(r"(\d+(?:\.\d+)?)\s*%")),
            ("ci", "ci", re.compile(r"(?:95%\s*)?CI\s*[=:]?\s*[\[(]?\s*(-?\d+(?:\.\d+)?)\s*(?:to|,|–|—|-)\s*(-?\d+(?:\.\d+)?)", re.I)),
            ("dose", "dose", re.compile(r"(\d+(?:\.\d+)?)\s*(mg|g|kg|ml|µg|μg)\b", re.I)),
            ("duration", "duration", re.compile(r"(\d+(?:\.\d+)?)\s*(weeks?|days?|months?|years?|h|hours?)\b", re.I)),
        ]
        for quantity, unit, pattern in patterns:
            for match in pattern.finditer(text):
                if quantity == "ci":
                    values = [match.group(1), match.group(2)]
                    raw = match.group(0)
                else:
                    values = [match.group(1)]
                    raw = match.group(0)
                for value in values:
                    triple = {
                        "quantity": quantity, "value": float(value), "raw": raw,
                        "unit": unit, "claim_id": claim["claim_id"],
                        "locator": claim["locator"], "context": nspace(text)[:160],
                    }
                    triples.append(triple)
                    groups.setdefault(quantity, []).append(triple)
        # Generic percentages without a decimal still captured above.
        if re.search(r"\b(19|20)\d{2}\b", text) and "year" not in groups:
            groups.setdefault("year", [])
    conflict_groups: List[Dict[str, Any]] = []
    for quantity, entries in groups.items():
        values = sorted({round(item["value"], 6) for item in entries})
        if len(values) > 1:
            conflict_groups.append({
                "quantity": quantity, "distinct_values": values,
                "entries": entries,
                "note": "same-quantity candidate group; review context before treating as a conflict",
            })
    return {"triples": triples, "same_quantity_groups": conflict_groups}


def requirement_checks(line: str) -> List[str]:
    low = line.lower()
    explicit = re.findall(r"\b([A-F][1-6])\b", line.upper())
    checks: List[str] = []
    for code in explicit:
        if code not in checks:
            checks.append(code)
    rules = [
        (r"citation|reference|引用|文献|support|支持", "B2"),
        (r"sample|sample size|样本|百分比|percent|number|数值|一致|consisten", "A2"),
        (r"causal|因果|control|对照|random|随机", "C1"),
        (r"p\s*value|p\s*值|confidence|置信|统计|statistic", "D1"),
        (r"conclusion|结论|argument|论证|逻辑", "E1"),
        (r"data availability|数据可用|code availability|代码可用|规范|norms", "F3"),
        (r"retract|撤稿|preprint|预印本|publication status|出版状态", "A5"),
        (r"ethic|伦理|consent|知情", "F4"),
        (r"conflict|利益冲突|funding|资助", "F5"),
        (r"duplicate|重复发表|authorship|署名", "F2"),
        (r"image|图像", "F6"),
    ]
    for pattern, code in rules:
        if re.search(pattern, low) and code not in checks:
            checks.append(code)
    if not checks:
        checks = ["B2"]
    return checks


def load_requirements(input_dir: Path, case: Dict[str, Any]) -> List[Dict[str, Any]]:
    lines: List[str] = []
    task = input_dir / "task.md"
    if task.exists():
        raw = read_text(task)
        for line in raw.splitlines():
            value = line.strip()
            if not value or value.startswith("#"):
                continue
            value = re.sub(r"^[-*+]\s+", "", value)
            value = re.sub(r"^\d+[.)]\s+", "", value)
            if len(value) >= 10:
                lines.append(value)
    if not lines:
        for key in ("review_facets", "checks", "requirements", "focus", "must_check"):
            value = case.get(key)
            if not value:
                continue
            if isinstance(value, dict):
                lines.extend(str(item) for item in value.values())
            elif isinstance(value, list):
                lines.extend(str(item) for item in value)
            else:
                lines.append(str(value))
    if not lines:
        defaults = [
            ("Verify that numbers, sample sizes and object identifiers agree across abstract, methods, results and tables.", ["A2"]),
            ("Judge whether each citation supports the sentence to which it is attached.", ["B2"]),
            ("Check whether the study design supports causal language.", ["C1"]),
            ("Check p values, confidence intervals, precision and units for consistency.", ["D1"]),
            ("Check whether the conclusion follows from the reported results.", ["E1"]),
            ("Check data/code availability, ethics, conflicts and authorship statements.", ["F3"]),
        ]
        lines = [text for text, _ in defaults]
    requirements: List[Dict[str, Any]] = []
    for index, line in enumerate(lines[:20], 1):
        checks = requirement_checks(line)
        category = {
            "A": "fact", "B": "citation_support", "C": "method",
            "D": "statistics", "E": "argument", "F": "norms",
        }[checks[0][0]]
        requirements.append({
            "id": "REQ-%02d" % index, "text": line, "required": True,
            "checks": checks, "category": category,
        })
    return requirements


def choose_claims(claims: List[Dict[str, Any]], category: str, used: set[str]) -> Optional[Dict[str, Any]]:
    candidates = [claim for claim in claims if claim["claim_id"] not in used]
    if not candidates:
        return None
    if category == "norms":
        return None
    if category == "citation_support":
        pool = [c for c in candidates if c["has_citation"]]
    elif category == "fact":
        pool = [c for c in candidates if c["has_number"] or c["section"] == "results"]
    elif category == "method":
        pool = [c for c in candidates if c["section"] == "methods"]
    elif category == "statistics":
        pool = [c for c in candidates if c["claim_type"] == "statistical"]
    elif category == "argument":
        pool = [c for c in candidates if c["section"] in {"abstract", "discussion", "conclusion"}]
    else:
        pool = [c for c in candidates if c["section"] in {"discussion", "methods"}]
    if not pool:
        pool = candidates
    return pool[0]


def build_queue(claims: List[Dict[str, Any]], requirements: List[Dict[str, Any]], headings: List[Dict[str, Any]], queue_case: str) -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []
    used: set[str] = set()
    covered_categories: set[str] = set()

    def add_claim(claim: Dict[str, Any], category: str, rule: str, reason: str,
                  tier: int = 1, req_id: str = "") -> None:
        items.append({
            "item_id": "Q-%03d" % (len(items) + 1), "kind": "claim",
            "category": category, "section": claim.get("section", "other"),
            "claim_id": claim["claim_id"], "locator": claim["locator"],
            "quote": claim["quote"], "rule_id": rule, "tier": tier,
            "reason": reason, "requirement_id": req_id,
        })
        used.add(claim["claim_id"])
        if tier == 1:
            covered_categories.add(category)

    def add_check(category: str, rule: str, reason: str, tier: int = 1) -> None:
        heading = next((h for h in headings if h["section"] == "discussion"), None)
        if heading is None:
            heading = next((h for h in headings if h["section"] in {"methods", "results"}), None)
        if heading is None and headings:
            heading = headings[0]
        locator = heading["locator"] if heading else ""
        quote = heading["text"] if heading else ""
        items.append({
            "item_id": "Q-%03d" % (len(items) + 1), "kind": "check",
            "category": category, "section": heading["section"] if heading else "other",
            "claim_id": None, "locator": locator, "quote": quote,
            "rule_id": rule, "tier": tier, "reason": reason,
            "requirement_id": "",
        })
        if tier == 1:
            covered_categories.add(category)

    # 1. One item per explicit requirement.  Requirement categories also count
    # toward the six-category coverage of the first batch.
    for req in requirements:
        category = req["category"]
        claim = choose_claims(claims, category, used)
        if claim:
            add_claim(claim, category, req["checks"][0], "requirement:" + req["id"], 1, req["id"])
        else:
            add_check(category, req["checks"][0], "requirement:" + req["id"], 1)

    # 2. One low-ambiguity seed per category not already represented.
    for category in CATEGORY_NAMES:
        if category in covered_categories:
            continue
        rule = CATEGORY_RULE[category]
        claim = choose_claims(claims, category, used)
        if claim:
            add_claim(claim, category, rule, "category_seed:" + category)
        else:
            add_check(category, rule, "category_seed:" + category)

    # 3. One item from each key section.
    for section in ("abstract", "methods", "results", "discussion"):
        claim = next((c for c in claims if c["section"] == section and c["claim_id"] not in used), None)
        if claim:
            category = "statistics" if claim["claim_type"] == "statistical" else (
                "method" if section == "methods" else (
                    "argument" if section in {"abstract", "discussion"} else "fact"))
            add_claim(claim, category, CATEGORY_RULE[category], "section_seed:" + section)

    # 3b. Priority design/norm signals that carry a key inference even when
    # the sentence has no citation or number.
    for claim in claims:
        if claim["claim_id"] in used:
            continue
        low = claim["quote"].lower()
        if re.search(r"no control|not randomi[sz]ed|self-report|self report|"
                     r"no data availability|data availability|ethic|consent|"
                     r"conflict of interest|retract", low):
            category = "method" if claim["section"] == "methods" else "norms"
            add_claim(claim, category, CATEGORY_RULE[category], "priority:design_or_norm")

    # 4. Every remaining cited sentence, then every remaining numeric sentence.
    for claim in claims:
        if claim["claim_id"] not in used and claim["has_citation"]:
            add_claim(claim, "citation_support", "B2", "recall:citation")
    for claim in claims:
        if claim["claim_id"] not in used and claim["has_number"]:
            category = "statistics" if claim["claim_type"] == "statistical" else "fact"
            add_claim(claim, category, CATEGORY_RULE[category], "recall:number")

    # Tier 2: unselected method/statistics/norms material.
    for claim in claims:
        if claim["claim_id"] in used:
            continue
        category = "method" if claim["section"] == "methods" else (
            "statistics" if claim["claim_type"] == "statistical" else (
                "norms" if claim["section"] == "references" else "argument"))
        if category in {"method", "statistics", "norms"}:
            add_claim(claim, category, CATEGORY_RULE[category], "tier2:method_stat_norms", 2)

    # Tier 3: everything else, for completeness and explicit not_checked.
    for claim in claims:
        if claim["claim_id"] not in used:
            add_claim(claim, "argument", "E1", "tier3:remaining", 3)

    # Cap tier 1 at 40; anything beyond falls to tier 2 without losing coverage.
    tier1 = [item for item in items if item["tier"] == 1]
    if len(tier1) > 40:
        keep = {item["item_id"] for item in tier1[:40]}
        for item in items:
            if item["tier"] == 1 and item["item_id"] not in keep:
                item["tier"] = 2
                item["reason"] += ";budget_demoted"

    batch_size = 8
    batches = []
    for index in range(0, len(items), batch_size):
        batch_items = items[index:index + batch_size]
        batch_id = "B%02d" % (len(batches) + 1)
        for item in batch_items:
            item["batch_id"] = batch_id
        batches.append({"batch_id": batch_id,
                        "item_ids": [item["item_id"] for item in batch_items]})
    return {
        "case_id": queue_case, "batch_size": batch_size, "items": items,
        "batches": batches,
        "tier1_count": sum(1 for item in items if item["tier"] == 1),
        "tier2_count": sum(1 for item in items if item["tier"] == 2),
        "tier3_count": sum(1 for item in items if item["tier"] == 3),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare a citation/fact audit case")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    args = parser.parse_args(argv)
    started = time.time()
    input_dir = Path(args.input)
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    # Remove only our own intermediate products; /app/output is untouched.
    for name in ("text", "findings"):
        shutil.rmtree(work / name, ignore_errors=True)
    for name in ("input_inventory.json", "claims.json", "citations.json",
                 "numbers.json", "requirements.json", "queue.json", "refs.json"):
        try:
            (work / name).unlink()
        except FileNotFoundError:
            pass
    (work / "text").mkdir(parents=True, exist_ok=True)
    (work / "findings").mkdir(parents=True, exist_ok=True)

    degraded: List[str] = []
    case: Dict[str, Any] = {}
    case_path = input_dir / "case.json"
    if case_path.exists():
        try:
            case = json.loads(read_text(case_path))
        except Exception as exc:  # noqa: BLE001
            degraded.append("case_json_parse_error:%s" % exc.__class__.__name__)
    else:
        degraded.append("case_json_missing")
    case_id = str(case.get("case_id") or "unknown-case")
    task_present = (input_dir / "task.md").exists()
    if not task_present:
        degraded.append("task_md_missing")

    material_files: List[Path] = []
    skipped: List[Dict[str, str]] = []
    if input_dir.exists():
        for path in sorted(input_dir.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(input_dir).as_posix()
            if rel in {"case.json", "task.md", "gold_findings.json"} or path.name == "EXAMPLE_OUTPUT.md" or rel.startswith("."):
                continue
            if path.suffix.lower() in TEXT_EXTS | OTHER_EXTS:
                material_files.append(path)
            else:
                skipped.append({"path": rel, "reason": "unsupported_extension"})
    else:
        degraded.append("input_dir_missing")

    materials: List[Dict[str, Any]] = []
    texts: Dict[str, str] = {}
    line_maps: Dict[str, List[Dict[str, Any]]] = {}
    aliases: Dict[str, str] = {}
    for path in material_files:
        rel = path.relative_to(input_dir).as_posix()
        slug = rel.replace("/", "__")
        try:
            extracted = extract_material(path)
        except Exception as exc:  # noqa: BLE001
            degraded.append("extract_error:%s:%s" % (rel, exc.__class__.__name__))
            continue
        body = split_pages(extracted["text"].replace("\r\n", "\n").replace("\r", "\n"), extracted["pages"])
        if body and not body.endswith("\n"):
            body += "\n"
        text_rel = "text/%s.txt" % slug
        (work / text_rel).write_text(body, encoding="utf-8")
        line_map = make_line_map(body)
        (work / ("text/%s.lines.json" % slug)).write_text(
            json.dumps(line_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        raw_bytes = path.read_bytes()
        material = {
            "path": rel, "doc_id": slug, "kind": extracted["kind"],
            "chars": len(nspace(body)), "lines": len(line_map),
            "pages": extracted["pages"], "text_layer_ratio": extracted["text_layer_ratio"],
            "scanned": extracted["scanned"], "line_map": extracted["line_map"],
            "sha256": sha256_bytes(raw_bytes), "text_file": text_rel,
            "notes": extracted["notes"],
        }
        materials.append(material)
        texts[rel] = body
        line_maps[rel] = line_map
        aliases[rel] = text_rel
        aliases[Path(rel).name] = text_rel
        for note in extracted["notes"]:
            degraded.append("%s:%s" % (rel, note))

    claims: List[Dict[str, Any]] = []
    headings: List[Dict[str, Any]] = []
    for material in materials:
        got_claims, got_headings = extract_claims(material, texts[material["path"]], line_maps[material["path"]])
        claims.extend(got_claims)
        headings.extend(got_headings)
    # Renumber globally in document order.
    for index, claim in enumerate(claims, 1):
        claim["claim_id"] = "C-%03d" % index

    refs: List[Dict[str, Any]] = []
    for material in materials:
        parsed, _ = parse_references(material, texts[material["path"]])
        if parsed:
            refs = parsed
            break
    citations = bind_citations(claims, refs, materials, texts)
    (work / "refs.json").write_text(json.dumps({"references": refs}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    elapsed = time.time() - started
    numbers = {"triples": [], "same_quantity_groups": []}
    if elapsed < 90:
        numbers = numeric_triples(claims)
    else:
        degraded.append("timeout:numbers_skipped")

    requirements = load_requirements(input_dir, case)
    queue = build_queue(claims, requirements, headings, case_id)

    inventory = {
        "case_id": case_id,
        "input_dir": str(input_dir),
        "task_present": task_present,
        "materials": materials,
        "skipped": skipped,
        "aliases": aliases,
        "tools": {
            "pdftotext": bool(shutil.which("pdftotext")),
            "pypdf": bool(importlib.util.find_spec("pypdf")),
            "pdftoppm": bool(shutil.which("pdftoppm")),
            "tesseract": bool(shutil.which("tesseract")),
        },
        "degraded": sorted(set(degraded)),
        "contract_keys": sorted(case.get("output_contract", {}).keys()) if isinstance(case.get("output_contract"), dict) else (
            list(case.get("output_contract", [])) if isinstance(case.get("output_contract"), list) else []),
        "elapsed_seconds": round(time.time() - started, 3),
    }
    (work / "input_inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "claims.json").write_text(json.dumps({"case_id": case_id, "claims": claims, "headings": headings}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "citations.json").write_text(json.dumps({"case_id": case_id, **citations}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "numbers.json").write_text(json.dumps({"case_id": case_id, **numbers}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "requirements.json").write_text(json.dumps({"case_id": case_id, "requirements": requirements}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "queue.json").write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    total_batches = len(queue["batches"])
    print("prepared case_id=%s materials=%d claims=%d refs=%d requirements=%d"
          % (case_id, len(materials), len(claims), len(refs), len(requirements)))
    if inventory["degraded"]:
        print("degraded: " + "; ".join(inventory["degraded"]))
    print("NEXT ACTION: %d batches; tier1=%d; run python3 /skills/weekly-skill/scripts/prepare_case.py only once, then adjudicate batch %s into /app/work/findings/batch_01.json and run check_evidence.py --strict"
          % (total_batches, queue["tier1_count"], queue["batches"][0]["batch_id"] if queue["batches"] else "NONE"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
