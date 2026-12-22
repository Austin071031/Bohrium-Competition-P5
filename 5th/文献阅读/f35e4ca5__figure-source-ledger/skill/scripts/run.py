#!/usr/bin/env python3
"""Upstream source ledger for scientific figure parsing.

Reads the actual image and every original table. Table headers and numbers
stay verbatim. Missing units stay unlabeled. Captions without pixels become
gaps. Pixel readings are approximate and never invented.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif", ".bmp"}
TABLE_EXT = {".csv", ".tsv"}
UNIT_RE = re.compile(
    r"\b(mV|µV|uV|kV|V|mA|µA|uA|A|nm|µm|um|mm|cm|km|m|mg|µg|ug|kg|g|"
    r"MPa|kPa|Pa|°C|K|Hz|kHz|MHz|s|ms|min|h|mol|mM|µM|nM|%|wt%|rpm)\b"
)
FIG_RE = re.compile(r"(?:Figure|Fig\.?|图)\s*([0-9]+[A-Za-z]?)", re.I)
PIPE_ROW = re.compile(r"^\s*\|.+\|\s*$")
HTML_TABLE = re.compile(r"<table[\s\S]*?</table>", re.I)
HTML_ROW = re.compile(r"<tr[\s\S]*?</tr>", re.I)
HTML_CELL = re.compile(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", re.I)
TAG_RE = re.compile(r"<[^>]+>")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
    return "unknown"


def png_size(path: Path) -> tuple[int, int] | None:
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
        return None
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def ocr_text(path: Path) -> tuple[str, str]:
    binary = shutil.which("tesseract")
    if not binary:
        return "", "tesseract-missing"
    try:
        proc = subprocess.run(
            [binary, str(path), "stdout", "--psm", "6"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "", f"tesseract-error:{exc}"
    if proc.returncode != 0:
        return "", "tesseract-failed"
    return proc.stdout.strip(), "tesseract"


def find_file(root: Path, rel: str) -> Path | None:
    cand = (root / rel).resolve()
    if cand.is_file():
        return cand
    name = Path(rel).name
    hits = list(root.rglob(name))
    return hits[0] if hits else None


def load_optional_json(root: Path, name: str) -> Any:
    path = root / name
    if path.is_file():
        return load_json(path)
    hits = list(root.rglob(name))
    return load_json(hits[0]) if hits else None


def scope_of(case: dict[str, Any], root: Path) -> dict[str, Any]:
    scope = case.get("organizer_supplied_scope")
    if isinstance(scope, dict):
        return scope
    loaded = load_optional_json(root, "organizer-supplied-scope.json")
    return loaded if isinstance(loaded, dict) else {}


def required_images(scope: dict[str, Any], root: Path) -> list[str]:
    files: list[str] = []
    for item in scope.get("required_actual_image_files") or []:
        if isinstance(item, dict) and item.get("file"):
            files.append(str(item["file"]))
        elif isinstance(item, str):
            files.append(item)
    if files:
        return files
    found = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.suffix.lower() in IMAGE_EXT]
    return found[:1]


def required_table_ids(scope: dict[str, Any]) -> list[str]:
    ids = scope.get("required_literal_source_table_ids") or []
    return [str(x) for x in ids]


def strip_html(text: str) -> str:
    return TAG_RE.sub("", text).replace("&nbsp;", " ").strip()


def parse_pipe_table(text: str) -> dict[str, Any] | None:
    rows = [line.strip() for line in text.splitlines() if PIPE_ROW.match(line)]
    if len(rows) < 2:
        return None
    parsed: list[list[str]] = []
    for line in rows:
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
            continue
        parsed.append(cells)
    if len(parsed) < 2:
        return None
    return {"headers": parsed[0], "rows": parsed[1:], "literal": text, "format": "pipe"}


def parse_html_table(text: str) -> dict[str, Any] | None:
    match = HTML_TABLE.search(text)
    if not match:
        return None
    rows: list[list[str]] = []
    for row_html in HTML_ROW.findall(match.group(0)):
        cells = [strip_html(c) for c in HTML_CELL.findall(row_html)]
        if cells:
            rows.append(cells)
    if len(rows) < 2:
        return None
    return {"headers": rows[0], "rows": rows[1:], "literal": match.group(0), "format": "html"}


def parse_csv_file(path: Path) -> dict[str, Any]:
    dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle, dialect))
    headers = rows[0] if rows else []
    body = rows[1:] if len(rows) > 1 else []
    return {
        "headers": headers,
        "rows": body,
        "literal": path.read_text(encoding="utf-8-sig"),
        "format": path.suffix.lower().lstrip("."),
    }


def node_text(node: Any) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, (int, float)):
        return str(node)
    if isinstance(node, list):
        return "\n".join(node_text(x) for x in node)
    if isinstance(node, dict):
        parts = []
        for key in ("caption", "title", "text", "content", "html", "markdown", "body", "literal"):
            if key in node:
                parts.append(node_text(node[key]))
        if "headers" in node or "rows" in node:
            parts.append(json.dumps({"headers": node.get("headers"), "rows": node.get("rows")}, ensure_ascii=False))
        return "\n".join(p for p in parts if p)
    return ""


def table_from_node(node: Any, table_id: str, source: str) -> dict[str, Any]:
    literal = node_text(node)
    parsed = None
    if isinstance(node, dict) and (node.get("headers") or node.get("rows")):
        headers = [str(x) for x in (node.get("headers") or [])]
        rows = [[str(c) for c in row] for row in (node.get("rows") or [])]
        parsed = {"headers": headers, "rows": rows, "literal": literal or json.dumps(node, ensure_ascii=False), "format": "json"}
    if parsed is None:
        parsed = parse_html_table(literal) or parse_pipe_table(literal)
    if parsed is None:
        parsed = {"headers": [], "rows": [], "literal": literal, "format": "unparsed"}
    units = []
    unlabeled = []
    for header in parsed["headers"]:
        found = UNIT_RE.findall(header)
        if found:
            units.append({"header": header, "unit": found[0], "status": "labeled"})
        else:
            unlabeled.append(header)
            units.append({"header": header, "unit": None, "status": "unlabeled"})
    return {
        "table_id": table_id,
        "source": source,
        "headers": parsed["headers"],
        "rows": parsed["rows"],
        "literal": parsed["literal"],
        "format": parsed["format"],
        "units": units,
        "unlabeled_headers": unlabeled,
        "n_rows": len(parsed["rows"]),
        "verbatim": True,
    }


def walk_tables(node: Any, wanted: set[str], source: str, found: dict[str, dict[str, Any]]) -> None:
    if isinstance(node, dict):
        node_id = str(node.get("id") or node.get("table_id") or node.get("paragraph_id") or "")
        looks_table = bool(node.get("headers") or node.get("rows") or node.get("html") or "table" in node_id.lower())
        if node_id and (node_id in wanted or (not wanted and looks_table)):
            found[node_id] = table_from_node(node, node_id, source)
        for value in node.values():
            walk_tables(value, wanted, source, found)
    elif isinstance(node, list):
        for item in node:
            walk_tables(item, wanted, source, found)


def collect_text_blobs(root: Path, case: dict[str, Any]) -> list[tuple[str, str]]:
    blobs: list[tuple[str, str]] = []
    for name in ("task.md", "material.json", "paper.md", "paper.txt"):
        path = root / name
        if path.is_file():
            blobs.append((name, path.read_text(encoding="utf-8-sig")))
    material = load_optional_json(root, "material.json")
    if material is not None:
        blobs.append(("material.json", json.dumps(material, ensure_ascii=False)))
    instruction = case.get("task_instruction")
    if instruction:
        blobs.append(("case.json", str(instruction)))
    return blobs


def classify_figure(ocr: str, domain: str) -> dict[str, Any]:
    text = f"{ocr}\n{domain}".lower()
    photo_words = ("photo", "photograph", "schematic", "cutaway", "照片", "示意", "剖视")
    chart_words = ("axis", "xlabel", "ylabel", "mpa", "curve", "scatter", "bar", "坐标", "曲线")
    has_ticks = bool(re.search(r"\b\d+(?:\.\d+)?\b", ocr)) and any(w in text for w in chart_words)
    photo = any(w in text for w in photo_words) and not has_ticks
    if photo or (not has_ticks and not ocr):
        kind = "photo_or_schematic"
        axes = "not_applicable"
    elif has_ticks:
        kind = "chart"
        axes = "readable_from_ocr" if ocr else "unreadable"
    else:
        kind = "unclassified"
        axes = "unreadable"
    units = UNIT_RE.findall(ocr)
    log_hint = bool(re.search(r"\blog\b|对数", ocr, re.I))
    return {
        "kind": kind,
        "quantitative_axes": axes,
        "axis_scale": "log_suspected" if log_hint else ("linear_unconfirmed" if axes.startswith("readable") else "not_applicable"),
        "units_seen": units,
        "ocr_excerpt": ocr[:400],
    }


def fill_contract(case: dict[str, Any], payload: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    payload["output_contract"] = contract
    keys: list[str] = []
    if isinstance(contract, dict):
        if isinstance(contract.get("required"), list):
            keys.extend(str(x) for x in contract["required"])
        else:
            keys.extend(str(k) for k in contract.keys())
    for key in keys:
        if key in payload and payload[key] not in (None, ""):
            continue
        if key == "case_id":
            payload[key] = payload.get("case_id")
        elif key == "status":
            payload[key] = payload.get("status")
        elif key == "result":
            payload[key] = payload.get("result")
        elif key == "claims":
            payload[key] = payload.get("claims")
        elif key == "uncertainties":
            payload[key] = payload.get("uncertainties")
        else:
            payload[key] = {"draft": True, "reason": f"no measured value for {key}"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()

    root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case_path = Path(args.case)
    if not case_path.is_file():
        payload = {
            "case_id": "unknown",
            "status": "input_error",
            "status_reason": "case.json missing",
            "result": {},
            "claims": [],
            "uncertainties": [{"item": "case.json", "reason": "missing"}],
            "sources": [],
            "change_records": [],
        }
        write_json(output / "result.json", payload)
        return 0

    case = load_json(case_path)
    case_id = case_id_of(case)
    scope = scope_of(case, root)
    material = load_optional_json(root, "material.json")
    wanted = set(required_table_ids(scope))
    tables: dict[str, dict[str, Any]] = {}
    if material is not None:
        walk_tables(material, wanted, "material.json", tables)
    for path in root.rglob("*"):
        if path.suffix.lower() in TABLE_EXT and path.is_file():
            parsed = parse_csv_file(path)
            tables[path.name] = table_from_node(
                {"id": path.name, "headers": parsed["headers"], "rows": parsed["rows"], "literal": parsed["literal"]},
                path.name,
                path.relative_to(root).as_posix(),
            )

    figures = []
    missing_images = []
    for rel in required_images(scope, root):
        path = find_file(root, rel)
        if path is None:
            missing_images.append(rel)
            continue
        size = png_size(path) if path.suffix.lower() == ".png" else None
        ocr, ocr_backend = ocr_text(path)
        domain = str(scope.get("actual_scientific_domain") or case.get("domain") or "")
        klass = classify_figure(ocr, domain)
        figures.append(
            {
                "file": rel,
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
                "width": None if size is None else size[0],
                "height": None if size is None else size[1],
                "ocr_backend": ocr_backend,
                **klass,
                "pixel_readings": [],
                "note": "Photo or schematic without axes is not digitized. Chart ticks stay unread unless OCR recovered labels.",
            }
        )

    blobs = collect_text_blobs(root, case)
    mentioned = []
    for source, text in blobs:
        for match in FIG_RE.finditer(text):
            mentioned.append({"id": f"Figure {match.group(1)}", "source": source, "quote": match.group(0)})
    provided_names = {Path(f["file"]).stem.lower() for f in figures}
    gaps = []
    seen_gap = set()
    for item in mentioned:
        key = item["id"]
        if key in seen_gap:
            continue
        token = item["id"].split()[-1].lower()
        if any(token in name for name in provided_names) or any(token in Path(rel).name.lower() for rel in required_images(scope, root)):
            continue
        if figures and item["id"].endswith("1") and len(required_images(scope, root)) == 1:
            continue
        seen_gap.add(key)
        gaps.append(
            {
                "object": key,
                "reason": "caption present, pixels not in the required image list",
                "source": item["source"],
                "quote": item["quote"],
            }
        )

    missing_tables = [tid for tid in wanted if tid not in tables]
    claims = []
    sources = []
    uncertainties = []
    for table in tables.values():
        quote = " | ".join(table["headers"][:6]) if table["headers"] else (table["literal"][:120] if table["literal"] else "")
        claims.append(
            {
                "kind": "direct",
                "text": f"Table {table['table_id']} headers kept verbatim with {table['n_rows']} data rows.",
                "evidence": quote,
                "source_id": table["table_id"],
                "location": table["source"],
            }
        )
        sources.append({"source_id": table["table_id"], "location": table["source"], "quote": quote})
        for header in table["unlabeled_headers"]:
            uncertainties.append(
                {
                    "item": f"{table['table_id']}:{header}",
                    "reason": "unit not labeled; not treated as dimensionless",
                }
            )
    for fig in figures:
        claims.append(
            {
                "kind": "direct" if fig["kind"] != "unclassified" else "undetermined",
                "text": f"Image {fig['file']} classified as {fig['kind']}; quantitative axes {fig['quantitative_axes']}.",
                "evidence": fig["ocr_excerpt"][:160] or fig["sha256"],
                "source_id": fig["file"],
                "location": fig["file"],
            }
        )
        sources.append({"source_id": fig["file"], "location": fig["file"], "quote": fig["sha256"]})
        if fig["quantitative_axes"] == "not_applicable":
            uncertainties.append({"item": fig["file"], "reason": "no quantitative axis, legend, or error bar to read"})
        if fig["ocr_backend"] != "tesseract":
            uncertainties.append({"item": fig["file"], "reason": f"OCR unavailable ({fig['ocr_backend']})"})
    for gap in gaps:
        uncertainties.append({"item": gap["object"], "reason": gap["reason"]})
    for tid in missing_tables:
        uncertainties.append({"item": tid, "reason": "required literal table not found"})
    for rel in missing_images:
        uncertainties.append({"item": rel, "reason": "required image file missing"})

    parsed_tables = [tables[k] for k in tables]
    status = "answered"
    reasons = []
    if missing_images or missing_tables:
        status = "partial" if (figures or parsed_tables) else "insufficient_evidence"
        reasons.append("required image or table missing")
    if not figures and not parsed_tables:
        status = "insufficient_evidence"
        reasons.append("no image or table parsed")

    result = {
        "figures": figures,
        "tables": parsed_tables,
        "gaps": gaps,
        "reading_result": (
            f"Parsed {len(figures)} required image(s) and {len(parsed_tables)} table(s). "
            f"Listed {len(gaps)} caption(s) without pixels."
        ),
    }
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "; ".join(reasons) if reasons else "required images and tables parsed from source files",
        "result": result,
        "claims": claims,
        "uncertainties": uncertainties,
        "sources": sources,
        "uncertainty": uncertainties,
        "change_records": [
            {
                "step": "source_ledger",
                "images": [f["file"] for f in figures],
                "tables": [t["table_id"] for t in parsed_tables],
                "gaps": [g["object"] for g in gaps],
            }
        ],
        "skill": "figure-source-ledger",
        "limits": [
            "Does not invent pixels for captions without images.",
            "Does not rewrite table headers or numbers.",
            "Unlabeled units stay unlabeled.",
        ],
    }
    fill_contract(case, payload)
    write_json(work / "tables.json", parsed_tables)
    write_json(work / "figures.json", figures)
    write_json(work / "result.json", payload)
    write_json(output / "result.json", payload)
    write_json(output / "source_ledger.json", {"figures": figures, "tables": parsed_tables, "gaps": gaps})
    return 0


if __name__ == "__main__":
    sys.exit(main())
