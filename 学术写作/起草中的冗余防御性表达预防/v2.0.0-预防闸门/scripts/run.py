#!/usr/bin/env python3
"""Prevention-guard discussion drafter (v2.0.0).

Draft a discussion from research materials, then prove it clean against the
record with seven invariants (scripts/guard.py):
  F1 defect inflation, F2 unsupported caveat, F3 dropped boundary,
  F4 strength inflation, F5 number fabrication, F6 polarity reversal,
  F7 required coverage.

Reads the task and word range from case.json / input.json (its "task" field is
where official cases C01-C03 state "350—500字"), task.md, and any task
instruction file. Supports JSON evidence, Markdown evidence, outline tables,
tagged bullets and heading-scoped outlines. Also works as an --audit gate on
an existing draft.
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
    "established": FACT, "fact": FACT, "facts": FACT, "verified": FACT, "recorded": FACT,
    "finding": FACT, "findings": FACT, "reported": FACT, "observation": FACT,
    "observations": FACT, "established_fact": FACT, "confirmed": FACT, "result": FACT,
    "results": FACT, "research_fact": FACT, "研究事实": FACT, "已确认": FACT,
    "已报告": FACT, "观察": FACT, "结果": FACT, "事实": FACT, "阳性结果": FACT,
    "design_boundary": BOUNDARY, "boundary": BOUNDARY, "boundaries": BOUNDARY,
    "limitation": BOUNDARY, "limitations": BOUNDARY, "limit": BOUNDARY, "limits": BOUNDARY,
    "constraint": BOUNDARY, "constraints": BOUNDARY, "recorded_limitation": BOUNDARY,
    "scope": BOUNDARY, "design_limit": BOUNDARY, "study_boundary": BOUNDARY,
    "设计边界": BOUNDARY, "真实限制": BOUNDARY, "限制": BOUNDARY, "局限性": BOUNDARY,
    "适用范围": BOUNDARY, "研究边界": BOUNDARY, "边界": BOUNDARY,
    "negative_result": NEGATIVE, "negative": NEGATIVE, "negative_results": NEGATIVE,
    "negatives": NEGATIVE, "null_result": NEGATIVE, "null": NEGATIVE,
    "negative_finding": NEGATIVE, "阴性结果": NEGATIVE, "阴性": NEGATIVE, "零结果": NEGATIVE,
    "unverified": UNVERIFIED, "to_verify": UNVERIFIED, "to-verify": UNVERIFIED,
    "hypothesis": UNVERIFIED, "question": UNVERIFIED, "questions": UNVERIFIED,
    "pending": UNVERIFIED, "open": UNVERIFIED, "open_question": UNVERIFIED,
    "open_questions": UNVERIFIED, "unresolved": UNVERIFIED,
    "待核实": UNVERIFIED, "待核实问题": UNVERIFIED, "待核实项": UNVERIFIED,
    "假设": UNVERIFIED, "存疑": UNVERIFIED, "待确认": UNVERIFIED, "未证实": UNVERIFIED,
    "future": FUTURE, "future_work": FUTURE, "future-work": FUTURE,
    "future_works": FUTURE, "recommendation": FUTURE, "recommendations": FUTURE,
    "future_recommendation": FUTURE, "next_step": FUTURE, "next_steps": FUTURE,
    "follow_up": FUTURE, "next_work": FUTURE, "future_direction": FUTURE,
    "建议": FUTURE, "未来建议": FUTURE, "后续": FUTURE, "后续工作": FUTURE,
    "下一步": FUTURE, "展望": FUTURE, "未来": FUTURE,
}

SKIP_NAMES = {"case.json", "input.json", "task.md", "config.json",
              "task-instruction.txt", "output-requirements.md"}
TEXT_SUFFIX = {".md", ".txt", ".csv", ".tsv", ".json", ".bib", ".tex"}
MACHINE_KEYS = {"case_id", "question_id", "case_version", "task", "output_mode",
                "network", "source", "material_base", "materials", "metadata",
                "study", "title", "note", "notes", "citation", "license", "disclaimer",
                "comment", "id", "name", "date", "label"}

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


def task_text_of(case: dict[str, Any], input_dir: Path) -> str:
    """Collect task wording from case.json/input.json, task.md and any instruction file."""
    chunks: list[str] = []
    for key in ("task", "instruction", "prompt", "brief", "question"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            chunks.append(value.strip())
    for name in ("task.md", "task-instruction.txt", "instruction.md", "output-requirements.md"):
        path = input_dir / name
        if path.is_file():
            chunks.append(read_text(path).strip())
    return "\n".join(chunks)


def case_id_of(case: dict[str, Any]) -> tuple[str, bool]:
    for key in ("case_id", "caseId", "id"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip(), False
    return "unknown", True


PATH_KEYS = {"materials", "material", "files", "file", "path", "paths", "manuscript",
             "outline_path", "record_path", "research_record", "research_records",
             "records", "attachments", "input_files", "documents", "discussion_outline",
             "outline", "drafts", "sources", "evidence", "evidence_path"}


def looks_like_path(value: str) -> bool:
    if not value or "\n" in value or len(value) > 256:
        return False
    if value.startswith(("materials/", "./", "/input/", "/app/")):
        return True
    return Path(value).suffix.lower() in TEXT_SUFFIX


def walk_paths(value: Any, key: str | None = None) -> list[str]:
    out: list[str] = []
    if isinstance(value, str):
        if key == "parts":
            return out
        if (key in PATH_KEYS or looks_like_path(value)) and Path(value).name not in SKIP_NAMES:
            out.append(value)
    elif isinstance(value, list):
        for item in value:
            out.extend(walk_paths(item, key))
    elif isinstance(value, dict):
        for child_key, item in value.items():
            out.extend(walk_paths(item, str(child_key)))
    return out


def resolve(input_dir: Path, rel: str, case_path: Path | None = None) -> Path | None:
    raw = Path(rel)
    bases = [input_dir]
    if case_path is not None:
        bases.insert(0, case_path.parent)
    candidates: list[Path] = []
    for base in bases:
        candidates.append(base / rel)
        candidates.append(base / "materials" / raw.name)
        candidates.append(base / "materials" / rel)
    candidates.append(raw)
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    # Last resort: search the input tree by relative suffix.
    if not raw.is_absolute():
        for base in bases:
            if not base.is_dir():
                continue
            for path in base.rglob(raw.name):
                if path.is_file() and "_work" not in path.parts:
                    return path
    return None


def collect_materials(case: dict[str, Any], input_dir: Path,
                      case_path: Path | None = None) -> tuple[list[Path], list[str]]:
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

    for rel in walk_paths(case.get("materials")):
        add(resolve(input_dir, rel, case_path), rel)
    for base in (input_dir / "materials", input_dir, input_dir / "resources" / "materials"):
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
    text = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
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
        re.search(r"会不会|是否|能否|有没有|why\b|whether\b", text, re.I))


def _scalarise(value: Any) -> str:
    if isinstance(value, (str, int, float)):
        return str(value)
    if isinstance(value, list):
        return "、".join(_scalarise(v) for v in value if isinstance(v, (str, int, float)))
    return ""


def parse_evidence_json(path: Path) -> list[dict[str, Any]]:
    """Flatten structured JSON evidence into status-tagged text items."""
    try:
        data = json.loads(read_text(path))
    except (OSError, json.JSONDecodeError):
        return []
    items: list[dict[str, Any]] = []

    def emit(text: Any, status: str | None, locator: str) -> None:
        text = str(text).strip()
        if not text or text.startswith(("#", "|", "{", "[")):
            return
        items.append({"text": text, "declared": status, "source": locator,
                      "locator": locator})

    def walk(value: Any, inherited: str | None, locator: str) -> None:
        if isinstance(value, str):
            text, tagged = split_tagged(value)
            emit(text, tagged or inherited, locator)
        elif isinstance(value, list):
            for i, item in enumerate(value, start=1):
                walk(item, inherited, f"{locator}[{i}]")
        elif isinstance(value, dict):
            declared = norm_status(
                value.get("source_status") or value.get("status") or value.get("type")
                or value.get("kind") or value.get("category") or value.get("claim_type"))
            own = declared or inherited
            text = ""
            for key in ("text", "content", "claim", "statement", "description",
                        "finding", "summary", "point", "item", "sentence"):
                if isinstance(value.get(key), str):
                    text = value[key]
                    break
            if text:
                stripped, tagged = split_tagged(text)
                emit(stripped, tagged or own, locator)
            else:
                scalars = [(k, _scalarise(v)) for k, v in value.items()
                           if k not in MACHINE_KEYS and isinstance(v, (str, int, float, list))
                           and _scalarise(v)]
                if scalars:
                    joined = "；".join(f"{k}：{v}" for k, v in scalars)
                    emit(joined, own, locator)
            for key, child in value.items():
                key_status = norm_status(key)
                if key_status is not None:
                    walk(child, key_status, f"{locator}.{key}")
                elif key in MACHINE_KEYS or key in {"text", "content", "claim", "statement",
                                                    "description", "summary", "status",
                                                    "type", "source_status", "kind", "category"}:
                    continue
                elif isinstance(child, (list, dict)):
                    walk(child, own, f"{locator}.{key}")

    walk(data, None, path.name)
    return items


def parse_markdown_tables(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract status-tagged rows from Markdown tables in an outline/evidence file."""
    out: list[dict[str, Any]] = []
    block: list[dict[str, Any]] = []

    def flush() -> None:
        nonlocal block
        if len(block) >= 2:
            cells_list = [split_table_row(r["text"]) for r in block]
            header = cells_list[0]
            status_col = next((i for i, c in enumerate(header) if norm_status(c)), None)
            id_col = next((i for i, c in enumerate(header)
                           if re.fullmatch(r"(?:编号|序号|id|#|no\.?)", c.strip(), re.I)), None)
            sep = re.match(r"^\|[\s:|-]+\|$", block[1]["text"].strip())
            data_rows = block[2:] if sep else block[1:]
            for row, cells in zip(data_rows, cells_list[2:] if sep else cells_list[1:]):
                if all(re.match(r"^[\s:|-]+$", c) for c in cells):
                    continue
                status = None
                text_parts: list[str] = []
                for i, cell in enumerate(cells):
                    cell = cell.strip()
                    if not cell or i == id_col:
                        continue
                    mapped = norm_status(cell)
                    if mapped and (status_col == i or status is None):
                        status = mapped
                        continue
                    text_parts.append(cell)
                if not text_parts and status_col is not None and status_col < len(cells):
                    continue
                text = "；".join(text_parts).strip()
                if not text:
                    continue
                cleaned, tagged = split_tagged(text)
                out.append({"text": cleaned, "declared": tagged or status,
                            "source": row["locator"], "locator": row["locator"]})
        block = []

    for row in rows:
        if row["text"].startswith("|") and row["text"].endswith("|"):
            block.append(row)
        else:
            flush()
    flush()
    return out


def split_table_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def outline_bullets(paths: list[Path], records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Bullet lines under an outline file, inheriting status from the nearest heading."""
    out: list[dict[str, Any]] = []
    wanted = {str(p.resolve()) for p in paths}
    current: str | None = None
    for rec in records:
        if str(rec["path"].resolve()) not in wanted:
            continue
        raw = rec["text"]
        if raw.startswith("#"):
            heading = re.sub(r"^#+\s*", "", raw).strip()
            match = norm_status(heading)
            if match is None:
                for token in re.split(r"[\s/|｜:：\-—()（）]+", heading):
                    match = norm_status(token)
                    if match:
                        break
            current = match
            continue
        if raw.startswith(("|", "```", "{")):
            continue
        text, status = split_tagged(raw)
        if not text or len(text) < 4:
            continue
        out.append({"text": text, "declared": status or current,
                    "source": rec["locator"], "locator": rec["locator"]})
    return out


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    normed: list[str] = []
    for it in items:
        it["text"] = guard.clean_text(it["text"]).strip("；; ")
        key = guard.normalize(it["text"])
        if not key:
            continue
        duplicate = False
        for existing, ekey in zip(kept, normed):
            if key == ekey or (min(len(key), len(ekey)) >= 10
                               and (key in ekey or ekey in key)
                               and min(len(key), len(ekey)) / max(len(key), len(ekey)) >= 0.6):
                duplicate = True
                if it.get("declared") and not existing.get("declared"):
                    existing["declared"] = it["declared"]
                break
        if not duplicate:
            kept.append(it)
            normed.append(key)
    for i, it in enumerate(kept, start=1):
        it.setdefault("id", f"O{i:02d}")
    return kept


def outline_items(case: dict[str, Any], records: list[dict[str, Any]],
                  material_paths: list[Path] | None = None) -> list[dict[str, Any]]:
    """Locate the claim list: case.outline, then outline tables/bullets, then evidence.json, then records."""
    material_paths = material_paths or []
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
                           or raw.get("claim") or raw.get("statement") or "").strip()
                if not text:
                    continue
                status = norm_status(raw.get("source_status") or raw.get("status")
                                     or raw.get("origin") or raw.get("type"))
                if status is None:
                    text, status = split_tagged(text)
                items.append({"id": str(raw.get("id") or f"O{i:02d}"), "text": text,
                              "declared": status, "source": "case.outline"})
    if len(items) >= 2:
        return _dedupe(items)

    outline_files = [p for p in material_paths
                     if "outline" in p.name.lower() and p.suffix.lower() in {".md", ".txt"}]
    table_items: list[dict[str, Any]] = []
    for path in outline_files:
        table_items.extend(parse_markdown_tables(numbered_lines(path)))
    if len(table_items) < 2 and not outline_files:
        for path in material_paths:
            if path.suffix.lower() in {".md", ".txt"} and "outline" in path.name.lower():
                table_items.extend(parse_markdown_tables(numbered_lines(path)))
    if len(table_items) >= 2:
        return _dedupe(table_items)
    bullets = outline_bullets(outline_files, records) if outline_files else []
    if len(bullets) >= 2:
        return _dedupe(bullets)

    # No usable outline: read statuses from structured evidence.json, then tagged record lines.
    for path in material_paths:
        if path.suffix.lower() == ".json" and "outline" not in path.name.lower():
            structured_items = parse_evidence_json(path)
            if len(structured_items) >= 2:
                return _dedupe(structured_items)
    tagged: list[dict[str, Any]] = []
    for rec in records:
        text, status = split_tagged(rec["text"])
        if status is None or not text or text.startswith(("#", "|")):
            continue
        tagged.append({"text": text, "declared": status, "source": rec["locator"],
                       "locator": rec["locator"]})
    return _dedupe(tagged)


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
            # Fuzzy fallback: strong token overlap with a record claim is treated as fact.
            best, best_score = None, 0.0
            for rec in records:
                _, jaccard, contain = guard._token_overlap(rec["text"], text)
                score = max(jaccard, contain)
                if score > best_score:
                    best, best_score = rec, score
            if best is not None and best_score >= 0.62:
                row["status"], row["rule"] = FACT, "high token overlap with record"
                row["locator"] = best["locator"]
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
    match = re.search(r"(\d{2,4})\s*[–—\-~～至到]\s*(\d{2,4})", task_text)
    if match and re.search(r"(?:字|words?|词|字左右|字以内)", task_text):
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"(\d{2,4})\s+to\s+(\d{2,4})\s*words?", task_text, re.I)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"between\s+(\d{2,4})\s+and\s+(\d{2,4})\s*words?", task_text, re.I)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"(?:不超过|至多|within|at most)\s*(\d{2,4})\s*(?:字|words?)", task_text)
    if match:
        return None, int(match.group(1))
    match = re.search(r"(?:至少|不少于|at least)\s*(\d{2,4})\s*(?:字|words?)", task_text)
    if match:
        return int(match.group(1)), None
    return None, None


def count_text(text: str, lang: str) -> int:
    if lang == "zh":
        return len(re.findall(r"[\u4e00-\u9fff]", text)) + len(re.findall(r"[A-Za-z0-9]+", text))
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text))


def sentence(text: str, lang: str) -> str:
    return guard.as_sentence(text, lang)


def draft_body(rows: list[dict[str, Any]], lang: str) -> list[str]:
    facts = [r for r in rows if r["status"] == FACT]
    bounds = [r for r in rows if r["status"] == BOUNDARY]
    negs = [r for r in rows if r["status"] == NEGATIVE]
    opens = [r for r in rows if r["status"] == UNVERIFIED]
    futures = [r for r in rows if r["status"] == FUTURE]

    paragraphs: list[str] = []
    if facts:
        lead = "研究记录显示，" if lang == "zh" else "The research record reports that "
        paragraphs.append(lead + "".join(sentence(r["text"], lang) for r in facts)
                          if lang == "zh" else
                          lead + " ".join(sentence(r["text"], lang) for r in facts))
    if bounds or negs:
        lead = "在适用条件与结果边界方面，" if lang == "zh" \
            else "Regarding scope and recorded boundaries, "
        parts = [sentence(r["text"], lang) for r in bounds + negs]
        paragraphs.append(lead + "".join(parts) if lang == "zh" else lead + " ".join(parts))
    if opens:
        lead = "现有材料尚不足以回答以下问题：" if lang == "zh" \
            else "The materials do not yet resolve the following points: "
        parts = [guard.open_question(r["text"], lang) for r in opens]
        paragraphs.append(lead + "".join(parts) if lang == "zh" else lead + " ".join(parts))
    if futures:
        lead = "后续研究可以" if lang == "zh" else "Follow-up work could "
        if lang == "zh":
            items = []
            for r in futures:
                text = r["text"].strip().rstrip("。.;；")
                items.append(sentence(text if re.match(r"^(后续|今后|未来|下一步|建议|进一步)", text)
                                      else f"考虑{text}", "zh"))
            paragraphs.append(lead + "".join(items))
        else:
            items = []
            for r in futures:
                text = r["text"].strip().rstrip(".")
                text = re.sub(r"^(future work|next step|we recommend|recommendation)[:：]\s*", "",
                              text, flags=re.I)
                items.append(sentence(text[0].lower() + text[1:] if text else text, "en"))
            paragraphs.append(lead + " ".join(items))
    if not paragraphs:
        paragraphs.append("给定材料中没有可写入讨论的研究事实、设计边界或阴性结果。" if lang == "zh"
                          else "The given materials contain no draftable findings, boundaries, or negative results.")
    return paragraphs


NUMERIC = re.compile(r"\d+(?:[,.]\d+)?\s*(?:%|mg|g|kg|ml|mL|L|mm|cm|m|nm|h|min|s|d|岁|例|名|人|天|周|月|年|倍|次|±)?", re.I)


def extend_to_range(paragraphs: list[str], rows: list[dict[str, Any]],
                    records: list[dict[str, Any]], lang: str, minimum: int | None) -> list[str]:
    """Top up a short draft with grounded material lines using neutral connectives."""
    if minimum is None:
        return paragraphs
    used = {r.get("locator") for r in rows if r.get("locator")}
    used_text = guard.normalize("\n".join(paragraphs))
    pool: list[str] = []
    body_text = "\n\n".join(paragraphs)
    body_nums = guard.number_values(body_text)
    body_tokens = guard.topic_tokens(body_text)
    for rec in records:
        if rec["locator"] in used:
            continue
        if rec["path"].suffix.lower() != ".md":
            continue
        raw = rec["text"]
        if raw.startswith(("#", "|", "```", "{")):
            continue
        text = split_tagged(raw)[0]
        clean = guard.clean_text(text).strip()
        if len(clean) < 12 or guard.normalize(clean) in body_text:
            continue
        new_nums = guard.number_values(clean) - body_nums
        if not new_nums and guard.covered(clean, body_text, body_tokens, body_nums):
            continue
        if NUMERIC.search(clean):
            pool.append(clean)
    if count_text("\n\n".join(paragraphs), lang) >= minimum or not pool:
        return paragraphs
    connectives_zh = ("具体而言，", "材料还记录，", "此外，", "记录中另列出，")
    connectives_en = ("Specifically, ", "The materials also record that ", "In addition, ", "The record lists ")

    def _styled(clean: str) -> str:
        # Keep colon-led record lines readable ("Design: ..." -> "实验设计方面，...。")
        m = re.match(r"^([A-Za-z][A-Za-z /-]{1,24}):\s*(.+)$", clean)
        if not m:
            return clean
        label, rest = m.group(1).strip().lower(), m.group(2).strip()
        if lang != "zh":
            return rest[0].upper() + rest[1:] if rest else rest
        lead = {
            "design": "实验设计方面，", "culture": "培养条件方面，", "assay": "检测方法方面，",
            "sampling": "取样安排方面，", "statistics": "统计方法方面，",
            "primary result": "主要结果方面，", "cell biomass": "菌体结果方面，",
            "mechanism": "机制方面，", "yield": "产量方面，", "kinetics": "动力学方面，",
            "scale-up scope": "放大验证范围方面，", "qc": "质量控制方面，",
        }.get(label)
        return f"{lead}{rest}" if lead else rest

    styled = [_styled(c) for c in pool]
    idx = 0
    added_sentences: list[str] = []
    for text in styled:
        if count_text("\n\n".join(paragraphs + added_sentences), lang) >= minimum:
            break
        if lang == "zh":
            lead = connectives_zh[idx % len(connectives_zh)]
            added_sentences.append(f"{lead}{sentence(text, 'zh')}")
        else:
            lead = connectives_en[idx % len(connectives_en)]
            added_sentences.append(f"{lead}{sentence(text, 'en')}")
        idx += 1
    if not added_sentences:
        return paragraphs
    chunk = "".join(added_sentences) if lang == "zh" else " ".join(added_sentences)
    return paragraphs + [chunk]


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
    task_text = task_text_of(case, input_dir)
    case_id, case_id_draft = case_id_of(case)

    files, gaps = collect_materials(case, input_dir, case_path)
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
    task_path = input_dir / "task.md"
    if task_path.is_file():
        sources.insert(1 if case_path else 0, str(task_path))
    if case_err:
        gaps.append(case_err)
    if not task_text.strip():
        gaps.append("task text is missing or empty")

    lang = detect_language(case, task_text, records)
    minimum, maximum = detect_range(case, task_text)
    materials_text = "\n".join(materials_chunks)

    raw_items = outline_items(case, records, files)
    rows = route(raw_items, records)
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
                                     boundary_texts, negative_texts, record_texts, lang,
                                     task_text=task_text)
    ok = guard.passed(findings)

    discussion_path = output / "discussion.md"
    discussion_path.write_text(repaired, encoding="utf-8")
    count = count_text(repaired, lang)

    codes = ("F1", "F2", "F3", "F4", "F5", "F6", "F7")
    report = {
        "passed": ok,
        "regenerated": regenerated,
        "findings": findings,
        "counts": {c: sum(1 for f in findings if f["code"] == c) for c in codes},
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
    elif maximum is not None and count > maximum:
        status, reason = "partial", f"Audit passed but the draft exceeds the maximum ({count} > {maximum})."
    else:
        status = "complete"
        reason = ("Audit passed: no defect inflation, unsupported caveat, dropped boundary, "
                  "strength inflation, number fabrication, polarity reversal, or missing coverage.")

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
        "action": "drafted, then audited the body against the records and repaired findings in place",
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
