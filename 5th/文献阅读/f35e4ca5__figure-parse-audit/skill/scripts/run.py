#!/usr/bin/env python3
"""Integrated figure parse: source ledger, then claim audit.

Tables stay verbatim. Images are inventoried from bytes. Claims survive
only when the quote and numbers are in the source. Gaps and conflicts stay
explicit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

IMAGE_SUFFIX = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
FIGURE = re.compile(r"(?:Figure|Fig\.?|图)\s*([0-9]+)", re.I)
UNIT = re.compile(r"(MPa|kPa|Pa|mm|cm|mV|µV|uV|V|%|°C)")


def save(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def locate_json(root: Path, name: str) -> Any:
    if (root / name).is_file():
        return load(root / name)
    hits = list(root.rglob(name))
    return load(hits[0]) if hits else None


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_wh(path: Path) -> tuple[int | None, int | None]:
    raw = path.read_bytes()[:24]
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 24:
        return None, None
    w, h = struct.unpack(">II", raw[16:24])
    return int(w), int(h)


def read_ocr(path: Path) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        return ""
    proc = subprocess.run([exe, str(path), "stdout", "--psm", "6"], capture_output=True, text=True, timeout=30)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def tables_in(material: Any, wanted: list[str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            tid = str(node.get("id") or "")
            if tid and node.get("headers") and node.get("rows") is not None:
                headers = [str(h) for h in node["headers"]]
                rows = [[str(c) for c in row] for row in node["rows"]]
                unlabeled = [h for h in headers if not UNIT.search(h)]
                found.append({
                    "table_id": tid,
                    "headers": headers,
                    "rows": rows,
                    "caption": node.get("caption"),
                    "unlabeled_headers": unlabeled,
                    "verbatim": True,
                    "source": "material.json",
                })
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(material)
    if wanted:
        selected = [t for t in found if t["table_id"] in wanted]
        return selected or found
    return found


def prose_blocks(root: Path, material: Any) -> list[str]:
    blocks = []
    if (root / "task.md").is_file():
        blocks.append((root / "task.md").read_text(encoding="utf-8"))
    if isinstance(material, dict):
        for node in material.get("paragraphs") or []:
            if isinstance(node, dict):
                for key in ("text", "caption"):
                    if node.get(key):
                        blocks.append(str(node[key]))
    return blocks


def audit_claim(claim: dict[str, Any], corpus: str) -> dict[str, Any]:
    reasons = []
    evidence = str(claim.get("evidence") or "")
    if not evidence or evidence not in corpus:
        reasons.append("evidence not in source")
    for num in NUMBER.findall(str(claim.get("text") or "")):
        if num not in corpus:
            reasons.append(f"number {num} not in source")
    out = dict(claim)
    out["audit"] = "pass" if not reasons else "fail"
    out["audit_reasons"] = reasons
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()
    root, work, output = Path(args.input_root), Path(args.work), Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    if not Path(args.case).is_file():
        save(output / "result.json", {
            "case_id": "unknown",
            "status": "input_error",
            "result": {},
            "claims": [],
            "uncertainties": [{"item": "case.json", "reason": "missing"}],
        })
        return 0

    case = load(Path(args.case))
    case_id = str(case.get("case_id") or "unknown")
    scope = case.get("organizer_supplied_scope") or locate_json(root, "organizer-supplied-scope.json") or {}
    material = locate_json(root, "material.json") or {}
    wanted_tables = [str(x) for x in (scope.get("required_literal_source_table_ids") or [])]
    tables = tables_in(material, wanted_tables)

    image_rels = []
    for item in scope.get("required_actual_image_files") or []:
        image_rels.append(item["file"] if isinstance(item, dict) else str(item))
    if not image_rels:
        image_rels = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.suffix.lower() in IMAGE_SUFFIX][:1]

    figures = []
    corpus_parts = prose_blocks(root, material)
    for table in tables:
        corpus_parts.append(" ".join(table["headers"]))
        for row in table["rows"]:
            corpus_parts.extend(row)
    for rel in image_rels:
        path = root / rel
        if not path.is_file():
            hits = list(root.rglob(Path(rel).name))
            path = hits[0] if hits else path
        if not path.is_file():
            figures.append({"file": rel, "present": False})
            continue
        width, height = png_wh(path)
        ocr = read_ocr(path)
        corpus_parts.append(ocr)
        corpus_parts.append(rel)
        photo = not bool(UNIT.search(ocr) or re.search(r"\baxis\b|坐标", ocr, re.I))
        figures.append({
            "file": rel,
            "present": True,
            "sha256": file_sha(path),
            "width": width,
            "height": height,
            "ocr_excerpt": ocr[:240],
            "kind": "photo_or_schematic" if photo else "chart",
            "quantitative_axes": "not_applicable" if photo else "ocr_labels_present",
            "pixel_readings": [],
        })

    corpus = "\n".join(corpus_parts)
    gaps = []
    provided = " ".join(image_rels)
    for block in corpus_parts:
        for match in FIGURE.finditer(block):
            label = f"Figure {match.group(1)}"
            if match.group(1) == "1" and image_rels:
                continue
            if match.group(1) not in provided and label not in [g["object"] for g in gaps]:
                gaps.append({"object": label, "reason": "caption without pixels"})

    candidates = []
    for table in tables:
        quote = " | ".join(table["headers"])
        candidates.append({
            "kind": "direct",
            "text": f"Table {table['table_id']} headers: {quote}.",
            "evidence": table["headers"][0],
            "source_id": table["table_id"],
            "location": "material.json",
        })
        for row in table["rows"]:
            if len(row) < 2:
                continue
            candidates.append({
                "kind": "direct",
                "text": f"Table {table['table_id']} row {row[0]} value {row[1]}.",
                "evidence": row[1],
                "source_id": table["table_id"],
                "location": "material.json",
            })
    for fig in figures:
        if fig.get("present"):
            candidates.append({
                "kind": "direct",
                "text": f"Image {fig['file']} kind {fig['kind']}, axes {fig['quantitative_axes']}.",
                "evidence": fig["file"],
                "source_id": fig["file"],
                "location": fig["file"],
            })

    audited = [audit_claim(c, corpus) for c in candidates]
    accepted = [c for c in audited if c["audit"] == "pass"]
    rejected = [c for c in audited if c["audit"] == "fail"]

    uncertainties = []
    for table in tables:
        for header in table["unlabeled_headers"]:
            uncertainties.append({"item": f"{table['table_id']}:{header}", "reason": "unit unlabeled; not dimensionless"})
    for gap in gaps:
        uncertainties.append({"item": gap["object"], "reason": gap["reason"]})
    table_numbers = {cell for table in tables for row in table["rows"] for cell in row}
    for block in prose_blocks(root, material):
        for num in NUMBER.findall(block):
            if num not in table_numbers and "." in num or (num not in table_numbers and num not in {"1", "2", "3"}):
                if num not in table_numbers:
                    uncertainties.append({"item": "prose-number", "reason": "number not in any table cell", "value": num})
    for item in rejected:
        uncertainties.append({"item": item["text"], "reason": "; ".join(item["audit_reasons"])})

    missing = [t for t in wanted_tables if t not in {x["table_id"] for x in tables}]
    missing += [f["file"] for f in figures if not f.get("present")]
    status = "answered"
    if missing or rejected:
        status = "partial" if (tables or any(f.get("present") for f in figures)) else "insufficient_evidence"

    # de-duplicate prose-number noise: keep unique values
    uniq = []
    seen = set()
    for item in uncertainties:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if key not in seen:
            seen.add(key)
            uniq.append(item)

    result = {
        "figures": figures,
        "tables": tables,
        "gaps": gaps,
        "audit": {"accepted": len(accepted), "rejected": len(rejected)},
        "reading_result": f"Ledger {len(figures)} image(s), {len(tables)} table(s); audit accepted {len(accepted)}.",
    }
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "ledger then claim audit",
        "result": result,
        "claims": [{k: c[k] for k in ("kind", "text", "evidence", "source_id", "location")} for c in accepted],
        "uncertainties": uniq,
        "sources": [{"source_id": c["source_id"], "location": c["location"], "quote": c["evidence"]} for c in accepted],
        "uncertainty": uniq,
        "change_records": [
            {"step": "source_ledger", "tables": [t["table_id"] for t in tables], "images": image_rels},
            {"step": "claim_audit", "accepted": len(accepted), "rejected": len(rejected)},
        ],
        "output_contract": case.get("output_contract"),
        "skill": "figure-parse-audit",
        "limits": [
            "Does not invent pixels for missing figures.",
            "Does not rewrite table cells.",
            "Audit is source membership, not a laboratory remeasurement.",
        ],
    }
    save(work / "ledger.json", {"figures": figures, "tables": tables, "gaps": gaps})
    save(output / "ledger.json", {"figures": figures, "tables": tables, "gaps": gaps})
    save(output / "audit.json", {"accepted": accepted, "rejected": rejected})
    save(work / "result.json", payload)
    save(output / "result.json", payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
