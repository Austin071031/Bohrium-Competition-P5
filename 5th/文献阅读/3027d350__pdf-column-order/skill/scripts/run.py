#!/usr/bin/env python3
"""Restore multi-column reading order from PDF word boxes.

Focus: upstream text authenticity. Words stay verbatim. Columns are read
top-to-bottom, left-to-right. Repeating headers and footers are isolated.
Tables and formulas are not rebuilt here.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

NS = {"x": "http://www.w3.org/1999/xhtml"}
HEADER_FRAC = 0.08
FOOTER_FRAC = 0.08
LINE_Y_TOL = 3.0
COL_GAP_MIN = 18.0


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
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


def find_pdfs(case: dict[str, Any], input_root: Path) -> tuple[list[Path], list[str]]:
    listed = as_paths(case.get("materials", case.get("material", case.get("inputs"))))
    for key in ("pdf", "document", "paper", "file"):
        listed.extend(as_paths(case.get(key)))
    resolved: list[Path] = []
    missing: list[str] = []
    for raw in listed:
        path = Path(raw)
        if not path.is_absolute():
            path = (input_root / raw).resolve()
        if path.is_file():
            resolved.append(path)
        else:
            missing.append(raw)
    if not resolved:
        resolved = sorted(p for p in input_root.rglob("*.pdf") if p.is_file())
    return resolved, missing


def contract_keys(case: dict[str, Any]) -> list[str]:
    raw = case.get("output_contract")
    keys: list[str] = []
    if isinstance(raw, list):
        keys = [str(item) for item in raw]
    elif isinstance(raw, dict):
        if isinstance(raw.get("fields"), list):
            keys = [str(item) for item in raw["fields"]]
        elif isinstance(raw.get("required"), list):
            keys = [str(item) for item in raw["required"]]
        else:
            keys = [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    return keys


def run_cmd(argv: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(argv, check=False, capture_output=True)
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


def parse_bbox_html(html: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(html)
    except ET.ParseError:
        html = re.sub(r"<!DOCTYPE[^>]*>", "", html)
        root = ET.fromstring(html)
    page_nodes = root.findall(".//page") or root.findall(".//{http://www.w3.org/1999/xhtml}page")
    for index, page in enumerate(page_nodes, start=1):
        width = float(page.attrib.get("width", "612"))
        height = float(page.attrib.get("height", "792"))
        words = []
        word_nodes = list(page.findall("word")) + list(page.findall("{http://www.w3.org/1999/xhtml}word"))
        if not word_nodes:
            word_nodes = list(page.iter())
            word_nodes = [n for n in word_nodes if n.tag.endswith("word")]
        for node in word_nodes:
            text = "".join(node.itertext()).strip()
            if not text:
                continue
            words.append(
                {
                    "text": text,
                    "x0": float(node.attrib.get("xMin", "0")),
                    "y0": float(node.attrib.get("yMin", "0")),
                    "x1": float(node.attrib.get("xMax", "0")),
                    "y1": float(node.attrib.get("yMax", "0")),
                }
            )
        pages.append({"page": index, "width": width, "height": height, "words": words})
    return pages


def extract_bbox(pdf: Path) -> tuple[list[dict[str, Any]], str | None, str]:
    exe = shutil.which("pdftotext")
    if exe:
        code, out, err = run_cmd([exe, "-bbox", "-enc", "UTF-8", str(pdf), "-"])
        if code == 0 and "<word" in out:
            return parse_bbox_html(out), None, "pdftotext-bbox"
        bbox_err = err.strip() or f"pdftotext -bbox exit {code}"
    else:
        bbox_err = "pdftotext not found"
    try:
        import fitz  # type: ignore
    except Exception as exc:
        return [], f"{bbox_err}; pymupdf unavailable: {exc}", "none"
    try:
        doc = fitz.open(str(pdf))
    except Exception as exc:
        return [], f"{bbox_err}; pymupdf open failed: {exc}", "none"
    pages: list[dict[str, Any]] = []
    try:
        if doc.is_encrypted:
            return [], "encrypted PDF", "none"
        for index, page in enumerate(doc, start=1):
            words = []
            for item in page.get_text("words") or []:
                x0, y0, x1, y1, text = item[:5]
                text = str(text).strip()
                if text:
                    words.append({"text": text, "x0": float(x0), "y0": float(y0), "x1": float(x1), "y1": float(y1)})
            rect = page.rect
            pages.append({"page": index, "width": float(rect.width), "height": float(rect.height), "words": words})
    finally:
        doc.close()
    return pages, None, "pymupdf-words"


def cluster_lines(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    ordered = sorted(words, key=lambda w: (w["y0"], w["x0"]))
    lines: list[list[dict[str, Any]]] = []
    for word in ordered:
        if lines and abs(word["y0"] - lines[-1][0]["y0"]) <= LINE_Y_TOL:
            lines[-1].append(word)
        else:
            lines.append([word])
    for line in lines:
        line.sort(key=lambda w: w["x0"])
    return lines


def line_text(line: list[dict[str, Any]]) -> str:
    return " ".join(w["text"] for w in line)


def detect_split(words: list[dict[str, Any]], width: float) -> float | None:
    if len(words) < 8:
        return None
    centers = sorted((w["x0"] + w["x1"]) / 2.0 for w in words)
    best_gap = 0.0
    best_at = None
    for left, right in zip(centers, centers[1:]):
        gap = right - left
        mid = (left + right) / 2.0
        if gap > best_gap and width * 0.28 < mid < width * 0.72:
            best_gap = gap
            best_at = mid
    if best_at is None or best_gap < COL_GAP_MIN:
        return None
    left_n = sum(1 for w in words if (w["x0"] + w["x1"]) / 2.0 < best_at)
    right_n = len(words) - left_n
    if left_n < 3 or right_n < 3:
        return None
    return best_at


def band_words(words: list[dict[str, Any]], height: float, top: bool) -> list[dict[str, Any]]:
    if top:
        return [w for w in words if w["y1"] <= height * HEADER_FRAC]
    return [w for w in words if w["y0"] >= height * (1.0 - FOOTER_FRAC)]


def repeating_band_texts(pages: list[dict[str, Any]], top: bool) -> set[str]:
    counts: dict[str, int] = {}
    for page in pages:
        texts = {line_text(line) for line in cluster_lines(band_words(page["words"], page["height"], top))}
        for text in texts:
            if text:
                counts[text] = counts.get(text, 0) + 1
    threshold = 2 if len(pages) >= 2 else 99
    return {text for text, n in counts.items() if n >= threshold}


def order_page(page: dict[str, Any], headers: set[str], footers: set[str]) -> dict[str, Any]:
    height = page["height"]
    width = page["width"]
    header_words = []
    footer_words = []
    body_words = []
    for word in page["words"]:
        if word["y1"] <= height * HEADER_FRAC:
            header_words.append(word)
        elif word["y0"] >= height * (1.0 - FOOTER_FRAC):
            footer_words.append(word)
        else:
            body_words.append(word)
    header_lines = [line_text(line) for line in cluster_lines(header_words)]
    footer_lines = [line_text(line) for line in cluster_lines(footer_words)]
    kept_headers = [t for t in header_lines if t in headers] or header_lines
    kept_footers = [t for t in footer_lines if t in footers] or footer_lines
    split = detect_split(body_words, width)
    blocks: list[dict[str, Any]] = []
    if split is None:
        for line in cluster_lines(body_words):
            xs0 = min(w["x0"] for w in line)
            ys0 = min(w["y0"] for w in line)
            xs1 = max(w["x1"] for w in line)
            ys1 = max(w["y1"] for w in line)
            blocks.append(
                {
                    "role": "body",
                    "column": 0,
                    "text": line_text(line),
                    "bbox": [round(xs0, 2), round(ys0, 2), round(xs1, 2), round(ys1, 2)],
                }
            )
        columns = 1
    else:
        left = [w for w in body_words if (w["x0"] + w["x1"]) / 2.0 < split]
        right = [w for w in body_words if (w["x0"] + w["x1"]) / 2.0 >= split]
        spanning = []
        true_left = []
        true_right = []
        for word in body_words:
            if word["x0"] < split - 8 and word["x1"] > split + 8:
                spanning.append(word)
            elif (word["x0"] + word["x1"]) / 2.0 < split:
                true_left.append(word)
            else:
                true_right.append(word)
        columns = 2
        for role, group, col in (("span", spanning, 0), ("body", true_left, 1), ("body", true_right, 2)):
            for line in cluster_lines(group):
                xs0 = min(w["x0"] for w in line)
                ys0 = min(w["y0"] for w in line)
                xs1 = max(w["x1"] for w in line)
                ys1 = max(w["y1"] for w in line)
                blocks.append(
                    {
                        "role": role,
                        "column": col,
                        "text": line_text(line),
                        "bbox": [round(xs0, 2), round(ys0, 2), round(xs1, 2), round(ys1, 2)],
                    }
                )
        span_blocks = [b for b in blocks if b["role"] == "span"]
        left_blocks = [b for b in blocks if b["column"] == 1]
        right_blocks = [b for b in blocks if b["column"] == 2]
        span_blocks.sort(key=lambda b: b["bbox"][1])
        left_blocks.sort(key=lambda b: b["bbox"][1])
        right_blocks.sort(key=lambda b: b["bbox"][1])
        # Full-width lines above the two-column body stay first; then left, then right.
        if span_blocks and left_blocks:
            top_cut = min(b["bbox"][1] for b in left_blocks + right_blocks)
            head = [b for b in span_blocks if b["bbox"][1] <= top_cut + 2]
            tail = [b for b in span_blocks if b["bbox"][1] > top_cut + 2]
            blocks = head + left_blocks + right_blocks + tail
        else:
            blocks = span_blocks + left_blocks + right_blocks
    body_text = "\n".join(b["text"] for b in blocks)
    return {
        "page": page["page"],
        "width": width,
        "height": height,
        "columns": columns,
        "split_x": None if split is None else round(split, 2),
        "headers": kept_headers,
        "footers": kept_footers,
        "blocks": blocks,
        "text": body_text,
        "word_count": len(page["words"]),
        "backend_words": len(page["words"]),
    }


def naive_layout(pdf: Path) -> str:
    exe = shutil.which("pdftotext")
    if not exe:
        return ""
    code, out, _ = run_cmd([exe, "-layout", "-enc", "UTF-8", str(pdf), "-"])
    return out if code == 0 else ""


def fill_contract(case: dict[str, Any], payload: dict[str, Any]) -> None:
    for key in contract_keys(case):
        if key in payload:
            continue
        if key in {"document", "pages", "reading_order", "sources", "uncertainty", "change_records"}:
            continue
        payload[key] = {
            "draft": True,
            "note": "field listed on output_contract; this skill fills reading-order parse fields only",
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
    if not case_path.is_file():
        alt = input_root / "case.json"
        case_path = alt if alt.is_file() else case_path
    case: dict[str, Any] = {}
    if case_path.is_file():
        loaded = load_json(case_path)
        if isinstance(loaded, dict):
            case = loaded
    case_id = case_id_of(case)
    pdfs, missing = find_pdfs(case, input_root)
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    change_records: list[dict[str, Any]] = []
    pages_out: list[dict[str, Any]] = []
    unreadable: list[dict[str, Any]] = []
    status = "success"
    reasons: list[str] = []

    if not pdfs:
        status = "undetermined"
        reasons.append("no PDF found under /input")
        uncertainty.append({"item": "pdf", "reason": "missing material", "missing": missing})
    for pdf in pdfs:
        pages, err, backend = extract_bbox(pdf)
        change_records.append({"step": "extract_bbox", "pdf": str(pdf), "backend": backend, "error": err})
        if err or not pages:
            status = "undetermined" if status == "success" else status
            unreadable.append({"pdf": str(pdf), "reason": err or "no pages"})
            uncertainty.append({"item": str(pdf), "reason": err or "empty extract"})
            continue
        empty_pages = [p["page"] for p in pages if not p["words"]]
        if empty_pages:
            status = "partial"
            reasons.append("some pages have no text layer")
            for page_no in empty_pages:
                unreadable.append({"pdf": str(pdf), "page": page_no, "reason": "no text layer; OCR not run in this skill"})
        headers = repeating_band_texts(pages, True)
        footers = repeating_band_texts(pages, False)
        naive = naive_layout(pdf)
        (work / (pdf.stem + ".layout.txt")).write_text(naive, encoding="utf-8")
        for page in pages:
            ordered = order_page(page, headers, footers)
            ordered["pdf"] = pdf.name
            ordered["backend"] = backend
            pages_out.append(ordered)
            if ordered["text"]:
                sources.append(
                    {
                        "pdf": pdf.name,
                        "page": ordered["page"],
                        "quote": ordered["text"].split("\n", 1)[0][:180],
                        "locator": f"{pdf.name}:page:{ordered['page']}",
                    }
                )
        two_col = sum(1 for p in pages_out if p.get("pdf") == pdf.name and p["columns"] == 2)
        change_records.append(
            {
                "step": "column_order",
                "pdf": pdf.name,
                "two_column_pages": two_col,
                "headers_isolated": sorted(headers),
                "footers_isolated": sorted(footers),
            }
        )

    reading_text = "\n\n".join(f"[page {p['page']}]\n{p['text']}" for p in pages_out)
    if pages_out and status == "success" and any(p["columns"] == 1 for p in pages_out):
        # Single-column pages are valid; keep success unless something else failed.
        pass
    if pages_out and not reading_text.strip():
        status = "undetermined"
        reasons.append("text layer empty")
    if unreadable and pages_out and status == "success":
        status = "partial"

    document = {
        "title_guess": pages_out[0]["blocks"][0]["text"] if pages_out and pages_out[0]["blocks"] else None,
        "page_count": len(pages_out),
        "reading_text": reading_text,
        "method": "word-box column split, header/footer isolation, verbatim tokens",
    }
    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": "; ".join(reasons) if reasons else "column-order parse finished",
        "document": document,
        "pages": pages_out,
        "reading_order": [{"page": p["page"], "columns": p["columns"], "blocks": p["blocks"]} for p in pages_out],
        "unreadable": unreadable,
        "limits": [
            "Does not rebuild table cells or formula trees.",
            "Scanned pages without a text layer are marked unreadable.",
            "Encrypted PDFs are refused as undetermined.",
        ],
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "output_contract": case.get("output_contract"),
        "skill": "pdf-column-order",
    }
    fill_contract(case, payload)
    write_json(work / "result.json", payload)
    write_json(output / "result.json", payload)
    (output / "reading_order.txt").write_text(reading_text + "\n", encoding="utf-8")
    return 0 if status in {"success", "partial"} else 0


if __name__ == "__main__":
    sys.exit(main())
