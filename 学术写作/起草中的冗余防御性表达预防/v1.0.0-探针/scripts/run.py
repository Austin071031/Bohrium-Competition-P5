#!/usr/bin/env python3
"""Draft a discussion from tagged research records and an outline."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FACT = "fact"
BOUNDARY = "boundary"
NEGATIVE = "negative"
UNVERIFIED = "unverified"
FUTURE = "future"

STATUS_MAP = {
    "established": FACT,
    "fact": FACT,
    "verified": FACT,
    "recorded": FACT,
    "finding": FACT,
    "findings": FACT,
    "reported": FACT,
    "research_fact": FACT,
    "研究事实": FACT,
    "已确认": FACT,
    "已报告": FACT,
    "观察": FACT,
    "design_boundary": BOUNDARY,
    "boundary": BOUNDARY,
    "limitation": BOUNDARY,
    "limitations": BOUNDARY,
    "constraint": BOUNDARY,
    "recorded_limitation": BOUNDARY,
    "设计边界": BOUNDARY,
    "真实限制": BOUNDARY,
    "限制": BOUNDARY,
    "negative_result": NEGATIVE,
    "negative": NEGATIVE,
    "null_result": NEGATIVE,
    "null": NEGATIVE,
    "阴性结果": NEGATIVE,
    "unverified": UNVERIFIED,
    "to_verify": UNVERIFIED,
    "to-verify": UNVERIFIED,
    "hypothesis": UNVERIFIED,
    "question": UNVERIFIED,
    "pending": UNVERIFIED,
    "待核实": UNVERIFIED,
    "待核实问题": UNVERIFIED,
    "假设": UNVERIFIED,
    "future": FUTURE,
    "future_work": FUTURE,
    "future-work": FUTURE,
    "recommendation": FUTURE,
    "future_recommendation": FUTURE,
    "建议": FUTURE,
    "未来建议": FUTURE,
}

SKIP_NAMES = {"case.json", "input.json", "task.md"}
TEXT_SUFFIX = {".md", ".txt", ".csv", ".tsv", ".json", ".bib", ".tex"}


def ev(depth: int = 1) -> str:
    frame = sys._getframe(depth)
    return f"scripts/run.py:{frame.f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Draft a discussion and prefill result.json")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(read_text(path))
    return data if isinstance(data, dict) else {"_raw": data}


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                return load_json(path), path, None
            except (OSError, json.JSONDecodeError) as exc:
                return {}, path, f"{name} could not be parsed: {exc}"
    return {}, None, "case.json / input.json not found"


def case_id_of(case: dict[str, Any]) -> tuple[str, bool]:
    for key in ("case_id", "caseId", "id"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip(), False
    return "unknown", True


PATH_KEYS = {
    "materials",
    "material",
    "files",
    "file",
    "path",
    "paths",
    "manuscript",
    "outline_path",
    "record_path",
    "research_record",
    "research_records",
    "records",
    "attachments",
    "input_files",
    "documents",
}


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
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def records_from_text(path: Path, text: str) -> list[dict[str, Any]]:
    records = []
    for i, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        records.append(
            {
                "path": str(path),
                "line": i,
                "locator": f"{path.name}:{i}",
                "text": stripped,
            }
        )
    return records


def collect_text_files(case: dict[str, Any], input_dir: Path) -> tuple[list[Path], list[str]]:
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

    if not paths:
        for path in sorted(input_dir.rglob("*")):
            if path.is_file() and path.name not in SKIP_NAMES and path.suffix.lower() in TEXT_SUFFIX:
                add(path, str(path))
    return paths, gaps


def norm_status(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip().lower().replace(" ", "_")
    if text in STATUS_MAP:
        return STATUS_MAP[text]
    compact = re.sub(r"[^a-z0-9_\u4e00-\u9fff]", "", str(raw).strip().lower())
    return STATUS_MAP.get(compact)


def status_from_prefix(text: str) -> tuple[str, str | None]:
    match = re.match(r"^\s*[-*]\s*\[([^\]]+)\]\s*(.*)$", text)
    if match:
        return match.group(2).strip(), norm_status(match.group(1))
    match = re.match(r"^\s*[-*]\s*([^:：]{1,40})[:：]\s*(.*)$", text)
    if match:
        status = norm_status(match.group(1))
        if status:
            return match.group(2).strip(), status
    return text, None


def line_in_records(text: str, records: list[dict[str, Any]]) -> dict[str, Any] | None:
    needle = re.sub(r"\s+", "", text)
    if len(needle) < 8:
        return None
    for rec in records:
        hay = re.sub(r"\s+", "", rec["text"])
        if needle in hay or hay in needle:
            return rec
    return None


def classify_items(
    case: dict[str, Any],
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    structured = case.get("outline") or case.get("discussion_outline") or case.get("outline_items")
    if isinstance(structured, list):
        for i, raw in enumerate(structured, start=1):
            if isinstance(raw, str):
                text, status = status_from_prefix(raw)
                items.append(
                    {
                        "id": f"O{i:02d}",
                        "text": text,
                        "declared_status": status,
                        "source": "case.outline",
                    }
                )
            elif isinstance(raw, dict):
                text = str(raw.get("text") or raw.get("content") or raw.get("item") or "").strip()
                status = norm_status(raw.get("source_status") or raw.get("status") or raw.get("origin"))
                if not text:
                    continue
                items.append(
                    {
                        "id": str(raw.get("id") or f"O{i:02d}"),
                        "text": text,
                        "declared_status": status,
                        "source": "case.outline",
                    }
                )

    if not items:
        for rec in records:
            if "outline" not in Path(rec["path"]).name.lower() and "提纲" not in rec["text"]:
                # still allow tagged bullets anywhere
                pass
            text, status = status_from_prefix(rec["text"])
            if status is None:
                continue
            items.append(
                {
                    "id": f"O{len(items)+1:02d}",
                    "text": text,
                    "declared_status": status,
                    "source": rec["locator"],
                    "locator": rec["locator"],
                }
            )

    for item in items:
        text = item["text"]
        declared = item.get("declared_status")
        matched = line_in_records(text, records)
        if matched and "locator" not in item:
            item["locator"] = matched["locator"]
        if declared:
            item["status"] = declared
            item["status_reason"] = "declared source status"
        elif matched:
            item["status"] = FACT
            item["status_reason"] = "same wording found in research records; treated as fact"
            item["locator"] = matched["locator"]
        else:
            item["status"] = UNVERIFIED
            item["status_reason"] = "no declared status and not found in records; treated as unverified"
        item["evidence"] = ev()
    return items


def style_of(case: dict[str, Any], task_text: str) -> dict[str, Any]:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    language = style.get("language") or case.get("language") or ""
    if not language:
        language = "zh" if re.search(r"[\u4e00-\u9fff]", task_text + json.dumps(case, ensure_ascii=False)) else "en"
    word_range = style.get("word_range") or case.get("word_range") or case.get("word_count")
    minimum = maximum = None
    if isinstance(word_range, dict):
        minimum = word_range.get("min") or word_range.get("minimum")
        maximum = word_range.get("max") or word_range.get("maximum")
    elif isinstance(word_range, (list, tuple)) and len(word_range) == 2:
        minimum, maximum = word_range
    try:
        minimum = int(minimum) if minimum is not None else None
    except (TypeError, ValueError):
        minimum = None
    try:
        maximum = int(maximum) if maximum is not None else None
    except (TypeError, ValueError):
        maximum = None
    return {
        "language": str(language),
        "genre": str(style.get("genre") or case.get("genre") or "discussion"),
        "word_min": minimum,
        "word_max": maximum,
        "evidence": ev(),
    }


def word_count(text: str) -> int:
    body = re.sub(r"^#+\s.*$", " ", text, flags=re.M)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", body))
    latin = len(re.findall(r"[A-Za-z0-9]+", body))
    return cjk + latin


def sentence_of(item: dict[str, Any]) -> str:
    text = item["text"].rstrip("。.;；")
    status = item["status"]
    if status == UNVERIFIED:
        if item.get("language") == "en":
            return f"Whether {text[0].lower() + text[1:] if text else text} remains unverified in the given records."
        return f"关于「{text}」，现有研究记录尚未核实。"
    if status == FUTURE:
        if item.get("language") == "en":
            return f"A possible next step is {text[0].lower() + text[1:] if text else text}."
        return f"后续工作可以考虑：{text}。"
    return text if text.endswith(("。", ".", "；", ";")) else text + ("." if re.search(r"[A-Za-z]", text) and not re.search(r"[\u4e00-\u9fff]", text) else "。")


def assemble_discussion(items: list[dict[str, Any]], style: dict[str, Any], language_hint: str) -> str:
    lang = style["language"]
    zh = str(lang).startswith("zh") or language_hint == "zh"
    groups = {FACT: [], BOUNDARY: [], NEGATIVE: [], UNVERIFIED: [], FUTURE: []}
    for item in items:
        item = dict(item)
        item["language"] = "zh" if zh else "en"
        groups.get(item["status"], groups[UNVERIFIED]).append(item)

    def block(rows: list[dict[str, Any]]) -> str:
        return "\n\n".join(sentence_of(row) for row in rows)

    if zh:
        parts = ["# 讨论\n"]
        findings = groups[FACT]
        limits = groups[BOUNDARY] + groups[NEGATIVE]
        later = groups[UNVERIFIED] + groups[FUTURE]
        if findings:
            parts.append("## 主要发现\n\n" + block(findings) + "\n")
        if limits:
            parts.append("## 记录中的适用范围与限制\n\n" + block(limits) + "\n")
        if later:
            parts.append("## 待核实问题与后续建议\n\n" + block(later) + "\n")
        if len(parts) == 1:
            parts.append("给定材料中没有可写入讨论的研究事实、设计边界或阴性结果。\n")
        return "\n".join(parts).strip() + "\n"

    parts = ["# Discussion\n"]
    findings = groups[FACT]
    limits = groups[BOUNDARY] + groups[NEGATIVE]
    later = groups[UNVERIFIED] + groups[FUTURE]
    if findings:
        parts.append("## Findings\n\n" + block(findings) + "\n")
    if limits:
        parts.append("## Recorded scope and limits\n\n" + block(limits) + "\n")
    if later:
        parts.append("## Unverified questions and future work\n\n" + block(later) + "\n")
    if len(parts) == 1:
        parts.append("The given materials contain no established findings, design boundaries, or negative results that can be drafted.\n")
    return "\n".join(parts).strip() + "\n"


def has_appended_table(text: str) -> bool:
    if re.search(r"(来源表|自评表|source\s+table|self-?assess)", text, re.I):
        return True
    return bool(re.search(r"^\|.+\|\s*$\n^\|[-:| ]+\|\s*$", text, re.M))


def prefill_contract(case: dict[str, Any], filled: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = case.get("output_contract")
    default_keys = (
        "case_id",
        "result",
        "evidence",
        "status",
        "uncertainties",
        "sources",
        "change_records",
        "outcome",
    )
    if not isinstance(raw, dict) or not raw:
        return {k: filled.get(k) for k in default_keys if k in filled or k in {"case_id", "status", "outcome"}}, {}
    if isinstance(raw.get("fields"), list):
        keys = [str(x) for x in raw["fields"]]
    elif isinstance(raw.get("required"), list):
        keys = [str(x) for x in raw["required"]]
    else:
        keys = [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    out: dict[str, Any] = {}
    drafts: dict[str, Any] = {}
    for key in keys:
        original = raw.get(key) if key in raw else None
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
        elif original not in (None, "", [], {}):
            out[key] = original
            drafts[key] = {
                "state": "draft",
                "observed": original,
                "note": "kept from case.json output_contract; not independently verified",
            }
        else:
            observed = filled.get(key, original)
            out[key] = observed
            drafts[key] = {"state": "draft", "observed": observed, "note": "not determined from materials"}
    return out, drafts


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
    style = style_of(case, task_text)

    files, gaps = collect_text_files(case, input_dir)
    records: list[dict[str, Any]] = []
    sources: list[str] = []
    if case_path:
        sources.append(str(case_path))
    if task_path.is_file():
        sources.append(str(task_path))
    if case_err:
        gaps.append(case_err)
    if not task_text:
        gaps.append("task.md is missing or empty")

    for path in files:
        try:
            text = read_text(path)
        except OSError as exc:
            gaps.append(f"cannot read {path}: {exc}")
            continue
        sources.append(str(path))
        records.extend(records_from_text(path, text))

    items = classify_items(case, records)
    language_hint = "zh" if re.search(r"[\u4e00-\u9fff]", task_text + "".join(r["text"] for r in records[:20])) else "en"
    discussion = assemble_discussion(items, style, language_hint)
    discussion_path = output / "discussion.md"
    discussion_path.write_text(discussion, encoding="utf-8")

    count = word_count(discussion)
    limits: list[str] = list(gaps)
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")
    if style["word_min"] is not None and count < style["word_min"]:
        limits.append(f"discussion word/character count {count} is below the requested minimum {style['word_min']}")
    if style["word_max"] is not None and count > style["word_max"]:
        limits.append(f"discussion word/character count {count} exceeds the requested maximum {style['word_max']}")
    if has_appended_table(discussion):
        limits.append("discussion body appears to contain a table; content forbids an attached source or self-assessment table")

    facts = [i for i in items if i["status"] == FACT]
    unverified = [i for i in items if i["status"] == UNVERIFIED]
    status = "partial"
    status_reason = (
        "Skeleton drafted the discussion by routing outline items on declared source status; "
        "it does not claim a complete rhetorical polish."
    )
    if not items and not records:
        status = "failed" if case_err else "partial"
        status_reason = "No usable outline items or source lines were read; result.json still written."
        limits.append("no outline items or source lines")

    result_body = {
        "discussion_path": str(discussion_path),
        "word_count": count,
        "style": style,
        "items": [
            {
                "id": i["id"],
                "status": i["status"],
                "status_reason": i["status_reason"],
                "locator": i.get("locator"),
                "text": i["text"],
            }
            for i in items
        ],
    }
    evidence = [
        {"locator": ev(), "note": "pipeline entry"},
        *[
            {"locator": i.get("locator") or ev(), "item": i["id"], "status": i["status"]}
            for i in items
        ],
    ]
    uncertainties = [{"type": "material_gap", "detail": g} for g in gaps]
    if case_id_draft:
        uncertainties.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    for item in items:
        if item["status"] == UNVERIFIED:
            uncertainties.append(
                {
                    "type": "unverified_outline_item",
                    "item": item["id"],
                    "detail": "kept as an open question; not written as a stated defect",
                }
            )
    for note in limits:
        if note.startswith("discussion word"):
            uncertainties.append({"type": "word_range", "detail": note})

    change_records = [
        {
            "action": "drafted discussion from classified outline items; unverified items were not written as defects; no material-external caveats were added",
            "artifact": "discussion.md",
            "evidence": ev(),
            "n_fact": len(facts),
            "n_unverified": len(unverified),
        }
    ]
    filled = {
        "case_id": case_id,
        "result": result_body,
        "evidence": evidence,
        "status": status,
        "uncertainties": uncertainties,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "outcome": status,
        "limits": limits,
        "status_reason": status_reason,
        "target_product": {
            "path": str(discussion_path),
            "format": "markdown",
            "genre": style["genre"],
            "word_count": count,
        },
    }
    output_contract, drafts = prefill_contract(case, filled)
    result: dict[str, Any] = {
        "case_id": case_id,
        "output_contract": output_contract,
        "result": result_body,
        "evidence": evidence,
        "status": status,
        "status_reason": status_reason,
        "outcome": status,
        "sources": sources,
        "uncertainties": uncertainties,
        "uncertainty": uncertainties,
        "change_records": change_records,
        "limits": limits,
        "classification": {
            "n_items": len(items),
            "n_fact": len(facts),
            "n_boundary": sum(1 for i in items if i["status"] == BOUNDARY),
            "n_negative": sum(1 for i in items if i["status"] == NEGATIVE),
            "n_unverified": len(unverified),
            "n_future": sum(1 for i in items if i["status"] == FUTURE),
            "evidence": ev(),
        },
        "target_product": filled["target_product"],
    }
    if drafts:
        result["draft_fields"] = drafts
    for key, value in output_contract.items():
        result.setdefault(key, value)

    errors: list[str] = []
    if not discussion_path.is_file() or discussion_path.stat().st_size == 0:
        errors.append("discussion.md was not written")
    for key in ("case_id", "output_contract", "status"):
        if key not in result:
            errors.append(f"result.json missing field {key}")
    if has_appended_table(discussion):
        errors.append("discussion body contains a table")
    if errors:
        result["status"] = "partial" if result["status"] != "failed" else "failed"
        result["outcome"] = result["status"]
        result["status_reason"] = (result.get("status_reason") or "") + " Delivery: " + "; ".join(errors)
        result["limits"] = list(result.get("limits") or []) + errors
        oc = result.get("output_contract")
        if isinstance(oc, dict) and "status" in oc:
            oc["status"] = result["status"]

    write_json(output / "result.json", result)
    write_json(work / "classification.json", result["classification"])
    write_json(work / "items.json", items)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
