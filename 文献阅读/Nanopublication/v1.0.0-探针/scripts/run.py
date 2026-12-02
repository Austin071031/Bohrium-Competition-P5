#!/usr/bin/env python3
"""Nanopublication probe: classify, repair text, prefill contract, emit result.json."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
DEFAULT_CONTRACT_PATH = SKILL_DIR / "resources" / "output_contract.json"

DEFAULT_FIELDS = [
    "case_id",
    "status",
    "status_reason",
    "answer",
    "provenance",
    "spans",
    "assertions",
    "rejected_spans",
    "quality_checks",
    "sources",
    "uncertainty",
    "change_records",
    "limits",
]
LIST_FIELDS = {
    "spans",
    "assertions",
    "rejected_spans",
    "quality_checks",
    "sources",
    "uncertainty",
    "change_records",
    "limits",
}
ASSERTION_FIELDS = [
    "assertion_id",
    "span_id",
    "subject",
    "relation",
    "object",
    "conditions",
    "assertion_text",
    "evidence_quote",
    "evidence_kind",
    "evidence_locator",
    "confidence",
    "confidence_basis",
    "provenance",
]
VERB_RE = re.compile(
    r"\b(did not report|was not reported|were not reported|"
    r"removed|increased|decreased|reduced|improved|showed|demonstrated|"
    r"caused|produced|yielded|found|observed|reported|proposed|"
    r"is|are|was|were|has|have|had)\b",
    re.I,
)
HEADING_RE = re.compile(
    r"^(abstract|introduction|methods?|results?|discussion|"
    r"conclusions?|references?|acknowledg(e)?ments?)\s*$",
    re.I,
)
SECTION_RE = re.compile(
    r"(conclusion|conclusions|results? and discussion|results?)\b",
    re.I,
)
SENTENCE_RE = re.compile(r"(?<=[.!?。！？])\s+|\n{2,}")
ABBREV_RE = re.compile(r"(?:^|\s)([A-Za-z])\.$")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def contract_fields(case: dict, default: list[str] | None = None) -> list[str]:
    fields = list(default or DEFAULT_FIELDS)
    oc = case.get("output_contract") if isinstance(case, dict) else None
    live: list[str] = []
    if isinstance(oc, dict):
        for key in ("fields", "required", "keys"):
            val = oc.get(key)
            if isinstance(val, list):
                live.extend(str(x) for x in val if isinstance(x, (str, int)))
    elif isinstance(oc, list):
        live.extend(str(x) for x in oc)
    out: list[str] = []
    for f in ["case_id", "status", "status_reason", *live, *fields]:
        if f not in out:
            out.append(f)
    return out


def harvest_provenance(case: dict, task_text: str, source_path: Path | None) -> dict[str, Any]:
    raw = {}
    if isinstance(case, dict):
        for key in ("paper_provenance", "provenance", "source_metadata", "paper", "source"):
            val = case.get(key)
            if isinstance(val, dict):
                raw.update(val)
                break
    wanted = ["source_id", "title", "authors", "year", "version", "identifiers"]
    out = {k: raw.get(k) if raw.get(k) not in ("", []) else None for k in wanted}
    if out.get("identifiers") is None and isinstance(raw.get("doi"), str) and raw["doi"].strip():
        out["identifiers"] = {"doi": raw["doi"].strip()}
    if source_path is not None:
        out["was_derived_from"] = str(source_path)
    # Do not invent year/DOI/title from loose labels. Keep missing as null.
    unused_task = task_text  # task.md is instruction, not paper text
    del unused_task
    return out


def resolve_source(case: dict, input_root: Path) -> tuple[Path | None, str]:
    """Return (path, note). path is None if missing."""
    candidates: list[Path] = []
    materials = case.get("materials") if isinstance(case, dict) else None

    def add(value: Any) -> None:
        if isinstance(value, str) and value.strip():
            candidates.append(Path(value.strip()))
        elif isinstance(value, dict):
            for k in ("path", "file", "source", "pdf", "uri", "name"):
                if isinstance(value.get(k), str) and value[k].strip():
                    candidates.append(Path(value[k].strip()))
                    break

    if isinstance(materials, dict):
        for k in ("source", "paper", "pdf", "document", "file", "text"):
            if k in materials:
                add(materials[k])
        files = materials.get("files") or materials.get("documents")
        if isinstance(files, list):
            for item in files:
                add(item)
    elif isinstance(materials, list):
        for item in materials:
            add(item)
    if isinstance(case, dict):
        for k in ("source", "pdf", "paper", "document"):
            if k in case and k != "paper_provenance":
                add(case[k])

    seen: set[str] = set()
    for rel in candidates:
        key = str(rel)
        if key in seen:
            continue
        seen.add(key)
        paths = [rel, input_root / rel]
        if not rel.is_absolute():
            paths.append(Path("/input") / rel)
        for p in paths:
            if p.is_file():
                return p.resolve(), "resolved"
    if candidates:
        return None, f"declared source not found: {candidates[0]}"
    # last resort: a single pdf/md/txt under input_root, excluding case.json/task.md
    extras = [
        p
        for p in sorted(input_root.rglob("*"))
        if p.is_file() and p.suffix.lower() in {".pdf", ".md", ".txt"} and p.name not in {"case.json", "task.md"}
    ]
    if len(extras) == 1:
        return extras[0].resolve(), "single material file under input root"
    if len(extras) > 1:
        return None, "multiple material files and no materials.source"
    return None, "no source file declared or found"


def extract_text(path: Path, work: Path) -> tuple[list[dict[str, Any]], str]:
    """Return (pages, method). Each page: {page, text}."""
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".text"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        return [{"page": 1, "text": text, "file": str(path)}], "plain-text"

    work.mkdir(parents=True, exist_ok=True)
    out_txt = work / "source.pdftotext.txt"
    commands = []
    pdf_text_tool = shutil.which("pdf-text-tool")
    if pdf_text_tool:
        commands.append([pdf_text_tool, str(path), str(out_txt)])
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        commands.append([pdftotext, "-layout", str(path), str(out_txt)])
        commands.append([pdftotext, str(path), str(out_txt)])

    last_err = "no pdf text tool"
    for cmd in commands:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            last_err = str(exc)
            continue
        if proc.returncode == 0 and out_txt.is_file():
            raw = out_txt.read_text(encoding="utf-8", errors="replace")
            pages = []
            chunks = re.split(r"\f", raw)
            for i, chunk in enumerate(chunks, 1):
                if chunk.strip() or i == 1:
                    pages.append({"page": i, "text": chunk, "file": str(path)})
            if any(p["text"].strip() for p in pages):
                return pages, cmd[0]
            last_err = "empty text layer"
        else:
            last_err = (proc.stderr or proc.stdout or f"exit {proc.returncode}")[:400]
    return [], last_err


def repair_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n(?!\n)", " ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    # Do not split on initials such as "A." or "B."
    pieces: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        buf.append(ch)
        if ch in ".!?。！？":
            nxt = text[i + 1] if i + 1 < len(text) else ""
            token = "".join(buf).rstrip()
            if ch == "." and ABBREV_RE.search(token):
                i += 1
                continue
            if nxt == "" or nxt.isspace() or nxt in "\"')}]":
                sent = "".join(buf).strip()
                if sent:
                    pieces.append(re.sub(r"\s+", " ", sent).strip())
                buf = []
        i += 1
    tail = re.sub(r"\s+", " ", "".join(buf)).strip()
    if tail:
        pieces.append(tail)
    return [p for p in pieces if p]


def _paragraphs_from_page(raw: str) -> list[str]:
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    if re.search(r"\n\s*\n", raw):
        return [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
    # Layout PDFs often have no blank lines; treat each non-empty line as a block.
    lines = [ln.strip() for ln in raw.split("\n") if ln.strip()]
    return lines


def pick_claim_sentences(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    for page in pages:
        raw = page.get("text") or ""
        if not repair_text(raw):
            continue
        paragraphs = _paragraphs_from_page(raw)
        preferred: list[tuple[int, str]] = []
        using_preferred = False
        current_is_preferred = False
        body_blocks: list[tuple[int, str]] = []
        for idx, para in enumerate(paragraphs, 1):
            first = repair_text(para.split("\n", 1)[0])
            heading = bool(
                HEADING_RE.match(first)
                or (len(first) < 48 and SECTION_RE.search(first) and "." not in first)
            )
            if heading:
                current_is_preferred = bool(SECTION_RE.search(first))
                if current_is_preferred:
                    using_preferred = True
                continue
            body_blocks.append((idx, para))
            if current_is_preferred:
                preferred.append((idx, para))
        chosen = preferred if using_preferred and preferred else body_blocks
        for para_no, para in chosen:
            body = repair_text(para)
            raw_lines = [ln for ln in para.splitlines() if ln.strip()] or [para]
            for sent in split_sentences(body):
                if HEADING_RE.match(sent) or len(sent) < 8:
                    continue
                line_no = 1
                compact = repair_text
                for li, line in enumerate(raw_lines, 1):
                    if compact(sent) in compact(line) or compact(line) in compact(sent):
                        line_no = li
                        break
                spans.append(
                    {
                        "page": page.get("page"),
                        "paragraph": para_no,
                        "line": line_no,
                        "file": page.get("file"),
                        "text": sent,
                    }
                )
    return spans

def parse_svo(sentence: str) -> tuple[str | None, str | None, str | None, bool]:
    m = VERB_RE.search(sentence)
    if not m:
        return None, None, None, False
    subj = sentence[: m.start()].strip().strip(",;: ")
    rel = re.sub(r"\s+", " ", m.group(0).lower())
    obj = sentence[m.end() :].strip().strip(",;: ")
    if obj.endswith("."):
        obj = obj[:-1].strip()
    if not subj or not obj:
        return subj or None, rel, obj or None, False
    return subj, rel, obj, True


def build_assertions(spans: list[dict[str, Any]], provenance: dict[str, Any]) -> tuple[list[dict], list[dict], list[str]]:
    assertions: list[dict] = []
    rejected: list[dict] = []
    drafts: list[str] = []
    for i, span in enumerate(spans, 1):
        sent = span["text"]
        span_id = f"s{i}"
        span_rec = {
            "span_id": span_id,
            "text": sent,
            "locator": {
                "file": span.get("file"),
                "page": span.get("page"),
                "paragraph": span.get("paragraph"),
                "line": span.get("line"),
            },
        }
        # Keep all body sentences as candidate claims in this skeleton.
        subj, rel, obj, parsed = parse_svo(sent)
        if not parsed:
            drafts.append(f"{span_id}: subject/relation/object left draft; sentence kept as assertion_text")
            subj, rel, obj = subj, rel or "states", obj or sent
            conf, basis = "low", "mechanical sentence split; SVO parse incomplete (draft)"
        else:
            conf, basis = "medium", "mechanical sentence split; evidence_quote is the source sentence"
        assertion = {
            "assertion_id": f"a{i}",
            "span_id": span_id,
            "subject": subj,
            "relation": rel,
            "object": obj,
            "conditions": [],
            "assertion_text": sent,
            "evidence_quote": sent,
            "evidence_kind": "direct",
            "evidence_locator": {
                "file": span.get("file"),
                "page": span.get("page"),
                "paragraph": span.get("paragraph"),
                "line": span.get("line"),
                "file_line": f"{span.get('file')}:{span.get('line')}" if span.get("file") else None,
            },
            "confidence": conf,
            "confidence_basis": basis,
            "provenance": provenance,
        }
        assertions.append({"_span": span_rec, **assertion})
    # split span records out
    span_records = []
    clean_assertions = []
    for a in assertions:
        span_records.append(a.pop("_span"))
        clean_assertions.append({k: a[k] for k in ASSERTION_FIELDS})
    return clean_assertions, span_records, drafts


def verify_quotes(assertions: list[dict], pages: list[dict[str, Any]]) -> list[str]:
    blob = "\n".join(repair_text(p.get("text") or "") for p in pages)
    raw = "\n".join(p.get("text") or "" for p in pages)
    problems = []
    for a in assertions:
        q = a.get("evidence_quote") or ""
        if not q:
            problems.append(f"{a.get('assertion_id')}: empty evidence_quote")
            continue
        compact_q = repair_text(q)
        if compact_q not in blob and q not in raw:
            problems.append(f"{a.get('assertion_id')}: evidence_quote not found in source")
    return problems


def classify(case_path: Path | None, source_path: Path | None, source_note: str, pages: list[dict], extract_note: str) -> tuple[str, str]:
    if case_path is None or not case_path.is_file():
        return "refused", "case.json missing"
    if source_path is None:
        return "refused", source_note or "source file missing"
    if not pages or not any((p.get("text") or "").strip() for p in pages):
        return "undetermined", f"no extractable text layer ({extract_note})"
    return "ok", "inputs readable"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the nanopublication probe.")
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output/result.json")
    args = parser.parse_args(argv)

    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)

    change_records: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    limits: list[str] = [
        "This is a mechanical probe skeleton: sentence-level split and quote binding only.",
        "It does not add extra direction checks (quality rules, controlled vocab, dedup).",
        "subject/relation/object may be marked draft when the sentence does not parse.",
        "Year, DOI and other identifiers are copied from case metadata only; never invented.",
    ]

    case_path = Path(args.case)
    if not case_path.is_file() and (input_root / "case.json").is_file():
        case_path = input_root / "case.json"
    case: dict[str, Any] = {}
    if case_path.is_file():
        try:
            loaded = load_json(case_path)
            case = loaded if isinstance(loaded, dict) else {"_raw": loaded}
            change_records.append({"step": "classify", "detail": f"loaded case.json from {case_path}"})
        except json.JSONDecodeError as exc:
            case = {}
            uncertainty.append({"field": "case.json", "note": f"JSON parse failed: {exc}"})
    else:
        case_path = Path(args.case)

    task_path = input_root / "task.md"
    task_text = task_path.read_text(encoding="utf-8", errors="replace") if task_path.is_file() else ""

    default_fields = list(DEFAULT_FIELDS)
    if DEFAULT_CONTRACT_PATH.is_file():
        try:
            saved = load_json(DEFAULT_CONTRACT_PATH)
            if isinstance(saved, dict) and isinstance(saved.get("required"), list):
                default_fields = [str(x) for x in saved["required"]]
        except json.JSONDecodeError:
            pass
    fields = contract_fields(case, default_fields)

    source_path, source_note = resolve_source(case, input_root) if case else (None, "case.json missing")
    pages: list[dict[str, Any]] = []
    extract_note = "not attempted"
    if source_path is not None:
        pages, extract_note = extract_text(source_path, work)
        change_records.append({"step": "repair", "detail": f"extracted text via {extract_note} from {source_path}"})
        (work / "source_text.json").write_text(
            json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    kind, reason = classify(
        case_path if case_path.is_file() else None,
        source_path,
        source_note,
        pages,
        extract_note,
    )
    change_records.append({"step": "classify", "detail": f"{kind}: {reason}"})

    provenance = harvest_provenance(case, task_text, source_path)
    missing_prov = [k for k in ("title", "authors", "year") if not provenance.get(k)]
    if missing_prov:
        uncertainty.append(
            {"field": "provenance", "note": f"missing {', '.join(missing_prov)} (left null, not invented)", "draft": True}
        )

    assertions: list[dict] = []
    spans: list[dict] = []
    drafts: list[str] = []
    quote_problems: list[str] = []
    if kind == "ok":
        raw_spans = pick_claim_sentences(pages)
        assertions, spans, drafts = build_assertions(raw_spans, provenance)
        quote_problems = verify_quotes(assertions, pages)
        change_records.append(
            {
                "step": "verify",
                "detail": f"{len(assertions)} assertions, {len(spans)} spans, {len(quote_problems)} quote problems",
            }
        )
        for d in drafts:
            uncertainty.append({"field": "assertions", "note": d, "draft": True})

    if kind == "refused":
        status, status_reason = "refused", reason
    elif kind == "undetermined":
        status, status_reason = "undetermined", reason
    elif not assertions:
        status, status_reason = "partial", "source readable but no assertion sentences were produced"
    elif quote_problems or drafts or missing_prov:
        bits = []
        if drafts:
            bits.append("some SVO fields are draft")
        if missing_prov:
            bits.append("provenance incomplete")
        if quote_problems:
            bits.append("quote verification failed")
        status, status_reason = "partial", "; ".join(bits)
    else:
        status, status_reason = "success", "mechanical assertions written with in-source evidence quotes"

    answer = {
        "summary": status_reason,
        "assertion_count": len(assertions),
        "span_count": len(spans),
    }
    quality_checks = []
    if quote_problems:
        quality_checks.append({"check": "evidence_quote_in_source", "passed": False, "detail": quote_problems})
    elif assertions:
        quality_checks.append({"check": "evidence_quote_in_source", "passed": True, "detail": "all quotes found in extracted text"})

    sources = []
    if source_path is not None:
        sources.append({"path": str(source_path), "exists": source_path.is_file(), "extract_method": extract_note})
    if provenance:
        sources.append({"provenance": provenance})

    result: dict[str, Any] = {}
    values = {
        "case_id": case.get("case_id") if isinstance(case.get("case_id"), (str, int)) else None,
        "status": status,
        "status_reason": status_reason,
        "answer": answer,
        "provenance": provenance,
        "spans": spans,
        "assertions": assertions,
        "rejected_spans": [],
        "quality_checks": quality_checks,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records
        + [{"step": "prefill", "detail": f"fields={fields}", "at": datetime.now(timezone.utc).isoformat()}],
        "limits": limits,
        "output_contract": case.get("output_contract") if isinstance(case.get("output_contract"), (dict, list)) else {"fields": fields},
    }
    for field in fields:
        if field in values:
            result[field] = values[field]
        elif field in LIST_FIELDS:
            result[field] = []
            uncertainty.append({"field": field, "note": "live contract field present; no value determined (draft null-list)", "draft": True})
        else:
            result[field] = None
            uncertainty.append({"field": field, "note": "live contract field present; value unknown (draft)", "draft": True})
    # Keep case_id/status even if a live contract omitted them — Harbor asks for case_id and honest status.
    for mandatory in ("case_id", "status", "status_reason"):
        if mandatory not in result:
            result[mandatory] = values[mandatory]
    if "uncertainty" in result:
        result["uncertainty"] = uncertainty
    if "change_records" in result:
        result["change_records"] = values["change_records"]

    write_json(output, result)
    write_json(work / "result.json", result)
    print(f"wrote {output} status={status} assertions={len(assertions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
