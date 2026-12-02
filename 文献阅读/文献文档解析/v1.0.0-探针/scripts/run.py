#!/usr/bin/env python3
"""Classify a literature-parsing case, extract PDF text, prefill result.json."""

from __future__ import annotations

import argparse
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
# Content contract: parse result, evidence, run status, plus Harbor case_id / output_contract.
DEFAULT_FIELDS = (
    "document",
    "pages",
    "unreadable",
    "limits",
    "output_contract",
)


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
        found: list[str] = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def classify(case: dict[str, Any], case_path: Path, input_root: Path, task_path: Path | None) -> dict[str, Any]:
    materials = case.get("materials", case.get("material", case.get("inputs")))
    listed = as_paths(materials)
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
        for path in sorted(input_root.rglob("*.pdf")):
            if path.is_file():
                resolved.append(path)
    kind = "pdf" if resolved else ("missing_pdf" if missing or listed else "no_pdf_found")
    return {
        "kind": kind,
        "case_path": str(case_path),
        "task_path": str(task_path) if task_path and task_path.is_file() else None,
        "pdfs": [str(path) for path in resolved],
        "missing": missing,
        "has_questions": bool(case.get("questions") or case.get("tasks")),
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


def run_cmd(argv: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(argv, check=False, capture_output=True)
    out = proc.stdout.decode("utf-8", errors="replace")
    err = proc.stderr.decode("utf-8", errors="replace")
    return proc.returncode, out, err


def extract_with_pdftotext(pdf: Path) -> tuple[list[dict[str, Any]], str | None]:
    exe = shutil.which("pdftotext")
    if not exe:
        return [], "pdftotext not found"
    code, text, err = run_cmd([exe, "-layout", "-enc", "UTF-8", str(pdf), "-"])
    if code != 0:
        return [], err.strip() or f"pdftotext exit {code}"
    pages: list[dict[str, Any]] = []
    chunks = text.split("\f")
    if chunks and chunks[-1] == "":
        chunks = chunks[:-1]
    if not chunks:
        chunks = [text]
    for index, chunk in enumerate(chunks, start=1):
        pages.append(
            {
                "page": index,
                "text": chunk.replace("\r\n", "\n"),
                "char_count": len(chunk),
                "backend": "pdftotext-layout",
                "evidence": evidence(),
            }
        )
    return pages, None


def extract_with_fitz(pdf: Path) -> tuple[list[dict[str, Any]], str | None]:
    try:
        import fitz  # type: ignore
    except Exception as exc:
        return [], f"pymupdf unavailable: {exc}"
    try:
        doc = fitz.open(str(pdf))
    except Exception as exc:
        return [], f"pymupdf open failed: {exc}"
    pages: list[dict[str, Any]] = []
    try:
        for index, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            pages.append(
                {
                    "page": index,
                    "text": text,
                    "char_count": len(text),
                    "backend": "pymupdf-text",
                    "evidence": evidence(),
                }
            )
    finally:
        doc.close()
    return pages, None


def extract_pdf(pdf: Path) -> tuple[list[dict[str, Any]], list[str], str]:
    notes: list[str] = []
    pages, err = extract_with_pdftotext(pdf)
    backend = "pdftotext-layout"
    if err:
        notes.append(err)
        pages, err2 = extract_with_fitz(pdf)
        backend = "pymupdf-text"
        if err2:
            notes.append(err2)
            return [], notes, "none"
    return pages, notes, backend if pages else "none"


def draft(note: str, value: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"draft": True, "note": note}
    if value is not None:
        item["value"] = value
    return item


def prefill(case: dict[str, Any], classified: dict[str, Any], pages_by_pdf: list[dict[str, Any]]) -> dict[str, Any]:
    fields, raw_contract = contract_fields(case)
    case_id = case_id_of(case)
    all_pages: list[dict[str, Any]] = []
    unreadable: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    change_records: list[dict[str, Any]] = [
        {
            "step": "classify",
            "detail": classified,
            "evidence": classified.get("evidence") or evidence(),
        }
    ]

    nonempty = 0
    for item in pages_by_pdf:
        pdf = item["pdf"]
        backend = item["backend"]
        change_records.append(
            {
                "step": "extract",
                "pdf": pdf,
                "backend": backend,
                "notes": item["notes"],
                "evidence": evidence(),
            }
        )
        if not item["pages"]:
            unreadable.append({"pdf": pdf, "reason": "; ".join(item["notes"]) or "no text extracted"})
            continue
        for page in item["pages"]:
            all_pages.append({"pdf": pdf, **page})
            snippet = " ".join((page.get("text") or "").split())
            if snippet:
                nonempty += 1
                sources.append(
                    {
                        "page": page["page"],
                        "pdf": pdf,
                        "locator": f"page {page['page']} text layer",
                        "quote": snippet[:240],
                        "evidence": page.get("evidence") or evidence(),
                    }
                )
            else:
                unreadable.append({"pdf": pdf, "page": page["page"], "reason": "empty text layer"})

    limits = [
        "Skeleton extracts the PDF text layer only (pdftotext -layout, then PyMuPDF if present).",
        "It does not reorder columns, recover table structure, reconstruct formulas, or run OCR.",
        "Unread or empty pages are listed in unreadable; text is never invented.",
    ]
    if classified.get("has_questions"):
        uncertainty.append(
            {
                "item": "answers",
                "note": "This skeleton does not answer task questions; see page extracts.",
            }
        )
        limits.append("Questions in the case are not answered by this probe.")

    if classified["kind"] != "pdf":
        status = "undetermined" if classified["kind"] == "no_pdf_found" else "refused"
        reason = "No PDF was found under /input or the paths listed in case.json."
        if classified["missing"]:
            reason = "Listed PDF path was missing: " + ", ".join(classified["missing"])
    elif not all_pages:
        status = "undetermined"
        reason = "No extractable text layer. OCR and layout repair are out of scope for this skeleton."
    elif unreadable or nonempty < len(all_pages) or classified.get("has_questions"):
        status = "partial"
        reason = "Text was extracted for some or all pages, but structured sections/tables/formulas are not produced."
    else:
        status = "partial"
        reason = "Page text was extracted from the text layer. Section, table, and formula structure are not produced."

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "document": {
            "paths": classified.get("pdfs") or [],
            "page_count": len(all_pages),
            "nonempty_page_count": nonempty,
            "evidence": evidence(),
        },
        "pages": all_pages,
        "unreadable": unreadable,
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
    parser = argparse.ArgumentParser(description="Parse a literature PDF into result.json")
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
                    "kind": "no_case",
                    "pdfs": [],
                    "missing": [str(case_path)],
                    "evidence": evidence(),
                },
                [],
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

    pages_by_pdf: list[dict[str, Any]] = []
    for pdf in classified["pdfs"]:
        pages, notes, backend = extract_pdf(Path(pdf))
        pages_by_pdf.append({"pdf": pdf, "pages": pages, "notes": notes, "backend": backend})

    result = prefill(case, classified, pages_by_pdf)
    fields, _ = contract_fields(case)
    errors = verify(result, fields)
    result["change_records"].append(
        {
            "step": "verify",
            "errors": errors,
            "evidence": evidence(),
        }
    )
    if errors:
        result["uncertainty"].append({"item": "delivery", "note": "; ".join(errors)})
        if result["status"] == "success":
            result["status"] = "partial"
            result["status_reason"] = "Delivery checks failed: " + "; ".join(errors)

    write_json(output, result)
    # Main artifact landed. Non-empty verify issues stay in the JSON; exit 0.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
