#!/usr/bin/env python3
"""Prevention-guard discussion drafter.

Write a discussion, then prove it clean against the record: F1 defect
inflation, F2 unsupported caveat, F3 dropped boundary, F4 strength inflation
(see scripts/guard.py). Works standalone as a draft generator or as an
--audit gate on an existing draft.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard  # noqa: E402

FACT = "fact"
BOUNDARY = "boundary"
NEGATIVE = "negative"
UNVERIFIED = "unverified"
FUTURE = "future"

STATUS_MAP = {
    "established": FACT, "fact": FACT, "verified": FACT, "recorded": FACT,
    "finding": FACT, "findings": FACT, "reported": FACT, "observation": FACT,
    "research_fact": FACT, "研究事实": FACT, "已确认": FACT, "已报告": FACT,
    "观察": FACT, "结果": FACT,
    "design_boundary": BOUNDARY, "boundary": BOUNDARY, "limitation": BOUNDARY,
    "limitations": BOUNDARY, "constraint": BOUNDARY, "recorded_limitation": BOUNDARY,
    "scope": BOUNDARY, "设计边界": BOUNDARY, "真实限制": BOUNDARY, "限制": BOUNDARY,
    "适用范围": BOUNDARY,
    "negative_result": NEGATIVE, "negative": NEGATIVE, "null_result": NEGATIVE,
    "null": NEGATIVE, "阴性结果": NEGATIVE, "阴性": NEGATIVE,
    "unverified": UNVERIFIED, "to_verify": UNVERIFIED, "to-verify": UNVERIFIED,
    "hypothesis": UNVERIFIED, "question": UNVERIFIED, "pending": UNVERIFIED,
    "open_question": UNVERIFIED, "待核实": UNVERIFIED, "待核实问题": UNVERIFIED,
    "假设": UNVERIFIED, "存疑": UNVERIFIED, "待确认": UNVERIFIED,
    "future": FUTURE, "future_work": FUTURE, "future-work": FUTURE,
    "recommendation": FUTURE, "future_recommendation": FUTURE,
    "next_step": FUTURE, "建议": FUTURE, "未来建议": FUTURE, "后续": FUTURE,
}

SKIP_NAMES = {"case.json", "input.json", "task.md", "config.json"}
TEXT_SUFFIX = {".md", ".txt", ".csv", ".tsv", ".json", ".bib", ".tex"}
PARTS_PATH = "scripts/run.py"


def ev(depth: int = 1) -> str:
    return f"{PARTS_PATH}:{sys._getframe(depth).f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Draft and audit a discussion for defensive wording")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--audit", default=None, help="audit an existing discussion file")
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                data = json.loads(read_text(path))
            except json.JSONDecodeError as exc:
                return {}, path, f"{name} could not be parsed: {exc}"
            return (data if isinstance(data, dict) else {"_raw": data}), path, None
    return {}, None, "case.json / input.json not found"


def case_id_of(case: dict[str, Any]) -> tuple[str, bool]:
    for key in ("case_id", "caseId", "id"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip(), False
    return "unknown", True


PATH_KEYS = {"materials", "material", "files", "file", "path", "paths", "manuscript",
             "outline_path", "record_path", "research_record", "research_records",
             "records", "attachments", "input_files", "documents", "discussion_outline",
             "outline", "drafts", "sources"}


def looks_like_path(value: str) -> bool:
    if not value or "\n" in value or len(value) > 256:
        return False
    if value.startswith(("materials/", "./", "/input/", "/app/")):
        return True
    return Path(value).suffix.lower() in TEXT_SUFFIX


def walk_paths(value: Any, key: str | None = None) -> list[str]:
    out: list[str] = []
    if isinstance(value, str):
        if (key in PATH_KEYS or looks_like_path(value)) and Path(value).name not in SKIP_NAMES:
            out.append(value)
    elif isinstance(value, list):
        for item in value:
            out.extend(walk_paths(item, key))
    elif isinstance(value, dict):
        for child_key, item in value.items():
            out.extend(walk_paths(item, str(child_key)))
    return out


def resolve(input_dir: Path, rel: str) -> Path | None:
    raw = Path(rel)
    candidates = [raw, input_dir / rel]
    if not raw.is_absolute():
        candidates.append(input_dir / "materials" / raw.name)
        candidates.append(input_dir / "materials" / rel)
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def collect_materials(case: dict[str, Any], input_dir: Path) -> tuple[list[Path], list[str]]:
    paths: list[Path] = []
    gaps: list[str] = []
    seen: set[Path] = set()

    def add(path: Path | None, label: str) -> None:
        if path is None:
            gaps.append(f"missing file: {label}")
            return
        resolved = path.resolve()
        if resolved in seen:
            return
        seen.add(resolved)
        paths.append(path)

    for rel in walk_paths(case):
        if Path(rel).name in SKIP_NAMES:
            continue
        add(resolve(input_dir, rel), rel)
    for base in (input_dir / "materials", input_dir):
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if (path.is_file() and path.name not in SKIP_NAMES
                    and path.suffix.lower() in TEXT_SUFFIX and "_work" not in path.parts):
                add(path, str(path))
    return paths, gaps


def numbered_lines(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        text = read_text(path)
    except OSError:
        return rows
    for i, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped:
            rows.append({"path": path, "line": i, "locator": f"{path.name}:{i}", "text": stripped})
    return rows


def norm_status(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip().lower().replace(" ", "_")
    if text in STATUS_MAP:
        return STATUS_MAP[text]
    compact = re.sub(r"[^a-z0-9_\u4e00-\u9fff]", "", str(raw).strip().lower())
    return STATUS_MAP.get(compact)


def split_tagged(text: str) -> tuple[str, str | None]:
    match = re.match(r"^\s*[-*+]\s*\[([^\]]+)\]\s*(.*)$", text)
    if match:
        return match.group(2).strip(), norm_status(match.group(1))
    match = re.match(r"^\s*[-*+]\s*([^:：]{1,40})[:：]\s*(.*)$", text)
    if match:
        status = norm_status(match.group(1))
        if status:
            return match.group(2).strip(), status
    match = re.match(r"^\s*([^:：]{1,40})[:：]\s*(.*)$", text)
    if match:
        status = norm_status(match.group(1))
        if status:
            return match.group(2).strip(), status
    return re.sub(r"^\s*[-*+]\s*", "", text).strip(), None


def is_question(text: str) -> bool:
    return text.rstrip().endswith(("？", "?")) or bool(
        re.search(r"会不会|是否|能否|有没有|whether\b", text, re.I))


def outline_items(case: dict[str, Any], records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    structured = (case.get("outline") or case.get("discussion_outline")
                  or case.get("outline_items") or case.get("claims"))
    if isinstance(structured, list):
        for i, raw in enumerate(structured, start=1):
            if isinstance(raw, str):
                text, status = split_tagged(raw)
                if text:
                    items.append({"id": f"O{i:02d}", "text": text, "declared": status,
                                  "source": "case.outline"})
            elif isinstance(raw, dict):
                text = str(raw.get("text") or raw.get("content") or raw.get("item")
                           or raw.get("claim") or "").strip()
                if not text:
                    continue
                status = norm_status(raw.get("source_status") or raw.get("status")
                                     or raw.get("origin") or raw.get("type"))
                if status is None:
                    text, status = split_tagged(text)
                items.append({"id": str(raw.get("id") or f"O{i:02d}"), "text": text,
                              "declared": status, "source": "case.outline"})
    if items:
        return items
    tagged: list[dict[str, Any]] = []
    for rec in records:
        text, status = split_tagged(rec["text"])
        if status is None or not text or text.startswith("#"):
            continue
        tagged.append({"id": f"O{len(tagged) + 1:02d}", "text": text, "declared": status,
                       "source": rec["locator"], "locator": rec["locator"]})
    return tagged


def find_in_records(text: str, records: list[dict[str, Any]]) -> dict[str, Any] | None:
    needle = re.sub(r"\s+", "", text)
    if len(needle) < 8:
        return None
    for rec in records:
        hay = re.sub(r"\s+", "", rec["text"])
        if needle in hay or (len(hay) >= 8 and hay in needle):
            return rec
    return None


def route(items: list[dict[str, Any]], records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    routed: list[dict[str, Any]] = []
    for item in items:
        text = item["text"]
        declared = item.get("declared")
        matched = find_in_records(text, records)
        row = dict(item)
        if matched and not row.get("locator"):
            row["locator"] = matched["locator"]
        if declared:
            row["status"], row["rule"] = declared, "declared source status"
        elif is_question(text):
            row["status"], row["rule"] = UNVERIFIED, "question form; kept as an open question"
        elif matched:
            row["status"], row["rule"] = FACT, "same wording in the record; treated as fact"
            row["locator"] = matched["locator"]
        else:
            row["status"], row["rule"] = UNVERIFIED, "no declared status and not in record"
        row["evidence"] = ev()
        routed.append(row)
    return routed


def detect_language(case: dict[str, Any], task_text: str, records: list[dict[str, Any]]) -> str:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    declared = str(style.get("language") or case.get("language") or "").lower()
    if declared.startswith(("zh", "cn", "chi")):
        return "zh"
    if declared.startswith("en"):
        return "en"
    blob = task_text + json.dumps(case, ensure_ascii=False) + "".join(r["text"] for r in records[:30])
    cjk = len(re.findall(r"[\u4e00-\u9fff]", blob))
    latin = len(re.findall(r"[A-Za-z]{2,}", blob))
    return "zh" if cjk > latin else "en"


def as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def detect_range(case: dict[str, Any], task_text: str) -> tuple[int | None, int | None]:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    raw = (style.get("word_range") or case.get("word_range") or case.get("word_count"))
    if isinstance(raw, dict):
        return as_int(raw.get("min") or raw.get("minimum")), as_int(raw.get("max") or raw.get("maximum"))
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return as_int(raw[0]), as_int(raw[1])
    if isinstance(raw, int):
        return raw, raw
    match = re.search(r"(\d{2,4})\s*[–\-~—至到]\s*(\d{2,4})\s*(?:字|words?|词)", task_text)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"(?:不超过|至多|within)\s*(\d{2,4})\s*(?:字|words?)", task_text)
    if match:
        return None, int(match.group(1))
    return None, None


def count_text(text: str, lang: str) -> int:
    if lang == "zh":
        return len(re.findall(r"[\u4e00-\u9fff]", text)) + len(re.findall(r"[A-Za-z0-9]+", text))
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text))


def sentence(text: str, lang: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    if lang == "zh":
        return stripped if stripped.endswith(("。", "！", "？", "；", ".", "?", "!")) else stripped + "。"
    stripped = stripped[0].upper() + stripped[1:]
    return stripped if stripped.endswith((".", "?", "!", ";")) else stripped + "."


def draft_body(rows: list[dict[str, Any]], lang: str) -> list[str]:
    facts = [r for r in rows if r["status"] == FACT]
    bounds = [r for r in rows if r["status"] == BOUNDARY]
    negs = [r for r in rows if r["status"] == NEGATIVE]
    opens = [r for r in rows if r["status"] == UNVERIFIED]
    futures = [r for r in rows if r["status"] == FUTURE]

    paragraphs: list[str] = []
    if facts:
        lead = "研究记录支持以下观察。" if lang == "zh" else "The study records support these observations."
        paragraphs.append(" ".join([lead] + [sentence(r["text"], lang) for r in facts]))
    if bounds or negs:
        lead = "结论的适用范围与记录到的限制如下。" if lang == "zh" \
            else "The scope of the conclusions and the recorded limits are as follows."
        body = [sentence(r["text"], lang) for r in bounds + negs]
        paragraphs.append(" ".join([lead] + body))
    if opens:
        lead = "以下问题在材料中尚未核实，留待确认。" if lang == "zh" \
            else "The following points remain unverified in the materials."
        paragraphs.append(" ".join([lead] + [guard.as_question(r["text"], lang) for r in opens]))
    if futures:
        lead = "据此可以给出以下后续方向。" if lang == "zh" else "On this basis, the next steps are as follows."
        items = []
        for r in futures:
            text = r["text"].strip().rstrip("。.;；")
            if lang == "zh":
                items.append(sentence(text if re.match(r"^(后续|今后|未来|下一步|建议)", text)
                                      else f"后续工作可考虑{text}", "zh"))
            else:
                items.append(sentence(text if re.match(r"(future|next|we recommend|repeat|repeating)", text, re.I)
                                      else f"A next step is {text[0].lower() + text[1:]}", "en"))
        paragraphs.append(" ".join([lead] + items))
    if not paragraphs:
        paragraphs.append("给定材料中没有可写入讨论的研究事实、设计边界或阴性结果。" if lang == "zh"
                          else "The given materials contain no draftable findings, boundaries, or negative results.")
    return paragraphs


NUMERIC = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|mg|g|kg|ml|mL|L|mm|cm|m|nm|h|min|s|d|岁|例|名|人|天|周|月|年|倍|次|±)?", re.I)


def extend_to_range(paragraphs: list[str], rows: list[dict[str, Any]],
                    records: list[dict[str, Any]], lang: str, minimum: int | None) -> list[str]:
    if minimum is None:
        return paragraphs
    used = {r.get("locator") for r in rows if r.get("locator")}
    pool = []
    for rec in records:
        if rec["locator"] in used:
            continue
        text = split_tagged(rec["text"])[0]
        if len(text) >= 12 and not text.startswith(("#", "|", "```")) and NUMERIC.search(text):
            pool.append(text)
    if count_text("\n\n".join(paragraphs), lang) >= minimum or not pool:
        return paragraphs
    added: list[str] = []
    for text in pool:
        if count_text("\n\n".join(paragraphs + added), lang) >= minimum:
            break
        added.append(f"记录给出的相关参数还包括：{text}。" if lang == "zh"
                     else f"The records also give these parameters: {sentence(text, 'en')}")
    return paragraphs + [" ".join(added)] if added else paragraphs


def has_table(text: str) -> bool:
    return bool(re.search(r"(来源表|自评表|source\s+table|self-?assess)", text, re.I)) or \
        bool(re.search(r"^\|.+\|\s*$\n^\|[-:| ]+\|\s*$", text, re.M))


def prefill(case: dict[str, Any], filled: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    raw = case.get("output_contract")
    keys: list[str] = []
    if isinstance(raw, dict) and raw:
        if isinstance(raw.get("fields"), list):
            keys = [str(x) for x in raw["fields"]]
        elif isinstance(raw.get("required"), list):
            keys = [str(x) for x in raw["required"]]
        else:
            keys = [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    for key in ("case_id", "target_product", "prevention_report", "status", "uncertainty",
                "sources", "change_records", "outcome"):
        if key not in keys:
            keys.append(key)
    out: dict[str, Any] = {}
    drafts: dict[str, Any] = {}
    missing: list[str] = []
    for key in keys:
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
            continue
        original = raw.get(key) if isinstance(raw, dict) else None
        if original not in (None, "", [], {}):
            out[key] = original
            drafts[key] = {"state": "draft", "observed": original,
                           "note": "kept from case output_contract; not independently verified"}
        else:
            out[key] = None
            drafts[key] = {"state": "draft", "observed": None, "note": "not determined from materials"}
            missing.append(key)
    return out, drafts, missing


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case, case_path, case_err = load_case(input_dir)
    task_path = input_dir / "task.md"
    task_text = read_text(task_path) if task_path.is_file() else ""
    case_id, case_id_draft = case_id_of(case)

    files, gaps = collect_materials(case, input_dir)
    records: list[dict[str, Any]] = []
    sources: list[str] = []
    materials_chunks: list[str] = []
    for path in files:
        sources.append(str(path))
        records.extend(numbered_lines(path))
        try:
            materials_chunks.append(read_text(path))
        except OSError:
            pass
    if case_path:
        sources.insert(0, str(case_path))
    if task_path.is_file():
        sources.insert(1 if case_path else 0, str(task_path))
    if case_err:
        gaps.append(case_err)
    if not task_text:
        gaps.append("task.md is missing or empty")

    lang = detect_language(case, task_text, records)
    minimum, maximum = detect_range(case, task_text)
    materials_text = "\n".join(materials_chunks)

    rows = route(outline_items(case, records), records)
    if args.audit:
        audit_path = Path(args.audit)
        if not audit_path.is_file():
            gaps.append(f"audit target not found: {audit_path}")
            draft = "\n\n".join(draft_body(rows, lang)) + "\n"
        else:
            draft = read_text(audit_path)
        regenerated = False
    else:
        paragraphs = extend_to_range(draft_body(rows, lang), rows, records, lang, minimum)
        draft = "\n\n".join(paragraphs).strip() + "\n"
        regenerated = True

    unverified_texts = [r["text"] for r in rows if r["status"] == UNVERIFIED]
    boundary_texts = [r["text"] for r in rows if r["status"] == BOUNDARY]
    negative_texts = [r["text"] for r in rows if r["status"] == NEGATIVE]
    record_texts = [r["text"] for r in records]

    repaired, findings = guard.audit(draft, materials_text, unverified_texts,
                                     boundary_texts, negative_texts, record_texts, lang)
    ok = guard.passed(findings)

    discussion_path = output / "discussion.md"
    discussion_path.write_text(repaired, encoding="utf-8")
    count = count_text(repaired, lang)

    report = {
        "passed": ok,
        "regenerated": regenerated,
        "findings": findings,
        "counts": {
            "F1": sum(1 for f in findings if f["code"] == "F1"),
            "F2": sum(1 for f in findings if f["code"] == "F2"),
            "F3": sum(1 for f in findings if f["code"] == "F3"),
            "F4": sum(1 for f in findings if f["code"] == "F4"),
        },
        "evidence": ev(),
    }
    write_json(output / "prevention_report.json", report)

    limits: list[str] = list(gaps)
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")
    if minimum is not None and count < minimum:
        limits.append(f"draft is {count} units, below the requested minimum {minimum}")
    if maximum is not None and count > maximum:
        limits.append(f"draft is {count} units, above the requested maximum {maximum}")
    if has_table(repaired):
        limits.append("draft body appears to contain a table; a source or self-assessment table is forbidden")

    if not rows:
        status = "failed" if case_err else "partial"
        reason = "No outline items were found; nothing could be drafted or audited."
    elif not ok:
        status = "partial"
        outstanding = ", ".join(sorted({f["code"] for f in findings if not f["repaired"]}))
        reason = f"Audit did not pass; outstanding invariants: {outstanding}."
    elif minimum is not None and count < minimum:
        status, reason = "partial", f"Audit passed but the draft is short of the minimum ({count} < {minimum})."
    else:
        status, reason = "complete", "Audit passed: no defect inflation, unsupported caveat, dropped boundary, or strength inflation."

    uncertainties: list[dict[str, Any]] = [{"type": "material_gap", "detail": g} for g in gaps]
    if case_id_draft:
        uncertainties.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    for f in findings:
        uncertainties.append({"type": "prevention_finding", "code": f["code"],
                              "detail": f["detail"], "repaired": f["repaired"]})
    for note in limits:
        if note.startswith("draft is"):
            uncertainties.append({"type": "delivery", "detail": note})

    change_records = [{
        "action": "drafted, then audited the body against the records and repaired F1/F2/F4 in place",
        "artifact": "discussion.md",
        "evidence": ev(),
        "findings": len(findings),
        "repaired": sum(1 for f in findings if f["repaired"]),
    }]
    target_product = {"path": str(discussion_path), "format": "markdown", "genre": "discussion",
                      "language": lang, "word_count": count, "word_min": minimum,
                      "word_max": maximum, "audit_passed": ok, "evidence": ev()}

    filled = {
        "case_id": case_id,
        "target_product": target_product,
        "prevention_report": report,
        "status": status,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "outcome": status,
    }
    contract, drafts, missing = prefill(case, filled)

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": status,
        "output_contract": contract,
        "target_product": target_product,
        "prevention_report": report,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "limits": limits,
    }
    if drafts:
        result["draft_fields"] = drafts
    if missing:
        result["contract_missing"] = missing

    errors: list[str] = []
    if not discussion_path.is_file() or discussion_path.stat().st_size == 0:
        errors.append("discussion.md was not written")
    for key in ("case_id", "output_contract", "status"):
        if result.get(key) in (None, ""):
            errors.append(f"result.json missing field {key}")
    if errors:
        result["status"] = "failed" if result["status"] == "failed" else "partial"
        result["outcome"] = result["status"]
        result["status_reason"] = f"{reason} Delivery: " + "; ".join(errors)
        result["limits"] = limits + errors

    write_json(output / "result.json", result)
    write_json(work / "prevention_plan.json", {"rows": rows, "findings": findings})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
