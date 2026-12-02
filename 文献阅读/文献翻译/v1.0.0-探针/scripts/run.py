#!/usr/bin/env python3
"""Classify a literature-translation case, segment source text, prefill result.json."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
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
# Content contract from this challenge: reading/translation result, evidence, run status,
# plus Harbor case_id / output_contract.
DEFAULT_FIELDS = (
    "reading_result",
    "evidence",
    "limits",
    "output_contract",
)
SKIP_NAMES = {"case.json", "task.md"}
PDF_SUFFIXES = {".pdf"}
TEXT_SUFFIXES = {".txt", ".md", ".text"}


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


def draft(note: str) -> dict[str, str]:
    return {"state": "draft", "note": note, "evidence": evidence()}


def as_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        found: list[str] = []
        for key in (
            "pdf",
            "path",
            "file",
            "document",
            "documents",
            "files",
            "items",
            "text",
            "source",
            "paper",
        ):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found: list[str] = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields: list[str] = list(DEFAULT_FIELDS)
    if isinstance(raw, dict):
        extra = raw.get("required") or raw.get("fields") or raw.get("keys")
        if isinstance(extra, list):
            for item in extra:
                if isinstance(item, str) and item not in fields:
                    fields.append(item)
        else:
            for key in raw:
                if isinstance(key, str) and key not in fields:
                    fields.append(key)
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item not in fields:
                fields.append(item)
    return fields, raw


def resolve_path(raw: str, case_path: Path, input_root: Path) -> Path:
    path = Path(raw)
    if path.is_file():
        return path
    candidates = [
        input_root / raw,
        case_path.parent / raw,
        Path("/input") / raw,
        Path(raw).name and (input_root / Path(raw).name),
    ]
    for cand in candidates:
        if cand and cand.is_file():
            return cand
    return path


def scan_inputs(input_root: Path) -> tuple[list[Path], list[Path]]:
    pdfs: list[Path] = []
    texts: list[Path] = []
    if not input_root.is_dir():
        return pdfs, texts
    for path in sorted(input_root.rglob("*")):
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        suffix = path.suffix.lower()
        if suffix in PDF_SUFFIXES:
            pdfs.append(path)
        elif suffix in TEXT_SUFFIXES:
            texts.append(path)
    return pdfs, texts


def classify(
    case: dict[str, Any], case_path: Path, input_root: Path, task_path: Path | None
) -> dict[str, Any]:
    materials = case.get("materials", case.get("material", case.get("inputs")))
    listed = as_paths(materials)
    for key in ("pdf", "document", "paper", "file", "source", "text"):
        listed.extend(as_paths(case.get(key)))

    pdfs: list[str] = []
    texts: list[str] = []
    missing: list[str] = []
    for raw in listed:
        path = resolve_path(raw, case_path, input_root)
        if not path.is_file():
            missing.append(raw)
            continue
        if path.suffix.lower() in PDF_SUFFIXES:
            pdfs.append(str(path))
        else:
            texts.append(str(path))

    if not pdfs and not texts:
        scanned_pdfs, scanned_texts = scan_inputs(input_root)
        pdfs = [str(p) for p in scanned_pdfs]
        texts = [str(p) for p in scanned_texts]

    kind = "pdf" if pdfs else ("text" if texts else "no_source_found")
    return {
        "kind": kind,
        "pdfs": pdfs,
        "texts": texts,
        "missing": missing,
        "has_task": bool(task_path and task_path.is_file()),
        "source_language": case.get("source_language") or case.get("src_lang"),
        "target_language": case.get("target_language") or case.get("tgt_lang"),
        "evidence": evidence(),
    }


def split_paragraphs(page_text: str) -> list[str]:
    chunks: list[str] = []
    buf: list[str] = []
    for line in (page_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.strip():
            buf.append(line.rstrip())
        elif buf:
            chunks.append("\n".join(buf).strip())
            buf = []
    if buf:
        chunks.append("\n".join(buf).strip())
    return [c for c in chunks if c]


def extract_pdf(path: Path) -> tuple[list[dict[str, Any]], list[str], str]:
    notes: list[str] = []
    if shutil.which("pdftotext"):
        tmp_dir = Path(tempfile.mkdtemp(prefix="pdftotext-"))
        tmp = tmp_dir / "page.txt"
        result = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), str(tmp)],
            capture_output=True,
            text=True,
        )
        try:
            if result.returncode == 0 and tmp.is_file():
                raw = tmp.read_text(encoding="utf-8", errors="replace")
                pages = [p for p in raw.split("\f")]
                while pages and not pages[-1].strip():
                    pages.pop()
                extracted = [
                    {"page": i + 1, "text": page, "evidence": evidence()}
                    for i, page in enumerate(pages)
                ]
                return extracted, notes, "pdftotext -layout"
            notes.append(result.stderr.strip() or f"pdftotext exited {result.returncode}")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    try:
        import fitz  # type: ignore
    except ImportError:
        notes.append("PyMuPDF (fitz) is not importable")
        return [], notes, "none"

    try:
        doc = fitz.open(path)
    except Exception as exc:  # noqa: BLE001 — report any open failure honestly
        notes.append(f"PyMuPDF could not open the file: {exc}")
        return [], notes, "pymupdf"

    extracted = []
    for i, page in enumerate(doc):
        extracted.append({"page": i + 1, "text": page.get_text("text") or "", "evidence": evidence()})
    doc.close()
    return extracted, notes, "pymupdf"


def extract_text_file(path: Path) -> tuple[list[dict[str, Any]], list[str], str]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return [], [f"{path} is not valid UTF-8"], "utf-8"
    pages = [p for p in raw.split("\f")]
    while pages and not pages[-1].strip():
        pages.pop()
    if not pages:
        pages = [raw]
    extracted = [{"page": i + 1, "text": page, "evidence": evidence()} for i, page in enumerate(pages)]
    return extracted, [], "utf-8-text"


def language_of(classified: dict[str, Any], field: str, fallback_note: str) -> dict[str, Any]:
    value = classified.get(field)
    if value:
        return {"value": str(value), "evidence": evidence()}
    return draft(fallback_note)


def prefill(
    case: dict[str, Any],
    classified: dict[str, Any],
    extracted_docs: list[dict[str, Any]],
) -> dict[str, Any]:
    fields, raw_contract = contract_fields(case)
    case_id = case_id_of(case)
    paragraphs: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    change_records: list[dict[str, Any]] = [
        {"step": "classify", "detail": classified, "evidence": classified.get("evidence") or evidence()}
    ]
    unreadable: list[dict[str, Any]] = []
    para_n = 0

    for item in extracted_docs:
        source = item["path"]
        change_records.append(
            {
                "step": "extract",
                "path": source,
                "backend": item["backend"],
                "notes": item["notes"],
                "evidence": evidence(),
            }
        )
        if not item["pages"]:
            unreadable.append({"path": source, "reason": "; ".join(item["notes"]) or "no text extracted"})
            continue
        for page in item["pages"]:
            parts = split_paragraphs(page.get("text") or "")
            if not parts and (page.get("text") or "").strip():
                parts = [(page.get("text") or "").strip()]
            if not parts:
                unreadable.append(
                    {"path": source, "page": page["page"], "reason": "empty text layer"}
                )
                continue
            for part in parts:
                para_n += 1
                para_id = f"p{para_n:03d}"
                locator = f"page {page['page']} paragraph {para_id}"
                snippet = " ".join(part.split())
                rec = {
                    "para_id": para_id,
                    "page": page["page"],
                    "path": source,
                    "locator": locator,
                    "source_text": part,
                    "translation": {
                        "text": None,
                        "state": "untranslated",
                        "note": "This skeleton does not generate translations.",
                    },
                    "evidence": evidence(),
                }
                paragraphs.append(rec)
                evidence_rows.append(
                    {
                        "para_id": para_id,
                        "locator": locator,
                        "quote": snippet[:240],
                        "evidence": rec["evidence"],
                    }
                )
                sources.append(
                    {
                        "para_id": para_id,
                        "page": page["page"],
                        "path": source,
                        "locator": locator,
                        "quote": snippet[:240],
                        "evidence": rec["evidence"],
                    }
                )

    limits = [
        "Skeleton extracts the source text layer and splits it into page-anchored paragraphs.",
        "It does not generate translations, lock a term table, or check numbers, formulas, or citations.",
        "Untranslated slots use translation.state=untranslated; wording is never invented.",
    ]
    uncertainty.append(
        {
            "item": "translation",
            "note": "Paragraph slots are aligned to the source; translation text is not filled by this skeleton.",
        }
    )

    kind = classified["kind"]
    if kind == "no_source_found":
        status = "undetermined"
        reason = "No PDF or text source was found under /input or the paths listed in case.json."
        if classified["missing"]:
            status = "refused"
            reason = "Listed source path was missing: " + ", ".join(classified["missing"])
    elif not paragraphs:
        status = "undetermined"
        reason = "No extractable text layer. OCR and layout repair are out of scope for this skeleton."
    else:
        status = "partial"
        reason = (
            f"Segmented {len(paragraphs)} paragraph(s) with locators. "
            "Translations are not produced by this skeleton."
        )
        if unreadable:
            reason += " Some pages had no extractable text; see limits and unreadable."
            limits.append("Unread or empty pages are listed in reading_result.unreadable.")

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "reading_result": {
            "source_language": language_of(
                classified, "source_language", "Source language was not stated in case.json."
            ),
            "target_language": language_of(
                classified, "target_language", "Target language was not stated in case.json; see task.md."
            ),
            "paragraphs": paragraphs,
            "unreadable": unreadable,
            "paragraph_count": len(paragraphs),
            "evidence": evidence(),
        },
        "evidence": evidence_rows,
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
    parser = argparse.ArgumentParser(description="Segment a literature source into bilingual result.json slots")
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
                    "kind": "no_source_found",
                    "pdfs": [],
                    "texts": [],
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

    extracted_docs: list[dict[str, Any]] = []
    for pdf in classified["pdfs"]:
        pages, notes, backend = extract_pdf(Path(pdf))
        extracted_docs.append({"path": pdf, "pages": pages, "notes": notes, "backend": backend})
    if not classified["pdfs"]:
        for text in classified["texts"]:
            pages, notes, backend = extract_text_file(Path(text))
            extracted_docs.append({"path": text, "pages": pages, "notes": notes, "backend": backend})

    result = prefill(case, classified, extracted_docs)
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
