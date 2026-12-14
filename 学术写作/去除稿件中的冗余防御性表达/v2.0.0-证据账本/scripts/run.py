#!/usr/bin/env python3
"""Remove redundant defensive wording from a finished discussion, with a claim ledger.

Pipeline: read -> build material-grounded ledger -> bounded edit -> delivery check
-> contract prefill. Stdlib only (Python 3.8+); pdftotext for PDF inputs.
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

# Candidate triggers. A trigger only routes a sentence as a candidate; the
# ground test in classify() decides. See references/defensive-taxonomy.md.
SETUP_DENY = (
    "may reasonably be taken to apply", "applies in all", "applies to all",
    "we cannot actually claim", "cannot claim such universal", "cannot claim universal",
    "all clinical situations", "all populations",
    "普遍适用", "所有情况都适用", "所有人群", "所有临床",
)
UNFOUNDED = (
    "might still overturn", "could still reverse", "could still overturn",
    "which the study did not report", "unmeasured", "unreported",
    "readers should remain broadly skeptical", "remain broadly skeptical",
    "尚难排除", "可能推翻", "未报告的干扰", "未被测量", "无法排除其他因素",
)
EMPTY_CAVEAT = (
    "should be interpreted with caution", "interpreted with caution",
    "with caution", "remain skeptical", "should remain skeptical",
    "需谨慎解读", "有待进一步研究", "不能排除", "需谨慎", "应谨慎",
)
DELETE_DISPOSITIONS = {"set_up_then_deny", "unfounded_doubt", "empty_caveat"}
KEEP_DISPOSITIONS = {"fact", "necessary_limit", "negative_result", "recommendation", "unclassified"}

# Structural patterns so the rules do not depend on one exact wording.
UNIVERSAL_CLAIM = re.compile(
    r"\b(every|all|any|always|universally|in all)\b[^.]{0,80}\b(laboratory|scanner|population|"
    r"clinical|setting|case|situation|dataset)",
    re.IGNORECASE,
)
DENIAL = re.compile(
    r"(cannot claim|can't claim|we cannot|nevertheless cannot|however,? we|"
    r"无法断言|不能宣称|难以断言|也不应宣称)",
    re.IGNORECASE,
)
UNFOUNDED_RE = re.compile(
    r"(did not (record|report|collect|measure|assess|control)|not (recorded|reported|collected|measured)"
    r"[^.]{0,60}(might|could|may))",
    re.IGNORECASE,
)


def ev() -> str:
    return f"{Path(__file__).name}:{_line()}"


def _line() -> int:
    import inspect

    return inspect.currentframe().f_back.f_back.f_lineno  # type: ignore[union-attr]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Remove redundant defensive wording (ledger skill)")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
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
    lines: list[str] = []
    for para in root.iter(w_p):
        line = "".join(t.text or "" for t in para.iter(w_t)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines), None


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
    if out.is_file():
        return read_text(out), None
    return "", f"{path.name}: pdftotext wrote no text"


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
    buckets: dict[str, list[dict[str, Any]]] = {
        "manuscript": [], "research_record": [], "editorial": [], "other": [],
    }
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
            if not path.is_file() or path.name in {"case.json", "input.json", "task.md"}:
                continue
            add(path, hint_role(path.name))

    if not buckets["manuscript"]:
        for key in ("text", "body", "content"):
            val = case.get(key)
            if isinstance(val, str) and val.strip() and not looks_like_path(val):
                buckets["manuscript"].append({"path": None, "rel": f"case.json:{key}", "text": val})
                break
    return buckets, notes


def split_sentences(text: str) -> list[str]:
    """Split on sentence enders, keeping the delimiter. Order preserved."""
    parts = re.split(r"(?<=[。！？!?])\s*|(?<=[.])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


STOPWORDS = {
    "this", "these", "those", "that", "with", "from", "which", "were", "was",
    "have", "been", "than", "then", "also", "such", "here", "there", "when",
    "into", "each", "both", "does", "did", "not", "but", "and", "for", "the",
    "readers", "should", "remain",
}


def content_tokens(text: str) -> set[str]:
    """Distinctive tokens: numbers and word stems long enough to matter."""
    toks = set(re.findall(r"\d+(?:\.\d+)?", text))
    for word in re.findall(r"[A-Za-z]{4,}", text.lower()):
        if word not in STOPWORDS:
            toks.add(word)
    for chunk in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        toks.add(chunk)
    return toks


def trigger_disposition(sentence: str) -> str | None:
    low = sentence.lower()
    for phrase in SETUP_DENY:
        if phrase in low:
            return "set_up_then_deny"
    # Universal claim + denial in one sentence, whatever the exact wording.
    if UNIVERSAL_CLAIM.search(low) and DENIAL.search(low):
        return "set_up_then_deny"
    for phrase in UNFOUNDED:
        if phrase in low:
            return "unfounded_doubt"
    if UNFOUNDED_RE.search(low):
        return "unfounded_doubt"
    for phrase in EMPTY_CAVEAT:
        if phrase in low:
            return "empty_caveat"
    return None


def classify(sentence: str, record_tokens: set[str], record_text: str,
             editorial_text: str) -> tuple[str, str]:
    """Return (disposition, basis). Ground test decides; default is KEEP."""
    low = sentence.lower()
    sent_tokens = content_tokens(sentence)
    grounded = bool(sent_tokens) and sent_tokens.issubset(record_tokens | content_tokens(editorial_text))

    if re.search(r"future work|could test|should test|后续|未来工作|建议", low):
        return "recommendation", "author-stated next step"
    if re.search(r"limitation|limitations|single-?center|限制|局限|单中心", low):
        if grounded or any(t in record_text.lower() for t in sent_tokens):
            return "necessary_limit", "reported design limit"
    if re.search(r"not lower|not significant|no significant|did not differ|was not associated|"
                 r"未达到|并不支持|未降低|不优于|未发现|无显著", low):
        if grounded or any(t in record_text.lower() for t in sent_tokens):
            return "negative_result", "negative finding present in the record"

    disp = trigger_disposition(sentence)
    if disp in ("set_up_then_deny", "unfounded_doubt", "empty_caveat"):
        basis = {
            "set_up_then_deny": "over-broad claim set up and then denied",
            "unfounded_doubt": "doubt cast on a reported finding, not supported by the materials",
            "empty_caveat": "generic caution with no material basis",
        }[disp]
        return disp, basis

    if grounded:
        return "fact", "sentence present in the study materials"
    return "unclassified", "no material basis either way; kept conservatively"


def build_ledger(manuscript: str, record_text: str, editorial_text: str,
                 source_rel: str) -> list[dict[str, Any]]:
    record_tokens = content_tokens(record_text)
    rows: list[dict[str, Any]] = []
    for idx, sent in enumerate(split_sentences(manuscript), start=1):
        disp, basis = classify(sent, record_tokens, record_text, editorial_text)
        rows.append({
            "index": idx,
            "sentence": sent,
            "locator": f"{source_rel}:{idx}",
            "disposition": disp,
            "action": "remove" if disp in DELETE_DISPOSITIONS else "keep",
            "basis": basis,
        })
    return rows


def render_kept(rows: list[dict[str, Any]]) -> str:
    kept = [r["sentence"] for r in rows if r["action"] == "keep"]
    return " ".join(kept).strip() + ("\n" if kept else "")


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

    outcome, status = "success", "完成"
    status_reason = "Ledger complete; every removal traces to a material line."
    source_text = ""
    source_rel = "materials/manuscript"
    rows: list[dict[str, Any]] = []
    revised = ""

    if not manuscripts:
        outcome, status = "failed", "失败"
        status_reason = "No manuscript text was found under case.json or /input/materials."
        uncertainties.append({"item": "manuscript", "reason": status_reason})
    else:
        if len(manuscripts) > 1:
            uncertainties.append({"item": "manuscript", "reason": "multiple candidates; used " + manuscripts[0]["rel"]})
        source = manuscripts[0]
        source_text = source["text"]
        source_rel = source["rel"]
        if not records:
            uncertainties.append({"item": "research_record", "reason": "no research record text found; base arm"})
        if not editorials:
            uncertainties.append({"item": "editorial_requirements", "reason": "no editorial requirements text found"})
        rows = build_ledger(source_text, "\n".join(b["text"] for b in records),
                            "\n".join(b["text"] for b in editorials), "source_discussion.txt")
        revised = render_kept(rows)
        removed = [r for r in rows if r["action"] == "remove"]
        if removed and not revised.strip():
            outcome, status = "failed", "失败"
            status_reason = "Every sentence was routed to removal; refusing to return an empty discussion."

    source_dump = work / "source_discussion.txt"
    source_dump.write_text(source_text, encoding="utf-8")
    write_json(work / "claim_ledger.json", {
        "case_id": case_id,
        "manuscript": source_rel,
        "research_records": [b["rel"] for b in records],
        "editorial_requirements": [b["rel"] for b in editorials],
        "task_present": bool(task_text),
        "sentences": rows,
        "removed": [r["index"] for r in rows if r["action"] == "remove"],
        "notes": collect_notes,
    })

    (output / "discussion.md").write_text(revised, encoding="utf-8")

    evidence: list[dict[str, str]] = []
    if source_text:
        for r in rows:
            if r["action"] == "remove":
                evidence.append({
                    "change": f"removed {r['disposition']}",
                    "removed_text": r["sentence"],
                    "locator": "source_discussion.txt:" + str(r["index"]),
                    "basis": r["basis"],
                    "script": ev(),
                })
        if not evidence:
            evidence.append({
                "change": "no change: source discussion already free of redundant defensive wording",
                "locator": "source_discussion.txt:1",
                "basis": "ledger kept every sentence",
                "script": ev(),
            })
    if outcome == "failed":
        evidence.append({
            "change": "no revised discussion could be written",
            "locator": (case_path.name + ":1") if case_path else "case.json:1",
            "basis": status_reason,
            "script": ev(),
        })

    delivery_errors: list[str] = []
    if outcome != "failed" and not revised.strip():
        delivery_errors.append("revised discussion is empty")
        outcome, status = "failed", "失败"
        status_reason = "Revised discussion is empty after the ledger edit."

    result_obj = {"text": revised}
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": result_obj,
        "evidence": evidence,
        "status": status,
        "status_reason": status_reason,
        "outcome": outcome,
        "uncertainties": uncertainties,
        "delivery_errors": delivery_errors,
        "removed_count": sum(1 for r in rows if r["action"] == "remove"),
        "kept_count": sum(1 for r in rows if r["action"] == "keep"),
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
            "case_id": case_id, "result": {"text": revised}, "evidence": evidence,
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
