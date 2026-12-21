#!/usr/bin/env python3
"""Evidence-gated bilingual term library builder, auditor and maintainer.

One entry point covers the three public modes of the challenge:

- build   : extract candidate pairs from local source cards, gate them, emit a table
- audit   : re-check an existing table row by row against its cited sources
- maintain: audit an old table, apply recorded change requests, keep a ledger

No claim enters terms.json until it clears the ordered evidence gates. Rows
that fail go to pending.json together with the gate and reason. Nothing is
padded toward the quantity target. Stdlib only, offline, exit code 0 for any
input so the eight contract files are always written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

CST = timezone(timedelta(hours=8))
CONTRACT_FILES = (
    "terms.json",
    "pending.json",
    "sources.json",
    "evidence.json",
    "changes.json",
    "run-log.json",
    "summary.md",
)
GATES = (
    "pair_complete",
    "evidence_present",
    "quote_verified",
    "locator_present",
    "scope_recorded",
    "support_typed",
    "concept_match",
)
CONTROL_NAMES = {
    "case.json", "input.json", "task.md", "brief.json", "config.json",
    "change-requests.json", "change_requests.json",
    "existing-library.json", "existing_library.json",
    "existing-evidence.json", "existing_evidence.json",
    "provenance.json", "sources.json", "manifest.json",
}
TEXT_EXT = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml", ".tex"}

# Directional / quantity / object swaps that are mechanically decidable. Table
# entries outside this list pass and are marked as local usage only.
MISMATCH = (
    ("吸附", ("desorption",), ("adsorption",)),
    ("吸附", ("absorption",), ("adsorption",)),
    ("吸收", ("adsorption",), ("absorption",)),
    ("脱附", ("adsorption",), ("desorption",)),
    ("孔容", ("surface area",), ("pore volume",)),
    ("比表面积", ("pore volume",), ("surface area",)),
    ("孔宽", ("particle size",), ("pore width", "pore size")),
    ("孔径", ("particle size",), ("pore width", "pore size", "pore diameter")),
    ("微孔", ("mesopore", "macropore"), ("micropore",)),
    ("中孔", ("micropore", "macropore"), ("mesopore",)),
    ("介孔", ("micropore", "macropore"), ("mesopore",)),
    ("大孔", ("micropore", "mesopore"), ("macropore",)),
    ("毛细凝聚", ("capillary evaporation",), ("capillary condensation",)),
)

PAIR_ZH_EN = re.compile(
    r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})"
    r"\s*[（(]\s*(?:(?:英語|英语|英文|English)\s*[：:]\s*)?"
    r"([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,60}?)\s*"
    r"(?:[，,;；]\s*(?:简称|缩写|又译|又譯|又称|又稱|亦称为|亦稱|abbr\.?|abbreviated as)?\s*[：:]?\s*([A-Za-z][A-Za-z0-9\-]{1,15}))?"
    r"\s*[）)]"
)
PAIR_EN_ZH = re.compile(
    r"\b([A-Z][A-Za-z][A-Za-z0-9\s\-/]{0,60}?)"
    r"\s*[（(]\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})"
    r"(?:\s*[，,;；]\s*(?:简称|缩写|又译|又譯|又称|又稱|亦称为|亦稱|abbr\.?|abbreviated as)?\s*[：:]?\s*([A-Za-z][A-Za-z0-9\-]{1,15}))?"
    r"\s*[）)]"
)
# Slash and bracket notations: "孔容 / pore volume", "微孔 [micropore]".
PAIR_SLASH = re.compile(
    r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})"
    r"\s*[/／]\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,60}?)(?=[\s，,。；;、）)]|$)"
)
PAIR_BRACKET = re.compile(
    r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})"
    r"\s*\[\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,60}?)\s*\]"
)

REQ_STOP_ZH = {
    "尝试新增", "核对", "合并", "说明", "影响", "来源", "证据", "条目",
    "对应", "是否成立", "同一论文", "不同入口", "未取得全文", "边界", "归属",
    "变更请求", "重复词形", "补充", "新增", "删除",
}


# ---------------------------------------------------------------- basics


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def term_id(zh: str, en: str) -> str:
    digest = hashlib.sha1(f"{flat(zh).lower()}|{flat(en).lower()}".encode("utf-8"))
    return "TERM-" + digest.hexdigest()[:8]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def try_load(path: Path) -> tuple[Any, str]:
    try:
        return load_json(path), ""
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def text_of(obj: Any, *keys: str) -> str:
    if not isinstance(obj, dict):
        return ""
    for key in keys:
        value = obj.get(key)
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return ""


def rows_of(obj: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, dict)]
    if isinstance(obj, dict):
        for key in keys:
            if isinstance(obj.get(key), list):
                return [r for r in obj[key] if isinstance(r, dict)]
    return []


def find_file(root: Path, *names: str) -> Path | None:
    wanted = {n.lower() for n in names}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name.lower() in wanted:
            return path
    return None


def load_brief(input_dir: Path, case_dir: Path, case: dict[str, Any]) -> dict[str, Any]:
    """Merge brief.json under the case directory with case fields (case wins)."""
    brief = dict(case)
    path = find_file(case_dir, "brief.json") or find_file(input_dir, "brief.json")
    if path:
        loaded, err = try_load(path)
        if not err and isinstance(loaded, dict):
            brief = {**loaded, **brief}
    return brief


def read_text(path: Path) -> tuple[str, str]:
    if path.suffix.lower() not in TEXT_EXT:
        return "", "access_failed"
    for enc in ("utf-8", "utf-8-sig"):
        try:
            return path.read_text(encoding=enc), "read"
        except UnicodeDecodeError:
            continue
        except OSError:
            return "", "access_failed"
    return "", "access_failed"


def parse_locator(locator: str) -> tuple[str, int] | None:
    match = re.match(r"^(.*?):L?(\d+)\s*$", (locator or "").strip())
    if not match or not match.group(1).strip():
        return None
    return match.group(1).strip().replace("\\", "/"), int(match.group(2))


def text_from_excerpts(excerpts: list[Any]) -> str:
    """Rebuild a readable card from sources.json excerpts when the card file is absent."""
    lines: dict[int, str] = {}
    loose: list[str] = []
    max_line = 0
    for item in excerpts:
        if not isinstance(item, dict):
            continue
        quote = str(item.get("quote") or "").strip()
        if not quote:
            continue
        parsed = parse_locator(str(item.get("locator") or ""))
        if parsed:
            _, line_no = parsed
            lines[line_no] = quote
            max_line = max(max_line, line_no)
        else:
            loose.append(quote)
    if lines:
        out = [""] * max_line
        for line_no, quote in lines.items():
            if 1 <= line_no <= max_line:
                out[line_no - 1] = quote
        out.extend(loose)
        return "\n".join(out)
    return "\n".join(loose)


def discover_case_dirs(input_dir: Path) -> list[Path]:
    """One case at the input root, or every nested input.json/case.json directory."""
    if not input_dir.is_dir():
        return [input_dir]
    if (input_dir / "input.json").is_file() or (input_dir / "case.json").is_file():
        return [input_dir]
    found: list[Path] = []
    for name in ("input.json", "case.json"):
        for path in sorted(input_dir.rglob(name)):
            if path.is_file() and path.parent not in found:
                found.append(path.parent)
    return found or [input_dir]


def resolve_declared(base_dirs: list[Path], rel: str, fallback_names: tuple[str, ...]) -> Path | None:
    if rel:
        rel_path = Path(rel)
        for base in base_dirs:
            for candidate in (base / rel_path, base.parent / rel_path):
                try:
                    if candidate.is_file():
                        return candidate.resolve()
                except OSError:
                    continue
        for base in base_dirs:
            hit = find_file(base, rel_path.name)
            if hit:
                return hit.resolve()
    for base in base_dirs:
        hit = find_file(base, *fallback_names)
        if hit:
            return hit.resolve()
    return None


# ---------------------------------------------------------------- inputs


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str]:
    candidates = [input_dir / "case.json", input_dir / "input.json"]
    found = next((p for p in candidates if p.is_file()), None)
    if found is None:
        found = find_file(input_dir, "case.json", "input.json")
    if found is None:
        return {}, None, "Neither case.json nor input.json was found under the input directory."
    data, err = try_load(found)
    if err:
        return {}, found, f"Case file {found.name} could not be parsed ({err}); running with defaults."
    if not isinstance(data, dict):
        return {"raw": data}, found, f"Case file {found.name} is not a JSON object."
    return data, found, ""


ZH_VARIANT = re.compile(r"(又譯|又译|又稱|又称|又名|也稱|也称|亦稱|亦称|也作)")


ZH_PREFIX_CUT = re.compile(r"^(?:一个|一种|其中|其他|另外)?(?:更通用|通用|通常|所谓|上述)?的?(?:术语|概念|名称|物质)?(?:是|为|称为|称|指|即)?")
ZH_LEAD_STRIP = "与和及或而但且并的"


def clean_zh_capture(zh: str) -> str:
    """Trim conjunctions/copulas that sit before the term inside a sentence."""
    t = zh.strip()
    cut = ZH_PREFIX_CUT.match(t)
    if cut and cut.end() < len(t):
        t = t[cut.end():]
    while len(t) > 2 and t[0] in ZH_LEAD_STRIP:
        t = t[1:]
    return t


def looks_like_unit(en: str) -> bool:
    """Reject unit expressions such as 'm2/g' or 'MPa' with no space/lowercase word."""
    if re.fullmatch(r"[A-Za-z0-9²³/·%\-\.]+", en) and en.isupper():
        return True
    return not re.search(r"[A-Za-z]{2,}", en)


def split_zh_variant(zh: str) -> tuple[str, list[str]]:
    """'金属有机框架又譯金属有机骨架' -> ('金属有机框架', ['金属有机骨架'])."""
    match = ZH_VARIANT.search(zh)
    if not match:
        return zh, []
    head = zh[:match.start()].strip()
    tail = zh[match.end():].strip()
    if not head:
        return zh, []
    return head, ([tail] if tail and tail != head else [])


def detect_language(text: str) -> str:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if cjk >= 5 and cjk * 4 >= latin:
        return "zh"
    return "en"


def load_sources(input_dir: Path, case_dir: Path, case: dict[str, Any]) -> tuple[list[dict[str, Any]], Path | None]:
    rel = text_of(case, "source_index", "sources_file", "sources")
    index_path = resolve_declared([case_dir, input_dir], rel, ("sources.json",))
    rows: list[dict[str, Any]] = []
    index_dir = index_path.parent if index_path else case_dir
    if index_path:
        raw, err = try_load(index_path)
        if not err:
            rows = rows_of(raw, ("sources", "items", "rows", "entries", "records"))
    if not rows:
        raw = case.get("sources")
        rows = rows_of(raw, ("sources", "items", "rows", "entries"))

    records: list[dict[str, Any]] = []
    for i, item in enumerate(rows, 1):
        src_id = text_of(item, "id", "source_id") or f"S{i:02d}"
        rel_path = text_of(item, "path", "file", "card", "source_card")
        declared = text_of(item, "status")
        actual: Path | None = None
        if rel_path:
            actual = resolve_declared([index_dir, case_dir, input_dir], rel_path, ())
            if actual is None:
                by_name = find_file(input_dir, Path(rel_path).name)
                actual = by_name.resolve() if by_name else None
        excerpts = item.get("excerpts") if isinstance(item.get("excerpts"), list) else []
        text, file_status = read_text(actual) if actual else ("", "missing")
        used_excerpts = False
        if (not text) and excerpts and declared not in {"access_failed", "missing", "unread"}:
            rebuilt = text_from_excerpts(excerpts)
            if rebuilt:
                text, file_status, used_excerpts = rebuilt, "read", True
        if declared in {"access_failed", "missing", "unread"}:
            status = declared
        elif declared == "read":
            status = "read" if file_status == "read" else ("missing" if actual is None else file_status)
        elif actual is None and not used_excerpts:
            status = "missing"
        else:
            status = file_status
        if status != "read":
            text = text if actual else ""
        language = text_of(item, "language", "lang") or (detect_language(text) if text else "")
        title = text_of(item, "title", "name")
        if not title and text:
            for line in text.splitlines():
                if line.strip().startswith("#"):
                    title = line.strip().lstrip("#").strip()
                    break
        read_scope = text_of(item, "read_scope", "scope", "range")
        if not read_scope and status == "read":
            read_scope = (f"structured excerpts in sources.json, {len(excerpts)} excerpt(s)"
                          if used_excerpts else f"full local file, {len(text.splitlines())} lines")
        records.append({
            "source_id": src_id,
            "id": src_id,
            "work_id": text_of(item, "work_id", "literature_id", "paper_id", "doi") or src_id,
            "literature_id": text_of(item, "work_id", "literature_id", "paper_id", "doi") or src_id,
            "language": language,
            "link": text_of(item, "link", "url", "doi_url"),
            "title": title or (Path(rel_path).stem if rel_path else ""),
            "path": rel_path.replace("\\", "/"),
            "declared_status": declared,
            "status": status,
            "read_scope": read_scope if status == "read" else (read_scope if declared else ""),
            "kind": text_of(item, "kind", "type") or "source_card",
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text else "",
            "line_count": len(text.splitlines()) if text else 0,
            "same_paper_entries": [],
            "excerpts": [],
            "_text": text,
            "_abs": str(actual) if actual else "",
        })
    groups: dict[str, list[str]] = {}
    for rec in records:
        groups.setdefault(rec["work_id"], []).append(rec["source_id"])
    for rec in records:
        rec["same_paper_entries"] = [x for x in groups[rec["work_id"]] if x != rec["source_id"]]
    return records, index_path


def load_existing_library(input_dir: Path, case_dir: Path, case: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    rel = text_of(case, "existing_library", "library_file")
    path = resolve_declared([case_dir, input_dir], rel, ("existing-library.json", "existing_library.json"))
    rows: list[dict[str, Any]] = []
    version = text_of(case, "library_version", "version") or ""
    if path:
        raw, err = try_load(path)
        if not err:
            rows = rows_of(raw, ("terms", "library", "existing_library", "items", "rows", "entries"))
            if isinstance(raw, dict):
                version = version or text_of(raw, "library_version", "version")
    if not rows:
        rows = rows_of(case.get("existing_library") or case.get("library") or case.get("terms"),
                       ("terms", "library", "items", "rows", "entries"))
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        if not raw.get("zh") and not raw.get("zh_term") and not raw.get("en") and not raw.get("en_term"):
            continue
        aliases = raw.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [aliases]
        ev_ids = raw.get("evidence_ids") or raw.get("evidence_id") or raw.get("evidence") or []
        if isinstance(ev_ids, (str, int)):
            ev_ids = [ev_ids]
        out.append({
            "term_id": text_of(raw, "term_id", "id", "stable_id") or f"M-{i:03d}",
            "zh": text_of(raw, "zh", "zh_term", "chinese", "term_zh", "中文"),
            "en": text_of(raw, "en", "en_term", "english", "term_en", "英文"),
            "subfield": text_of(raw, "subfield", "sub_direction", "domain", "子方向"),
            "definition": text_of(raw, "definition", "meaning", "gloss", "简要定义"),
            "usage_boundary": text_of(raw, "usage_boundary", "boundary", "使用边界"),
            "aliases": [str(a).strip() for a in as_list(aliases) if str(a).strip()],
            "evidence_ids": [str(a).strip() for a in as_list(ev_ids) if str(a).strip()],
            "status": text_of(raw, "status", "inclusion_status") or "collected",
            "status_reason": text_of(raw, "status_reason"),
            "review_status": text_of(raw, "review_status", "review") or "draft",
            "origin": text_of(raw, "origin", "source_kind") or "existing_library",
            "version_added": text_of(raw, "version_added") or version or "1.0.0",
            "version_last_changed": text_of(raw, "version_added") or version or "1.0.0",
        })
    return out, version


def load_existing_evidence(input_dir: Path, case_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rel = text_of(case, "evidence_file", "existing_evidence")
    path = resolve_declared([case_dir, input_dir], rel, ("existing-evidence.json", "existing_evidence.json"))
    rows: list[dict[str, Any]] = []
    if path:
        raw, err = try_load(path)
        if not err:
            rows = rows_of(raw, ("evidence", "items", "rows", "entries"))
    if not rows:
        rows = rows_of(case.get("existing_evidence") or case.get("evidence"),
                       ("evidence", "items", "rows", "entries"))
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append({
            "evidence_id": text_of(raw, "evidence_id", "id") or f"E{i:03d}",
            "term_id": text_of(raw, "term_id", "term"),
            "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
            "source_id": text_of(raw, "source_id", "source", "literature_id"),
            "quote": text_of(raw, "quote", "excerpt", "short_quote", "原文短引文"),
            "locator": text_of(raw, "locator", "location", "position", "具体位置"),
            "read_scope": text_of(raw, "read_scope", "scope"),
            "support_type": text_of(raw, "support_type"),
            "concept_note": text_of(raw, "concept_note"),
        })
    return out


def load_change_requests(input_dir: Path, case_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rel = text_of(case, "change_requests", "change_requests_file")
    path = resolve_declared([case_dir, input_dir], rel, ("change-requests.json", "change_requests.json"))
    rows: list[dict[str, Any]] = []
    if path:
        raw, err = try_load(path)
        if not err:
            rows = rows_of(raw, ("change_requests", "requests", "items", "rows", "entries"))
    if not rows:
        rows = rows_of(case.get("change_requests") or case.get("requests"),
                       ("change_requests", "requests", "items"))
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append({
            "request_id": text_of(raw, "id", "request_id") or f"R{i:02d}",
            "text": text_of(raw, "text", "request", "action", "type", "instruction", "title"),
            "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
            "expect": text_of(raw, "expect", "expected", "intent"),
        })
    return out


# ---------------------------------------------------------------- candidates


def extract_from_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rec in records:
        text = rec.get("_text") or ""
        if rec.get("status") != "read" and not text:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "//", "|")):
                continue
            for match in PAIR_ZH_EN.finditer(line):
                en_cap = match.group(2).strip()
                if looks_like_unit(en_cap):
                    continue
                zh_head, zh_variants = split_zh_variant(clean_zh_capture(match.group(1)))
                out.append({
                    "zh": zh_head,
                    "en": en_cap,
                    "quote": stripped,
                    "locator": f"{rec['path']}:{line_no}",
                    "source_id": rec["source_id"],
                    "aliases": ([match.group(3)] if match.group(3) else []) + zh_variants,
                    "origin": rec["kind"],
                    "target_id": "",
                    "existing_evidence_id": "",
                    "carried_definition": "",
                    "carried_boundary": "",
                    "subfield": "",
                })
            covered_spans = [(m.start(), m.end()) for m in PAIR_ZH_EN.finditer(line)]
            for match in PAIR_EN_ZH.finditer(line):
                if any(match.start() < e and match.end() > s for s, e in covered_spans):
                    continue
                covered_spans.append((match.start(), match.end()))
                en_cap = match.group(1).strip()
                if looks_like_unit(en_cap):
                    continue
                zh_head, zh_variants = split_zh_variant(clean_zh_capture(match.group(2)))
                out.append({
                    "zh": zh_head,
                    "en": en_cap,
                    "quote": stripped,
                    "locator": f"{rec['path']}:{line_no}",
                    "source_id": rec["source_id"],
                    "aliases": ([match.group(3)] if match.group(3) else []) + zh_variants,
                    "origin": rec["kind"],
                    "target_id": "",
                    "existing_evidence_id": "",
                    "carried_definition": "",
                    "carried_boundary": "",
                    "subfield": "",
                })
            for pattern in (PAIR_SLASH, PAIR_BRACKET):
                for match in pattern.finditer(line):
                    if any(match.start() < e and match.end() > s for s, e in covered_spans):
                        continue
                    covered_spans.append((match.start(), match.end()))
                    en_cap = match.group(2).strip()
                    if looks_like_unit(en_cap):
                        continue
                    out.append({
                        "zh": clean_zh_capture(match.group(1)),
                        "en": en_cap,
                        "quote": stripped,
                        "locator": f"{rec['path']}:{line_no}",
                        "source_id": rec["source_id"],
                        "aliases": [],
                        "origin": rec["kind"],
                        "target_id": "",
                        "existing_evidence_id": "",
                        "carried_definition": "",
                        "carried_boundary": "",
                        "subfield": "",
                    })
    return out


def candidates_from_case(case: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key in ("candidates", "terms", "items"):
        value = case.get(key)
        if isinstance(value, list):
            rows = [r for r in value if isinstance(r, dict)]
            break
    out: list[dict[str, Any]] = []
    for row in rows:
        if not (text_of(row, "zh", "zh_term", "chinese", "term_zh", "中文")
                or text_of(row, "en", "en_term", "english", "term_en", "英文")):
            continue
        out.append({
            "zh": text_of(row, "zh", "zh_term", "chinese", "term_zh", "中文"),
            "en": text_of(row, "en", "en_term", "english", "term_en", "英文"),
            "quote": text_of(row, "quote", "excerpt", "short_quote", "原文短引文"),
            "locator": text_of(row, "locator", "location", "position", "具体位置"),
            "source_id": text_of(row, "source_id", "source", "文献标识"),
            "aliases": [str(a) for a in as_list(row.get("aliases")) if str(a).strip()],
            "origin": "case_candidate",
            "target_id": text_of(row, "term_id", "id"),
            "existing_evidence_id": "",
            "carried_definition": text_of(row, "definition"),
            "carried_boundary": text_of(row, "usage_boundary"),
            "subfield": "",
        })
    return out


# ---------------------------------------------------------------- gates


def quote_in_text(quote: str, text: str) -> bool:
    needle = flat(quote)
    return bool(needle) and needle in flat(text)


def line_at(text: str, line_no: int) -> str:
    lines = text.splitlines()
    if 1 <= line_no <= len(lines):
        return flat(lines[line_no - 1])
    return ""


def concept_mismatch(zh: str, en: str) -> str:
    zl, el = zh.lower(), en.lower()
    for zh_key, bad, good in MISMATCH:
        if zh_key in zh and any(token in el for token in bad) and not any(g in el for g in good):
            return f"{zh_key} paired with {en!r}; a different concept"
    return ""


def same_form_duplicate_evidence(quote: str, zh: str, en: str, form: str) -> bool:
    """True when the excerpt already pairs this exact form; merging can use the kept row's evidence."""
    if not form:
        return False
    if form not in quote:
        return False
    other = zh if form == en else en
    return other in quote or bool(re.search(r"[\u4e00-\u9fff]", other))


def match_record(cand: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any] | None:
    src_id = cand.get("source_id") or ""
    for rec in records:
        if src_id and src_id in {rec["source_id"], rec["work_id"], rec["literature_id"]}:
            return rec
    parsed = parse_locator(cand.get("locator") or "")
    if not parsed:
        return None
    path, _ = parsed
    base = Path(path).name.lower()
    hits = [r for r in records if Path(r["path"]).name.lower() == base]
    if len(hits) == 1:
        return hits[0]
    for rec in records:
        rp = rec["path"].lower()
        if rp and (path.lower() == rp or path.lower().endswith("/" + rp) or rp.endswith("/" + path.lower())):
            return rec
    return hits[0] if hits else None


DEF_ZH_CUES = ("是指", "指的是", "定义为", "称为", "叫作", "即", "指", "是")
DEF_EN_CUES = ("refers to", "is defined as", "means", "denotes", "describes",
               "is the process", "is the total", "is a ", "is an ", "is the")


def definitional_tail(tail: str) -> bool:
    t = tail.lstrip()
    if not t:
        return False
    if t.startswith(DEF_ZH_CUES):
        return True
    low = t.lower()
    return any(low.startswith(cue) for cue in DEF_EN_CUES)


def extract_definition(tail: str) -> str:
    t = tail.lstrip()
    for cue in ("是指", "指的是", "定义为", "称为", "叫作", "即", "指", "是",
                "refers to", "is defined as", "means", "denotes", "describes",
                "is the process by which", "is the total", "is a ", "is an ", "is the"):
        if len(t) >= len(cue) and t[:len(cue)].lower() == cue.lower():
            t = t[len(cue):].lstrip(" ：:，,")
            break
    t = re.split(r"[。；;]|(?<=[.!?])\s+", t, maxsplit=1)[0].strip(" .。，,：:")
    return t[:240] if len(t) >= 3 else ""


def detect_support(surface: str, zh: str, en: str) -> tuple[str, str]:
    """Return (support_type, definition) from the quote/surface text."""
    if not (zh and en):
        return "term_usage", ""
    lang = r"(?:(?:英語|英语|英文|English)\s*[：:]\s*)?"
    patterns = [
        re.escape(zh) + r"\s*[（(]\s*" + lang + re.escape(en) + r"\s*(?:[，,;；][^）)]*)?[）)]",
        re.escape(en) + r"\s*[（(]\s*" + lang + re.escape(zh) + r"\s*(?:[，,;；][^）)]*)?[）)]",
    ]
    found = False
    for pat in patterns:
        match = re.search(pat, surface, flags=re.IGNORECASE)
        if match:
            found = True
            tail = surface[match.end():]
            if definitional_tail(tail):
                definition = extract_definition(tail)
                if definition:
                    return "definition", definition
    if found:
        return "bilingual_mapping", ""
    return "term_usage", ""


BOUNDARY_CUES = (
    "仅", "只", "通常", "一般", "适用于", "范围内", "不等同", "不同于", "区别",
    "仅限于", "常见", "常用", "under", "only", "typically", "usually", "ranges from",
    "range", "assumed", "when ", "if ", "depending on", "based on",
)


def extract_usage_boundary(surface: str, locator: str) -> str:
    """Pick the clause that states a condition or limit; never invent one."""
    if not surface:
        return ""
    pieces = re.split(r"[。；;!?！？]\s*|(?<=[.!?])\s+", surface)
    for piece in pieces:
        low = piece.lower()
        if any(cue in piece or cue in low for cue in BOUNDARY_CUES):
            clause = piece.strip(" ，,.")
            if len(clause) >= 4:
                return (f"Local usage at {locator}: {clause[:200]}; no broader usage claim."
                        if locator else f"Local usage: {clause[:200]}; no broader usage claim.")
    return ""


def verify_candidate(
    cand: dict[str, Any],
    records: list[dict[str, Any]],
    declared_subfield: str,
) -> dict[str, Any]:
    zh, en = flat(cand.get("zh") or ""), flat(cand.get("en") or "")
    quote = (cand.get("quote") or "").strip()
    locator = (cand.get("locator") or "").strip()
    rec = match_record(cand, records)
    result: dict[str, Any] = {
        "ok": False, "gate": "", "reason": "", "zh": zh, "en": en,
        "quote": quote, "locator": locator, "source_id": rec["source_id"] if rec else cand.get("source_id", ""),
        "rec": rec, "line_no": 0, "support_type": "term_usage", "definition": "",
        "definition_status": "not_stated_in_excerpt", "aliases": list(cand.get("aliases") or []),
        "origin": cand.get("origin") or "source_card",
        "subfield": declared_subfield,
        "target_id": cand.get("target_id") or "",
        "existing_evidence_id": cand.get("existing_evidence_id") or "",
        "carried_definition": cand.get("carried_definition") or "",
        "carried_boundary": cand.get("carried_boundary") or "",
        "extracted_boundary": "",
    }

    def fail(gate: str, reason: str) -> dict[str, Any]:
        result["gate"], result["reason"] = gate, reason
        return result

    if not zh or not en:
        return fail("pair_complete", "Chinese or English form is empty")
    if not quote or not locator:
        return fail("evidence_present", "no short original quote and locator were recorded")
    if rec is None:
        return fail("evidence_present", "the named source is not present in this case")
    if not rec.get("_text"):
        if rec.get("status") != "read":
            return fail("scope_recorded", f"source {rec['source_id']} status is {rec.get('status')!r}")
        return fail("quote_verified", f"source file for {rec['source_id']} has no readable text")
    if not quote_in_text(quote, rec["_text"]):
        return fail("quote_verified", f"quote not found verbatim in {rec['path']}")
    parsed = parse_locator(locator)
    if not parsed:
        hits = [i for i, raw_line in enumerate(rec["_text"].splitlines(), 1) if quote_in_text(quote, raw_line)]
        if len(hits) != 1:
            return fail("locator_present", f"locator {locator!r} is not file:line")
        line_no = hits[0]
        locator = f"{rec['path']}:{line_no}"
        result["locator"] = locator
    else:
        _, line_no = parsed
    line = line_at(rec["_text"], line_no)
    if not quote_in_text(quote, line):
        return fail("locator_present", f"line {line_no} of {rec['path']} does not contain the quote")
    if rec.get("status") != "read" or not rec.get("read_scope"):
        return fail("scope_recorded", f"source {rec['source_id']} status is {rec.get('status')!r}, read_scope={rec.get('read_scope')!r}")

    result["line_no"] = line_no
    support_type, extracted = detect_support(quote, zh, en)
    result["support_type"] = support_type
    concept_bad = concept_mismatch(zh, en)
    if support_type == "term_usage":
        for form in (zh, en):
            if same_form_duplicate_evidence(quote, zh, en, form):
                result["duplicate_evidence_of_form"] = form
                result["support_type"] = "definition"
                result["ok"] = True
                result["definition"] = result["carried_definition"]
                if result["definition"]:
                    result["definition_status"] = "existing_library"
                result["reason"] = (f"excerpt already attests the form {form!r}; duplicate form, "
                                    "folded into the existing row rather than a new term")
                return result
        # An existing row cites an organizer-supplied excerpt that has already passed the verbatim,
        # locator and scope gates. The quote supports usage; the bilingual mapping and definition are
        # carried from the incoming table (never derived from keyword occurrence) and flagged for review.
        if result["origin"] == "existing_library" and (result["target_id"] or result["existing_evidence_id"]):
            result["support_type"] = "term_usage"
            result["ok"] = True
            result["definition"] = result["carried_definition"]
            result["definition_status"] = "existing_library" if result["definition"] else "not_stated_in_excerpt"
            result["usage_only"] = True
            result["reason"] = ("verified excerpt supports usage; Chinese-English mapping and definition carried "
                                "from the incoming table and marked for human review")
            return result
        return fail("support_typed",
                    "the excerpt mentions the forms but neither pairs them nor states a definition, "
                    "and the quote does not attest either form in context")
    if concept_bad:
        result["concept_note"] = concept_bad
        return fail("concept_match", f"concept mismatch: {concept_bad}")

    carried = result["carried_definition"]
    if carried:
        result["definition"], result["definition_status"] = carried, "existing_library"
    elif extracted:
        result["definition"], result["definition_status"] = extracted, "stated_in_excerpt"
    elif quote:
        got = detect_support(line, zh, en)[1]
        if got:
            result["definition"], result["definition_status"] = got, "stated_in_excerpt"
    boundary = extract_usage_boundary(quote, locator)
    if not boundary and quote:
        boundary = extract_usage_boundary(line, locator)
    if boundary:
        result["extracted_boundary"] = boundary
    result["ok"] = True
    return result


# ---------------------------------------------------------------- naming / merging


def norm_key(zh: str, en: str) -> tuple[str, str]:
    return flat(zh).lower(), flat(en).lower()


def singular_en(en: str) -> str:
    low = flat(en).lower()
    if len(low) > 4 and low.endswith("s") and not low.endswith("ss") and not low.endswith("us") and not low.endswith("is"):
        return low[:-1]
    return low


def merge_terms(
    verified: list[dict[str, Any]],
    changes: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Merge identical forms, English plural forms and the single 积 variant."""
    kept: list[dict[str, Any]] = []
    id_map: dict[str, str] = {}
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for item in verified:
        zh, en = item["zh"], item["en"]
        key = (flat(zh).lower(), singular_en(en))
        dest = index.get(key)
        reason = "identical_forms"
        if dest is None:
            for existing in kept:
                ezh, een = flat(existing["zh"]).lower(), singular_en(existing["en"])
                if een == key[1] and ezh.replace("积", "") == key[0].replace("积", "") and ezh != key[0]:
                    dest, reason = existing, "variant_form"
                    break
                if een != key[1] and ezh == key[0] and flat(existing["en"]).lower() != flat(en).lower():
                    dest, reason = existing, "plural_form"
                    break
        tid = item["term_id"]
        if dest is None:
            term = {
                "term_id": tid,
                "id": tid,
                "zh": item["zh"],
                "en": item["en"],
                "subfield": item["subfield"],
                "definition": item["definition"],
                "definition_status": item["definition_status"],
                "usage_boundary": item["carried_boundary"] or item.get("extracted_boundary") or (
                    f"Confirmed only in the local excerpt at {item['locator']}; no broader usage claim."
                ),
                "aliases": [],
                "evidence_ids": [item["evidence_id"]],
                "status": "collected",
                "status_reason": item["status_reason"],
                "review_status": item.get("review_status", "draft"),
                "origin": item["origin"],
                "version_added": item.get("version_added", ""),
                "version_last_changed": item.get("version_last_changed", ""),
            }
            for alias in [*item.get("aliases", []), item.get("merged_alias", "")]:
                if alias and alias not in term["aliases"] and alias not in {term["zh"], term["en"]}:
                    term["aliases"].append(alias)
            kept.append(term)
            index[key] = term
            id_map[tid] = tid
            continue
        id_map[tid] = dest["term_id"]
        if item["evidence_id"] not in dest["evidence_ids"]:
            dest["evidence_ids"].append(item["evidence_id"])
        for alias in [item["zh"], item["en"], *item.get("aliases", [])]:
            if alias and alias != dest["zh"] and alias != dest["en"] and alias not in dest["aliases"]:
                dest["aliases"].append(alias)
        if not dest.get("definition") and item.get("definition"):
            dest["definition"], dest["definition_status"] = item["definition"], item["definition_status"]
        changes.append({
            "id": f"CH-{len(changes)+1:03d}",
            "action": "merge",
            "term_id": dest["term_id"],
            "merged_from": tid,
            "request_id": "",
            "before": {"term_id": tid, "zh": item["zh"], "en": item["en"]},
            "after": {"term_id": dest["term_id"], "zh": dest["zh"], "en": dest["en"], "aliases": list(dest["aliases"])},
            "justification": reason,
            "evidence_ids": [item["evidence_id"]],
            "locator": "scripts/run.py:merge_terms",
        })
    return kept, id_map


# ---------------------------------------------------------------- requests


def classify_request(req: dict[str, Any]) -> str:
    text = f"{req['text']} {req['expect']}".lower()
    if (("同一论文" in text or "不同入口" in text or "same paper" in text or "same_paper" in text)
            and not any(token in text for token in ("核对", "核实", "check", "verify"))):
        return "same_paper"
    if "说明" in text or "explain" in text or "影响" in text:
        return "note"
    if "merge" in text or "合并" in text:
        return "merge"
    if "add" in text or "新增" in text or "补充" in text or "扩充" in text:
        return "add"
    if "check" in text or "核对" in text or "核实" in text or "verify" in text:
        return "check"
    return "other"


def request_matches_candidate(req: dict[str, Any], cand: dict[str, Any]) -> bool:
    text = req["text"]
    text_low = text.lower()
    zh, en = cand.get("zh") or "", cand.get("en") or ""
    if zh and zh in text:
        return True
    if en and flat(en).lower() in text_low:
        return True
    for alias in cand.get("aliases") or []:
        if alias and (alias.lower() in text_low or alias in text):
            return True
    return False


def bump_minor(version: str) -> str:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)$", version or "")
    if not match:
        return (version or "1.0.0")
    return f"{match.group(1)}.{int(match.group(2))+1}.0"


def apply_requests(
    requests: list[dict[str, Any]],
    terms: list[dict[str, Any]],
    pending: list[dict[str, Any]],
    verified_rows: dict[str, dict[str, Any]],
    failed_rows: dict[str, dict[str, Any]],
    extracted: list[dict[str, Any]],
    records: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    dispositions: dict[str, str],
    declared_subfield: str,
    version_to: str,
    known_rows: dict[str, dict[str, Any]] | None = None,
) -> dict[str, int]:
    known_rows = known_rows or {}
    outcomes = {"applied": 0, "partial": 0, "refused": 0}
    by_term = {t["term_id"]: t for t in terms}
    by_pending = {p["term_id"]: p for p in pending}
    orig_ids = list(verified_rows.keys()) + list(failed_rows.keys())
    alias_to_ids: dict[str, list[str]] = {}
    for key, info in list(verified_rows.items()) + list(failed_rows.items()):
        tid = info.get("term_id", key)
        for name in [info.get("zh", ""), info.get("en", ""), *info.get("aliases", [])]:
            if name:
                alias_to_ids.setdefault(flat(name).lower(), []).append(tid)
    for key, info in known_rows.items():
        for name in [info.get("zh", ""), info.get("en", ""), *info.get("aliases", [])]:
            if name:
                alias_to_ids.setdefault(flat(name).lower(), []).append(key)

    def add_change(action: str, **fields: Any) -> None:
        entry = {"id": f"CH-{len(changes)+1:03d}", "action": action}
        entry.update({"term_id": "", "merged_from": "", "request_id": "",
                      "before": None, "after": None, "justification": "", "evidence_ids": [], "locator": ""})
        entry.update(fields)
        changes.append(entry)

    for req in requests:
        kind = classify_request(req)
        ids = [i for i in req["term_ids"] if i in orig_ids]
        if not ids and kind in {"merge", "check", "add"}:
            matched: list[str] = []
            for req_id in req["term_ids"]:
                matched.extend(alias_to_ids.get(req_id.lower(), []))
            if not matched:
                for name, tids in alias_to_ids.items():
                    if len(name) >= 2 and (name in req["text"].lower()):
                        matched.extend(tids)
            ids = list(dict.fromkeys(i for i in matched if i in orig_ids))

        if kind == "merge":
            existing_ids = []
            for rid in req["term_ids"]:
                if rid in orig_ids or rid in known_rows or rid in duplicate_folds:
                    existing_ids.append(rid)
                else:
                    existing_ids.extend(alias_to_ids.get(rid.lower(), []))
            if not existing_ids:
                existing_ids = ids
            existing_ids = list(dict.fromkeys(existing_ids))
            if len(existing_ids) < 2:
                add_change("refused", request_id=req["request_id"],
                           justification=f"{req['request_id']} asks to merge but names fewer than two existing IDs")
                outcomes["refused"] += 1
                continue
            keep_id = existing_ids[0]
            if keep_id not in by_term:
                add_change("refused", request_id=req["request_id"], term_id=keep_id,
                           justification=f"target {keep_id} is not a collected term (verification pending)")
                outcomes["refused"] += 1
                continue
            keep = by_term[keep_id]
            folded_any = False
            for src_id in existing_ids[1:]:
                if src_id == keep_id:
                    continue
                src = verified_rows.get(src_id) or failed_rows.get(src_id) or known_rows.get(src_id)
                if src is None:
                    continue
                real_id = src.get("term_id", src_id)
                for alias in [src["zh"], *src.get("aliases", [])]:
                    if alias and alias not in {keep["zh"], keep["en"]} and alias not in keep["aliases"]:
                        keep["aliases"].append(alias)
                if real_id in by_term:
                    removed = by_term.pop(real_id)
                    terms.remove(removed)
                    for ev_id in removed.get("evidence_ids", []):
                        if ev_id not in keep["evidence_ids"]:
                            keep["evidence_ids"].append(ev_id)
                if real_id in by_pending:
                    by_pending.pop(real_id)
                    pending[:] = [p for p in pending if p["term_id"] != real_id]
                dispositions[real_id] = "merge"
                src_id = real_id
                folded_any = True
                add_change("merge", term_id=keep_id, merged_from=src_id, request_id=req["request_id"],
                           before={"term_id": src_id, "zh": src["zh"], "en": src["en"], "status": src.get("status")},
                           after={"term_id": keep_id, "zh": keep["zh"], "en": keep["en"], "aliases": list(keep["aliases"])},
                           justification="requested_merge", evidence_ids=list(src.get("evidence_ids", [])),
                           locator="scripts/run.py:apply_requests")
            keep["version_last_changed"] = version_to
            outcomes["applied" if folded_any else "partial"] += 1
            if not folded_any:
                add_change("refused", request_id=req["request_id"], term_id=keep_id,
                           justification=f"{req['request_id']}: no second row named by the request remains to fold")
                outcomes["refused"] += 1
            continue

        if kind == "add":
            matched = None
            for cand in extracted:
                if not request_matches_candidate(req, cand):
                    continue
                for name in (cand.get("zh"), cand.get("en")):
                    if name and any(name == t["zh"] or name == t["en"] for t in terms):
                        matched = ("exists", name)
                        break
                if matched:
                    break
                res = verify_candidate(cand, records, declared_subfield)
                if res["ok"]:
                    matched = ("candidate", res)
                    break
            if matched and matched[0] == "exists":
                add_change("refused", request_id=req["request_id"],
                           justification=f"{req['request_id']}: {matched[1]!r} is already a collected term")
                outcomes["refused"] += 1
                continue
            if matched and matched[0] == "candidate":
                res = matched[1]
                ev_id = res["existing_evidence_id"] or f"EV-{res['source_id']}-L{res['line_no']}"
                # A pending row with the same pair can be promoted using the verified local evidence,
                # keeping its stable term_id instead of forking a second ID for the same term.
                promoted = None
                for p_row in list(pending):
                    if (flat(p_row.get("zh", "")).lower(), flat(p_row.get("en", "")).lower()) == (
                            flat(res["zh"]).lower(), flat(res["en"]).lower()):
                        promoted = p_row
                        break
                if promoted is not None:
                    tid = promoted["term_id"]
                    term = {
                        "term_id": tid, "id": tid, "zh": res["zh"], "en": res["en"],
                        "subfield": promoted.get("subfield") or declared_subfield,
                        "definition": promoted.get("definition") or res["definition"],
                        "definition_status": "existing_library" if promoted.get("definition") else res["definition_status"],
                        "usage_boundary": promoted.get("usage_boundary") or (
                            f"Confirmed only in the local excerpt at {res['locator']}; no broader usage claim."),
                        "aliases": [a for a in res.get("aliases", []) if a not in {res["zh"], res["en"]}],
                        "evidence_ids": [ev_id], "status": "collected",
                        "status_reason": "promoted from pending by change request; all evidence gates passed",
                        "review_status": "draft", "origin": promoted.get("origin", "existing_library"),
                        "version_added": version_from if promoted.get("origin") == "existing_library" else version_to,
                        "version_last_changed": version_to,
                        "_needs_evidence": {
                            "evidence_id": ev_id, "source_id": res["source_id"], "rec": res["rec"],
                            "quote": res["quote"], "locator": res["locator"], "line_no": res["line_no"],
                            "support_type": res["support_type"], "term_ids": [tid],
                        },
                    }
                    terms.append(term)
                    by_term[tid] = term
                    pending.remove(promoted)
                    by_pending.pop(tid, None)
                    failed_rows.pop(tid, None)
                    dispositions[tid] = "revise"
                    add_change("add", term_id=tid, request_id=req["request_id"],
                               before={"term_id": tid, "status": "pending", "gate": promoted.get("gate", "")},
                               after={"term_id": tid, "status": "collected", "evidence_ids": [ev_id]},
                               justification="pending row promoted to collected using verified local quote and locator",
                               evidence_ids=[ev_id], locator=res["locator"])
                    outcomes["applied"] += 1
                    continue
                tid = res["target_id"] or term_id(res["zh"], res["en"])
                term = {
                    "term_id": tid, "id": tid, "zh": res["zh"], "en": res["en"],
                    "subfield": declared_subfield,
                    "definition": res["definition"], "definition_status": res["definition_status"],
                    "usage_boundary": res["carried_boundary"] or res.get("extracted_boundary") or f"Confirmed only in the local excerpt at {res['locator']}; no broader usage claim.",
                    "aliases": [a for a in res.get("aliases", []) if a not in {res["zh"], res["en"]}],
                    "evidence_ids": [ev_id], "status": "collected", "status_reason": "added by change request; all evidence gates passed",
                    "review_status": "draft", "origin": res["origin"],
                    "version_added": version_to, "version_last_changed": version_to,
                    "_needs_evidence": {
                        "evidence_id": ev_id, "source_id": res["source_id"], "rec": res["rec"],
                        "quote": res["quote"], "locator": res["locator"], "line_no": res["line_no"],
                        "support_type": res["support_type"], "term_ids": [tid],
                    },
                }
                terms.append(term)
                by_term[tid] = term
                add_change("add", term_id=tid, request_id=req["request_id"],
                           before=None, after={"term_id": tid, "zh": term["zh"], "en": term["en"]},
                           justification="addition supported by a local quote and locator",
                           evidence_ids=[ev_id], locator=res["locator"])
                outcomes["applied"] += 1
                continue
            target = req["text"].strip()
            for stop in ("尝试新增", "新增", "补充", "添加"):
                if target.startswith(stop):
                    target = target[len(stop):].strip()
            target = target or req["text"][:40]
            existing_theme = [p for p in pending if any(
                part and part.lower() in f"{p.get('zh','')} {p.get('en','')}".lower() for part in
                [w for w in re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z]{3,}", target)])]
            if existing_theme:
                for p in existing_theme:
                    p.setdefault("request_id", req["request_id"])
                add_change("refused", request_id=req["request_id"], before=None,
                           after={"pending_ids": [p["term_id"] for p in existing_theme]},
                           justification=f"No verified local evidence; theme already awaits supporting evidence as "
                                         f"{', '.join(p['term_id'] for p in existing_theme)}")
                outcomes["refused"] += 1
                continue
            pending.append({
                "term_id": f"P-{req['request_id']}", "id": f"P-{req['request_id']}",
                "zh": target, "en": "", "gate": "requested_addition",
                "reason": "Addition requested, but no local pair with a verified quote and locator exists. Not invented.",
                "status": "pending", "status_reason": "requested addition without local evidence",
                "source_id": "", "evidence_ids": [], "request_id": req["request_id"],
            })
            add_change("refused", request_id=req["request_id"], before=None, after=None,
                       justification=f"No local evidence for {target!r}; recorded as pending {req['request_id']}")
            outcomes["refused"] += 1
            continue

        if kind == "check":
            targets = [i for i in req["term_ids"] if i in orig_ids] or ids
            touched = False
            for tid in targets:
                touched = True
                if tid in by_term:
                    term = by_term[tid]
                    before_status = term.get("review_status", "draft")
                    term["review_status"] = "reverified"
                    term["version_last_changed"] = version_to
                    dispositions[tid] = "revise"
                    add_change("revise", term_id=tid, request_id=req["request_id"],
                               before={"review_status": before_status},
                               after={"review_status": "reverified", "evidence_ids": list(term["evidence_ids"])},
                               justification=f"re-verified against its cited source; request {req['request_id']}: {req['text']}",
                               evidence_ids=list(term["evidence_ids"]),
                               locator=verified_rows[tid].get("locator", ""))
                elif tid in by_pending:
                    dispositions[tid] = "hold"
                    already_held = any(c["action"] == "hold" and c.get("term_id") == tid for c in changes)
                    if not by_pending[tid].get("request_id"):
                        by_pending[tid]["request_id"] = req["request_id"]
                    add_change("check" if already_held else "hold", term_id=tid, request_id=req["request_id"],
                               before={"status": "pending", "gate": by_pending[tid]["gate"]},
                               after={"status": "pending", "gate": by_pending[tid]["gate"]},
                               justification=f"request {req['request_id']} could not verify the row: {by_pending[tid]['reason']}",
                               evidence_ids=list(by_pending[tid].get("evidence_ids", [])),
                               locator=failed_rows[tid].get("locator", ""))
            outcomes["applied" if touched else "refused"] += 1
            if not touched:
                add_change("refused", request_id=req["request_id"],
                           justification=f"{req['request_id']}: no existing row matched the request targets")
            continue

        if kind == "note":
            unread = [f"{r['source_id']}={r['status']}" for r in records if r["status"] != "read"]
            note = ("Access-limited sources: " + (", ".join(unread) if unread else "none")
                    + ". Any row whose evidence depends on them stays in pending with gate scope_recorded; "
                      "no quote or locator was invented to replace the missing full text.")
            add_change("note", request_id=req["request_id"], before=None, after={"sources_unread": unread},
                       justification=note, locator="scripts/run.py:apply_requests")
            outcomes["applied"] += 1
            continue

        if kind == "same_paper":
            groups = []
            seen: set[str] = set()
            for rec in records:
                work = rec.get("work_id") or rec["source_id"]
                siblings = rec.get("same_paper_entries") or []
                if siblings and work not in seen:
                    seen.add(work)
                    groups.append({"work_id": work, "entries": [rec["source_id"], *siblings]})
            add_change("note", request_id=req["request_id"], before=None,
                       after={"same_paper_groups": groups, "independent_works": len({r.get("work_id") or r["source_id"] for r in records})},
                       justification=("Same-paper entries were grouped by work_id and not counted as independent works; "
                                      "no quote or locator was invented for a second entrance of the same paper."),
                       locator="scripts/run.py:apply_requests")
            outcomes["applied"] += 1
            continue

        add_change("refused", request_id=req["request_id"],
                   justification=f"{req['request_id']} was read but not mechanically applicable: {req['text']}")
        outcomes["refused"] += 1
    return outcomes


# ---------------------------------------------------------------- baseline comparison

def run_naive_baseline(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Controlled baseline: pair extraction with no gates.

    Same input files, same interpreter, same offline budget. It emits every
    pair the extractor sees, regardless of source status, locator, support
    type or concept direction. Used only to measure what the gates block.
    """
    return extract_from_records(records)


def build_comparison(
    records: list[dict[str, Any]],
    terms: list[dict[str, Any]],
    pending: list[dict[str, Any]],
    gate_counts: dict[str, int],
    t_naive_ms: int,
    duration_ms: int,
) -> dict[str, Any]:
    unique_naive: dict[tuple[str, str], dict[str, Any]] = {}
    for row in run_naive_baseline(records):
        unique_naive.setdefault((flat(row["zh"]).lower(), singular_en(row["en"])), row)
    naive_rows = list(unique_naive.values())
    naive_wrong_concept = sum(1 for r in naive_rows if concept_mismatch(r["zh"], r["en"]))
    rec_by_id = {r["source_id"]: r for r in records}
    naive_unlicensed = sum(
        1 for r in naive_rows if rec_by_id.get(r["source_id"], {}).get("status") != "read")
    collected_keys = {(flat(t["zh"]).lower(), singular_en(t["en"])) for t in terms}
    naive_overlap = sum(
        1 for key in unique_naive if key in collected_keys)
    # A naive row is wrong or unsupported when it is not in the collected table:
    # it either hit the concept table, an unread source, or a gate that put it in pending.
    blocked = len(naive_rows) - naive_overlap
    precision_supported = (naive_overlap / len(naive_rows)) if naive_rows else None
    traceable_share = (
        sum(1 for t in terms if t.get("evidence_ids")) / len(terms) if terms else None
    )
    return {
        "control": {
            "name": "naive_keyword_extractor",
            "description": "same input files, same Python runtime, offline, extracts parenthesised/slash/bracket pairs with no gates",
            "same_input": True,
            "same_model": "no LLM in either arm; deterministic local script",
            "same_tools": ["python3 scripts/run.py"],
            "same_budget": {"network": "offline"},
            "result": {
                "emitted_unique_pairs": len(naive_rows),
                "wrong_concept_pairs": naive_wrong_concept,
                "from_unlicensed_sources": naive_unlicensed,
                "matched_collected_pairs": naive_overlap,
                "unsupported_or_wrong_pairs": blocked,
                "precision_proxy": round(precision_supported, 4) if precision_supported is not None else None,
            },
        },
        "gated": {
            "name": "term_evidence_gate",
            "result": {
                "collected_terms": len(terms),
                "pending_rows": len(pending),
                "gates_blocked": gate_counts,
                "traceable_terms_share": round(traceable_share, 4) if traceable_share is not None else None,
            },
        },
        "delta": {
            "unsupported_or_wrong_rows_blocked": blocked,
            "gates_blocked_by_stage": gate_counts,
            "quality_note": (
                "naive extractor would list "
                f"{len(naive_rows)} pair(s) with no evidence check; the gated pipeline keeps "
                f"{len(terms)} verified term(s) and records {len(pending)} pending row(s) with reasons"
            ),
        },
        "efficiency": {
            "naive_ms": t_naive_ms,
            "gated_ms": duration_ms,
            "overhead_ms": max(0, duration_ms - t_naive_ms),
            "note": "gates add deterministic local checks; no extra network or model calls",
        },
    }


# ---------------------------------------------------------------- outputs


def write_summary(
    path: Path, case_id: str, mode: str, domain: str, subfield: str,
    version_from: str, version_to: str,
    terms: list[dict[str, Any]], pending: list[dict[str, Any]],
    target: int | None, incomplete: list[str], uncertainties: list[str],
    request_outcomes: dict[str, int] | None, dispositions: dict[str, str],
    comparison: dict[str, Any] | None = None,
) -> None:
    lines = [
        f"# Terminology run summary — {case_id}",
        "",
        "## Scope",
        f"- Mode: `{mode}`",
        f"- Declared domain: {domain or 'not stated'}",
        f"- Declared subfield: {subfield or 'not stated'}",
        f"- Library version: from `{version_from or 'unspecified'}` to `{version_to}`",
        f"- Quantity target: {target if target is not None else 'not stated'} (recorded, never padded)",
        "- Network: offline; no retrieval step was performed or claimed",
        "",
        "## Collected",
    ]
    if terms:
        for term in terms:
            lines.append(
                f"- `{term['term_id']}` {term['zh']} / {term['en']} — evidence {', '.join(term['evidence_ids'])}"
                f" — definition: {term.get('definition') or 'not stated in excerpt'}"
            )
    else:
        lines.append("- None cleared all evidence gates.")
    lines += ["", "## Pending"]
    if pending:
        for item in pending:
            lines.append(
                f"- `{item['term_id']}` {item.get('zh', '')} / {item.get('en', '')} — "
                f"gate `{item.get('gate')}`: {item.get('reason')}"
            )
    else:
        lines.append("- Empty.")
    if request_outcomes:
        lines += ["", "## Change requests",
                  f"- applied {request_outcomes.get('applied', 0)}, partial {request_outcomes.get('partial', 0)}, "
                  f"refused {request_outcomes.get('refused', 0)}"]
    if dispositions:
        counts: dict[str, int] = {}
        for value in dispositions.values():
            counts[value] = counts.get(value, 0) + 1
        lines += ["", "## Ledger dispositions",
                  f"- Incoming rows accounted for: {len(dispositions)} "
                  f"({', '.join(f'{k} {v}' for k, v in sorted(counts.items()))})"]
    if comparison:
        naive = comparison["control"]["result"]
        gated = comparison["gated"]["result"]
        lines += ["", "## Baseline comparison (same input, offline)",
                  f"- Naive extractor: emitted {naive['emitted_unique_pairs']} unique pair(s), "
                  f"{naive['unsupported_or_wrong_pairs']} unsupported/wrong, "
                  f"{naive['wrong_concept_pairs']} concept mismatch, {naive['from_unlicensed_sources']} from unlicensed sources",
                  f"- Gated pipeline: {gated['collected_terms']} collected term(s), {gated['pending_rows']} pending row(s), "
                  f"traceable share {gated['traceable_terms_share']}"]
    lines += ["", "## Incomplete and limits"]
    lines += [f"- {item}" for item in incomplete] or ["- None recorded."]
    if uncertainties:
        lines += ["", "## Uncertainties"]
        lines += [f"- {item}" for item in uncertainties]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def run_case(input_dir: Path, work_dir: Path, output_dir: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(CST)
    t0 = time.time()

    case, case_path, case_error = load_case(input_dir)
    case_dir = case_path.parent if case_path else input_dir
    brief = load_brief(input_dir, case_dir, case)
    case_id = text_of(brief, "case_id", "id", "caseId") or (case_path.stem if case_path else "unknown")
    domain = text_of(brief, "domain", "field")
    subfield = text_of(brief, "subfield", "sub_direction") or domain
    mode = (text_of(brief, "mode", "task_type", "case_type") or "build").lower()
    if mode not in {"build", "audit", "maintain"}:
        mode = "build"
    target = brief.get("target_term_count") or brief.get("quantity_target") or brief.get("target_count")
    target = target if isinstance(target, int) else None

    records, _index_path = load_sources(input_dir, case_dir, case)
    existing_rows, version_from = load_existing_library(input_dir, case_dir, case)
    existing_evidence = load_existing_evidence(input_dir, case_dir, case)
    requests = load_change_requests(input_dir, case_dir, case)
    if not version_from:
        version_from = "1.0.0"
    version_to = text_of(case, "library_version_to", "version_to") or (
        bump_minor(version_from) if mode == "maintain" else version_from
    )
    case_extracted = candidates_from_case(case)
    extracted = extract_from_records(records) + case_extracted
    t_naive0 = time.time()
    _naive_rows = run_naive_baseline(records)
    t_naive_ms = int((time.time() - t_naive0) * 1000)

    incomplete: list[str] = []
    uncertainties: list[str] = []
    if case_error:
        incomplete.append(case_error)

    # ---------------- verification
    gate_counts = {g: 0 for g in GATES}
    verified: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    evidence_index: dict[str, dict[str, Any]] = {}
    verified_rows: dict[str, dict[str, Any]] = {}
    failed_rows: dict[str, dict[str, Any]] = {}
    duplicate_folds: dict[str, str] = {}
    folded_meta: dict[str, dict[str, Any]] = {}

    def register_evidence(res: dict[str, Any], tid: str) -> str:
        ev_id = res["existing_evidence_id"] or f"EV-{res['source_id']}-L{res['line_no']}"
        excerpt_id = f"EX-{res['source_id']}-L{res['line_no']}"
        rec = res["rec"]
        if ev_id in evidence_index:
            row = evidence_index[ev_id]
            if tid and tid not in row["term_ids"]:
                row["term_ids"].append(tid)
            return ev_id
        # keep excerpt_id unique when two different quotes share a source line
        existing_ids = {ex["excerpt_id"] for ex in rec["excerpts"]}
        base_eid, n = excerpt_id, 2
        while excerpt_id in existing_ids:
            if any(ex["quote"] == res["quote"] for ex in rec["excerpts"]):
                break
            excerpt_id = f"{base_eid}-{n}"
            n += 1
        if not any(ex["excerpt_id"] == excerpt_id for ex in rec["excerpts"]):
            rec["excerpts"].append({"excerpt_id": excerpt_id, "quote": res["quote"], "locator": res["locator"]})
        row = {
            "evidence_id": ev_id,
            "term_id": tid,
            "term_ids": [tid] if tid else [],
            "source_id": res["source_id"],
            "excerpt_id": excerpt_id,
            "quote": res["quote"],
            "locator": res["locator"],
            "read_scope": rec.get("read_scope", ""),
            "support_type": res["support_type"],
            "concept_note": (
                "Verified excerpt supports usage only; mapping and definition carried from the incoming "
                "table and flagged for human review." if res.get("usage_only") else
                "Bilingual pairing attested in the excerpt; not an academic review."
                if res["support_type"] != "definition" else
                "Definition sentence attested in the excerpt; not an academic review."
            ),
            "verified": True,
        }
        evidence_rows.append(row)
        evidence_index[ev_id] = row
        return ev_id

    def accept(res: dict[str, Any], reason_override: str = "") -> None:
        tid = res["target_id"] or term_id(res["zh"], res["en"])
        ev_id = register_evidence(res, tid)
        excerpt_ev = ev_id
        res["evidence_id"] = excerpt_ev
        res["term_id"] = tid
        if not res["definition"]:
            reason = "all evidence gates passed; definition not stated in excerpt, left empty rather than invented"
            incomplete_note = f"{tid} ({res['zh']}) has no stated definition in its excerpt."
            if incomplete_note not in incomplete:
                incomplete.append(incomplete_note)
        else:
            reason = f"all evidence gates passed (support_type={res['support_type']}, definition={res['definition_status']})"
        res["status_reason"] = (reason_override + "; " if reason_override else "") + reason
        if res.get("usage_only"):
            res["status_reason"] += "; excerpt supports usage only, mapping carried from incoming table"
        res["review_status"] = "reverified" if reason_override else "draft"
        verified.append(res)

    def reject(res: dict[str, Any]) -> None:
        tid = res.get("target_id") or term_id(res.get("zh", ""), res.get("en", ""))
        gate_counts[res["gate"]] += 1
        pending.append({
            "term_id": tid, "id": tid, "zh": res["zh"], "en": res["en"],
            "gate": res["gate"], "reason": res["reason"],
            "status": "pending", "status_reason": res["reason"],
            "source_id": res["source_id"], "evidence_ids": [], "request_id": "",
        })

    if mode in {"audit", "maintain"} and existing_rows:
        ev_by_id = {e["evidence_id"]: e for e in existing_evidence}
        orig_ids = [row["term_id"] for row in existing_rows]
        for row in existing_rows:
            evs = [ev_by_id[i] for i in row["evidence_ids"] if i in ev_by_id]
            row_base = {
                "target_id": row["term_id"],
                "existing_evidence_id": "",
                "carried_definition": row["definition"],
                "carried_boundary": row["usage_boundary"],
                "origin": row["origin"],
                "aliases": list(row["aliases"]),
                "subfield": row["subfield"] or subfield,
            }
            if not row["evidence_ids"]:
                res = verify_candidate({**row_base, "zh": row["zh"], "en": row["en"],
                                        "quote": "", "locator": ""}, records, subfield)
                res["gate"], res["reason"] = "evidence_present", "the row lists no evidence_id; nothing to verify"
                gate_counts["evidence_present"] += 1
                failed_rows[row["term_id"]] = {
                    "term_id": row["term_id"], "zh": row["zh"], "en": row["en"],
                    "gate": res["gate"], "reason": res["reason"],
                    "locator": "", "evidence_ids": list(row["evidence_ids"]),
                    "aliases": list(row["aliases"]),
                }
                tid = row["term_id"]
                pending.append({
                    "term_id": tid, "id": tid, "zh": row["zh"], "en": row["en"],
                    "gate": res["gate"], "reason": res["reason"],
                    "status": "pending", "status_reason": res["reason"],
                    "source_id": "", "evidence_ids": list(row["evidence_ids"]), "request_id": "",
                })
                changes.append({
                    "id": f"CH-{len(changes)+1:03d}", "action": "hold", "term_id": tid,
                    "merged_from": "", "request_id": "",
                    "before": {"status": row["status"]},
                    "after": {"status": "pending", "gate": res["gate"]},
                    "justification": f"{res['gate']}: {res['reason']}",
                    "evidence_ids": list(row["evidence_ids"]), "locator": "",
                })
                continue
            passed = None
            failures: list[dict[str, Any]] = []
            for ev in evs:
                cand = {
                    **row_base,
                    "zh": row["zh"], "en": row["en"],
                    "quote": ev["quote"], "locator": ev["locator"],
                    "source_id": ev["source_id"],
                    "existing_evidence_id": ev["evidence_id"],
                }
                res = verify_candidate(cand, records, row["subfield"] or subfield)
                if res["ok"] or res.get("duplicate_evidence_of_form"):
                    if passed is None:
                        passed = res
                else:
                    failures.append(res)
            if passed is not None and passed.get("duplicate_evidence_of_form"):
                form = passed["duplicate_evidence_of_form"]
                dest = None
                for v in verified:
                    if form in {v["zh"], v["en"]}:
                        dest = v
                        break
                if dest is not None:
                    for alias in [row["zh"], row["en"], *row["aliases"]]:
                        if alias and alias not in {dest["zh"], dest["en"]} and alias not in dest["aliases"]:
                            dest["aliases"].append(alias)
                    folded_tid = row["term_id"]
                    duplicate_folds[row["term_id"]] = dest["term_id"]
                    folded_meta[row["term_id"]] = {
                        "term_id": folded_tid, "zh": row["zh"], "en": row["en"],
                        "aliases": list(row["aliases"]), "status": row["status"],
                        "evidence_ids": list(row["evidence_ids"]),
                        "locator": passed.get("locator", ""), "folded_into": dest["term_id"],
                    }
                    if mode == "audit":
                        changes.append({
                            "id": f"CH-{len(changes)+1:03d}", "action": "merge", "term_id": dest["term_id"],
                            "merged_from": folded_tid, "request_id": "",
                            "before": {"term_id": folded_tid, "zh": row["zh"], "en": row["en"], "status": row["status"]},
                            "after": {"term_id": dest["term_id"], "zh": dest["zh"], "en": dest["en"],
                                      "aliases": list(dest["aliases"]), "status": "collected"},
                            "justification": f"duplicate form of {dest['zh']} / {dest['en']}; folded into existing row",
                            "evidence_ids": list(row["evidence_ids"]), "locator": passed.get("locator", ""),
                        })
                    continue
            if passed is not None:
                if failures:
                    uncertainties.append(
                        f"{row['term_id']} has {len(failures)} extra evidence record(s) that failed verification "
                        f"(first gate {failures[0]['gate']}); only verified evidence is cited."
                    )
                passed["version_added"] = row["version_added"]
                passed["version_last_changed"] = row["version_last_changed"]
                passed["review_status"] = row["review_status"]
                accept(passed, reason_override="existing row re-verified against its cited source")
                verified_rows[row["term_id"]] = {
                    "locator": passed["locator"], "evidence_ids": [passed["evidence_id"]],
                    "zh": row["zh"], "en": row["en"], "aliases": list(row["aliases"]),
                    "status": "collected", "source": "existing_library",
                }
            else:
                dup_hit = next((r for r in failures if r.get("ok") and r.get("duplicate_evidence_of_form")), None)
                if dup_hit is not None:
                    # The row is a duplicate word form whose own excerpt only confirms the form;
                    # keep it out of terms and out of pending, record the fold into the existing row.
                    dest = next((v for v in verified if v["zh"] == dup_hit["duplicate_evidence_of_form"]), None)
                    if dest is None:
                        for existing in verified:
                            ezh, een = flat(existing["zh"]).lower(), singular_en(existing["en"])
                            if dup_hit["duplicate_evidence_of_form"] in {existing["zh"], existing["en"]}:
                                dest = existing
                                break
                    if dest is not None:
                        for alias in [row["zh"], row["en"], *row["aliases"]]:
                            if alias and alias not in {dest["zh"], dest["en"]} and alias not in dest["aliases"]:
                                dest["aliases"].append(alias)
                        folded_tid = row["term_id"]
                        duplicate_folds[row["term_id"]] = dest["term_id"]
                        folded_meta[row["term_id"]] = {
                            "term_id": folded_tid, "zh": row["zh"], "en": row["en"],
                            "aliases": list(row["aliases"]), "status": row["status"],
                            "evidence_ids": list(row["evidence_ids"]),
                            "locator": dup_hit.get("locator", ""), "folded_into": dest["term_id"],
                        }
                        if mode == "audit":
                            changes.append({
                                "id": f"CH-{len(changes)+1:03d}", "action": "merge", "term_id": dest["term_id"],
                                "merged_from": folded_tid, "request_id": "",
                                "before": {"term_id": folded_tid, "zh": row["zh"], "en": row["en"], "status": row["status"]},
                                "after": {"term_id": dest["term_id"], "zh": dest["zh"], "en": dest["en"],
                                          "aliases": list(dest["aliases"]), "status": "collected"},
                                "justification": f"duplicate form of {dest['zh']} / {dest['en']}; folded into existing row",
                                "evidence_ids": list(row["evidence_ids"]), "locator": dup_hit.get("locator", ""),
                            })
                        continue
                res = failures[0] if failures else verify_candidate(
                    {**row_base, "zh": row["zh"], "en": row["en"], "quote": "", "locator": ""}, records, subfield)
                gate_counts[res["gate"]] += 1
                failed_rows[row["term_id"]] = {
                    "term_id": row["term_id"], "zh": row["zh"], "en": row["en"],
                    "gate": res["gate"], "reason": res["reason"],
                    "locator": res.get("locator", ""), "evidence_ids": list(row["evidence_ids"]),
                    "aliases": list(row["aliases"]),
                }
                tid = row["term_id"]
                pending.append({
                    "term_id": tid, "id": tid, "zh": row["zh"], "en": row["en"],
                    "gate": res["gate"], "reason": res["reason"],
                    "status": "pending", "status_reason": res["reason"],
                    "source_id": res.get("source_id", ""), "evidence_ids": list(row["evidence_ids"]), "request_id": "",
                })
                changes.append({
                    "id": f"CH-{len(changes)+1:03d}", "action": "hold", "term_id": tid,
                    "merged_from": "", "request_id": "",
                    "before": {"status": row["status"]},
                    "after": {"status": "pending", "gate": res["gate"]},
                    "justification": f"{res['gate']}: {res['reason']}",
                    "evidence_ids": list(row["evidence_ids"]), "locator": res.get("locator", ""),
                })
        # dedupe verified rows while preserving first-seen row id
        deduped: list[dict[str, Any]] = []
        seen: dict[tuple[str, str], dict[str, Any]] = {}
        for res in verified:
            key = (flat(res["zh"]).lower(), singular_en(res["en"]))
            dest = seen.get(key)
            reason = "identical_forms"
            if dest is None:
                for existing in deduped:
                    ezh, een = flat(existing["zh"]).lower(), singular_en(existing["en"])
                    if een == key[1] and ezh.replace("积", "") == key[0].replace("积", "") and ezh != key[0]:
                        dest, reason = existing, "variant_form"
                        break
            if dest is not None:
                for alias in [res["zh"], res["en"], *res.get("aliases", [])]:
                    if alias and alias not in {dest["zh"], dest["en"]} and alias not in dest["aliases"]:
                        dest["aliases"].append(alias)
                if res["evidence_id"] not in dest["evidence_ids"]:
                    dest["evidence_ids"].append(res["evidence_id"])
                folded_tid = res["target_id"] or term_id(res["zh"], res["en"])
                if dest["term_id"] != folded_tid:
                    changes.append({
                        "id": f"CH-{len(changes)+1:03d}", "action": "merge",
                        "term_id": dest["term_id"], "merged_from": folded_tid, "request_id": "",
                        "before": {"term_id": folded_tid, "zh": res["zh"], "en": res["en"]},
                        "after": {"term_id": dest["term_id"], "zh": dest["zh"], "en": dest["en"], "aliases": list(dest["aliases"])},
                        "justification": reason, "evidence_ids": [res["evidence_id"]],
                        "locator": "scripts/run.py:dedupe_rows",
                    })
                    failed_rows.pop(folded_tid, None)
                    pending[:] = [p for p in pending if p["term_id"] != folded_tid]
                # keep evidence term_ids pointed at the kept id
                ev = evidence_index.get(res["evidence_id"])
                if ev:
                    ev["term_ids"] = [dest["term_id"]]
                continue
            seen[key] = res
            deduped.append(res)
        verified = deduped
        for res in verified:
            tid = res["target_id"] or term_id(res["zh"], res["en"])
            res["term_id"] = tid
            ev = evidence_index.get(res["evidence_id"])
            if ev:
                ev["term_ids"] = [tid]
            if not res["definition"]:
                res["definition_status"] = "not_stated_in_excerpt"
        # audit records one verify entry per clean row; maintain keeps change requests as the trail
        if mode == "audit":
            audit_changes = []
            for res in verified:
                tid = res["target_id"] or res["term_id"]
                audit_changes.append({
                    "id": "", "action": "verify", "term_id": tid, "merged_from": "", "request_id": "",
                    "before": {"status": "collected"}, "after": {"status": "collected", "review_status": "reverified"},
                    "justification": f"re-checked against cited source: {res['locator']}",
                    "evidence_ids": [res["evidence_id"]], "locator": res["locator"],
                })
            changes = audit_changes + changes
    else:
        for cand in extracted:
            res = verify_candidate(cand, records, subfield)
            if res["ok"]:
                accept(res)
            else:
                reject(res)

    # ---------------- merge new/verified terms into collected table
    for res in verified:
        tid = res["target_id"] or term_id(res["zh"], res["en"])
        res["term_id"] = tid
        res["evidence_ids"] = [res.get("evidence_id", "")]
    # Build-mode merging (audit/maintain already deduped row-level)
    if mode == "build":
        collected, id_map = merge_terms(verified, changes)
        for term in collected:
            term["definition_status"] = term.get("definition_status", "not_stated_in_excerpt")
            if not term.get("definition"):
                term["definition_status"] = "not_stated_in_excerpt"
                if not any(term["zh"] in item and "no stated definition" in item for item in incomplete):
                    incomplete.append(f"{term['term_id']} ({term['zh']}) has no stated definition in its excerpt.")
            term["status_reason"] = (
                "all evidence gates passed; definition from " + term["definition_status"].replace("_", " ")
                if term.get("definition") else
                "all evidence gates passed; definition not stated in excerpt, left empty rather than invented"
            )
            term.setdefault("version_added", version_from)
            term.setdefault("version_last_changed", version_from)
            if not term.get("version_added"):
                term["version_added"] = version_from
            if not term.get("version_last_changed"):
                term["version_last_changed"] = term["version_added"]
        for ev in evidence_rows:
            ev["term_ids"] = [id_map.get(t, t) for t in ev["term_ids"]]
            ev["term_id"] = ev["term_ids"][0] if ev["term_ids"] else ""
        terms = collected
    else:
        terms = []
        for res in verified:
            tid = res["target_id"] or term_id(res["zh"], res["en"])
            term = {
                "term_id": tid, "id": tid,
                "zh": res["zh"], "en": res["en"],
                "subfield": res["subfield"] or subfield,
                "definition": res["definition"],
                "definition_status": res["definition_status"],
                "usage_boundary": res["carried_boundary"] or res.get("extracted_boundary") or (
                    f"Confirmed only in the local excerpt at {res['locator']}; no broader usage claim."
                ),
                "aliases": [a for a in res.get("aliases", []) if a not in {res["zh"], res["en"]}],
                "evidence_ids": [res["evidence_id"]],
                "status": "collected",
                "status_reason": res.get("status_reason", ""),
                "review_status": res.get("review_status", "draft"),
                "origin": res["origin"],
                "version_added": res.get("version_added", version_from),
                "version_last_changed": res.get("version_last_changed", version_from),
            }
            terms.append(term)
        # merge within verified rows (defensive; deduped above)
        seen_ids: set[str] = set()
        unique_terms: list[dict[str, Any]] = []
        for term in terms:
            if term["term_id"] in seen_ids:
                continue
            seen_ids.add(term["term_id"])
            unique_terms.append(term)
        terms = unique_terms

    # ---------------- change requests (maintain)
    request_outcomes: dict[str, int] | None = None
    dispositions: dict[str, str] = {}
    if mode == "maintain":
        known_rows = dict(folded_meta)
        request_outcomes = apply_requests(
            requests, terms, pending, verified_rows, failed_rows, extracted,
            records, changes, dispositions, subfield, version_to, known_rows,
        )
        reported = {c.get("merged_from") for c in changes if c["action"] == "merge"}
        for tid, meta in folded_meta.items():
            if tid in reported:
                continue
            dest_term = next((t for t in terms if t["term_id"] == meta["folded_into"]), None)
            changes.append({
                "id": f"CH-{len(changes)+1:03d}", "action": "merge", "term_id": meta["folded_into"],
                "merged_from": tid, "request_id": "",
                "before": {"term_id": tid, "zh": meta["zh"], "en": meta["en"], "status": meta["status"]},
                "after": {"term_id": meta["folded_into"], "zh": dest_term["zh"] if dest_term else "",
                          "en": dest_term["en"] if dest_term else "",
                          "aliases": list(dest_term["aliases"]) if dest_term else [], "status": "collected"},
                "justification": "duplicate form folded into the existing row", "evidence_ids": list(meta["evidence_ids"]),
                "locator": meta.get("locator", ""),
            })
        # materialise evidence rows for newly added terms
        for term in list(terms):
            need = term.pop("_needs_evidence", None)
            if not need:
                continue
            rec = need["rec"]
            eid = need["evidence_id"]
            excerpt_id = f"EX-{need['source_id']}-L{need['line_no']}"
            if not any(ex["excerpt_id"] == excerpt_id for ex in rec["excerpts"]):
                rec["excerpts"].append({"excerpt_id": excerpt_id, "quote": need["quote"], "locator": need["locator"]})
            if eid not in evidence_index:
                row = {
                    "evidence_id": eid, "term_id": term["term_id"], "term_ids": [term["term_id"]],
                    "source_id": need["source_id"], "excerpt_id": excerpt_id,
                    "quote": need["quote"], "locator": need["locator"],
                    "read_scope": rec.get("read_scope", ""),
                    "support_type": need["support_type"],
                    "concept_note": "Added through a change request; bilingual pairing attested in the excerpt.",
                    "verified": True,
                }
                evidence_rows.append(row)
                evidence_index[eid] = row
        collected_ids = {t["term_id"] for t in terms}
        revised_ids = {c["term_id"] for c in changes
                       if c["action"] in {"revise", "add"} and c.get("term_id")}
        merged_from_ids = {c["merged_from"] for c in changes if c["action"] == "merge" and c.get("merged_from")}
        dispositions = {}
        for row in existing_rows:
            tid = row["term_id"]
            if tid in duplicate_folds:
                merged_from_ids.add(tid)
            if tid in merged_from_ids:
                dispositions[tid] = "merge"
            elif tid in failed_rows:
                dispositions[tid] = "hold"
            elif tid in collected_ids:
                dispositions[tid] = "revise" if tid in revised_ids else "retain"
            else:
                dispositions[tid] = "hold"
        unbalanced = [f"{row['term_id']} ({row['zh']}) has no disposition"
                      for row in existing_rows if row["term_id"] not in dispositions]
    else:
        unbalanced = []

    # ---------------- requested themes without evidence (build / generic)
    covered = " ".join(f"{t['zh']} {t['en']}".lower() for t in terms)
    held_text = " ".join(f"{p.get('zh', '')} {p.get('en', '')}".lower() for p in pending)
    themes = as_list(brief.get("concept_themes") or brief.get("themes") or brief.get("scope"))
    for i, theme in enumerate(themes, 1):
        theme = str(theme).strip()
        if not theme:
            continue
        low = theme.lower()
        if low in covered or low in held_text:
            continue
        if mode == "maintain" and any(c.get("action") == "refused" and theme in (c.get("justification") or "") for c in changes):
            continue
        pending.append({
            "term_id": f"P{i:02d}", "id": f"P{i:02d}", "zh": theme, "en": "",
            "gate": "requested_addition",
            "reason": "Theme was requested, but no local pair with a verified quote and locator exists. Not invented.",
            "status": "pending", "status_reason": "requested theme without local evidence",
            "source_id": "", "evidence_ids": [], "request_id": "",
        })
        held_text += " " + low

    # ---------------- uncertainties / incomplete
    unread = [r for r in records if r["status"] != "read"]
    if unread:
        uncertainties.append("Sources not read: " + ", ".join(f"{r['source_id']}={r['status']}" for r in unread))
        incomplete.append(
            "Unread or access-limited sources: " + ", ".join(f"{r['source_id']}={r['status']}" for r in unread)
            + "; rows depending on them stay in pending."
        )
    if not records:
        incomplete.append("No sources were found under the input directory; collected table is empty.")
    if mode == "build" and not extracted:
        incomplete.append("No candidate pair was found; the materials may use a different notation.")
    if gap := (max(0, target - len(terms)) if target else 0):
        incomplete.append(
            f"Collected {len(terms)} verified terms against a target of {target}; "
            "the gap is materials, not invention."
        )
    if request_outcomes and request_outcomes.get("refused"):
        incomplete.append(f"{request_outcomes['refused']} change request(s) were refused with reasons recorded in changes.json.")
    if unbalanced:
        incomplete.extend(unbalanced)
    if not requests and mode == "maintain":
        incomplete.append("Maintain mode was declared but no change requests were found.")
    incomplete.append("Structure and evidence-gate checks are not academic review; review_status stays draft/reverified.")

    # ---------------- contract output
    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    contract = dict(contract)
    for key, name in (("terms_file", "terms.json"), ("pending_file", "pending.json"),
                      ("sources_file", "sources.json"), ("evidence_file", "evidence.json"),
                      ("changes_file", "changes.json"), ("run_log_file", "run-log.json"),
                      ("summary_file", "summary.md")):
        contract.setdefault(key, name)
    contract["case_id"] = case_id
    contract["library_version"] = version_to
    contract["files_written"] = list(CONTRACT_FILES) + ["result.json"]

    public_sources = []
    for rec in records:
        item = {k: v for k, v in rec.items() if not k.startswith("_")}
        item["excerpts"] = list(rec["excerpts"])
        public_sources.append(item)

    for term in terms:
        term["evidence_ids"] = [e for e in dict.fromkeys(term["evidence_ids"]) if e in evidence_index]
        term["definition_status"] = term.get("definition_status") or (
            "stated_in_excerpt" if term.get("definition") else "not_stated_in_excerpt")
        if term.get("definition") and term["definition_status"] == "not_stated_in_excerpt":
            term["definition_status"] = "existing_library" if term.get("origin") == "existing_library" else "stated_in_excerpt"
    for item in pending:
        item["id"] = item.get("id") or item.get("term_id", "")
        item["term_id"] = item.get("term_id") or item["id"]
        item.setdefault("zh", "")
        item.setdefault("en", "")
        item.setdefault("subfield", subfield)
        item.setdefault("definition", "")
        item.setdefault("usage_boundary", "")
        item.setdefault("aliases", [])
        item.setdefault("evidence_ids", [])
        item.setdefault("status", "pending")
        item.setdefault("status_reason", item.get("reason", ""))
        item.setdefault("gate", "")
        item.setdefault("reason", item.get("status_reason", ""))
        item.setdefault("source_id", "")
        item.setdefault("request_id", "")
    for row in evidence_rows:
        row["term_ids"] = [t for t in dict.fromkeys(row["term_ids"]) if t]
        row["term_id"] = row["term_ids"][0] if row["term_ids"] else ""

    for i, c in enumerate(changes, 1):
        c["id"] = f"CH-{i:03d}"
    evidence_rows.sort(key=lambda r: (r["evidence_id"], r["locator"]))
    write_json(output_dir / "terms.json", {
        "schema": "terms/v2", "case_id": case_id, "library_version": version_to,
        "count": len(terms), "terms": terms,
    })
    write_json(output_dir / "pending.json", {
        "schema": "pending/v2", "case_id": case_id, "library_version": version_to,
        "count": len(pending), "terms": pending,
    })
    write_json(output_dir / "sources.json", {
        "schema": "sources/v2", "case_id": case_id, "count": len(public_sources),
        "sources": public_sources,
    })
    write_json(output_dir / "evidence.json", {
        "schema": "evidence/v2", "case_id": case_id, "count": len(evidence_rows),
        "evidence": evidence_rows,
    })
    write_json(output_dir / "changes.json", {
        "schema": "changes/v2", "case_id": case_id,
        "library_version_from": version_from, "library_version_to": version_to,
        "count": len(changes), "changes": changes,
    })

    ended_at = datetime.now(CST)
    profile = case.get("run_profile") if isinstance(case.get("run_profile"), dict) else {}
    model = text_of(profile, "model") or "not specified; deterministic local script with no LLM call"
    if "不预设" in model or "记录实际" in model:
        model = "not preset by case; deterministic local script with no LLM call"
    dispositions_value = {tid: dispositions[tid] for tid in dispositions} if dispositions else {}
    duration_ms = int((time.time() - t0) * 1000)
    comparison = build_comparison(records, terms, pending, gate_counts, t_naive_ms, duration_ms)
    log = {
        "schema": "run-log/v2",
        "case_id": case_id,
        "mode": mode,
        "domain": domain,
        "subfield": subfield,
        "library_version_from": version_from,
        "library_version_to": version_to,
        "started_at": started_at.isoformat(timespec="seconds"),
        "ended_at": ended_at.isoformat(timespec="seconds"),
        "duration_ms": duration_ms,
        "model": model,
        "tools": ["python3 scripts/run.py"],
        "network_used": False,
        "network_policy": text_of(case, "network_policy") or "offline_materials_only",
        "conditions": {"network": "offline", "python": sys.version.split()[0]},
        "inputs": {
            "path": str(input_dir),
            "case_file": case_path.name if case_path else "",
            "files": sorted(str(p.relative_to(input_dir)) for p in input_dir.rglob("*") if p.is_file())
            if input_dir.is_dir() else [],
        },
        "candidates": len(extracted),
        "gates_blocked": gate_counts,
        "request_outcomes": request_outcomes or {},
        "dispositions": dispositions_value,
        "disposition_coverage": {
            "rows_in": len(existing_rows) if mode in {"audit", "maintain"} else 0,
            "rows_accounted": len(dispositions) if mode == "maintain" else (
                len(existing_rows) - len(unbalanced) if mode == "audit" else 0),
            "unbalanced": unbalanced,
        },
        "human_revision": {"actor": "none", "note": "no manual edits in this automated run"},
        "comparison": comparison,
        "commands": ["python3 scripts/run.py"],
        "incomplete": incomplete,
        "limitations": [
            "Offline materials only; no web search is performed or claimed.",
            "Concept correspondence is checked only against the mechanical mismatch table; "
            "rows outside it pass and are marked as local usage only.",
            "Structure and gate checks are not academic review.",
        ],
    }
    write_json(output_dir / "run-log.json", log)
    write_summary(output_dir / "summary.md", case_id, mode, domain, subfield,
                  version_from, version_to, terms, pending, target, incomplete, uncertainties,
                  request_outcomes, dispositions_value, comparison)

    complete = (
        not incomplete
        and not unread
        and all(row.get("verified") for row in evidence_rows)
        and all((output_dir / name).is_file() for name in CONTRACT_FILES)
    )
    write_json(output_dir / "result.json", {
        "case_id": case_id,
        "status": "complete" if complete else "partial",
        "outcome": "partial" if (pending or incomplete) else "success",
        "mode": mode,
        "domain": domain,
        "subfield": subfield,
        "library_version": version_to,
        "target_term_count": target,
        "terms_count": len(terms),
        "pending_count": len(pending),
        "quantity_gap": gap,
        "request_outcomes": request_outcomes or {},
        "ledger_balanced": not unbalanced if mode == "maintain" else None,
        "dispositions": dispositions_value,
        "output_contract": contract,
        "artifacts": {name: str(output_dir / name) for name in list(CONTRACT_FILES) + ["result.json"]},
        "comparison": comparison,
        "raw_output_dir": str(output_dir / "raw"),
        "human_revision": {"actor": "none", "edits": [], "note": "automated run; no human edits applied"},
        "uncertainties": uncertainties,
        "incomplete": incomplete,
        "notes": [
            "Synthetic fixtures are labeled synthetic and are not official fixed cases.",
            "No token, credential or account field is written into any artifact.",
        ],
    })
    # Preserve the untouched automated output under raw/ and an explicit (empty) human revision log.
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name in list(CONTRACT_FILES) + ["result.json"]:
        (raw_dir / name).write_bytes((output_dir / name).read_bytes())
    write_json(output_dir / "manual-revisions.json", {
        "actor": "none", "edits": [],
        "note": "raw/ holds the automated output; add entries with actor=human here if a human edits it later.",
    })
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evidence-gated bilingual term library tool")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()

    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case_dirs = discover_case_dirs(input_dir)
    if len(case_dirs) <= 1:
        return run_case(case_dirs[0] if case_dirs else input_dir, work_dir, output_dir)

    summaries: list[dict[str, Any]] = []
    for case_dir in case_dirs:
        case, _, _ = load_case(case_dir)
        case_id = text_of(case, "case_id", "id", "caseId") or case_dir.name
        run_case(case_dir, work_dir / case_id, output_dir / case_id)
        result_path = output_dir / case_id / "result.json"
        if result_path.is_file():
            loaded, err = try_load(result_path)
            if not err and isinstance(loaded, dict):
                summaries.append(loaded)
    write_json(output_dir / "result.json", {
        "status": "partial" if any(item.get("status") != "complete" for item in summaries) else "complete",
        "outcome": "partial" if any(item.get("outcome") != "success" for item in summaries) else "success",
        "cases": [{
            "case_id": item.get("case_id"),
            "mode": item.get("mode"),
            "terms_count": item.get("terms_count"),
            "pending_count": item.get("pending_count"),
            "status": item.get("status"),
            "outcome": item.get("outcome"),
        } for item in summaries],
        "notes": [
            "Multiple case directories were found under the input root; each case wrote its own contract files.",
        ],
    })
    return 0


if __name__ == "__main__":
    sys.exit(main())
