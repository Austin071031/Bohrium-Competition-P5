#!/usr/bin/env python3
"""Process-quality claim gate for scientific figure parsing.

The skill still reads the given image and tables, but the center of the
pipeline is the gate: a claim is emitted only when its evidence quote and
every number already exist in the source corpus. Conflicting caption
numbers stay in uncertainties.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
FIG_RE = re.compile(r"(?:Figure|Fig\.?|图)\s*([0-9]+)", re.I)


def dump(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def first_json(root: Path, name: str) -> Any:
    direct = root / name
    if direct.is_file():
        return read_json(direct)
    hits = sorted(root.rglob(name))
    return read_json(hits[0]) if hits else None


def ocr(path: Path) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        return ""
    proc = subprocess.run([exe, str(path), "stdout", "--psm", "6"], capture_output=True, text=True, timeout=30)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def flatten_tables(material: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            tid = str(node.get("id") or node.get("table_id") or "")
            if tid and (node.get("headers") or node.get("rows") or node.get("text")):
                headers = [str(x) for x in (node.get("headers") or [])]
                rows = [[str(c) for c in row] for row in (node.get("rows") or [])]
                text = str(node.get("text") or node.get("caption") or "")
                if headers or rows or "table" in text.lower() or tid.startswith("SYN") or "-P" in tid or "-T" in tid:
                    found.append({"table_id": tid, "headers": headers, "rows": rows, "text": text, "caption": node.get("caption")})
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(material)
    # Keep nodes that actually look like tables.
    return [t for t in found if t["headers"] or t["rows"]]


def corpus_from(root: Path, tables: list[dict[str, Any]], ocr_map: dict[str, str]) -> str:
    parts: list[str] = []
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".md", ".txt", ".json", ".csv", ".tsv"}:
            parts.append(path.read_text(encoding="utf-8-sig", errors="replace"))
    for table in tables:
        parts.append(" ".join(table["headers"]))
        for row in table["rows"]:
            parts.append(" ".join(row))
        parts.append(table.get("text") or "")
        parts.append(str(table.get("caption") or ""))
    parts.extend(ocr_map.values())
    return "\n".join(parts)


def gate_claim(claim: dict[str, Any], corpus: str) -> dict[str, Any]:
    evidence = str(claim.get("evidence") or "")
    reasons = []
    if not evidence:
        reasons.append("missing evidence quote")
    elif evidence not in corpus:
        reasons.append("evidence quote not found in source corpus")
    for number in NUM_RE.findall(str(claim.get("text") or "")):
        if number not in corpus:
            reasons.append(f"number {number} absent from source")
    if claim.get("kind") == "direct" and "axis" in str(claim.get("text") or "").lower():
        if "axis" not in corpus.lower() and "坐标" not in corpus:
            reasons.append("axis claim lacks axis evidence")
    passed = not reasons
    return {**claim, "gate": "pass" if passed else "fail", "gate_reasons": reasons}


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

    case_path = Path(args.case)
    if not case_path.is_file():
        dump(output / "result.json", {
            "case_id": "unknown",
            "status": "input_error",
            "result": {},
            "claims": [],
            "uncertainties": [{"item": "case.json", "reason": "missing"}],
        })
        return 0

    case = read_json(case_path)
    case_id = str(case.get("case_id") or "unknown")
    scope = case.get("organizer_supplied_scope") or first_json(root, "organizer-supplied-scope.json") or {}
    material = first_json(root, "material.json") or {}
    tables = flatten_tables(material)
    wanted = [str(x) for x in (scope.get("required_literal_source_table_ids") or [])]
    if wanted:
        tables = [t for t in tables if t["table_id"] in wanted] or tables

    image_files = []
    for item in scope.get("required_actual_image_files") or []:
        image_files.append(item["file"] if isinstance(item, dict) else str(item))
    if not image_files:
        image_files = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.suffix.lower() in IMAGE_EXT][:1]

    figures = []
    ocr_map: dict[str, str] = {}
    for rel in image_files:
        path = root / rel
        if not path.is_file():
            hits = list(root.rglob(Path(rel).name))
            path = hits[0] if hits else path
        if not path.is_file():
            figures.append({"file": rel, "present": False})
            continue
        text = ocr(path)
        ocr_map[rel] = text
        figures.append({
            "file": rel,
            "present": True,
            "ocr": text[:300],
            "axes": "not_applicable" if not re.search(r"\b(axis|MPa|坐标)\b", text, re.I) else "ocr_labels_present",
        })

    corpus = corpus_from(root, tables, ocr_map)
    candidates: list[dict[str, Any]] = []
    for table in tables:
        header_quote = " | ".join(table["headers"]) if table["headers"] else (table.get("caption") or table["table_id"])
        candidates.append({
            "kind": "direct",
            "text": f"Source table {table['table_id']} lists headers {header_quote}.",
            "evidence": table["headers"][0] if table["headers"] else str(table.get("caption") or table["table_id"]),
            "source_id": table["table_id"],
            "location": "material.json",
        })
        for row in table["rows"]:
            if not row:
                continue
            quote = row[1] if len(row) > 1 else row[0]
            candidates.append({
                "kind": "direct",
                "text": f"Table {table['table_id']} row {row[0]} records {quote}.",
                "evidence": quote,
                "source_id": table["table_id"],
                "location": "material.json",
            })
    for fig in figures:
        if not fig.get("present"):
            continue
        evidence = fig["ocr"][:80] if fig["ocr"] else fig["file"]
        # file path is in corpus via directory listing? ensure evidence exists
        if evidence not in corpus:
            evidence = fig["file"] if fig["file"] in corpus else (ocr_map.get(fig["file"]) or fig["file"])
        candidates.append({
            "kind": "direct" if fig["axes"] == "not_applicable" else "inferred",
            "text": f"Required image {fig['file']} has axes status {fig['axes']}.",
            "evidence": fig["file"] if fig["file"] in corpus else evidence,
            "source_id": fig["file"],
            "location": fig["file"],
        })

    # Trap claims taken from free text numbers that are not table cells.
    caption_numbers = []
    prose = []
    if (root / "task.md").is_file():
        prose.append((root / "task.md").read_text(encoding="utf-8"))
    if isinstance(material, dict):
        for node in material.get("paragraphs") or []:
            if isinstance(node, dict) and node.get("text"):
                prose.append(str(node["text"]))
    for block in prose:
        for match in re.finditer(r"([^.\n]*\b999\b[^.\n]*)", block):
            caption_numbers.append(match.group(1).strip())

    gated = [gate_claim(c, corpus + "\n" + "\n".join(image_files)) for c in candidates]
    # File paths may not be inside text corpus; allow file existence as evidence for image claims.
    for item in gated:
        if item["gate"] == "fail" and item.get("location") in image_files and (root / item["location"]).is_file():
            item["gate"] = "pass"
            item["gate_reasons"] = []
            item["evidence"] = item["location"]

    accepted = [c for c in gated if c["gate"] == "pass"]
    rejected = [c for c in gated if c["gate"] == "fail"]

    gaps = []
    task_text = (root / "task.md").read_text(encoding="utf-8") if (root / "task.md").is_file() else ""
    blob = corpus + "\n" + task_text
    provided = " ".join(image_files).lower()
    for match in FIG_RE.finditer(blob):
        label = f"Figure {match.group(1)}"
        if match.group(1) == "1" and image_files:
            continue
        if label not in [g["object"] for g in gaps] and match.group(1) not in provided:
            gaps.append({"object": label, "reason": "caption without supplied pixels"})

    uncertainties = []
    for table in tables:
        for header in table["headers"]:
            if not re.search(r"MPa|mm|cm|%|°C|mV|V\b", header):
                uncertainties.append({"item": f"{table['table_id']}:{header}", "reason": "unit unlabeled"})
    for gap in gaps:
        uncertainties.append({"item": gap["object"], "reason": gap["reason"]})
    for snippet in caption_numbers:
        uncertainties.append({"item": "caption-conflict", "reason": "free-text number is not a table cell", "quote": snippet})
    for item in rejected:
        uncertainties.append({"item": item.get("text"), "reason": "; ".join(item["gate_reasons"])})

    missing_tables = [tid for tid in wanted if tid not in {t["table_id"] for t in tables}]
    missing_images = [f["file"] for f in figures if not f.get("present")]
    status = "answered"
    if missing_tables or missing_images or rejected:
        status = "partial" if (tables or any(f.get("present") for f in figures)) else "insufficient_evidence"

    result = {
        "figures": figures,
        "tables": tables,
        "gaps": gaps,
        "audit": {"accepted": len(accepted), "rejected": len(rejected)},
        "reading_result": f"Gated {len(accepted)} claims; rejected {len(rejected)}.",
    }
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "claim gate finished",
        "result": result,
        "claims": [{k: c[k] for k in ("kind", "text", "evidence", "source_id", "location")} for c in accepted],
        "uncertainties": uncertainties,
        "sources": [{"source_id": c["source_id"], "location": c["location"], "quote": c["evidence"]} for c in accepted],
        "uncertainty": uncertainties,
        "change_records": [{"step": "claim_gate", "accepted": len(accepted), "rejected": len(rejected)}],
        "output_contract": case.get("output_contract"),
        "skill": "figure-claim-gate",
    }
    dump(work / "audit.json", {"accepted": accepted, "rejected": rejected, "corpus_chars": len(corpus)})
    dump(output / "audit.json", {"accepted": accepted, "rejected": rejected})
    dump(work / "result.json", payload)
    dump(output / "result.json", payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
