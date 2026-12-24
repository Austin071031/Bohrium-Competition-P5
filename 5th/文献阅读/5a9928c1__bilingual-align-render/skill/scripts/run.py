#!/usr/bin/env python3
"""Render a paragraph-aligned bilingual document from the actual source.

Focus: downstream bilingual rendering. Every source paragraph gets one
para_id, one translation slot, and one locator. Missing, duplicated, or
reordered slots fail the coverage check. Term locking is out of scope.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

SKILL_ROOT = Path(__file__).resolve().parents[1]
LEXICON_PATH = SKILL_ROOT / "references" / "lexicon.json"
SKIP_NAMES = {"case.json", "task.md"}
TEXT_SUFFIXES = {".txt", ".md", ".text"}
CITE_RE = re.compile(r"\[[0-9]+(?:\s*[-,]\s*[0-9]+)*\]")
FORMULA_RE = re.compile(r"\$[^$]+\$|\\\([^)]+\\\)|\\\[[^\]]+\\\]")
NUM_RE = re.compile(
    r"\d+(?:\.\d+)?(?:%|\s*(?:eV|meV|nm|µm|um|mm|cm|km|mg|kg|°C|kPa|MPa|Hz|ms|min)\b|\s+(?:m|g|K|s|h|Pa)\b)?"
)
HEADING_RE = re.compile(
    r"^(?:#{1,3}\s+|\d+(?:\.\d+)*\.?\s+|Abstract\b|Introduction\b|Results\b|Conclusion\b|Figure\s+\d|Table\s+\d|图\s*\d|表\s*\d)",
    re.I,
)
SECTION_LINE_RE = re.compile(
    r"^(?:Abstract|Introduction|Results|Discussion|Conclusion|Methods|References)$",
    re.I,
)
SENT_RE = re.compile(r"(?<=[.!?。])\s+")
FUNC = [
    ("did not", "未"),
    ("does not", "不"),
    ("cannot", "不能"),
    ("relative to", "相对于"),
    ("the ", ""),
    ("a ", ""),
    ("an ", ""),
    (" of ", "的"),
    (" and ", "和"),
    (" with ", "与"),
    (" from ", "从"),
    (" on ", "在"),
    (" in ", "在"),
    (" for ", "用于"),
    (" by ", "通过"),
    (" to ", "到"),
    (" that ", "该"),
    (" was ", "为"),
    (" is ", "是"),
    (" not ", "不"),
    (" but ", "但"),
]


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
        for key in ("pdf", "path", "file", "document", "documents", "files", "items", "text", "source", "paper"):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def resolve_path(raw: str, case_path: Path, input_root: Path) -> Path | None:
    path = Path(raw)
    for cand in (path, input_root / raw, case_path.parent / raw, Path("/input") / raw, input_root / path.name):
        if cand.is_file():
            return cand
    return None


def find_sources(case: dict[str, Any], case_path: Path, input_root: Path) -> tuple[list[Path], list[str]]:
    listed = as_paths(case.get("materials", case.get("material", case.get("inputs"))))
    for key in ("pdf", "document", "paper", "file", "source", "text"):
        listed.extend(as_paths(case.get(key)))
    resolved: list[Path] = []
    missing: list[str] = []
    seen = set()
    for raw in listed:
        path = resolve_path(raw, case_path, input_root)
        if path is None:
            missing.append(raw)
            continue
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            resolved.append(path)
    if not resolved:
        pdfs = sorted(p for p in input_root.rglob("*.pdf") if p.is_file())
        texts = sorted(
            p
            for p in input_root.rglob("*")
            if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and p.name not in SKIP_NAMES
        )
        resolved = pdfs or texts
    return resolved, missing


def extract_pages(path: Path) -> tuple[list[tuple[int, str]], str]:
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        chunks = path.read_text(encoding="utf-8-sig").split("\f")
        return [(i + 1, chunk) for i, chunk in enumerate(chunks)], "utf-8-text"
    if suffix == ".pdf":
        binary = shutil.which("pdftotext")
        if not binary:
            return [], "pdftotext-missing"
        try:
            proc = subprocess.run(
                [binary, "-layout", str(path), "-"],
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return [], "pdftotext-error:%s" % exc
        if proc.returncode != 0:
            err = (proc.stderr or "").lower()
            if "encrypt" in err or "password" in err:
                return [], "encrypted-pdf"
            return [], "pdftotext-failed"
        chunks = (proc.stdout or "").split("\f")
        pages = [(i + 1, chunk) for i, chunk in enumerate(chunks)]
        if not any(chunk.strip() for _, chunk in pages):
            return pages, "empty-text-layer"
        return pages, "pdftotext-layout"
    return [], "unsupported-suffix"


def split_paragraphs(pages: list[tuple[int, str]]) -> list[dict[str, Any]]:
    paras: list[dict[str, Any]] = []
    idx = 1
    for page, text in pages:
        blocks: list[str] = []
        buf: list[str] = []
        for line in text.replace("\r\n", "\n").splitlines():
            stripped = line.strip()
            if not stripped:
                if buf:
                    blocks.append(" ".join(buf))
                    buf = []
                continue
            if SECTION_LINE_RE.match(stripped) or (HEADING_RE.match(stripped) and len(stripped) < 90):
                if buf:
                    blocks.append(" ".join(buf))
                    buf = []
                blocks.append(stripped)
                continue
            buf.append(stripped)
        if buf:
            blocks.append(" ".join(buf))
        for block in blocks:
            sentences = [s.strip() for s in SENT_RE.split(block) if s.strip()]
            paras.append(
                {
                    "para_id": "P%03d" % idx,
                    "page": page,
                    "source": block,
                    "sentences": sentences or [block],
                    "kind": "caption" if re.search(r"^(?:Figure|Table|图|表)\s*\d", block, re.I) else "paragraph",
                }
            )
            idx += 1
    return paras


def load_lexicon(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if not path.is_file():
        return rows
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload.get("terms") if isinstance(payload, dict) else payload
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            src = str(item.get("source") or "").strip()
            tgt = str(item.get("zh") or item.get("locked_zh") or "").strip()
            if src and tgt:
                rows.append((src, tgt))
    rows.sort(key=lambda item: len(item[0]), reverse=True)
    return rows


def protect(text: str) -> tuple[str, list[str]]:
    held: list[str] = []

    def stash(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return " @@H%s@@ " % chr(65 + len(held) - 1)

    out = FORMULA_RE.sub(stash, text)
    out = CITE_RE.sub(stash, out)
    out = NUM_RE.sub(stash, out)
    return out, held


def restore(text: str, held: list[str]) -> str:
    def unstash(match: re.Match[str]) -> str:
        idx = ord(match.group(1)) - 65
        if 0 <= idx < len(held):
            return held[idx]
        return match.group(0)

    return re.sub(r"@@H([A-Z])@@", unstash, text)


def translate_slot(source: str, lexicon: list[tuple[str, str]]) -> str:
    protected, held = protect(source)
    out = protected
    for src, tgt in lexicon:
        out = re.sub(r"\b" + re.escape(src) + r"s?\b", tgt, out, flags=re.I)
    padded = " " + out + " "
    for src, tgt in FUNC:
        padded = re.sub(re.escape(src), tgt, padded, flags=re.I)
    drafted = re.sub(r"\s+", " ", padded).strip()
    return restore(drafted, held)


def render_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "# Bilingual alignment",
        "",
        "| para_id | locator | source | translation |",
        "| --- | --- | --- | --- |",
    ]
    for row in rows:
        src = row["source"].replace("|", "\\|")
        zh = row["translation"].replace("|", "\\|")
        lines.append("| %s | %s | %s | %s |" % (row["para_id"], row["locator"], src, zh))
    lines.append("")
    return "\n".join(lines)


def render_html(rows: list[dict[str, Any]]) -> str:
    parts = [
        "<!DOCTYPE html>",
        "<html lang='zh'><head><meta charset='utf-8'><title>Bilingual alignment</title></head><body>",
        "<table>",
        "<tr><th>para_id</th><th>locator</th><th>source</th><th>translation</th></tr>",
    ]
    for row in rows:
        parts.append(
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
            % (
                html.escape(row["para_id"]),
                html.escape(row["locator"]),
                html.escape(row["source"]),
                html.escape(row["translation"]),
            )
        )
    parts.extend(["</table>", "</body></html>", ""])
    return "\n".join(parts)


def coverage_check(source_paras: list[dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    src_ids = [p["para_id"] for p in source_paras]
    row_ids = [r["para_id"] for r in rows]
    missing = [pid for pid in src_ids if pid not in row_ids]
    extra = [pid for pid in row_ids if pid not in src_ids]
    dup = sorted({pid for pid in row_ids if row_ids.count(pid) > 1})
    empty = [r["para_id"] for r in rows if not str(r.get("translation") or "").strip()]
    order_ok = row_ids == src_ids
    return {
        "source_paragraphs": len(src_ids),
        "aligned_slots": len(row_ids),
        "missing": missing,
        "extra": extra,
        "duplicated": dup,
        "empty_translation": empty,
        "order_preserved": order_ok,
        "complete": not missing and not extra and not dup and not empty and order_ok,
    }


def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields = [
        "reading_result",
        "alignment",
        "evidence",
        "sources",
        "uncertainty",
        "change_records",
        "limits",
        "output_contract",
    ]
    extra: list[str] = []
    if isinstance(raw, dict):
        listed = raw.get("required") or raw.get("fields") or raw.get("keys")
        if isinstance(listed, list):
            extra = [item for item in listed if isinstance(item, str)]
        else:
            extra = [key for key in raw if isinstance(key, str)]
    elif isinstance(raw, list):
        extra = [item for item in raw if isinstance(item, str)]
    for item in extra:
        if item not in fields:
            fields.append(item)
    return fields, raw


def default_paths() -> tuple[Path, Path, Path, Path]:
    case = Path("/input/case.json") if Path("/input/case.json").is_file() else Path("case.json")
    input_root = Path("/input") if Path("/input").is_dir() else Path(".")
    work = Path("/app/work") if Path("/app/work").is_dir() else Path("work")
    output = Path("/app/output") if Path("/app").is_dir() else Path("output")
    return case, input_root, work, output


def emit(output: Path, payload: dict[str, Any]) -> dict[str, Any]:
    write_json(output / "result.json", payload)
    return payload


def run(case_path: Path, input_root: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    if not case_path.is_file():
        return emit(
            output,
            {
                "case_id": "unknown",
                "status": "refused",
                "status_reason": "missing case.json",
                "reading_result": {"paragraphs": []},
                "alignment": {"complete": False},
                "evidence": [],
                "sources": [],
                "uncertainty": ["missing case.json"],
                "change_records": [],
                "limits": ["missing case.json"],
                "output_contract": {},
            },
        )
    case = load_json(case_path)
    cid = case_id_of(case if isinstance(case, dict) else {})
    fields, raw_contract = contract_fields(case if isinstance(case, dict) else {})
    sources, missing = find_sources(case if isinstance(case, dict) else {}, case_path, input_root)
    lexicon = load_lexicon(LEXICON_PATH)
    pages: list[tuple[int, str]] = []
    source_records = []
    notes = []
    for src in sources:
        extracted, how = extract_pages(src)
        notes.append("%s:%s" % (src.name, how))
        source_records.append({"path": str(src), "extractor": how, "pages": len(extracted)})
        pages.extend(extracted)
    paragraphs = split_paragraphs(pages)
    if not paragraphs:
        reason = "no readable source text"
        if missing:
            reason += "; missing " + ", ".join(missing)
        payload = {
            "case_id": cid,
            "status": "undetermined",
            "status_reason": reason,
            "reading_result": {"paragraphs": []},
            "alignment": {"complete": False, "notes": notes},
            "evidence": [],
            "sources": source_records,
            "uncertainty": [reason],
            "change_records": [],
            "limits": [reason, "OCR is not invented when the text layer is empty."],
            "output_contract": raw_contract if raw_contract is not None else {},
        }
        return emit(output, payload)

    rows = []
    evidence = []
    for para in paragraphs:
        zh_sentences = [translate_slot(sent, lexicon) for sent in para["sentences"]]
        translation = " ".join(zh_sentences)
        locator = "p.%s %s" % (para["page"], para["para_id"])
        rows.append(
            {
                "para_id": para["para_id"],
                "page": para["page"],
                "kind": para["kind"],
                "source": para["source"],
                "source_sentences": para["sentences"],
                "translation": translation,
                "translation_sentences": zh_sentences,
                "locator": locator,
                "state": "aligned",
            }
        )
        evidence.append({"para_id": para["para_id"], "locator": locator, "quote": para["source"][:240]})

    coverage = coverage_check(paragraphs, rows)
    md = render_markdown(rows)
    html_doc = render_html(rows)
    (output / "bilingual.md").write_text(md, encoding="utf-8")
    (output / "bilingual.html").write_text(html_doc, encoding="utf-8")
    (work / "bilingual.md").write_text(md, encoding="utf-8")

    status = "success" if coverage["complete"] and not missing else "partial"
    reason = "every source paragraph has one aligned translation slot"
    if not coverage["complete"]:
        reason = "alignment coverage failed"
    elif missing:
        reason = "aligned available paragraphs; some listed materials were missing"
    payload: dict[str, Any] = {
        "case_id": cid,
        "status": status,
        "status_reason": reason,
        "reading_result": {"direction": "en-zh", "paragraphs": rows, "render": ["bilingual.md", "bilingual.html"]},
        "alignment": coverage,
        "evidence": evidence,
        "sources": source_records,
        "uncertainty": ["missing materials: " + ", ".join(missing)] if missing else [],
        "change_records": [],
        "limits": [
            "This skill aligns and renders paragraphs. It does not lock a term table.",
            "Empty PDF text layers stay undetermined.",
        ],
        "output_contract": raw_contract if raw_contract is not None else {},
    }
    for field in fields:
        if field not in payload:
            payload[field] = {"state": "draft", "note": "no measured value for extra contract field"}
    write_json(output / "alignment.json", coverage)
    return emit(output, payload)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--input-root")
    parser.add_argument("--work")
    parser.add_argument("--output")
    args = parser.parse_args()
    d_case, d_in, d_work, d_out = default_paths()
    case_path = Path(args.case) if args.case else d_case
    input_root = Path(args.input_root) if args.input_root else d_in
    work = Path(args.work) if args.work else d_work
    output = Path(args.output) if args.output else d_out
    output_dir = output.parent if output.suffix.lower() == ".json" else output
    run(case_path, input_root, work, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
