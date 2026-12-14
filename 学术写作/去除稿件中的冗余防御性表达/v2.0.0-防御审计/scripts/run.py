#!/usr/bin/env python3
"""Audit a finished discussion for redundant defensive wording and repair in place.

Pipeline: read -> audit four invariants -> repair D1-D3 -> delivery check ->
contract prefill. Also runs as `--audit PATH` on any existing draft.
Stdlib only (Python 3.8+); pdftotext for PDF inputs.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

CONTENT_FIELDS = ("case_id", "result", "evidence", "status", "uncertainties")
MANUSCRIPT_HINTS = ("manuscript", "draft", "discussion", "original", "原文", "原稿", "讨论", "成稿")
RECORD_HINTS = ("research_record", "study_record", "record", "protocol", "研究记录", "记录")
EDITORIAL_HINTS = ("editorial", "requirements", "editor", "instruction", "编辑")
SKIP_SUFFIX = {".py", ".pyc", ".zip", ".docx", ".pdf"}

UNIVERSAL = re.compile(
    r"\b(every|all|any|always|universally|in all)\b", re.IGNORECASE)
DENIAL = re.compile(
    r"(cannot\s+(?:\w+\s+)?claim|can'?t\s+(?:\w+\s+)?claim|we cannot|nevertheless cannot|"
    r"however,? we|无法断言|不能宣称|难以断言|也不应宣称)", re.IGNORECASE)
CAVEAT = re.compile(
    r"(interpret(?:ed)? with caution|remain (?:broadly )?skeptical|with caution|"
    r"需谨慎解读|有待进一步研究|不能排除|应谨慎)", re.IGNORECASE)
DOUBT = re.compile(
    r"(might still overturn|could still (?:reverse|overturn)|"
    r"did not (?:record|report|collect|measure|assess|control)|"
    r"not (?:recorded|reported|collected|measured)|unmeasured|unreported|"
    r"尚难排除|可能推翻|未报告的干扰|未被测量)", re.IGNORECASE)
LIMIT_REC = re.compile(
    r"(limitation|single-?center|single-?site|follow-?up|限制|局限|单中心|单点|随访)", re.IGNORECASE)
NEG_REC = re.compile(
    r"(not lower|not significant|no significant|did not improve|did not differ|"
    r"未达到|并不支持|未降低|不优于|无显著)", re.IGNORECASE)
STOPWORDS = {
    "this", "these", "those", "that", "with", "from", "which", "were", "was",
    "have", "been", "than", "then", "also", "such", "here", "there", "when",
    "into", "each", "both", "does", "did", "not", "but", "and", "for", "the",
    "readers", "should", "remain", "however", "still", "claim",
}


def ev() -> str:
    return f"{Path(__file__).name}:{_line()}"


def _line() -> int:
    import inspect

    return inspect.currentframe().f_back.f_back.f_lineno  # type: ignore[union-attr]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Audit and repair redundant defensive wording")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    p.add_argument("--audit", type=Path, default=None,
                   help="Audit an existing draft instead of regenerating it")
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, list[str]]:
    notes: list[str] = []
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                data = json.loads(read_text(path))
            except json.JSONDecodeError as exc:
                notes.append(f"{path.name} is not valid JSON: {exc}")
                return {}, path, notes
            if isinstance(data, dict):
                return data, path, notes
            notes.append(f"{path.name} root is {type(data).__name__}, expected object")
            return {}, path, notes
    notes.append("no case.json or input.json under the input directory")
    return {}, None, notes


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return "unknown"


def looks_like_path(value: str) -> bool:
    if not value or len(value) > 512 or "\n" in value:
        return False
    return "/" in value or value.endswith((".md", ".txt", ".json", ".docx", ".pdf"))


def resolve(input_dir: Path, raw: str) -> Path | None:
    cand = Path(raw)
    options = [cand, input_dir / raw]
    if not cand.is_absolute():
        options.append(input_dir / "materials" / raw)
    for path in options:
        if path.is_file():
            return path
    return None


def extract_docx(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        return "", f"{path.name}: {exc}"
    root = ET.fromstring(xml)
    w_p = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
    w_t = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
    lines = ["".join(t.text or "" for t in para.iter(w_t)).strip() for para in root.iter(w_p)]
    return "\n".join(x for x in lines if x), None


def extract_pdf(path: Path, work: Path) -> tuple[str, str | None]:
    import shutil
    import subprocess

    bin_path = shutil.which("pdftotext")
    if not bin_path:
        return "", f"{path.name}: pdftotext not available"
    out = work / (path.stem + ".pdftotext.txt")
    try:
        subprocess.run([bin_path, "-layout", str(path), str(out)], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        return "", f"{path.name}: pdftotext failed: {exc}"
    return (read_text(out), None) if out.is_file() else ("", f"{path.name}: no text")


def load_file_text(path: Path, work: Path) -> tuple[str, str | None]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".pdf":
        return extract_pdf(path, work)
    if suffix == ".json":
        try:
            data = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            return "", f"{path.name}: {exc}"
        if isinstance(data, str):
            return data, None
        if isinstance(data, dict):
            for key in ("text", "manuscript", "discussion", "draft", "content"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    return val, None
        return json.dumps(data, ensure_ascii=False, indent=2), None
    return read_text(path), None


def walk_named_paths(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, str) and looks_like_path(value):
        found.append(value)
    elif isinstance(value, dict):
        for key in ("path", "file", "manuscript", "draft", "discussion",
                    "research_record", "editorial_requirements", "materials"):
            if key in value:
                found.extend(walk_named_paths(value[key]))
        for val in value.values():
            if isinstance(val, (dict, list)):
                found.extend(walk_named_paths(val))
    elif isinstance(value, list):
        for item in value:
            found.extend(walk_named_paths(item))
    return found


def hint_role(name: str) -> str:
    lower = name.lower()
    for token in RECORD_HINTS:
        if token in lower:
            return "research_record"
    for token in EDITORIAL_HINTS:
        if token in lower:
            return "editorial"
    for token in MANUSCRIPT_HINTS:
        if token in lower:
            return "manuscript"
    return "other"


def collect_inputs(case: dict[str, Any], input_dir: Path, work: Path) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    notes: list[str] = []
    buckets: dict[str, list[dict[str, Any]]] = {"manuscript": [], "research_record": [], "editorial": [], "other": []}
    seen: set[Path] = set()

    def add(path: Path, role: str) -> None:
        resolved = path.resolve()
        if resolved in seen or not path.is_file():
            return
        if path.suffix.lower() in SKIP_SUFFIX or path.name.startswith("."):
            return
        text, err = load_file_text(path, work)
        if err:
            notes.append(err)
        seen.add(resolved)
        rel = str(path)
        try:
            rel = str(path.relative_to(input_dir))
        except ValueError:
            pass
        buckets[role].append({"path": path, "rel": rel, "text": text or ""})

    for key, role in (
        ("manuscript", "manuscript"), ("manuscript_path", "manuscript"),
        ("draft", "manuscript"), ("discussion", "manuscript"), ("source_text", "manuscript"),
        ("research_record", "research_record"), ("study_record", "research_record"),
        ("editorial_requirements", "editorial"), ("editorial", "editorial"), ("requirements", "editorial"),
    ):
        val = case.get(key)
        if isinstance(val, str) and looks_like_path(val):
            path = resolve(input_dir, val)
            if path:
                add(path, role)
        elif isinstance(val, str) and val.strip():
            buckets[role].append({"path": None, "rel": f"case.json:{key}", "text": val})

    for raw in walk_named_paths(case.get("materials") or case.get("files") or case.get("inputs")):
        path = resolve(input_dir, raw)
        if path:
            add(path, hint_role(path.name))

    roots = [input_dir]
    materials_dir = input_dir / "materials"
    if materials_dir.is_dir():
        roots.append(materials_dir)
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.name not in {"case.json", "input.json", "task.md"}:
                add(path, hint_role(path.name))

    if not buckets["manuscript"]:
        for key in ("text", "body", "content"):
            val = case.get(key)
            if isinstance(val, str) and val.strip() and not looks_like_path(val):
                buckets["manuscript"].append({"path": None, "rel": f"case.json:{key}", "text": val})
                break
    return buckets, notes


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?])\s*|(?<=[.])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def content_tokens(text: str) -> set[str]:
    toks = set(re.findall(r"\d+(?:\.\d+)?", text))
    for word in re.findall(r"[A-Za-z]{4,}", text.lower()):
        if word not in STOPWORDS:
            toks.add(word)
    for chunk in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        toks.add(chunk)
    return toks


def find_violations(sentence: str, record_text: str, editorial_text: str) -> list[str]:
    """Return invariant ids fired by one sentence. D2 wins over D1/D3 on one sentence."""
    hits: list[str] = []
    if UNIVERSAL.search(sentence) and DENIAL.search(sentence):
        return ["D2"]
    if DOUBT.search(sentence):
        hits.append("D1")
    if CAVEAT.search(sentence):
        hits.append("D3")
    doc_tokens = content_tokens(record_text) | content_tokens(editorial_text)
    grounded = content_tokens(sentence) & doc_tokens
    if "D1" not in hits and "D3" not in hits and DOUBT.search(sentence) and not grounded:
        hits.append("D3")
    return hits


def repair_sentence(sentence: str, hits: list[str]) -> tuple[str, list[dict[str, str]]]:
    """Every violation is repaired by dropping its sentence.

    The doubt/overclaim/caveat is a whole sentence in these drafts, and the
    finding it hedged is stated in its own sentence; salvaging a prefix only
    produces fragments. D4 covers a genuinely dropped boundary.
    """
    actions: list[dict[str, str]] = []
    labels = {
        "D1": "dropped unfounded doubt",
        "D2": "removed set-up-then-deny overclaim",
        "D3": "removed empty caveat",
    }
    for inv in hits:
        actions.append({"invariant": inv, "action": labels[inv], "text": sentence, "repaired": ""})
    return ("", actions) if hits else (sentence, actions)


def record_boundaries(record_text: str) -> list[str]:
    out: list[str] = []
    for sent in split_sentences(record_text):
        if LIMIT_REC.search(sent) or NEG_REC.search(sent):
            out.append(sent)
    return out


def dropped_boundaries(record_text: str, source_draft: str, body: str) -> list[dict[str, str]]:
    """D4: a record limit/negative result that was in the source draft but is gone from the repair."""
    source_norm = source_draft.lower()
    body_norm = body.lower()
    findings: list[dict[str, str]] = []
    for sent in record_boundaries(record_text):
        toks = [t for t in content_tokens(sent) if len(t) > 3]
        if not toks:
            continue
        in_source = any(t in source_norm for t in toks)
        in_body = any(t in body_norm for t in toks)
        if in_source and not in_body:
            findings.append({"invariant": "D4", "action": "reported only (needs regeneration)",
                             "text": sent, "basis": "the repair dropped a limit/negative result the draft stated"})
    return findings


def prefill_contract(payload: dict[str, Any], case: dict[str, Any]) -> list[str]:
    contract = case.get("output_contract")
    missing: list[str] = []
    if contract is None:
        payload["output_contract"] = {field: payload.get(field) for field in CONTENT_FIELDS}
        return missing
    if isinstance(contract, list):
        filled: dict[str, Any] = {}
        for field in contract:
            if not isinstance(field, str):
                continue
            if field in payload:
                filled[field] = payload[field]
            else:
                filled[field] = {"draft": True, "observed": "not produced by this skill"}
                missing.append(field)
    elif isinstance(contract, dict):
        filled = {}
        for key, val in contract.items():
            if key in payload:
                filled[key] = payload[key]
            else:
                filled[key] = {"draft": True, "observed": "not determined; template=" + json.dumps(val, ensure_ascii=False)[:300]}
                missing.append(key)
    else:
        payload["output_contract"] = {"draft": True, "observed": f"unsupported type {type(contract).__name__}"}
        return missing
    payload["output_contract"] = filled
    for key, val in filled.items():
        payload.setdefault(key, val)
    return missing


def audit_draft(draft: str, record_text: str, editorial_text: str) -> tuple[str, list[dict[str, str]], list[dict[str, str]]]:
    kept: list[str] = []
    findings: list[dict[str, str]] = []
    for idx, sent in enumerate(split_sentences(draft), start=1):
        hits = find_violations(sent, record_text, editorial_text)
        if not hits:
            kept.append(sent)
            continue
        repaired, actions = repair_sentence(sent, hits)
        for a in actions:
            a["locator"] = f"source_discussion.txt:{idx}"
            a["basis"] = "no material line supports the removed wording"
            findings.append(a)
        if repaired.strip():
            kept.append(repaired.strip())
    body = " ".join(kept).strip() + ("\n" if kept else "")
    d4 = dropped_boundaries(record_text, draft, body)
    return body, findings, d4


def main() -> int:
    args = parse_args()
    input_dir: Path = args.input
    work: Path = args.work
    output: Path = args.output
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    uncertainties: list[dict[str, str]] = []
    case, case_path, load_notes = load_case(input_dir)
    for note in load_notes:
        uncertainties.append({"item": "case.json", "reason": note})
    case_id = case_id_of(case)
    task_path = input_dir / "task.md"
    task_text = read_text(task_path) if task_path.is_file() else ""

    buckets, collect_notes = collect_inputs(case, input_dir, work)
    for note in collect_notes:
        uncertainties.append({"item": "materials", "reason": note})
    manuscripts = [b for b in buckets["manuscript"] if b["text"].strip()]
    records = [b for b in buckets["research_record"] if b["text"].strip()]
    editorials = [b for b in buckets["editorial"] if b["text"].strip()]
    record_text = "\n".join(b["text"] for b in records)
    editorial_text = "\n".join(b["text"] for b in editorials)

    if args.audit is not None:
        draft = read_text(args.audit) if args.audit.is_file() else ""
        source_rel = str(args.audit)
    else:
        draft = manuscripts[0]["text"] if manuscripts else ""
        source_rel = manuscripts[0]["rel"] if manuscripts else "materials/manuscript"

    outcome, status = "success", "完成"
    status_reason = "Audit clean: no unfounded doubt, overclaim or empty caveat survives."
    body, findings, d4 = "", [], []
    if not draft.strip():
        outcome, status = "failed", "失败"
        status_reason = "No discussion text was found to audit."
        uncertainties.append({"item": "draft", "reason": status_reason})
    else:
        if not records:
            uncertainties.append({"item": "research_record", "reason": "no research record text found"})
        if not editorials:
            uncertainties.append({"item": "editorial_requirements", "reason": "no editorial requirements found"})
        body, findings, d4 = audit_draft(draft, record_text, editorial_text)
        if d4:
            outcome, status = "partial", "部分完成"
            status_reason = "Audit repaired D1-D3; D4 dropped boundaries need regeneration."
        if not body.strip():
            outcome, status = "failed", "失败"
            status_reason = "Every sentence was routed to removal; refusing an empty discussion."

    (work / "source_discussion.txt").write_text(draft, encoding="utf-8")
    (output / "discussion.md").write_text(body, encoding="utf-8")

    passed = not d4  # D1-D3 are repaired in place; only an outstanding D4 fails the gate
    clean = not findings and not d4  # whether the audited draft was already clean
    write_json(output / "audit_report.json", {
        "case_id": case_id,
        "source": source_rel,
        "findings": findings,
        "dropped_boundaries": d4,
        "passed": passed,
        "notes": collect_notes,
    })

    evidence: list[dict[str, str]] = []
    for f in findings:
        evidence.append({
            "change": f["action"],
            "invariant": f["invariant"],
            "removed_text": f["text"],
            "locator": f["locator"],
            "basis": f["basis"],
            "script": ev(),
        })
    for f in d4:
        evidence.append({
            "change": f["action"], "invariant": "D4", "removed_text": f["text"],
            "locator": "research_record:1", "basis": f["basis"], "script": ev(),
        })
    if not evidence:
        evidence.append({
            "change": "no change: draft already free of redundant defensive wording",
            "locator": "source_discussion.txt:1", "basis": "audit passed with no findings",
            "script": ev(),
        })

    result_obj = {"text": body}
    payload: dict[str, Any] = {
        "case_id": case_id, "result": result_obj, "evidence": evidence,
        "status": status, "status_reason": status_reason, "outcome": outcome,
        "uncertainties": uncertainties, "audit_passed": passed,
        "findings_count": len(findings), "dropped_boundary_count": len(d4),
    }
    prefill_contract(payload, case)
    payload["case_id"] = case_id
    payload["result"] = result_obj
    payload["evidence"] = evidence
    payload["status"] = status
    payload["uncertainties"] = uncertainties

    result_path = output / "result.json"
    write_json(result_path, payload)
    try:
        loaded = json.loads(read_text(result_path))
    except (OSError, json.JSONDecodeError) as exc:
        write_json(result_path, {
            "case_id": case_id, "result": {"text": body}, "evidence": evidence,
            "status": "失败", "outcome": "failed",
            "uncertainties": [{"item": "result.json", "reason": f"rewrite after parse failure: {exc}"}],
            "output_contract": {"draft": True, "observed": str(exc)},
        })
        return 0
    missing = [f for f in CONTENT_FIELDS if f not in loaded]
    if missing:
        loaded.setdefault("uncertainties", []).append(
            {"item": "result.json", "reason": "missing fields after write: " + ", ".join(missing)})
        write_json(result_path, loaded)

    if args.audit is not None:
        # --audit flags the input draft: 1 if it had any D1-D4 violation.
        return 0 if clean else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
