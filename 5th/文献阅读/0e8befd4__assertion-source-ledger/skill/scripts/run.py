#!/usr/bin/env python3
"""Upstream assertion-source ledger.

Every assertion is a ledger row: verbatim quote, original file:line,
and provenance copied from case metadata. Compound sentences are split
into independently testable clauses. Quotes are never paraphrased.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

DEFAULT_FIELDS = [
    "case_id", "status", "status_reason", "answer", "provenance", "spans",
    "assertions", "rejected_spans", "quality_checks", "sources",
    "uncertainty", "change_records", "limits",
]
LIST_FIELDS = {
    "spans", "assertions", "rejected_spans", "quality_checks", "sources",
    "uncertainty", "change_records", "limits",
}
HEADING_RE = re.compile(
    r"^(abstract|introduction|methods?|results?|discussion|conclusions?|"
    r"references?|acknowledg(e)?ments?)\s*$",
    re.I,
)
SKIP_LINE_RE = re.compile(
    r"^(authors?|year|version|doi|this file is|example only)\b",
    re.I,
)
VERB_RE = re.compile(
    r"\b(did not report|was not reported|were not reported|does not report|"
    r"removed|increased|decreased|reduced|improved|reached|showed|"
    r"demonstrated|caused|produced|yielded|found|observed|reported|"
    r"proposed|is|are|was|were|has|have|had)\b",
    re.I,
)
CLAUSE_SPLIT_RE = re.compile(r"\s*(?:;|,?\s+\band\b|,?\s+\bbut\b|,?\s+\bwhile\b)\s+", re.I)
SENT_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+")


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def contract_fields(case: dict[str, Any]) -> list[str]:
    live: list[str] = []
    oc = case.get("output_contract") if isinstance(case, dict) else None
    if isinstance(oc, dict):
        for key in ("fields", "required", "keys"):
            val = oc.get(key)
            if isinstance(val, list):
                live.extend(str(x) for x in val if isinstance(x, (str, int)))
    elif isinstance(oc, list):
        live.extend(str(x) for x in oc)
    out: list[str] = []
    for name in ["case_id", "status", "status_reason", *live, *DEFAULT_FIELDS]:
        if name not in out:
            out.append(name)
    return out


def harvest_provenance(case: dict[str, Any], source: Path | None) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    for key in ("paper_provenance", "provenance", "source_metadata", "paper"):
        val = case.get(key)
        if isinstance(val, dict):
            raw.update(val)
            break
    out = {
        "source_id": raw.get("source_id"),
        "title": raw.get("title"),
        "authors": raw.get("authors"),
        "year": raw.get("year"),
        "version": raw.get("version"),
        "identifiers": raw.get("identifiers"),
    }
    if out["identifiers"] is None and isinstance(raw.get("doi"), str) and raw["doi"].strip():
        out["identifiers"] = {"doi": raw["doi"].strip()}
    if source is not None:
        out["was_derived_from"] = str(source)
    return out


def resolve_source(case: dict[str, Any], root: Path) -> tuple[Path | None, str]:
    candidates: list[Path] = []

    def add(value: Any) -> None:
        if isinstance(value, str) and value.strip():
            candidates.append(Path(value.strip()))
        elif isinstance(value, dict):
            for key in ("path", "file", "source", "pdf", "uri", "name"):
                if isinstance(value.get(key), str) and value[key].strip():
                    candidates.append(Path(value[key].strip()))
                    break

    materials = case.get("materials")
    if isinstance(materials, dict):
        for key in ("source", "paper", "pdf", "document", "file", "text"):
            if key in materials:
                add(materials[key])
        files = materials.get("files") or materials.get("documents")
        if isinstance(files, list):
            for item in files:
                add(item)
    elif isinstance(materials, list):
        for item in materials:
            add(item)
    for key in ("source", "pdf", "paper", "document"):
        if key in case and key != "paper_provenance":
            add(case[key])
    seen: set[str] = set()
    for rel in candidates:
        if str(rel) in seen:
            continue
        seen.add(str(rel))
        for path in (rel, root / rel, Path("/input") / rel):
            if path.is_file():
                return path.resolve(), "resolved"
    extras = [
        p for p in sorted(root.rglob("*"))
        if p.is_file() and p.suffix.lower() in {".pdf", ".md", ".txt"}
        and p.name not in {"case.json", "task.md"}
    ]
    if len(extras) == 1:
        return extras[0].resolve(), "single material file"
    if candidates:
        return None, f"declared source not found: {candidates[0]}"
    return None, "no source file declared or found"


def display_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return path.name


def extract_pages(path: Path, work: Path, label: str) -> tuple[list[dict[str, Any]], str]:
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".text"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        return [{"page": 1, "text": text, "file": label}], "plain-text"
    work.mkdir(parents=True, exist_ok=True)
    out_txt = work / "source.pdftotext.txt"
    commands: list[list[str]] = []
    tool = shutil.which("pdf-text-tool")
    if tool:
        commands.append([tool, str(path), str(out_txt)])
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        commands.append([pdftotext, "-layout", str(path), str(out_txt)])
        commands.append([pdftotext, str(path), str(out_txt)])
    last = "no pdf text tool"
    for cmd in commands:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            last = str(exc)
            continue
        if proc.returncode == 0 and out_txt.is_file():
            raw = out_txt.read_text(encoding="utf-8", errors="replace")
            pages = []
            for i, chunk in enumerate(re.split(r"\f", raw), 1):
                pages.append({"page": i, "text": chunk, "file": label})
            if any((p["text"] or "").strip() for p in pages):
                return pages, cmd[0]
            last = "empty text layer"
        else:
            last = (proc.stderr or proc.stdout or f"exit {proc.returncode}")[:400]
    return [], last


def locate(pages: list[dict[str, Any]], quote: str) -> dict[str, Any]:
    needle = re.sub(r"\s+", " ", quote).strip()
    for page in pages:
        raw = page.get("text") or ""
        idx = raw.find(quote)
        if idx < 0:
            compact = re.sub(r"\s+", " ", raw)
            cidx = compact.find(needle)
            if cidx < 0:
                continue
            # Map compact index back to original line by scanning.
            consumed = 0
            line_no = 1
            for line in raw.splitlines(True):
                piece = re.sub(r"\s+", " ", line)
                if consumed + len(piece) > cidx:
                    break
                consumed += len(piece)
                line_no += 1
            return {
                "file": page.get("file"),
                "page": page.get("page"),
                "line": line_no,
                "file_line": f"{page.get('file')}:{line_no}",
            }
        line_no = raw[:idx].count("\n") + 1
        return {
            "file": page.get("file"),
            "page": page.get("page"),
            "line": line_no,
            "file_line": f"{page.get('file')}:{line_no}",
        }
    return {"file": pages[0].get("file") if pages else None, "page": None, "line": None, "file_line": None}


def parse_svo(text: str) -> tuple[str | None, str | None, str | None]:
    match = VERB_RE.search(text)
    if not match:
        return None, None, None
    subj = text[: match.start()].strip(" ,;:")
    rel = re.sub(r"\s+", " ", match.group(0).lower())
    obj = text[match.end() :].strip(" ,;:.")
    return subj or None, rel, obj or None


def split_clauses(sentence: str) -> list[str]:
    parts = [p.strip(" .") for p in CLAUSE_SPLIT_RE.split(sentence) if p.strip(" .")]
    if len(parts) < 2:
        return [sentence.strip()]
    kept = []
    for part in parts:
        if VERB_RE.search(part) and len(part) >= 12:
            kept.append(part if part.endswith(".") else part + ".")
        else:
            return [sentence.strip()]
    return kept or [sentence.strip()]


def collect_sentences(pages: list[dict[str, Any]]) -> list[str]:
    preferred: list[str] = []
    body: list[str] = []
    in_pref = False
    saw_pref = False
    for page in pages:
        for raw_line in (page.get("text") or "").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            heading = line.lstrip("#").strip()
            if HEADING_RE.match(heading) or (line.startswith("#") and len(heading) < 48):
                in_pref = bool(re.search(r"result|conclusion", heading, re.I))
                saw_pref = saw_pref or in_pref
                continue
            if SKIP_LINE_RE.match(line) or line.startswith("#"):
                continue
            target = preferred if in_pref else body
            for sent in SENT_SPLIT_RE.split(line):
                sent = sent.strip()
                if len(sent) >= 12 and not HEADING_RE.match(sent):
                    target.append(sent)
    return preferred if saw_pref and preferred else body


def quote_in_source(pages: list[dict[str, Any]], quote: str) -> bool:
    blob = "\n".join(p.get("text") or "" for p in pages)
    if quote in blob:
        return True
    return re.sub(r"\s+", " ", quote) in re.sub(r"\s+", " ", blob)


def build_ledger(pages: list[dict[str, Any]], provenance: dict[str, Any]) -> tuple[list[dict], list[dict], list[dict]]:
    assertions: list[dict] = []
    spans: list[dict] = []
    ledger: list[dict] = []
    n = 0
    for sent in collect_sentences(pages):
        for clause in split_clauses(sent):
            n += 1
            quote = clause.strip()
            # Bind the shortest original substring that still contains the clause words.
            locator = locate(pages, quote.rstrip("."))
            if locator.get("line") is None:
                locator = locate(pages, sent.rstrip("."))
                quote = sent.strip()
            subj, rel, obj = parse_svo(quote)
            span_id = f"s{n}"
            assertion_id = f"a{n}"
            spans.append({"span_id": span_id, "text": quote, "locator": locator})
            row = {
                "assertion_id": assertion_id,
                "span_id": span_id,
                "subject": subj,
                "relation": rel or "states",
                "object": obj or quote,
                "conditions": [],
                "assertion_text": quote,
                "evidence_quote": quote if quote_in_source(pages, quote.rstrip(".")) or quote_in_source(pages, quote) else sent,
                "evidence_kind": "direct",
                "evidence_locator": locator,
                "confidence": "high" if subj and rel and obj else "medium",
                "confidence_basis": "verbatim source clause; locator is original file:line",
                "provenance": provenance,
            }
            assertions.append(row)
            ledger.append({
                "assertion_id": assertion_id,
                "evidence_quote": row["evidence_quote"],
                "locator": locator,
                "source_sentence": sent,
                "split_from_compound": clause.strip() != sent.strip(),
            })
    return assertions, spans, ledger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build an assertion-source ledger.")
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args(argv)

    root = Path(args.input_root)
    work = Path(args.work)
    out = Path(args.output)
    if out.suffix.lower() == ".json":
        result_path = out
        out_dir = out.parent
    else:
        out_dir = out
        result_path = out_dir / "result.json"
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    changes: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    limits = [
        "Upstream ledger only: split, verbatim quote, original locator, copied provenance.",
        "No quality rejection beyond quote-in-source. No nanopublication graph export.",
        "Year, DOI, authors and title come from case metadata only.",
    ]

    case_path = Path(args.case)
    if not case_path.is_file() and (root / "case.json").is_file():
        case_path = root / "case.json"
    case: dict[str, Any] = {}
    if case_path.is_file():
        try:
            loaded = load_json(case_path)
            case = loaded if isinstance(loaded, dict) else {}
        except json.JSONDecodeError as exc:
            uncertainty.append({"field": "case.json", "note": f"JSON parse failed: {exc}"})
    fields = contract_fields(case)
    source, source_note = resolve_source(case, root) if case else (None, "case.json missing")
    pages: list[dict[str, Any]] = []
    extract_note = "not attempted"
    if source is not None:
        pages, extract_note = extract_pages(source, work, display_path(source, root))
        changes.append({"step": "extract", "detail": f"{extract_note} from {display_path(source, root)}"})

    label = display_path(source, root) if source is not None else None
    provenance = harvest_provenance(case, Path(label) if label else None)
    missing = [k for k in ("title", "authors", "year") if not provenance.get(k)]
    if missing:
        uncertainty.append({"field": "provenance", "note": f"missing {', '.join(missing)}; left null", "draft": True})

    assertions: list[dict] = []
    spans: list[dict] = []
    ledger: list[dict] = []
    quote_fail: list[str] = []
    if not case_path.is_file():
        status, reason = "refused", "case.json missing"
    elif source is None:
        status, reason = "refused", source_note
    elif not pages or not any((p.get("text") or "").strip() for p in pages):
        status, reason = "undetermined", f"no extractable text layer ({extract_note})"
    else:
        assertions, spans, ledger = build_ledger(pages, provenance)
        for row in assertions:
            q = row["evidence_quote"]
            if not quote_in_source(pages, q) and not quote_in_source(pages, q.rstrip(".")):
                quote_fail.append(row["assertion_id"])
        if not assertions:
            status, reason = "partial", "source readable but no assertion clauses were produced"
        elif quote_fail or missing:
            status, reason = "partial", "ledger written; quote or provenance gaps remain"
        else:
            status, reason = "success", "verbatim assertion ledger with original locators"

    sources = []
    if source is not None:
        sources.append({"path": display_path(source, root), "exists": source.is_file(), "extract_method": extract_note})
    sources.append({"provenance": provenance})
    quality = [{
        "check": "evidence_quote_in_source",
        "passed": not quote_fail and bool(assertions),
        "detail": quote_fail or "all ledger quotes found in extracted text",
    }]
    values = {
        "case_id": case.get("case_id"),
        "status": status,
        "status_reason": reason,
        "answer": {"summary": reason, "assertion_count": len(assertions), "span_count": len(spans)},
        "provenance": provenance,
        "spans": spans,
        "assertions": assertions,
        "rejected_spans": [],
        "quality_checks": quality,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes + [{"step": "ledger", "detail": f"{len(ledger)} rows"}],
        "limits": limits,
    }
    result: dict[str, Any] = {}
    for field in fields:
        if field in values:
            result[field] = values[field]
        elif field in LIST_FIELDS:
            result[field] = []
            uncertainty.append({"field": field, "note": "live contract field; no value determined", "draft": True})
        else:
            result[field] = None
            uncertainty.append({"field": field, "note": "live contract field; value unknown", "draft": True})
    for mandatory in ("case_id", "status", "status_reason"):
        result.setdefault(mandatory, values[mandatory])
    result["uncertainty"] = uncertainty
    write_json(result_path, result)
    write_json(out_dir / "source_ledger.json", {"case_id": case.get("case_id"), "rows": ledger})
    write_json(work / "result.json", result)
    print(f"wrote {result_path} status={status} assertions={len(assertions)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
