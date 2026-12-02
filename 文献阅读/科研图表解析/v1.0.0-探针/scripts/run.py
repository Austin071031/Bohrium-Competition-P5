#!/usr/bin/env python3
"""Classify a figure-parsing case, inventory the given image and tables, prefill result.json."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"success", "partial", "undetermined", "refused"}
ENVELOPE = (
    "case_id",
    "status",
    "status_reason",
    "sources",
    "uncertainty",
    "change_records",
)
# Content: 1 original image + all original tables; gaps for captions without pixels;
# result.json must keep original output_contract fields and case_id.
DEFAULT_FIELDS = (
    "figure",
    "tables",
    "gaps",
    "reading_result",
    "limits",
    "output_contract",
)
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif", ".bmp"}
TABLE_EXT = {".csv", ".tsv", ".xlsx", ".xls", ".ods"}
IMAGE_KEYS = ("image", "images", "figure", "figures", "fig", "photo", "png", "jpg")
TABLE_KEYS = ("table", "tables", "spreadsheet", "spreadsheets", "csv", "tsv")


def evidence() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
    return "unknown"


def as_paths(value: Any) -> list[str]:
    if value is None or isinstance(value, bool):
        return []
    if isinstance(value, (str, Path)):
        text = str(value).strip()
        if not text or text.startswith("{") or "\n" in text:
            return []
        # Only treat path-like strings as paths.
        lower = text.lower()
        if any(lower.endswith(ext) for ext in IMAGE_EXT | TABLE_EXT | {".pdf", ".svg", ".json"}):
            return [text]
        if "/" in text or text.startswith("."):
            return [text]
        return []
    if isinstance(value, dict):
        found: list[str] = []
        for key in (
            "path",
            "file",
            "files",
            "items",
            *IMAGE_KEYS,
            *TABLE_KEYS,
        ):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found: list[str] = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def resolve(raw: str, input_root: Path) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = (input_root / raw).resolve()
    return path


def collect_listed(case: dict[str, Any], keys: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    materials = case.get("materials", case.get("material", case.get("inputs")))
    if isinstance(materials, dict):
        for key in keys:
            found.extend(as_paths(materials.get(key)))
    else:
        found.extend(as_paths(materials))
    for key in keys:
        found.extend(as_paths(case.get(key)))
    # de-dupe, keep order
    seen: set[str] = set()
    out: list[str] = []
    for item in found:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def mentioned_without_pixels(case: dict[str, Any], input_root: Path, image_files: list[Path]) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    have = {p.resolve() for p in image_files}
    blobs: list[Any] = []
    for key in ("mentioned_figures", "figure_captions", "captions", "figures"):
        value = case.get(key)
        if value:
            blobs.append(value)
    materials = case.get("materials")
    if isinstance(materials, dict) and materials.get("mentioned_figures"):
        blobs.append(materials["mentioned_figures"])
    for blob in blobs:
        items = blob if isinstance(blob, list) else [blob]
        for item in items:
            if isinstance(item, str):
                rec = {"id": item, "path": None}
            elif isinstance(item, dict):
                rec = {
                    "id": item.get("id") or item.get("label") or item.get("name"),
                    "path": item.get("path") or item.get("file") or item.get("image"),
                    "note": item.get("note"),
                }
            else:
                continue
            raw = rec.get("path")
            exists = False
            if raw:
                path = resolve(str(raw), input_root)
                exists = path.is_file() and path.resolve() in have
            if not exists:
                gaps.append(
                    {
                        "id": rec.get("id"),
                        "declared_path": raw,
                        "note": rec.get("note")
                        or "Caption or figure id is present, but no pixel file was given. Not constructed.",
                        "evidence": evidence(),
                    }
                )
    return gaps


def classify(case: dict[str, Any], case_path: Path, input_root: Path, task_path: Path | None) -> dict[str, Any]:
    listed_images = collect_listed(case, IMAGE_KEYS)
    listed_tables = collect_listed(case, TABLE_KEYS)
    images: list[Path] = []
    tables: list[Path] = []
    missing: list[str] = []
    for raw in listed_images:
        path = resolve(raw, input_root)
        if path.is_file():
            images.append(path)
        else:
            missing.append(raw)
    for raw in listed_tables:
        path = resolve(raw, input_root)
        if path.is_file():
            tables.append(path)
        else:
            missing.append(raw)
    if not images:
        for path in sorted(input_root.rglob("*")):
            if path.is_file() and path.suffix.lower() in IMAGE_EXT:
                images.append(path)
    if not tables:
        for path in sorted(input_root.rglob("*")):
            if path.is_file() and path.suffix.lower() in TABLE_EXT:
                tables.append(path)
    # Content v2: the required object is the 1 given original image (if several, keep all found, note it).
    pdfs = [p for p in input_root.rglob("*.pdf") if p.is_file()]
    return {
        "case_path": str(case_path),
        "task_path": str(task_path) if task_path and task_path.is_file() else None,
        "images": [str(p) for p in images],
        "tables": [str(p) for p in tables],
        "pdfs": [str(p) for p in pdfs],
        "missing": missing,
        "gaps_declared": mentioned_without_pixels(case, input_root, images),
        "has_questions": bool(case.get("questions") or case.get("tasks") or case.get("queries")),
        "evidence": evidence(),
    }


def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields = list(DEFAULT_FIELDS)
    if isinstance(raw, list):
        extra = [str(item) for item in raw]
    elif isinstance(raw, dict):
        if isinstance(raw.get("fields"), list):
            extra = [str(item) for item in raw["fields"]]
        elif isinstance(raw.get("required"), list):
            extra = [str(item) for item in raw["required"]]
        else:
            extra = [str(key) for key in raw.keys() if key not in {"fields", "required", "optional"}]
    else:
        extra = []
    for item in extra:
        if item not in fields and item not in ENVELOPE:
            fields.append(item)
    return fields, raw


def draft(note: str, value: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"draft": True, "note": note}
    if value is not None:
        item["value"] = value
    return item


def rel_to(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except Exception:
        return str(path)


def extract_image(path: Path, input_root: Path) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "path": rel_to(path, input_root),
        "abs_path": str(path),
        "evidence": evidence(),
    }
    try:
        from PIL import Image
    except Exception as exc:
        rec["error"] = f"PIL unavailable: {exc}"
        return rec
    try:
        with Image.open(path) as im:
            rec.update(
                {
                    "format": im.format,
                    "mode": im.mode,
                    "width": im.width,
                    "height": im.height,
                }
            )
    except Exception as exc:
        rec["error"] = f"open failed: {exc}"
        return rec
    exe = shutil.which("tesseract")
    if not exe:
        rec["ocr"] = {
            "available": False,
            "note": "tesseract not found; axis tick and unit text were not read from pixels.",
        }
        return rec
    proc = subprocess.run(
        [exe, str(path), "stdout", "--psm", "6"],
        check=False,
        capture_output=True,
    )
    text = proc.stdout.decode("utf-8", errors="replace")
    rec["ocr"] = {
        "available": True,
        "backend": "tesseract",
        "exit_code": proc.returncode,
        "text": text,
        "evidence": evidence(),
    }
    return rec


def extract_csv(path: Path, input_root: Path) -> dict[str, Any]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    rec: dict[str, Any] = {
        "path": rel_to(path, input_root),
        "abs_path": str(path),
        "kind": path.suffix.lower().lstrip("."),
        "headers": [],
        "rows": [],
        "row_sources": [],
        "evidence": evidence(),
    }
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, delimiter=delimiter)
            rows = list(reader)
    except Exception as exc:
        rec["error"] = f"read failed: {exc}"
        return rec
    if not rows:
        rec["note"] = "table file is empty"
        return rec
    rec["headers"] = rows[0]
    for index, row in enumerate(rows[1:], start=2):
        rec["rows"].append(row)
        rec["row_sources"].append(f"{rec['path']}:{index}")
    rec["row_count"] = len(rec["rows"])
    return rec


def extract_xlsx(path: Path, input_root: Path) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "path": rel_to(path, input_root),
        "abs_path": str(path),
        "kind": path.suffix.lower().lstrip("."),
        "sheets": [],
        "evidence": evidence(),
    }
    try:
        import openpyxl  # type: ignore
    except Exception as exc:
        rec["error"] = f"openpyxl unavailable: {exc}"
        return rec
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:
        rec["error"] = f"open failed: {exc}"
        return rec
    try:
        for sheet in wb.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                rows.append(["" if cell is None else cell for cell in row])
            headers = rows[0] if rows else []
            body = rows[1:] if len(rows) > 1 else []
            rec["sheets"].append(
                {
                    "name": sheet.title,
                    "headers": headers,
                    "rows": body,
                    "row_count": len(body),
                    "evidence": evidence(),
                }
            )
    finally:
        wb.close()
    return rec


def extract_table(path: Path, input_root: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix in {".csv", ".tsv"}:
        return extract_csv(path, input_root)
    if suffix in {".xlsx", ".xls", ".ods"}:
        return extract_xlsx(path, input_root)
    return {
        "path": rel_to(path, input_root),
        "error": f"unsupported table suffix {suffix}",
        "evidence": evidence(),
    }


def prefill(
    case: dict[str, Any],
    classified: dict[str, Any],
    figure_recs: list[dict[str, Any]],
    table_recs: list[dict[str, Any]],
    input_root: Path,
) -> dict[str, Any]:
    fields, raw_contract = contract_fields(case)
    case_id = case_id_of(case)
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    change_records: list[dict[str, Any]] = [
        {"step": "classify", "detail": classified, "evidence": classified.get("evidence") or evidence()}
    ]
    gaps = list(classified.get("gaps_declared") or [])

    # Keep the first given image as the required object; extras are noted, not dropped.
    primary = figure_recs[0] if figure_recs else None
    extra_images = figure_recs[1:]
    if extra_images:
        uncertainty.append(
            {
                "item": "figure_count",
                "note": "Content asks for the 1 given original image per case; extra image files were inventoried but not chosen as extra required objects.",
            }
        )

    for rec in figure_recs:
        src = {
            "kind": "figure",
            "path": rec.get("path"),
            "locator": f"{rec.get('path')}",
            "quote": f"image {rec.get('format')} {rec.get('width')}x{rec.get('height')} mode={rec.get('mode')}",
            "evidence": rec.get("evidence") or evidence(),
        }
        ocr = rec.get("ocr") or {}
        if ocr.get("text"):
            src["quote"] = " ".join(str(ocr["text"]).split())[:240]
            src["locator"] = f"{rec.get('path')} tesseract stdout"
        sources.append(src)
        if rec.get("error"):
            uncertainty.append({"item": rec.get("path"), "note": rec["error"]})
        if ocr and not ocr.get("available"):
            uncertainty.append({"item": "ocr", "note": ocr.get("note")})

    for rec in table_recs:
        if rec.get("error"):
            uncertainty.append({"item": rec.get("path"), "note": rec["error"]})
            continue
        headers = rec.get("headers")
        if not headers and rec.get("sheets"):
            headers = rec["sheets"][0].get("headers")
        locator = (rec.get("row_sources") or [rec.get("path")])[0]
        sources.append(
            {
                "kind": "table",
                "path": rec.get("path"),
                "locator": locator,
                "quote": "headers: " + ", ".join(str(h) for h in (headers or [])),
                "evidence": rec.get("evidence") or evidence(),
            }
        )

    change_records.append(
        {
            "step": "extract",
            "images": [r.get("path") for r in figure_recs],
            "tables": [r.get("path") for r in table_recs],
            "evidence": evidence(),
        }
    )

    limits = [
        "Skeleton inventories the given raster image and parses original table files (CSV/TSV, and XLSX when openpyxl is present).",
        "It does not digitize curves from pixels, classify axis type, or infer values that are not in a table or OCR text.",
        "Figure captions without a pixel file are listed in gaps and are not constructed.",
    ]
    if classified.get("pdfs") and not figure_recs:
        limits.append("A PDF is present but no standalone image was given; PDF page renders are not constructed as substitute figures.")
        gaps.append(
            {
                "id": None,
                "declared_path": None,
                "note": "PDF present without a given raster image; not used as a constructed figure.",
                "pdfs": classified["pdfs"],
                "evidence": evidence(),
            }
        )
    if classified.get("has_questions"):
        uncertainty.append(
            {
                "item": "answers",
                "note": "This skeleton does not answer free-form task questions; see figure inventory and table rows.",
            }
        )
        limits.append("Questions in the case are not answered by this probe.")

    if not figure_recs and not table_recs:
        if classified.get("missing"):
            status = "refused"
            reason = "Listed image or table path was missing: " + ", ".join(classified["missing"])
        else:
            status = "undetermined"
            reason = "No original image or table file was found under /input or the paths listed in case.json."
    elif not figure_recs:
        status = "partial"
        reason = "Original tables were parsed, but the required original image was not provided as pixels."
    else:
        status = "partial"
        reason = (
            "The given image was inventoried and original tables were parsed. "
            "Pixel-to-data calibration, curve digitization, and axis-type judgments are not produced by this skeleton."
        )

    reading_result = {
        "image_inventory": primary,
        "extra_images": extra_images,
        "table_records": table_recs,
        "units_and_values_from_tables": [],
        "axis_from_pixels": draft(
            "Axis type, tick origin, spacing, and unit magnitude are not judged from pixels by this skeleton."
        ),
        "evidence": evidence(),
    }
    # Copy table cells as structured values when headers look like quantities. No invented units.
    for rec in table_recs:
        if rec.get("headers") and rec.get("rows"):
            reading_result["units_and_values_from_tables"].append(
                {
                    "path": rec["path"],
                    "headers": rec["headers"],
                    "rows": rec["rows"],
                    "row_sources": rec.get("row_sources") or [],
                    "evidence": rec.get("evidence"),
                }
            )
        for sheet in rec.get("sheets") or []:
            reading_result["units_and_values_from_tables"].append(
                {
                    "path": rec["path"],
                    "sheet": sheet.get("name"),
                    "headers": sheet.get("headers"),
                    "rows": sheet.get("rows"),
                    "evidence": sheet.get("evidence"),
                }
            )

    figure_field: Any
    if primary:
        figure_field = primary
    else:
        figure_field = {
            "present": False,
            "note": "No original image with pixels was given.",
            "evidence": evidence(),
        }

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "figure": figure_field,
        "tables": table_recs,
        "gaps": gaps,
        "reading_result": reading_result,
        "limits": limits,
        "output_contract": raw_contract if raw_contract is not None else {"required": list(DEFAULT_FIELDS)},
    }
    known = set(result)
    for field in fields:
        if field not in known:
            result[field] = draft(
                "Field is listed on the case output_contract but this skeleton does not populate it."
            )
            uncertainty.append({"item": field, "note": "draft; not determined by this skeleton"})
    result["uncertainty"] = uncertainty
    return result


def verify(result: dict[str, Any], fields: list[str]) -> list[str]:
    errors: list[str] = []
    for key in list(ENVELOPE) + list(fields):
        if key not in result:
            errors.append(f"missing field: {key}")
    if result.get("status") not in ALLOWED_STATUS:
        errors.append("status must be success, partial, undetermined, or refused")
    for key in ("sources", "uncertainty", "change_records"):
        if key in result and not isinstance(result[key], list):
            errors.append(f"{key} must be a list")
    if result.get("status") in {"partial", "undetermined", "refused"}:
        if not result.get("uncertainty") and not result.get("limits"):
            errors.append(f"{result['status']} needs uncertainty or limits")
    text = json.dumps(result, ensure_ascii=False)
    if "FILL" in text or "<FILL>" in text:
        errors.append("placeholder FILL remains")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventory a scientific figure case into result.json")
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output/result.json")
    args = parser.parse_args(argv)

    case_path = Path(args.case)
    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)

    if not case_path.is_file():
        fallback = input_root / "case.json"
        if fallback.is_file():
            case_path = fallback
        else:
            payload = prefill(
                {"case_id": "unknown"},
                {
                    "images": [],
                    "tables": [],
                    "pdfs": [],
                    "missing": [str(case_path)],
                    "gaps_declared": [],
                    "evidence": evidence(),
                },
                [],
                [],
                input_root,
            )
            payload["status"] = "refused"
            payload["status_reason"] = f"case.json not found: {case_path}"
            write_json(output, payload)
            return 0

    case = load_json(case_path)
    if not isinstance(case, dict):
        raise SystemExit("case.json must be an object")

    task_path = input_root / "task.md"
    classified = classify(case, case_path, input_root, task_path if task_path.is_file() else None)
    write_json(work / "classification.json", classified)

    figure_recs = [extract_image(Path(p), input_root) for p in classified["images"]]
    table_recs = [extract_table(Path(p), input_root) for p in classified["tables"]]

    result = prefill(case, classified, figure_recs, table_recs, input_root)
    fields, _ = contract_fields(case)
    errors = verify(result, fields)
    result["change_records"].append({"step": "verify", "errors": errors, "evidence": evidence()})
    if errors:
        result["uncertainty"].append({"item": "delivery", "note": "; ".join(errors)})
        if result["status"] == "success":
            result["status"] = "partial"
            result["status_reason"] = "Delivery checks failed: " + "; ".join(errors)

    write_json(output, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
