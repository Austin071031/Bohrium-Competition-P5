#!/usr/bin/env python3
"""Recover section, table, and formula structure from a research PDF.

Focus: downstream rendering. Layout text is split into headings, paragraphs,
tables (Markdown + HTML), and numbered formulas. Column geometry is not the
job of this skill.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HEADING_RE = re.compile(
    r"^(?P<num>(?:\d+\.)*\d+)\s+(?P<title>\S.{0,80})$"
    r"|^(?P<named>Abstract|Introduction|Methods|Results|Discussion|Conclusion|"
    r"References|Acknowledgments|摘要|引言|方法|结果|讨论|结论|参考文献)\s*$",
    re.I,
)
FORMULA_RE = re.compile(
    r"^(?P<body>.+?)\s*[\(\[](?P<num>\d+[a-z]?)[\)\]]\s*$"
)
GREEK = "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
TABLE_GAP = re.compile(r"\s{2,}")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        if case.get(key):
            return str(case[key])
    return "unknown"


def as_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        found: list[str] = []
        for key in ("pdf", "path", "file", "document", "documents", "files", "items"):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def find_pdfs(case: dict[str, Any], input_root: Path) -> list[Path]:
    listed = as_paths(case.get("materials", case.get("material", case.get("inputs"))))
    for key in ("pdf", "document", "paper", "file"):
        listed.extend(as_paths(case.get(key)))
    resolved = []
    for raw in listed:
        path = Path(raw)
        if not path.is_absolute():
            path = (input_root / raw).resolve()
        if path.is_file():
            resolved.append(path)
    if not resolved:
        resolved = sorted(p for p in input_root.rglob("*.pdf") if p.is_file())
    return resolved


def contract_keys(case: dict[str, Any]) -> list[str]:
    raw = case.get("output_contract")
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, dict):
        if isinstance(raw.get("fields"), list):
            return [str(x) for x in raw["fields"]]
        if isinstance(raw.get("required"), list):
            return [str(x) for x in raw["required"]]
        return [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    return []


def extract_layout(pdf: Path) -> tuple[list[str], str, str | None]:
    exe = shutil.which("pdftotext")
    if exe:
        proc = subprocess.run(
            [exe, "-layout", "-enc", "UTF-8", str(pdf), "-"],
            check=False,
            capture_output=True,
        )
        if proc.returncode == 0:
            text = proc.stdout.decode("utf-8", errors="replace")
            pages = text.split("\f")
            if pages and pages[-1] == "":
                pages = pages[:-1]
            return pages or [text], "pdftotext-layout", None
        err = proc.stderr.decode("utf-8", errors="replace")
    else:
        err = "pdftotext not found"
    try:
        import fitz  # type: ignore
    except Exception as exc:
        return [], "none", f"{err}; pymupdf unavailable: {exc}"
    try:
        doc = fitz.open(str(pdf))
    except Exception as exc:
        return [], "none", f"{err}; open failed: {exc}"
    pages = []
    try:
        if doc.is_encrypted:
            return [], "none", "encrypted PDF"
        for page in doc:
            pages.append(page.get_text("text") or "")
    finally:
        doc.close()
    return pages, "pymupdf-text", None


def split_cells(line: str) -> list[str]:
    stripped = line.strip()
    if "|" in stripped:
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        return [c for c in cells if c != ""]
    parts = [p.strip() for p in TABLE_GAP.split(stripped) if p.strip()]
    if len(parts) >= 2:
        return parts
    tokens = stripped.split()
    if len(tokens) >= 3:
        return tokens
    return parts or tokens


def looks_like_table_row(line: str) -> bool:
    stripped = line.strip()
    if not stripped or HEADING_RE.match(stripped) or looks_like_formula(stripped):
        return False
    if "|" in stripped:
        return len(split_cells(stripped)) >= 2
    if TABLE_GAP.search(stripped) and len(split_cells(stripped)) >= 2:
        return True
    tokens = stripped.split()
    has_number = any(re.fullmatch(r"[-+]?\d+(?:\.\d+)?", tok) for tok in tokens)
    return len(tokens) >= 3 and has_number and all(len(tok) <= 16 for tok in tokens)


def render_table(rows: list[list[str]], page: int, table_id: str) -> dict[str, Any]:
    width = max(len(r) for r in rows)
    norm = [r + [""] * (width - len(r)) for r in rows]
    header, body = norm[0], norm[1:]
    md_lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in body:
        md_lines.append("| " + " | ".join(row) + " |")
    html_rows = ["<tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in header) + "</tr>"]
    for row in body:
        html_rows.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>")
    return {
        "table_id": table_id,
        "page": page,
        "n_rows": len(norm),
        "n_cols": width,
        "cells": norm,
        "markdown": "\n".join(md_lines),
        "html": "<table>\n" + "\n".join(html_rows) + "\n</table>",
        "locator": f"page:{page}:{table_id}",
    }


def looks_like_formula(line: str) -> bool:
    text = line.strip()
    if not text:
        return False
    if FORMULA_RE.match(text) and ("=" in text or any(ch in text for ch in GREEK) or "^" in text or "_" in text):
        return True
    if "=" in text and (any(ch in text for ch in GREEK) or re.search(r"[A-Za-z]\d|\d[A-Za-z]|[_^]", text)):
        return True
    return False


def parse_pages(pages: list[str]) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    formulas: list[dict[str, Any]] = []
    paragraphs: list[dict[str, Any]] = []
    current = {"level": 0, "number": None, "title": "front-matter", "page": 1, "paragraphs": []}
    table_buf: list[tuple[int, str]] = []
    para_buf: list[str] = []
    para_page = 1

    def flush_para() -> None:
        nonlocal para_buf
        text = " ".join(x.strip() for x in para_buf if x.strip())
        if text:
            item = {"page": para_page, "text": text, "section": current["title"]}
            paragraphs.append(item)
            current["paragraphs"].append(item)
        para_buf = []

    def flush_table() -> None:
        nonlocal table_buf
        if len(table_buf) >= 2:
            raw_rows = [line for _, line in table_buf]
            token_rows = [row.strip().split() for row in raw_rows]
            width = max(len(r) for r in token_rows)
            if all(len(r) == width for r in token_rows):
                rows = token_rows
            else:
                rows = [split_cells(line) for line in raw_rows]
            page = table_buf[0][0]
            tables.append(render_table(rows, page, f"T{len(tables) + 1}"))
        elif table_buf:
            for page, line in table_buf:
                para_buf.append(line)
        table_buf = []

    for page_no, page_text in enumerate(pages, start=1):
        for raw in page_text.splitlines():
            line = raw.rstrip()
            if looks_like_table_row(line):
                if not table_buf and para_buf:
                    header = para_buf[-1]
                    if len(header.split()) >= 2 and not HEADING_RE.match(header):
                        para_buf.pop()
                        flush_para()
                        table_buf.append((page_no, header))
                    else:
                        flush_para()
                elif not table_buf:
                    flush_para()
                table_buf.append((page_no, line))
                continue
            if table_buf:
                flush_table()
            stripped = line.strip()
            if not stripped:
                flush_para()
                continue
            if looks_like_formula(stripped):
                flush_para()
                match = FORMULA_RE.match(stripped)
                formulas.append(
                    {
                        "formula_id": f"F{len(formulas) + 1}",
                        "page": page_no,
                        "number": None if not match else match.group("num"),
                        "text": stripped,
                        "has_greek": any(ch in stripped for ch in GREEK),
                        "locator": f"page:{page_no}:formula:{len(formulas) + 1}",
                    }
                )
                continue
            heading = HEADING_RE.match(stripped)
            if heading and len(stripped) < 90:
                flush_para()
                if current["paragraphs"] or current["title"] != "front-matter" or sections:
                    sections.append(current)
                number = heading.group("num")
                title = heading.group("title") or heading.group("named") or stripped
                level = 1 if not number else number.count(".") + 1
                current = {
                    "level": level,
                    "number": number,
                    "title": title.strip(),
                    "page": page_no,
                    "paragraphs": [],
                }
                continue
            if not para_buf:
                para_page = page_no
            para_buf.append(stripped)
        flush_para()
        if table_buf:
            flush_table()
    flush_para()
    sections.append(current)
    markdown_parts = []
    for section in sections:
        hashes = "#" * max(1, min(section["level"] or 1, 4))
        label = section["title"] if not section["number"] else f"{section['number']} {section['title']}"
        markdown_parts.append(f"{hashes} {label}")
        for para in section["paragraphs"]:
            markdown_parts.append(para["text"])
            markdown_parts.append("")
    for table in tables:
        markdown_parts.append(f"Table {table['table_id']} (page {table['page']})")
        markdown_parts.append(table["markdown"])
        markdown_parts.append("")
    for formula in formulas:
        markdown_parts.append(f"Formula {formula['formula_id']}: `{formula['text']}`")
    return {
        "sections": sections,
        "paragraphs": paragraphs,
        "tables": tables,
        "formulas": formulas,
        "markdown": "\n".join(markdown_parts).strip() + "\n",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    case_path = Path(args.case)
    if not case_path.is_file() and (input_root / "case.json").is_file():
        case_path = input_root / "case.json"
    case: dict[str, Any] = load_json(case_path) if case_path.is_file() else {}
    if not isinstance(case, dict):
        case = {}
    pdfs = find_pdfs(case, input_root)
    status = "success"
    reasons: list[str] = []
    uncertainty: list[dict[str, Any]] = []
    change_records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    unreadable: list[dict[str, Any]] = []
    pages_text: list[dict[str, Any]] = []
    structured = {"sections": [], "paragraphs": [], "tables": [], "formulas": [], "markdown": ""}

    if not pdfs:
        status = "undetermined"
        reasons.append("no PDF found")
        uncertainty.append({"item": "pdf", "reason": "missing material"})
    for pdf in pdfs:
        pages, backend, err = extract_layout(pdf)
        change_records.append({"step": "extract_layout", "pdf": pdf.name, "backend": backend, "error": err})
        if err or not pages:
            status = "undetermined"
            unreadable.append({"pdf": pdf.name, "reason": err or "empty"})
            continue
        for i, text in enumerate(pages, start=1):
            pages_text.append({"page": i, "text": text, "char_count": len(text), "backend": backend, "pdf": pdf.name})
            if not text.strip():
                unreadable.append({"pdf": pdf.name, "page": i, "reason": "empty text layer"})
        structured = parse_pages(pages)
        (work / "structure.md").write_text(structured["markdown"], encoding="utf-8")
        change_records.append(
            {
                "step": "structure",
                "sections": len(structured["sections"]),
                "tables": len(structured["tables"]),
                "formulas": len(structured["formulas"]),
            }
        )
        if structured["paragraphs"]:
            sources.append(
                {
                    "pdf": pdf.name,
                    "page": structured["paragraphs"][0]["page"],
                    "quote": structured["paragraphs"][0]["text"][:180],
                    "locator": f"{pdf.name}:page:{structured['paragraphs'][0]['page']}",
                }
            )
        for table in structured["tables"]:
            sources.append(
                {
                    "pdf": pdf.name,
                    "page": table["page"],
                    "quote": table["cells"][0][0] if table["cells"] and table["cells"][0] else "",
                    "locator": table["locator"],
                }
            )

    if unreadable and pages_text:
        status = "partial"
        reasons.append("some pages empty")
    if pages_text and not any(p["text"].strip() for p in pages_text):
        status = "undetermined"
        reasons.append("no text layer")

    payload: dict[str, Any] = {
        "case_id": case_id_of(case),
        "status": status,
        "status_reason": "; ".join(reasons) if reasons else "structure render finished",
        "document": {
            "page_count": len(pages_text),
            "section_count": len(structured["sections"]),
            "table_count": len(structured["tables"]),
            "formula_count": len(structured["formulas"]),
            "markdown": structured["markdown"],
        },
        "pages": pages_text,
        "sections": structured["sections"],
        "tables": structured["tables"],
        "formulas": structured["formulas"],
        "unreadable": unreadable,
        "limits": [
            "Does not correct multi-column reading order.",
            "Merged cells and spanning headers are flattened to a rectangular grid.",
            "Formula text is preserved as extracted; it is not compiled to MathML.",
        ],
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "output_contract": case.get("output_contract"),
        "skill": "pdf-structure-layout",
    }
    for key in contract_keys(case):
        if key not in payload:
            payload[key] = {"draft": True, "note": "listed on output_contract; structure skill fills section/table/formula fields"}
    write_json(work / "result.json", payload)
    write_json(output / "result.json", payload)
    (output / "structure.md").write_text(structured["markdown"], encoding="utf-8")
    for table in structured["tables"]:
        (output / f"{table['table_id']}.html").write_text(table["html"] + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
