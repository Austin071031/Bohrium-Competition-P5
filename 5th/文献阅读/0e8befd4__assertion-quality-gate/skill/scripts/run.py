#!/usr/bin/env python3
"""Process quality gate for nanopublication assertions.

Candidate sentences stay unsplit. A candidate is accepted only when it is
one independently testable claim, the quote is in the source, a locator
exists, the relation is in the controlled vocabulary, and provenance is
present. Failed candidates go to rejected_spans with a reproducible reason.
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
SKIP_LINE_RE = re.compile(r"^(authors?|year|version|doi|this file is|example only)\b", re.I)
SENT_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+")
COMPOUND_RE = re.compile(r"\b(and|but|while)\b|;", re.I)
VERB_RE = re.compile(
    r"\b(did not report|was not reported|were not reported|does not report|"
    r"removed|increased|decreased|reduced|improved|reached|showed|"
    r"demonstrated|caused|produced|yielded|found|observed|reported|"
    r"proposed|is|are|was|were|has|have|had)\b",
    re.I,
)
REL_MAP = {
    "removed": "decreases",
    "decreased": "decreases",
    "reduced": "decreases",
    "increased": "increases",
    "improved": "increases",
    "reached": "measures",
    "showed": "reports",
    "demonstrated": "reports",
    "found": "reports",
    "observed": "reports",
    "reported": "reports",
    "did not report": "not_reported",
    "was not reported": "not_reported",
    "were not reported": "not_reported",
    "does not report": "not_reported",
    "caused": "causes",
    "produced": "produces",
    "yielded": "produces",
    "proposed": "proposes",
    "is": "is_a",
    "are": "is_a",
    "was": "is_a",
    "were": "is_a",
    "has": "has",
    "have": "has",
    "had": "has",
}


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
    out = {k: raw.get(k) for k in ("source_id", "title", "authors", "year", "version", "identifiers")}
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
    elif isinstance(materials, list):
        for item in materials:
            add(item)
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
    if path.suffix.lower() in {".md", ".txt", ".text"}:
        return [{"page": 1, "text": path.read_text(encoding="utf-8", errors="replace"), "file": label}], "plain-text"
    work.mkdir(parents=True, exist_ok=True)
    out_txt = work / "gate.pdftotext.txt"
    commands: list[list[str]] = []
    tool = shutil.which("pdf-text-tool")
    if tool:
        commands.append([tool, str(path), str(out_txt)])
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        commands += [[pdftotext, "-layout", str(path), str(out_txt)], [pdftotext, str(path), str(out_txt)]]
    last = "no pdf text tool"
    for cmd in commands:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            last = str(exc)
            continue
        if proc.returncode == 0 and out_txt.is_file():
            raw = out_txt.read_text(encoding="utf-8", errors="replace")
            pages = [{"page": i, "text": chunk, "file": label} for i, chunk in enumerate(re.split(r"\f", raw), 1)]
            if any((p["text"] or "").strip() for p in pages):
                return pages, cmd[0]
            last = "empty text layer"
        else:
            last = (proc.stderr or proc.stdout or f"exit {proc.returncode}")[:400]
    return [], last


def locate(pages: list[dict[str, Any]], quote: str) -> dict[str, Any] | None:
    for page in pages:
        raw = page.get("text") or ""
        idx = raw.find(quote)
        if idx < 0:
            compact = re.sub(r"\s+", " ", raw)
            needle = re.sub(r"\s+", " ", quote)
            if needle not in compact:
                continue
            line_no = 1
            for line in raw.splitlines():
                if needle[:24] in re.sub(r"\s+", " ", line) or re.sub(r"\s+", " ", line) in needle:
                    break
                line_no += 1
            return {"file": page.get("file"), "page": page.get("page"), "line": line_no,
                    "file_line": f"{page.get('file')}:{line_no}"}
        line_no = raw[:idx].count("\n") + 1
        return {"file": page.get("file"), "page": page.get("page"), "line": line_no,
                "file_line": f"{page.get('file')}:{line_no}"}
    return None


def collect_candidates(pages: list[dict[str, Any]]) -> list[str]:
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
            bucket = preferred if in_pref else body
            for sent in SENT_SPLIT_RE.split(line):
                sent = sent.strip()
                if len(sent) >= 12:
                    bucket.append(sent)
    return preferred if saw_pref and preferred else body


def parse_svo(text: str) -> tuple[str | None, str | None, str | None]:
    match = VERB_RE.search(text)
    if not match:
        return None, None, None
    return (
        text[: match.start()].strip(" ,;:") or None,
        re.sub(r"\s+", " ", match.group(0).lower()),
        text[match.end() :].strip(" ,;:.") or None,
    )


def gate(sentence: str, pages: list[dict[str, Any]], provenance: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    verbs = VERB_RE.findall(sentence)
    if COMPOUND_RE.search(sentence) and len(verbs) >= 2:
        reasons.append("Q1_overwide: sentence holds two independently testable verbs")
    locator = locate(pages, sentence.rstrip("."))
    blob = "\n".join(p.get("text") or "" for p in pages)
    if sentence.rstrip(".") not in blob and sentence not in blob:
        reasons.append("Q2_quote_missing: candidate sentence is not a source substring")
    if locator is None:
        reasons.append("Q3_locator_missing: original file:line could not be bound")
    subj, rel, obj = parse_svo(sentence)
    mapped = REL_MAP.get(rel or "")
    if not subj:
        reasons.append("Q4_subject_missing: no subject before the relation verb")
    if not mapped:
        reasons.append("Q5_relation_unmapped: relation is outside the controlled vocabulary")
    if not provenance.get("title") or not provenance.get("year"):
        reasons.append("Q6_provenance_missing: title or year absent from case metadata")
    numbers = re.findall(r"\d+(?:\.\d+)?%?", sentence)
    quote = sentence
    if numbers and not all(num in quote for num in numbers):
        reasons.append("Q2_evidence_insufficient: numeric claim is not inside the quote")
    return {
        "accepted": not reasons,
        "reasons": reasons,
        "subject": subj,
        "relation": mapped or rel,
        "raw_relation": rel,
        "object": obj,
        "locator": locator,
        "quote": quote,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate nanopublication assertions.")
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args(argv)

    root = Path(args.input_root)
    work = Path(args.work)
    out = Path(args.output)
    result_path = out if out.suffix.lower() == ".json" else out / "result.json"
    out_dir = result_path.parent
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    uncertainty: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    limits = [
        "Quality gate only: candidates stay sentence-level and are not split.",
        "Failed candidates are rejected with a named rule. No graph export.",
        "Provenance is copied from case metadata; missing title or year fails Q6.",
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
    provenance = harvest_provenance(case, Path(display_path(source, root)) if source is not None else None)

    assertions: list[dict] = []
    spans: list[dict] = []
    rejected: list[dict] = []
    audit: list[dict] = []
    if not case_path.is_file():
        status, reason = "refused", "case.json missing"
    elif source is None:
        status, reason = "refused", source_note
    elif not pages or not any((p.get("text") or "").strip() for p in pages):
        status, reason = "undetermined", f"no extractable text layer ({extract_note})"
    else:
        for i, sent in enumerate(collect_candidates(pages), 1):
            decision = gate(sent, pages, provenance)
            span_id = f"s{i}"
            spans.append({"span_id": span_id, "text": sent, "locator": decision["locator"]})
            audit.append({"span_id": span_id, "sentence": sent, **decision})
            if not decision["accepted"]:
                rejected.append({
                    "span_id": span_id,
                    "text": sent,
                    "reasons": decision["reasons"],
                    "locator": decision["locator"],
                })
                continue
            assertions.append({
                "assertion_id": f"a{len(assertions)+1}",
                "span_id": span_id,
                "subject": decision["subject"],
                "relation": decision["relation"],
                "object": decision["object"] or sent,
                "conditions": [],
                "assertion_text": sent,
                "evidence_quote": sent,
                "evidence_kind": "direct",
                "evidence_locator": decision["locator"],
                "confidence": "high",
                "confidence_basis": "passed Q1-Q6 fail-closed gate",
                "provenance": provenance,
            })
        if not assertions and rejected:
            status, reason = "partial", "every candidate failed the quality gate"
        elif rejected:
            status, reason = "partial", f"{len(assertions)} accepted, {len(rejected)} rejected by gate"
        elif assertions:
            status, reason = "success", "all candidates passed the quality gate"
        else:
            status, reason = "partial", "no candidate sentences found"

    sources = []
    if source is not None:
        sources.append({"path": display_path(source, root), "exists": source.is_file(), "extract_method": extract_note})
    sources.append({"provenance": provenance})
    quality = [
        {"check": "Q1_overwide", "passed": not any("Q1_" in r for row in rejected for r in row["reasons"]),
         "detail": "compound sentences with two verbs are rejected, not kept"},
        {"check": "Q2_quote_in_source", "passed": not any("Q2_" in r for row in rejected for r in row["reasons"]),
         "detail": "accepted quotes are source substrings"},
        {"check": "accepted_count", "passed": bool(assertions), "detail": len(assertions)},
        {"check": "rejected_count", "passed": True, "detail": len(rejected)},
    ]
    values = {
        "case_id": case.get("case_id"),
        "status": status,
        "status_reason": reason,
        "answer": {
            "summary": reason,
            "assertion_count": len(assertions),
            "rejected_count": len(rejected),
        },
        "provenance": provenance,
        "spans": spans,
        "assertions": assertions,
        "rejected_spans": rejected,
        "quality_checks": quality,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes + [{"step": "gate", "detail": f"accepted={len(assertions)} rejected={len(rejected)}"}],
        "limits": limits,
    }
    result: dict[str, Any] = {}
    for field in fields:
        if field in values:
            result[field] = values[field]
        elif field in LIST_FIELDS:
            result[field] = []
        else:
            result[field] = None
    for mandatory in ("case_id", "status", "status_reason"):
        result.setdefault(mandatory, values[mandatory])
    write_json(result_path, result)
    write_json(out_dir / "quality_audit.json", {"case_id": case.get("case_id"), "rows": audit})
    write_json(work / "result.json", result)
    print(f"wrote {result_path} status={status} accepted={len(assertions)} rejected={len(rejected)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
