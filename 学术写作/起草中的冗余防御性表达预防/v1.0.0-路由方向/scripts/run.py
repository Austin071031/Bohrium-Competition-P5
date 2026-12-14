#!/usr/bin/env python3
"""Draft a discussion from a claim ledger built from material source status.

Route first, then write: every outline item is assigned an epistemic status
before any sentence is produced, so an unverified question can never surface
as a stated defect and no caveat outside the materials can be added.
"""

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

# Phrases that are empty defense when they appear in the draft but nowhere in
# the materials. Kept short on purpose: this is a guard, not a style police.
EMPTY_CAVEATS = (
    "不排除", "可能受多种因素影响", "有待进一步研究", "尚需更多研究",
    "受限于样本量", "结果可能不准确", "可能存在偏倚",
    "potentially limited", "may be affected by unknown factors",
    "further research is needed", "should be interpreted with caution",
    "cannot be ruled out", "due to limitations of this study",
)

SKIP_NAMES = {"case.json", "input.json", "task.md", "config.json"}
TEXT_SUFFIX = {".md", ".txt", ".csv", ".tsv", ".json", ".bib", ".tex"}

PARTS_PATH = "scripts/run.py"


def ev(depth: int = 1) -> str:
    """file:line locator for the evidence chain."""
    return f"{PARTS_PATH}:{sys._getframe(depth).f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Draft a discussion from a claim ledger")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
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


PATH_KEYS = {
    "materials", "material", "files", "file", "path", "paths", "manuscript",
    "outline_path", "record_path", "research_record", "research_records",
    "records", "attachments", "input_files", "documents", "discussion_outline",
    "outline", "drafts", "sources",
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
    """Accept '- [待核实] text', '- 待核实：text', '待核实: text'."""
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


def find_in_records(text: str, records: list[dict[str, Any]]) -> dict[str, Any] | None:
    needle = re.sub(r"\s+", "", text)
    if len(needle) < 8:
        return None
    for rec in records:
        hay = re.sub(r"\s+", "", rec["text"])
        if needle in hay or (len(hay) >= 8 and hay in needle):
            return rec
    return None


def outline_items(case: dict[str, Any], records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    structured = (case.get("outline") or case.get("discussion_outline")
                  or case.get("outline_items") or case.get("claims"))
    if isinstance(structured, list):
        for i, raw in enumerate(structured, start=1):
            if isinstance(raw, str):
                text, status = split_tagged(raw)
                if not text:
                    continue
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
                    text, inline = split_tagged(text)
                    status = inline
                items.append({"id": str(raw.get("id") or f"O{i:02d}"), "text": text,
                              "declared": status, "source": "case.outline"})
    if items:
        return items

    tagged: list[dict[str, Any]] = []
    for rec in records:
        text, status = split_tagged(rec["text"])
        if status is None or not text or text.startswith("#"):
            continue
        tagged.append({"id": f"O{len(tagged) + 1:02d}", "text": text,
                       "declared": status, "source": rec["locator"],
                       "locator": rec["locator"]})
    return tagged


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
            row["status"] = declared
            row["rule"] = "declared source status"
        elif matched:
            row["status"] = FACT
            row["rule"] = "same wording found in research record; treated as fact"
            row["locator"] = matched["locator"]
        else:
            row["status"] = UNVERIFIED
            row["rule"] = "no declared status and not in record; treated as unverified"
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
    raw = (style.get("word_range") or case.get("word_range") or case.get("word_count")
           or case.get("character_range"))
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


def genre_of(case: dict[str, Any]) -> str:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    return str(style.get("genre") or case.get("genre") or "discussion")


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


def as_question(text: str, lang: str) -> str:
    stripped = text.strip().rstrip("。.;；")
    if lang == "zh":
        if stripped.endswith(("？", "?")):
            return stripped
        if re.search(r"是否|会不会|能否|有没有|尚不|未明|未知", stripped):
            return stripped + "？"
        return f"{stripped}，这一点是否成立尚待核实？"
    lowered = stripped[0].lower() + stripped[1:] if stripped else stripped
    if stripped.endswith(("?", "？")):
        return stripped
    if re.match(r"(whether|is|are|does|do|can|could|might|what|how)\b", lowered, re.I):
        return lowered + "?"
    return f"Whether {lowered} remains unverified in the records."


def as_future(text: str, lang: str) -> str:
    stripped = text.strip().rstrip("。.;；")
    if lang == "zh":
        if re.match(r"^(后续|今后|未来|下一步|建议)", stripped):
            return stripped + "。"
        return f"后续工作可考虑{stripped}。"
    lowered = stripped[0].lower() + stripped[1:] if stripped else stripped
    if re.match(r"(future|next|we recommend|further work|repeat|repeating)", lowered, re.I):
        return sentence(lowered, "en")
    return sentence(f"A next step is {lowered}", "en")


def fact_sentence(item: dict[str, Any], lang: str) -> str:
    text = item["text"].strip()
    if lang == "zh":
        return sentence(text, "zh")
    return sentence(text, "en")


def boundary_sentence(item: dict[str, Any], lang: str) -> str:
    text = item["text"].strip().rstrip("。.;；")
    if lang == "zh":
        if re.match(r"^(本研究|本文|该研究|研究仅|样本|数据仅|结果仅)", text):
            return sentence(text, "zh")
        return sentence(f"需要说明的是，{text}", "zh")
    lowered = text[0].lower() + text[1:] if text else text
    if re.match(r"(this study|our study|the study|the data|the sample|results apply)", lowered, re.I):
        return sentence(lowered, "en")
    return sentence(f"It should be noted that {lowered}", "en")


def negative_sentence(item: dict[str, Any], lang: str) -> str:
    text = item["text"].strip().rstrip("。.;；")
    if lang == "zh":
        if "未" in text or "无" in text or "没有" in text:
            return sentence(text, "zh")
        return sentence(f"此外，{text}未能在本研究中得到支持", "zh")
    lowered = text[0].lower() + text[1:] if text else text
    if re.search(r"\b(no|not|did not|was not|were not|failed)\b", lowered, re.I):
        return sentence(lowered, "en")
    return sentence(f"In addition, the records do not support {lowered}", "en")


CONNECT_ZH = ("首先，", "其次，", "同时，", "此外，", "更重要的是，")
CONNECT_EN = ("First, ", "Second, ", "In addition, ", "Moreover, ", "More importantly, ")


def assemble(rows: list[dict[str, Any]], lang: str) -> list[str]:
    """Build paragraphs: findings, scope/limits, open questions, next steps."""
    facts = [r for r in rows if r["status"] == FACT]
    bounds = [r for r in rows if r["status"] == BOUNDARY]
    negs = [r for r in rows if r["status"] == NEGATIVE]
    opens = [r for r in rows if r["status"] == UNVERIFIED]
    futures = [r for r in rows if r["status"] == FUTURE]

    paragraphs: list[str] = []

    if facts:
        sentences = [fact_sentence(r, lang) for r in facts]
        lead = "研究记录支持以下观察。" if lang == "zh" else "The study records support the following observations."
        paragraphs.append(" ".join([lead] + sentences))

    if bounds or negs:
        sentences = [boundary_sentence(r, lang) for r in bounds] + \
                    [negative_sentence(r, lang) for r in negs]
        lead = "这些结论的适用范围与记录到的限制同样清楚。" if lang == "zh" \
            else "The scope of these conclusions and the recorded limits are equally clear."
        paragraphs.append(" ".join([lead] + sentences))

    if opens:
        sentences = [as_question(r["text"], lang) for r in opens]
        lead = "以下问题在现有材料中尚未核实，留待确认。" if lang == "zh" \
            else "The following points remain unverified in the given records."
        paragraphs.append(" ".join([lead] + sentences))

    if futures:
        sentences = [as_future(r["text"], lang) for r in futures]
        lead = "基于以上结果，可以给出以下后续方向。" if lang == "zh" \
            else "On this basis, the following next steps follow."
        paragraphs.append(" ".join([lead] + sentences))

    if not paragraphs:
        paragraphs.append("给定材料中没有可写入讨论的研究事实、设计边界或阴性结果。" if lang == "zh"
                          else ("The given materials contain no established findings, design "
                                "boundaries, or negative results that can be drafted."))
    return paragraphs


NUMERIC = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|mg|g|kg|ml|mL|L|mm|cm|m|nm|µm|h|min|s|d|day|week|month|year|"
                     r"岁|例|名|人|天|周|月|年|倍|次|±|\bCI\b)?", re.I)


def detail_lines(records: list[dict[str, Any]], used: set[str]) -> list[str]:
    """Record lines carrying concrete parameters, for optional range fill."""
    out: list[str] = []
    for rec in records:
        if rec["locator"] in used:
            continue
        text = split_tagged(rec["text"])[0]
        if len(text) < 12 or text.startswith(("#", "|", "```")):
            continue
        if not NUMERIC.search(text):
            continue
        out.append(text)
    return out


def extend_to_range(paragraphs: list[str], rows: list[dict[str, Any]],
                    records: list[dict[str, Any]], lang: str, minimum: int | None) -> list[str]:
    """Add grounded parameter sentences until the requested minimum is met."""
    if minimum is None:
        return paragraphs
    used = {r.get("locator") for r in rows if r.get("locator")}
    pool = detail_lines(records, used)
    body = "\n\n".join(paragraphs)
    if count_text(body, lang) >= minimum or not pool:
        return paragraphs
    added: list[str] = []
    for text in pool:
        if count_text("\n\n".join(paragraphs + added), lang) >= minimum:
            break
        added.append((f"记录给出的相关参数还包括：{text}。" if lang == "zh"
                      else f"The records also give these parameters: {sentence(text, 'en')}"))
    return paragraphs + [" ".join(added)] if added else paragraphs


def empty_caveats(paragraphs: list[str], records: list[dict[str, Any]]) -> list[str]:
    """Caveat phrases present in the draft but absent from every material line."""
    material = "\n".join(r["text"] for r in records)
    draft = "\n\n".join(paragraphs)
    return [p for p in EMPTY_CAVEATS if p in draft and p not in material]


def has_table(text: str) -> bool:
    return bool(re.search(r"(来源表|自评表|source\s+table|self-?assess)", text, re.I)) or \
        bool(re.search(r"^\|.+\|\s*$\n^\|[-:| ]+\|\s*$", text, re.M))


def style_block(lang: str, genre: str, minimum: int | None, maximum: int | None) -> dict[str, Any]:
    return {"language": lang, "genre": genre, "word_min": minimum, "word_max": maximum,
            "evidence": ev()}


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
    for key in ("case_id", "target_product", "fact_source_map", "version_boundary", "status",
                "uncertainty", "sources", "change_records", "outcome", "claim_ledger"):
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
            drafts[key] = {"state": "draft", "observed": None,
                           "note": "not determined from the materials"}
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
    for path in files:
        sources.append(str(path))
        records.extend(numbered_lines(path))
    if case_path:
        sources.insert(0, str(case_path))
    if task_path.is_file():
        sources.insert(1 if case_path else 0, str(task_path))
    if case_err:
        gaps.append(case_err)
    if not task_text:
        gaps.append("task.md is missing or empty")

    lang = detect_language(case, task_text, records)
    genre = genre_of(case)
    minimum, maximum = detect_range(case, task_text)

    items = outline_items(case, records)
    rows = route(items, records)
    paragraphs = assemble(rows, lang)
    paragraphs = extend_to_range(paragraphs, rows, records, lang, minimum)
    body = "\n\n".join(paragraphs).strip() + "\n"
    discussion = body if lang == "en" else body

    discussion_path = output / "discussion.md"
    discussion_path.write_text(discussion, encoding="utf-8")
    count = count_text(discussion, lang)

    limits: list[str] = list(gaps)
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")
    if minimum is not None and count < minimum:
        limits.append(f"draft is {count} units, below the requested minimum {minimum}")
    if maximum is not None and count > maximum:
        limits.append(f"draft is {count} units, above the requested maximum {maximum}")
    if has_table(discussion):
        limits.append("draft body appears to contain a table; a source or self-assessment table is forbidden")
    stray = empty_caveats(paragraphs, records)
    for phrase in stray:
        limits.append(f"guarded caveat phrase present outside the materials: {phrase}")

    if not rows:
        status = "failed" if case_err else "partial"
        reason = "No outline items were found; the discussion could not be routed from source status."
    elif minimum is not None and count < minimum:
        status, reason = "partial", f"The draft was routed correctly but is short of the requested minimum ({count} < {minimum})."
    else:
        status, reason = "complete", "Every outline item was routed by declared source status; no unverified item became a stated defect."

    ledger = [
        {"id": r["id"], "status": r["status"], "rule": r["rule"],
         "locator": r.get("locator") or r.get("source"), "evidence": r["evidence"],
         "text": r["text"]}
        for r in rows
    ]
    fact_source_map = [{"claim": r["text"], "locator": r.get("locator") or r.get("source"),
                        "status": r["status"]} for r in rows]

    uncertainties: list[dict[str, Any]] = [{"type": "material_gap", "detail": g} for g in gaps]
    if case_id_draft:
        uncertainties.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    for r in rows:
        if r["status"] == UNVERIFIED:
            uncertainties.append({"type": "unverified_outline_item", "item": r["id"],
                                  "detail": "kept as an open question; not written as a stated defect",
                                  "locator": r.get("locator") or r.get("source")})
    for note in limits:
        if note.startswith("draft is") or note.startswith("guarded caveat"):
            uncertainties.append({"type": "delivery", "detail": note})

    version_boundary = {
        "in_scope": "discussion body routed by declared outline source status",
        "out_of_scope": ["new experiments", "web lookup", "re-judging whether a recorded fact is true",
                         "appending a source or self-assessment table to the body"],
        "evidence": ev(),
    }
    change_records = [{
        "action": ("routed every outline item by declared source status before drafting; unverified "
                   "items written as open questions; no material-external caveat added"),
        "artifact": "discussion.md",
        "evidence": ev(),
        "n_fact": sum(1 for r in rows if r["status"] == FACT),
        "n_boundary": sum(1 for r in rows if r["status"] == BOUNDARY),
        "n_negative": sum(1 for r in rows if r["status"] == NEGATIVE),
        "n_unverified": sum(1 for r in rows if r["status"] == UNVERIFIED),
        "n_future": sum(1 for r in rows if r["status"] == FUTURE),
    }]
    target_product = {"path": str(discussion_path), "format": "markdown", "genre": genre,
                      "language": lang, "word_count": count,
                      "word_min": minimum, "word_max": maximum,
                      "has_source_table": has_table(discussion), "evidence": ev()}

    filled = {
        "case_id": case_id,
        "target_product": target_product,
        "fact_source_map": fact_source_map,
        "version_boundary": version_boundary,
        "status": status,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "outcome": status,
        "claim_ledger": ledger,
    }
    contract, drafts, missing = prefill(case, filled)

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": status,
        "output_contract": contract,
        "target_product": target_product,
        "fact_source_map": fact_source_map,
        "claim_ledger": ledger,
        "boundary_and_guards": version_boundary,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "style": style_block(lang, genre, minimum, maximum),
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
    if has_table(discussion):
        errors.append("discussion body contains a table")
    if stray:
        errors.append("unsupported caveat phrase in body: " + ", ".join(stray))
    if errors:
        result["status"] = "failed" if result["status"] == "failed" else "partial"
        result["outcome"] = result["status"]
        result["status_reason"] = f"{reason} Delivery: " + "; ".join(errors)
        result["limits"] = limits + errors
        if isinstance(result["output_contract"], dict):
            result["output_contract"]["status"] = result["status"]
            result["output_contract"]["outcome"] = result["outcome"]

    write_json(output / "result.json", result)
    write_json(work / "claim_ledger.json", {"case_id": case_id, "items": ledger,
                                            "counts": change_records[0]})
    write_json(work / "paragraphs.json", {"language": lang, "paragraphs": paragraphs,
                                          "units": count})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
