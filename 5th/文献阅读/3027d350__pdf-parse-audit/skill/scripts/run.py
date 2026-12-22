#!/usr/bin/env python3
"""Integrate column-aware extraction, structure rendering, and quote audit.

Focus: process quality control. Every emitted block, table cell, and formula
must occur in the page word stream. Mismatches stay in the audit log and
force honest partial status. This file does not import the other skills.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

HEADING_RE = re.compile(
    r"^(?P<num>(?:\d+\.)*\d+)\s+(?P<title>\S.{0,80})$"
    r"|^(?P<named>Abstract|Introduction|Methods|Results|Discussion|Conclusion|References)\s*$",
    re.I,
)
FORMULA_RE = re.compile(r"\((\d+[a-z]?)\)\s*$")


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
        if isinstance(raw.get("required"), list):
            return [str(x) for x in raw["required"]]
        if isinstance(raw.get("fields"), list):
            return [str(x) for x in raw["fields"]]
        return [str(k) for k in raw if k not in {"fields", "required", "optional"}]
    return []


def extract_words(pdf: Path) -> tuple[list[dict[str, Any]], str, str | None]:
    exe = shutil.which("pdftotext")
    if exe:
        proc = subprocess.run([exe, "-bbox", "-enc", "UTF-8", str(pdf), "-"], check=False, capture_output=True)
        html_text = proc.stdout.decode("utf-8", errors="replace")
        if proc.returncode == 0 and "<word" in html_text:
            try:
                root = ET.fromstring(html_text)
            except ET.ParseError:
                root = ET.fromstring(re.sub(r"<!DOCTYPE[^>]*>", "", html_text))
            pages = []
            nodes = [n for n in root.iter() if n.tag.endswith("page")]
            for index, page in enumerate(nodes, start=1):
                words = []
                for node in page.iter():
                    if not node.tag.endswith("word"):
                        continue
                    text = "".join(node.itertext()).strip()
                    if not text:
                        continue
                    words.append(
                        {
                            "text": text,
                            "x0": float(node.attrib.get("xMin", 0)),
                            "y0": float(node.attrib.get("yMin", 0)),
                            "x1": float(node.attrib.get("xMax", 0)),
                            "y1": float(node.attrib.get("yMax", 0)),
                        }
                    )
                pages.append(
                    {
                        "page": index,
                        "width": float(page.attrib.get("width", 612)),
                        "height": float(page.attrib.get("height", 792)),
                        "words": words,
                    }
                )
            return pages, "pdftotext-bbox", None
        err = proc.stderr.decode("utf-8", errors="replace") or "bbox extract failed"
    else:
        err = "pdftotext not found"
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(pdf))
    except Exception as exc:
        return [], "none", f"{err}; {exc}"
    pages = []
    try:
        if doc.is_encrypted:
            return [], "none", "encrypted PDF"
        for index, page in enumerate(doc, start=1):
            words = []
            for item in page.get_text("words") or []:
                text = str(item[4]).strip()
                if text:
                    words.append({"text": text, "x0": float(item[0]), "y0": float(item[1]), "x1": float(item[2]), "y1": float(item[3])})
            pages.append({"page": index, "width": float(page.rect.width), "height": float(page.rect.height), "words": words})
    finally:
        doc.close()
    return pages, "pymupdf-words", None


def lines_from_words(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    ordered = sorted(words, key=lambda w: (round(w["y0"], 1), w["x0"]))
    lines: list[list[dict[str, Any]]] = []
    for word in ordered:
        if lines and abs(word["y0"] - lines[-1][0]["y0"]) <= 3:
            lines[-1].append(word)
        else:
            lines.append([word])
    for line in lines:
        line.sort(key=lambda w: w["x0"])
    return lines


def column_split(words: list[dict[str, Any]], width: float) -> float | None:
    centers = sorted((w["x0"] + w["x1"]) / 2 for w in words)
    best = None
    gap_best = 0.0
    for a, b in zip(centers, centers[1:]):
        gap = b - a
        mid = (a + b) / 2
        if gap > gap_best and width * 0.28 < mid < width * 0.72:
            gap_best = gap
            best = mid
    if best is None or gap_best < 18:
        return None
    left = sum(1 for w in words if (w["x0"] + w["x1"]) / 2 < best)
    if left < 3 or len(words) - left < 3:
        return None
    return best


def ordered_lines(page: dict[str, Any]) -> tuple[list[str], int, list[str], list[str]]:
    height = page["height"]
    headers, footers, body = [], [], []
    for word in page["words"]:
        if word["y1"] <= height * 0.08:
            headers.append(word)
        elif word["y0"] >= height * 0.92:
            footers.append(word)
        else:
            body.append(word)
    split = column_split(body, page["width"])
    header_lines = [" ".join(w["text"] for w in line) for line in lines_from_words(headers)]
    footer_lines = [" ".join(w["text"] for w in line) for line in lines_from_words(footers)]
    if split is None:
        body_lines = [" ".join(w["text"] for w in line) for line in lines_from_words(body)]
        return body_lines, 1, header_lines, footer_lines
    left = [w for w in body if (w["x0"] + w["x1"]) / 2 < split]
    right = [w for w in body if (w["x0"] + w["x1"]) / 2 >= split]
    body_lines = [" ".join(w["text"] for w in line) for line in lines_from_words(left)]
    body_lines += [" ".join(w["text"] for w in line) for line in lines_from_words(right)]
    return body_lines, 2, header_lines, footer_lines


def parse_structure(page_lines: list[tuple[int, str]]) -> dict[str, Any]:
    sections = []
    tables = []
    formulas = []
    current = {"title": "front-matter", "number": None, "page": 1, "lines": []}
    table_buf: list[tuple[int, list[str]]] = []

    def flush_table() -> None:
        nonlocal table_buf
        if len(table_buf) >= 2:
            cells = [row for _, row in table_buf]
            page = table_buf[0][0]
            header = cells[0]
            md = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
            html_rows = ["<tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in header) + "</tr>"]
            for row in cells[1:]:
                md.append("| " + " | ".join(row) + " |")
                html_rows.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>")
            tables.append(
                {
                    "table_id": f"T{len(tables)+1}",
                    "page": page,
                    "cells": cells,
                    "markdown": "\n".join(md),
                    "html": "<table>" + "".join(html_rows) + "</table>",
                    "locator": f"page:{page}:T{len(tables)+1}",
                }
            )
        table_buf = []

    for page, line in page_lines:
        tokens = line.split()
        numeric = any(re.fullmatch(r"[-+]?\d+(?:\.\d+)?", tok) for tok in tokens)
        if len(tokens) >= 3 and numeric and not HEADING_RE.match(line):
            if not table_buf and current["lines"]:
                header = current["lines"][-1].split()
                if len(header) == len(tokens):
                    current["lines"].pop()
                    table_buf.append((page, header))
            table_buf.append((page, tokens))
            continue
        if table_buf:
            flush_table()
        if FORMULA_RE.search(line) and ("=" in line or "^" in line or "_" in line):
            formulas.append({"formula_id": f"F{len(formulas)+1}", "page": page, "text": line, "locator": f"page:{page}:F{len(formulas)+1}"})
            continue
        heading = HEADING_RE.match(line)
        if heading:
            if current["lines"] or current["title"] != "front-matter" or sections:
                sections.append(current)
            current = {
                "title": (heading.group("title") or heading.group("named") or line).strip(),
                "number": heading.group("num"),
                "page": page,
                "lines": [],
            }
            continue
        current["lines"].append(line)
    if table_buf:
        flush_table()
    sections.append(current)
    return {"sections": sections, "tables": tables, "formulas": formulas}


def page_vocab(page: dict[str, Any]) -> str:
    return " ".join(w["text"] for w in page["words"])


def audit_quote(quote: str, vocab: str) -> bool:
    tokens = [tok for tok in re.findall(r"[A-Za-z0-9.^_=-]+", quote) if tok]
    if not tokens:
        return quote.strip() == "" or quote in vocab
    return all(tok in vocab for tok in tokens[:12])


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
    case = load_json(case_path) if case_path.is_file() else {}
    if not isinstance(case, dict):
        case = {}
    pdfs = find_pdfs(case, input_root)
    pages_out = []
    reading_lines: list[tuple[int, str]] = []
    sources = []
    uncertainty = []
    change_records = []
    unreadable = []
    audit = []
    status = "success"
    reasons = []

    if not pdfs:
        status = "undetermined"
        reasons.append("no PDF found")
    for pdf in pdfs:
        pages, backend, err = extract_words(pdf)
        change_records.append({"step": "extract_words", "backend": backend, "error": err, "pdf": pdf.name})
        if err or not pages:
            status = "undetermined"
            unreadable.append({"pdf": pdf.name, "reason": err or "empty"})
            continue
        for page in pages:
            if not page["words"]:
                unreadable.append({"pdf": pdf.name, "page": page["page"], "reason": "no text layer"})
                status = "partial"
                continue
            body, columns, headers, footers = ordered_lines(page)
            vocab = page_vocab(page)
            page_audit = []
            for line in body:
                ok = audit_quote(line, vocab)
                page_audit.append({"page": page["page"], "quote": line, "ok": ok, "kind": "reading_line"})
                if not ok:
                    status = "partial"
                    reasons.append("reading line failed quote audit")
            reading_lines.extend((page["page"], line) for line in body)
            pages_out.append(
                {
                    "page": page["page"],
                    "columns": columns,
                    "headers": headers,
                    "footers": footers,
                    "lines": body,
                    "text": "\n".join(body),
                    "backend": backend,
                    "pdf": pdf.name,
                }
            )
            audit.extend(page_audit)
            if body:
                sources.append({"pdf": pdf.name, "page": page["page"], "quote": body[0][:180], "locator": f"{pdf.name}:page:{page['page']}"})

    structured = parse_structure(reading_lines)
    vocab_all = " ".join(p["text"] for p in pages_out)
    for table in structured["tables"]:
        for row in table["cells"]:
            for cell in row:
                ok = audit_quote(cell, vocab_all)
                audit.append({"page": table["page"], "quote": cell, "ok": ok, "kind": "table_cell"})
                if not ok:
                    status = "partial"
                    reasons.append("table cell failed quote audit")
    for formula in structured["formulas"]:
        ok = audit_quote(formula["text"], vocab_all)
        audit.append({"page": formula["page"], "quote": formula["text"], "ok": ok, "kind": "formula"})
        if not ok:
            status = "partial"
            reasons.append("formula failed quote audit")

    failed = [item for item in audit if not item["ok"]]
    payload = {
        "case_id": case_id_of(case),
        "status": status if pages_out or status != "success" else "undetermined",
        "status_reason": "; ".join(dict.fromkeys(reasons)) if reasons else "integrated parse and audit finished",
        "document": {
            "page_count": len(pages_out),
            "reading_text": "\n".join(line for _, line in reading_lines),
            "section_count": len(structured["sections"]),
            "table_count": len(structured["tables"]),
            "formula_count": len(structured["formulas"]),
        },
        "pages": pages_out,
        "reading_order": [{"page": p["page"], "columns": p["columns"], "lines": p["lines"]} for p in pages_out],
        "sections": structured["sections"],
        "tables": structured["tables"],
        "formulas": structured["formulas"],
        "audit": {"checked": len(audit), "failed": len(failed), "items": audit[:200]},
        "unreadable": unreadable,
        "limits": [
            "OCR is not run; image-only pages stay unreadable.",
            "Quote audit checks extracted tokens against the page word stream.",
            "A failed audit lowers status to partial and keeps the quote.",
        ],
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records + [{"step": "audit", "checked": len(audit), "failed": len(failed)}],
        "output_contract": case.get("output_contract"),
        "skill": "pdf-parse-audit",
    }
    if not pages_out and status == "success":
        payload["status"] = "undetermined"
    for key in contract_keys(case):
        if key not in payload:
            payload[key] = {"draft": True, "note": "listed on output_contract; integrated skill fills parse and audit fields"}
    write_json(work / "result.json", payload)
    write_json(output / "result.json", payload)
    write_json(output / "audit.json", payload["audit"])
    (output / "reading_order.txt").write_text(payload["document"]["reading_text"] + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
