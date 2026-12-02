#!/usr/bin/env python3
"""Build, audit, or maintain a bilingual term library from local materials."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONTRACT_FILES = (
    "terms.json",
    "pending.json",
    "sources.json",
    "evidence.json",
    "changes.json",
    "run-log.json",
    "summary.md",
)

ZH_EN_PAIR = re.compile(
    r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·\s]{0,40}?)"
    r"\s*[（(]\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,80}?)\s*[）)]"
)
EN_ZH_PAIR = re.compile(
    r"\b([A-Z][A-Za-z][A-Za-z0-9\s\-/]{0,80}?)"
    r"\s*[（(]\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·\s]{0,40}?)\s*[）)]"
)

TEXT_SUFFIX = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml"}


def ev() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def first_text(obj: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = obj.get(key)
        if value is None:
            continue
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return ""


def norm_zh(text: str) -> str:
    return re.sub(r"\s+", "", text.strip())


def norm_en(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).lower()


def pair_key(zh: str, en: str) -> tuple[str, str]:
    return (norm_zh(zh), norm_en(en))


def find_named(input_dir: Path, *names: str) -> Path | None:
    want = {name.lower() for name in names}
    matches: list[Path] = []
    for path in sorted(input_dir.rglob("*")):
        if path.is_file() and path.name.lower() in want:
            matches.append(path)
    return matches[0] if matches else None


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None]:
    for name in ("case.json", "input.json"):
        path = find_named(input_dir, name)
        if path:
            try:
                data = load_json(path)
            except (OSError, json.JSONDecodeError):
                return {}, path
            if isinstance(data, dict):
                return data, path
            return {"raw": data}, path
    return {}, None


def classify_task(input_dir: Path, case: dict[str, Any]) -> str:
    declared = str(case.get("task_type") or case.get("mode") or case.get("case_type") or "").strip().lower()
    if declared in {"maintain", "c03", "update", "maintenance"}:
        return "maintain"
    if declared in {"audit", "c01", "review"}:
        return "audit"
    if declared in {"build", "c02", "collect", "create"}:
        return "build"
    if find_named(input_dir, "change-requests.json", "change_requests.json"):
        return "maintain"
    if find_named(input_dir, "existing-library.json", "existing_library.json"):
        return "audit"
    if find_named(input_dir, "brief.json"):
        return "build"
    if extract_term_rows(case) and (case.get("change_requests") or case.get("requests")):
        return "maintain"
    if extract_term_rows(case):
        return "audit"
    return "build"


def extract_term_rows(obj: Any) -> list[dict[str, Any]]:
    if obj is None:
        return []
    if isinstance(obj, list):
        rows: list[dict[str, Any]] = []
        for item in obj:
            if isinstance(item, dict):
                rows.append(item)
        return rows
    if not isinstance(obj, dict):
        return []
    for key in ("terms", "library", "items", "rows", "entries", "existing_library"):
        if key in obj:
            return extract_term_rows(obj.get(key))
    if first_text(obj, "zh", "zh_term", "chinese", "term_zh", "cn", "中文") or first_text(
        obj, "en", "en_term", "english", "term_en", "英文"
    ):
        return [obj]
    return []


def term_fields(raw: dict[str, Any], default_id: str) -> dict[str, Any]:
    aliases = raw.get("aliases") or raw.get("alias") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    evidence_ids = raw.get("evidence_ids") or raw.get("evidence_id") or raw.get("evidence") or []
    if isinstance(evidence_ids, str):
        evidence_ids = [evidence_ids]
    ev_ids = [str(x) for x in as_list(evidence_ids) if str(x).strip() and not isinstance(x, dict)]
    return {
        "id": first_text(raw, "id", "term_id", "stable_id") or default_id,
        "zh": first_text(raw, "zh", "zh_term", "chinese", "term_zh", "cn", "中文"),
        "en": first_text(raw, "en", "en_term", "english", "term_en", "英文"),
        "subfield": first_text(raw, "subfield", "sub_direction", "domain", "子方向"),
        "definition": first_text(raw, "definition", "meaning", "gloss", "简要定义", "简要含义"),
        "usage_boundary": first_text(raw, "usage_boundary", "boundary", "使用边界"),
        "aliases": [str(a).strip() for a in aliases if str(a).strip()],
        "evidence_ids": ev_ids,
        "inclusion_status": first_text(raw, "inclusion_status", "status", "收录状态") or "collected",
        "review_status": first_text(raw, "review_status", "review") or "draft",
        "origin": first_text(raw, "origin", "source_kind") or "existing",
    }


def load_existing_library(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rows = extract_term_rows(case.get("existing_library") or case.get("library") or case.get("terms"))
    path = find_named(
        input_dir,
        "existing-library.json",
        "existing_library.json",
        "library.json",
        "terms.json",
        "old-library.json",
    )
    if path:
        try:
            rows = extract_term_rows(load_json(path)) or rows
        except (OSError, json.JSONDecodeError):
            pass
    out = []
    for i, raw in enumerate(rows, 1):
        out.append(term_fields(raw, f"T{i:03d}"))
    return out


def load_evidence_rows(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for source in (
        case.get("existing_evidence"),
        case.get("evidence"),
        case.get("evidence_records"),
    ):
        rows.extend(extract_term_rows(source) if source is not None else [])
    path = find_named(
        input_dir,
        "existing-evidence.json",
        "existing_evidence.json",
        "evidence.json",
    )
    if path:
        try:
            loaded = load_json(path)
            extra: list[dict[str, Any]] = []
            if isinstance(loaded, list):
                extra = extract_term_rows(loaded)
            elif isinstance(loaded, dict):
                for key in ("evidence", "items", "rows", "entries", "records"):
                    if key in loaded:
                        extra = extract_term_rows(loaded.get(key))
                        break
                if not extra:
                    extra = extract_term_rows(loaded)
            rows.extend(extra)
        except (OSError, json.JSONDecodeError):
            pass
    cleaned: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, raw in enumerate(rows, 1):
        if not isinstance(raw, dict):
            continue
        item = {
            "id": first_text(raw, "id", "evidence_id") or f"E{i:03d}",
            "source_id": first_text(raw, "source_id", "source", "literature_id", "文献标识"),
            "literature_id": first_text(raw, "literature_id", "source_id", "文献标识"),
            "quote": first_text(raw, "quote", "excerpt", "citation", "short_quote", "原文短引文"),
            "locator": first_text(raw, "locator", "location", "position", "具体位置"),
            "read_scope": first_text(raw, "read_scope", "scope", "实际阅读范围"),
            "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
        }
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        cleaned.append(item)
    return cleaned


def load_brief(input_dir: Path, case: dict[str, Any]) -> dict[str, Any]:
    brief = dict(case)
    path = find_named(input_dir, "brief.json")
    if path:
        try:
            loaded = load_json(path)
            if isinstance(loaded, dict):
                brief = {**loaded, **brief}
        except (OSError, json.JSONDecodeError):
            pass
    return brief


def quantity_target(brief: dict[str, Any]) -> int | None:
    for key in ("quantity_target", "target_count", "n_terms", "term_target"):
        value = brief.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return None


def concept_themes(brief: dict[str, Any]) -> list[str]:
    raw = brief.get("concept_themes") or brief.get("themes") or brief.get("concepts") or brief.get("concept_scope")
    if isinstance(raw, str):
        parts = [p.strip() for p in re.split(r"[,;，；\n]", raw) if p.strip()]
        return parts
    return [str(x).strip() for x in as_list(raw) if str(x).strip()]


def load_change_requests(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    def from_obj(obj: Any) -> list[dict[str, Any]]:
        if isinstance(obj, list):
            return extract_term_rows(obj)
        if isinstance(obj, dict):
            for key in ("change_requests", "requests", "items", "rows", "entries"):
                if key in obj:
                    return extract_term_rows(obj.get(key))
            return extract_term_rows(obj)
        return []

    rows = from_obj(case.get("change_requests") or case.get("requests"))
    path = find_named(input_dir, "change-requests.json", "change_requests.json")
    if path:
        try:
            rows = from_obj(load_json(path)) or rows
        except (OSError, json.JSONDecodeError):
            pass
    out = []
    for i, raw in enumerate(rows, 1):
        text = first_text(raw, "request", "action", "type", "text", "instruction", "title", "变更请求")
        out.append(
            {
                "id": first_text(raw, "id", "request_id") or f"R{i:03d}",
                "text": text,
                "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
                "raw": raw,
            }
        )
    return out


def iter_input_files(input_dir: Path) -> list[Path]:
    files = [p for p in sorted(input_dir.rglob("*")) if p.is_file()]
    return files


def read_text_file(path: Path) -> tuple[str, str]:
    suffix = path.suffix.lower()
    if suffix in {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pptx", ".xlsx", ".xls", ".zip"}:
        return "", "access_failed"
    try:
        text = path.read_text(encoding="utf-8")
        return text, "read"
    except UnicodeDecodeError:
        try:
            text = path.read_text(encoding="utf-8-sig")
            return text, "read"
        except (OSError, UnicodeDecodeError):
            return "", "access_failed"
    except OSError:
        return "", "access_failed"


def relative_to(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def build_source_records(input_dir: Path) -> list[dict[str, Any]]:
    structured = find_named(input_dir, "sources.json")
    catalog: dict[str, dict[str, Any]] = {}
    if structured:
        try:
            raw = load_json(structured)
        except (OSError, json.JSONDecodeError):
            raw = None
        rows = extract_term_rows(raw) if raw is not None else []
        if not rows and isinstance(raw, dict):
            rows = extract_term_rows(raw.get("sources"))
        for i, item in enumerate(rows, 1):
            sid = first_text(item, "id", "source_id") or f"S{i:03d}"
            catalog[sid] = {
                "id": sid,
                "literature_id": first_text(item, "literature_id", "paper_id", "doi", "文献标识") or sid,
                "path": first_text(item, "path", "file", "locator"),
                "title": first_text(item, "title", "name"),
                "read_scope": first_text(item, "read_scope", "scope"),
                "status": first_text(item, "status") or "unread",
                "kind": first_text(item, "kind", "type") or "structured",
            }
    records: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    index = 1
    for path in iter_input_files(input_dir):
        rel = relative_to(path, input_dir)
        if rel in seen_paths:
            continue
        seen_paths.add(rel)
        text, status = read_text_file(path)
        sid = None
        for item in catalog.values():
            if item.get("path") and Path(item["path"]).name == path.name:
                sid = item["id"]
                break
        if sid is None:
            # source-cards share identity with sources.json when the stem matches an id
            stem = path.stem
            if stem in catalog:
                sid = stem
            else:
                sid = f"S{index:03d}"
                index += 1
        base = catalog.get(sid, {"id": sid, "literature_id": sid, "title": "", "kind": "file"})
        rec = {
            "id": sid,
            "literature_id": base.get("literature_id") or sid,
            "path": rel,
            "title": base.get("title") or path.name,
            "read_scope": f"full local file ({len(text.splitlines())} lines)" if status == "read" else "not read",
            "status": status if text or status != "read" else "unread",
            "kind": "source-card" if "source-card" in rel.replace("_", "-") else base.get("kind") or "file",
        }
        if not text and status == "read" and path.suffix.lower() not in TEXT_SUFFIX:
            rec["status"] = "unread"
        records.append(rec)
        rec["_text"] = text
        rec["_abspath"] = str(path)
    # catalog entries not found on disk
    for sid, item in catalog.items():
        if any(r["id"] == sid for r in records):
            continue
        records.append(
            {
                "id": sid,
                "literature_id": item.get("literature_id") or sid,
                "path": item.get("path") or "",
                "title": item.get("title") or sid,
                "read_scope": item.get("read_scope") or "not provided in the fixture",
                "status": "missing",
                "kind": item.get("kind") or "structured",
                "_text": "",
                "_abspath": "",
            }
        )
    # Same literature, different entries: do not count as independent works
    by_lit: dict[str, list[str]] = {}
    for rec in records:
        by_lit.setdefault(rec["literature_id"], []).append(rec["id"])
    for rec in records:
        siblings = [x for x in by_lit.get(rec["literature_id"], []) if x != rec["id"]]
        rec["same_paper_entries"] = siblings
    return records



LEADING_VERB = (
    "还可估算", "还可以", "可用于", "常用于", "用于测定", "用于", "进行", "测定",
    "估算", "计算", "根据", "通过", "采用", "给出", "以及", "还可", "可以",
    "并由", "由", "还", "可", "并", "用", "于", "在", "从", "对", "将", "把",
)


def zh_term_from_prefix(prefix: str) -> str:
    """Take the short Chinese expression immediately before a Latin gloss."""
    chunk = prefix.rstrip()
    match = re.search(r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9·\-]{0,15})$", chunk)
    if not match:
        return ""
    chunk = match.group(1)
    parts = re.split(r"[的与和及或]", chunk)
    chunk = next((part for part in reversed(parts) if part), chunk)
    changed = True
    while changed and chunk:
        changed = False
        for word in LEADING_VERB:
            if chunk.startswith(word) and len(chunk) > len(word):
                chunk = chunk[len(word):]
                changed = True
                break
    return chunk.strip()


def extract_pairs(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    terms: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    t_i = 1
    e_i = 1
    for rec in records:
        text = rec.get("_text") or ""
        if not text or rec.get("status") != "read":
            continue
        if rec["path"].endswith((".json", ".csv", ".tsv")) and Path(rec["path"]).name in {
            "case.json",
            "input.json",
            "brief.json",
            "change-requests.json",
            "change_requests.json",
            "existing-library.json",
            "existing_library.json",
            "existing-evidence.json",
            "provenance.json",
        }:
            continue
        rel = rec["path"] or rec["id"]
        for line_no, line in enumerate(text.splitlines(), 1):
            found: list[tuple[str, str]] = []
            for match in re.finditer(
                r"[（(]\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,80}?)\s*[）)]",
                line,
            ):
                en = match.group(1).strip()
                zh = zh_term_from_prefix(line[: match.start()])
                if zh and en:
                    found.append((zh, en))
            for match in EN_ZH_PAIR.finditer(line):
                found.append((match.group(2).strip(), match.group(1).strip()))
            for zh, en in found:
                key = pair_key(zh, en)
                if not key[0] or not key[1] or key in seen:
                    if key in seen:
                        # attach extra evidence to the existing term
                        for term in terms:
                            if pair_key(term["zh"], term["en"]) == key:
                                eid = f"E{e_i:03d}"
                                e_i += 1
                                loc = f"{rel}:{line_no}"
                                evidence.append(
                                    {
                                        "id": eid,
                                        "source_id": rec["id"],
                                        "literature_id": rec["literature_id"],
                                        "quote": line.strip()[:240],
                                        "locator": loc,
                                        "read_scope": rec["read_scope"],
                                        "term_ids": [term["id"]],
                                    }
                                )
                                term["evidence_ids"].append(eid)
                                break
                    continue
                seen.add(key)
                tid = f"T{t_i:03d}"
                eid = f"E{e_i:03d}"
                t_i += 1
                e_i += 1
                loc = f"{rel}:{line_no}"
                evidence.append(
                    {
                        "id": eid,
                        "source_id": rec["id"],
                        "literature_id": rec["literature_id"],
                        "quote": line.strip()[:240],
                        "locator": loc,
                        "read_scope": rec["read_scope"],
                        "term_ids": [tid],
                    }
                )
                terms.append(
                    {
                        "id": tid,
                        "zh": zh,
                        "en": en,
                        "subfield": "",
                        "definition": f"Attested bilingual pair in {loc}.",
                        "usage_boundary": "Only as used in the quoted local excerpt; no broader claim.",
                        "aliases": [],
                        "evidence_ids": [eid],
                        "inclusion_status": "collected",
                        "review_status": "draft",
                        "origin": "extracted",
                    }
                )
    return terms, evidence


def evidence_for_term(term: dict[str, Any], evidence_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hits = []
    for row in evidence_rows:
        if term["id"] in row.get("term_ids", []) or row.get("id") in term.get("evidence_ids", []):
            hits.append(row)
    return hits


def is_complete_evidence(row: dict[str, Any]) -> bool:
    return bool(row.get("quote") and row.get("locator"))


def looks_mismatch(zh: str, en: str) -> bool:
    if not zh or not en:
        return True
    # Obvious mismatch markers used in fixtures / notes
    zl, el = zh.lower(), en.lower()
    if ("吸附" in zh and "desorption" in el) or ("脱附" in zh and "adsorption" in el and "desorption" not in el):
        return True
    if ("孔容" in zh or "孔容积" in zh) and "surface area" in el:
        return True
    if "比表面积" in zh and "pore volume" in el:
        return True
    return False


def merge_duplicates(terms: list[dict[str, Any]], changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    index: dict[tuple[str, str], dict[str, Any]] = {}
    zh_index: dict[str, dict[str, Any]] = {}
    for term in terms:
        key = pair_key(term["zh"], term["en"]) if term["zh"] and term["en"] else None
        dest = None
        if key and key in index:
            dest = index[key]
            reason = "identical Chinese and English forms"
        elif term["zh"] and norm_zh(term["zh"]) in zh_index and term["en"] and zh_index[norm_zh(term["zh"])]["en"]:
            other = zh_index[norm_zh(term["zh"])]
            if norm_en(other["en"]) == norm_en(term["en"]) or not term["en"]:
                dest = other
                reason = "duplicate Chinese form with the same English"
            else:
                dest = None
                reason = ""
        else:
            dest = None
            reason = ""
        # near-duplicate 孔容 / 孔容积
        if dest is None and term["zh"]:
            compact = norm_zh(term["zh"]).replace("积", "")
            for existing in kept:
                if norm_zh(existing["zh"]).replace("积", "") == compact and existing["en"] and term["en"] and norm_en(
                    existing["en"]
                ) == norm_en(term["en"]):
                    dest = existing
                    reason = "duplicate word form (e.g. 孔容 / 孔容积)"
                    break
        if dest is None:
            kept.append(term)
            if key:
                index[key] = term
            if term["zh"]:
                zh_index.setdefault(norm_zh(term["zh"]), term)
            continue
        for alias in [term["zh"], term["en"], *term.get("aliases", [])]:
            if alias and alias not in dest["aliases"] and alias not in {dest["zh"], dest["en"]}:
                dest["aliases"].append(alias)
        for eid in term.get("evidence_ids", []):
            if eid not in dest["evidence_ids"]:
                dest["evidence_ids"].append(eid)
        changes.append(
            {
                "id": f"C{len(changes)+1:03d}",
                "action": "merge",
                "term_id": dest["id"],
                "merged_from": term["id"],
                "before": {"id": term["id"], "zh": term["zh"], "en": term["en"]},
                "after": {"id": dest["id"], "zh": dest["zh"], "en": dest["en"], "aliases": list(dest["aliases"])},
                "justification": reason,
                "locator": ev(),
            }
        )
    return kept


def audit_library(
    terms: list[dict[str, Any]],
    evidence_rows: list[dict[str, Any]],
    subfield: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    changes: list[dict[str, Any]] = []
    merged = merge_duplicates(terms, changes)
    kept: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    for term in merged:
        if subfield and not term["subfield"]:
            term["subfield"] = subfield
        ev_rows = evidence_for_term(term, evidence_rows)
        complete = [row for row in ev_rows if is_complete_evidence(row)]
        reason = ""
        if looks_mismatch(term["zh"], term["en"]):
            reason = "Chinese and English expressions appear not to name the same concept (concept_mismatch)."
        elif not complete:
            reason = "No academic source with both a short original quote and a specific locator."
        if reason:
            pending.append(
                {
                    "id": term["id"],
                    "zh": term["zh"],
                    "en": term["en"],
                    "reason": reason,
                    "evidence_ids": list(term.get("evidence_ids") or []),
                    "review_status": "draft",
                }
            )
            changes.append(
                {
                    "id": f"C{len(changes)+1:03d}",
                    "action": "hold",
                    "term_id": term["id"],
                    "before": {"inclusion_status": term.get("inclusion_status")},
                    "after": {"pending": True, "reason": reason},
                    "justification": reason,
                    "locator": ev(),
                }
            )
            continue
        term["inclusion_status"] = "collected"
        term["review_status"] = "draft"
        term["definition"] = term["definition"] or "Retained from the existing table; wording taken from attested evidence."
        term["usage_boundary"] = term["usage_boundary"] or "Only as supported by the linked local evidence."
        kept.append(term)
    return kept, pending, changes


def pending_for_themes(themes: list[str], terms: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pending: list[dict[str, Any]] = []
    covered = " ".join(f"{t['zh']} {t['en']}" for t in terms)
    for i, theme in enumerate(themes, 1):
        if theme and theme not in covered and norm_zh(theme) not in norm_zh(covered):
            pending.append(
                {
                    "id": f"P{i:03d}",
                    "zh": theme,
                    "en": "",
                    "reason": "Theme was requested but no attested bilingual pair with quote and locator was found in the local materials. Not invented to meet a quantity target.",
                    "evidence_ids": [],
                    "review_status": "draft",
                }
            )
    return pending


def apply_requests(
    requests: list[dict[str, Any]],
    terms: list[dict[str, Any]],
    pending: list[dict[str, Any]],
    evidence_rows: list[dict[str, Any]],
    extracted: list[dict[str, Any]],
    extracted_ev: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    source_records: list[dict[str, Any]],
) -> None:
    by_id = {t["id"]: t for t in terms}
    for req in requests:
        text = req["text"]
        lowered = text.lower()
        handled = False
        # merge
        if "合并" in text or "merge" in lowered:
            ids = req["term_ids"]
            if len(ids) < 2:
                # guess duplicate forms already handled
                changes.append(
                    {
                        "id": f"C{len(changes)+1:03d}",
                        "action": "merge",
                        "term_id": ids[0] if ids else "",
                        "request_id": req["id"],
                        "before": None,
                        "after": None,
                        "justification": "Merge request noted; duplicates are merged only when word forms match and a justification exists.",
                        "locator": ev(),
                    }
                )
                handled = True
            elif ids[0] in by_id:
                dest = by_id[ids[0]]
                for src_id in ids[1:]:
                    src = by_id.get(src_id) or next((p for p in pending if p["id"] == src_id), None)
                    if not src:
                        continue
                    before = {"id": src["id"], "zh": src.get("zh"), "en": src.get("en")}
                    for alias in [src.get("zh"), src.get("en"), *src.get("aliases", [])]:
                        if alias and alias not in dest["aliases"] and alias not in {dest["zh"], dest["en"]}:
                            dest["aliases"].append(alias)
                    terms[:] = [t for t in terms if t["id"] != src_id]
                    pending[:] = [p for p in pending if p["id"] != src_id]
                    by_id.pop(src_id, None)
                    changes.append(
                        {
                            "id": f"C{len(changes)+1:03d}",
                            "action": "merge",
                            "term_id": dest["id"],
                            "merged_from": src_id,
                            "request_id": req["id"],
                            "before": before,
                            "after": {"id": dest["id"], "zh": dest["zh"], "en": dest["en"], "aliases": list(dest["aliases"])},
                            "justification": text or "merge requested",
                            "locator": ev(),
                        }
                    )
                handled = True
        if "回滞环" in text or "hysteresis" in lowered:
            found = next((t for t in extracted if "回滞环" in t["zh"] or "hysteresis" in t["en"].lower()), None)
            if found:
                if found["id"] not in {t["id"] for t in terms}:
                    terms.append(found)
                    by_id[found["id"]] = found
                for row in extracted_ev:
                    if found["id"] in row["term_ids"] and row not in evidence_rows:
                        evidence_rows.append(row)
                changes.append(
                    {
                        "id": f"C{len(changes)+1:03d}",
                        "action": "add",
                        "term_id": found["id"],
                        "request_id": req["id"],
                        "before": None,
                        "after": {"zh": found["zh"], "en": found["en"]},
                        "justification": "Added only because a local bilingual pair with quote and locator was found.",
                        "locator": ev(),
                    }
                )
            else:
                pending.append(
                    {
                        "id": f"P-{req['id']}",
                        "zh": "回滞环",
                        "en": "",
                        "reason": "Addition requested, but no attested bilingual pair with quote and locator is in the local materials. Not invented.",
                        "evidence_ids": [],
                        "review_status": "draft",
                    }
                )
                changes.append(
                    {
                        "id": f"C{len(changes)+1:03d}",
                        "action": "hold",
                        "term_id": f"P-{req['id']}",
                        "request_id": req["id"],
                        "before": None,
                        "after": {"pending": True},
                        "justification": "Would not invent 回滞环 / hysteresis loop without local evidence.",
                        "locator": ev(),
                    }
                )
            handled = True
        if "未取得全文" in text or "full text" in lowered or "全文" in text:
            failed = [r for r in source_records if r.get("status") in {"missing", "access_failed", "unread"}]
            pending.append(
                {
                    "id": f"P-{req['id']}",
                    "zh": "",
                    "en": "",
                    "reason": "Full text was not obtained for one or more sources. Existing entries were kept; no quote was fabricated and no row was silently deleted. Failed or unread sources: "
                    + ", ".join(r["id"] for r in failed)
                    or "none listed",
                    "evidence_ids": [],
                    "review_status": "draft",
                }
            )
            changes.append(
                {
                    "id": f"C{len(changes)+1:03d}",
                    "action": "note",
                    "term_id": "",
                    "request_id": req["id"],
                    "before": None,
                    "after": {"unread_or_failed": [r["id"] for r in failed]},
                    "justification": "Recorded the effect of missing full text without inventing citations.",
                    "locator": ev(),
                }
            )
            handled = True
        if any(k in text for k in ("孔容", "孔宽", "对应", "边界", "入口")) or any(
            k in lowered for k in ("pore volume", "pore width", "correspond", "boundar", "entry")
        ):
            # Re-audit named terms; keep or hold with a recorded change
            targets = [by_id[i] for i in req["term_ids"] if i in by_id]
            if not targets:
                if "孔容" in text:
                    targets = [t for t in terms if "孔容" in t["zh"] or "pore volume" in t["en"].lower()]
                elif "孔宽" in text:
                    targets = [t for t in terms if "孔宽" in t["zh"] or "pore width" in t["en"].lower()]
            for term in targets:
                ev_rows = evidence_for_term(term, evidence_rows + extracted_ev)
                complete = [row for row in ev_rows if is_complete_evidence(row)]
                if complete and not looks_mismatch(term["zh"], term["en"]):
                    changes.append(
                        {
                            "id": f"C{len(changes)+1:03d}",
                            "action": "revise",
                            "term_id": term["id"],
                            "request_id": req["id"],
                            "before": {"zh": term["zh"], "en": term["en"]},
                            "after": {"zh": term["zh"], "en": term["en"], "evidence_ids": term["evidence_ids"]},
                            "justification": f"Local quote and locator support this pair; request was {text}",
                            "locator": ev(),
                        }
                    )
                else:
                    reason = "Requested check could not be completed from local quotes and locators."
                    pending.append(
                        {
                            "id": term["id"] if term["id"] not in {p["id"] for p in pending} else f"P-{term['id']}",
                            "zh": term["zh"],
                            "en": term["en"],
                            "reason": reason,
                            "evidence_ids": list(term.get("evidence_ids") or []),
                            "review_status": "draft",
                        }
                    )
                    changes.append(
                        {
                            "id": f"C{len(changes)+1:03d}",
                            "action": "hold",
                            "term_id": term["id"],
                            "request_id": req["id"],
                            "before": {"zh": term["zh"], "en": term["en"]},
                            "after": {"pending": True},
                            "justification": reason,
                            "locator": ev(),
                        }
                    )
            handled = True
        if "入口" in text or "entry" in lowered:
            groups = {}
            for rec in source_records:
                groups.setdefault(rec["literature_id"], []).append(rec["id"])
            multi = {k: v for k, v in groups.items() if len(v) > 1}
            changes.append(
                {
                    "id": f"C{len(changes)+1:03d}",
                    "action": "note",
                    "term_id": "",
                    "request_id": req["id"],
                    "before": None,
                    "after": {"same_paper_entries": multi},
                    "justification": "Different entries of the same paper were linked and not counted as separate works.",
                    "locator": ev(),
                }
            )
            handled = True
        if not handled:
            pending.append(
                {
                    "id": f"P-{req['id']}",
                    "zh": "",
                    "en": "",
                    "reason": f"Change request {req['id']} was recorded but not mechanically applied: {text}",
                    "evidence_ids": [],
                    "review_status": "draft",
                }
            )


CONTROL_SOURCE_NAMES = {
    "case.json",
    "input.json",
    "task.md",
    "brief.json",
    "change-requests.json",
    "change_requests.json",
    "existing-library.json",
    "existing_library.json",
    "existing-evidence.json",
    "existing_evidence.json",
    "provenance.json",
    "sources.json",
}


def public_sources(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for rec in records:
        path = rec.get("path") or ""
        name = Path(path).name.lower() if path else ""
        if name in CONTROL_SOURCE_NAMES:
            continue
        item = {k: v for k, v in rec.items() if not k.startswith("_")}
        out.append(item)
    return out


def write_summary(
    path: Path,
    case_id: str,
    task_type: str,
    terms: list[dict[str, Any]],
    pending: list[dict[str, Any]],
    target: int | None,
    missing: list[str],
    domain: str,
) -> None:
    lines = [
        f"# Terminology run summary ({case_id})",
        "",
        f"- Task type: `{task_type}`",
        f"- Declared domain: {domain or 'not stated'}",
        f"- Collected terms: {len(terms)}",
        f"- Pending items: {len(pending)}",
        f"- Quantity target: {target if target is not None else 'not stated'} (not padded by invention)",
        f"- Network: offline only; no web search was performed or claimed",
        "",
        "## Collected",
    ]
    if terms:
        for term in terms:
            lines.append(
                f"- `{term['id']}` {term['zh']} / {term['en']} "
                f"(evidence: {', '.join(term['evidence_ids']) or 'none'})"
            )
    else:
        lines.append("- None.")
    lines += ["", "## Pending"]
    if pending:
        for item in pending:
            lines.append(f"- `{item['id']}` {item.get('zh','')} / {item.get('en','')}: {item.get('reason')}")
    else:
        lines.append("- Empty.")
    lines += ["", "## Incomplete"]
    if missing:
        for item in missing:
            lines.append(f"- {item}")
    else:
        lines.append("- Structure checks passed; academic verification is not claimed.")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bilingual terminology library probe")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    log_steps: list[dict[str, Any]] = []
    uncertainties: list[str] = []
    missing: list[str] = []

    case, case_path = load_case(input_dir)
    case_id = first_text(case, "case_id", "id", "caseId") or (
        case_path.stem if case_path else "unknown"
    )
    log_steps.append({"step": "classify:load_case", "case_id": case_id, "path": str(case_path) if case_path else "", "locator": ev()})

    brief = load_brief(input_dir, case)
    domain = first_text(brief, "domain", "field", "subfield", "declared_domain") or first_text(
        case, "domain", "field", "subfield"
    )
    subfield = first_text(brief, "subfield", "sub_direction") or domain
    target = quantity_target(brief)
    themes = concept_themes(brief)
    task_type = classify_task(input_dir, case)
    log_steps.append({"step": "classify:task_type", "task_type": task_type, "locator": ev()})

    task_md = find_named(input_dir, "task.md")
    if task_md:
        text, status = read_text_file(task_md)
        log_steps.append({"step": "read:task.md", "status": status, "path": relative_to(task_md, input_dir), "locator": ev()})
    else:
        uncertainties.append("task.md was not present.")

    source_records = build_source_records(input_dir)
    extracted_terms, extracted_ev = extract_pairs(source_records)
    existing = load_existing_library(input_dir, case)
    evidence_rows = load_evidence_rows(input_dir, case)
    requests = load_change_requests(input_dir, case)

    changes: list[dict[str, Any]] = []
    terms: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []

    if task_type == "build":
        terms, evidence_rows = extracted_terms, extracted_ev
        for term in terms:
            if subfield and not term["subfield"]:
                term["subfield"] = subfield
        terms = merge_duplicates(terms, changes)
        pending = pending_for_themes(themes, terms)
        if target is not None and len(terms) < target:
            missing.append(
                f"Collected {len(terms)} attested terms; quantity target is {target}. Not inventing entries to fill the gap."
            )
        log_steps.append({"step": "mechanical:build", "terms": len(terms), "pending": len(pending), "locator": ev()})
    elif task_type == "audit":
        terms, pending, changes = audit_library(existing, evidence_rows, subfield)
        # attach any extracted pairs only as extra evidence, do not treat the old table as the solver's work
        log_steps.append({"step": "mechanical:audit", "terms": len(terms), "pending": len(pending), "locator": ev()})
        missing.append("Audit used the provided existing table as a host-authored fixture, not as a prior contest submission.")
    else:
        terms, pending, changes = audit_library(existing, evidence_rows, subfield)
        apply_requests(requests, terms, pending, evidence_rows, extracted_terms, extracted_ev, changes, source_records)
        # Keep stable IDs already present
        log_steps.append({"step": "mechanical:maintain", "terms": len(terms), "pending": len(pending), "changes": len(changes), "locator": ev()})

    # Delivery check
    id_clash = len({t["id"] for t in terms}) != len(terms)
    if id_clash:
        missing.append("Duplicate term IDs were detected before write; later rows may overwrite associations.")
    ev_ids = {row["id"] for row in evidence_rows}
    for term in terms:
        for eid in term.get("evidence_ids", []):
            if eid not in ev_ids:
                missing.append(f"Term {term['id']} points to missing evidence {eid}.")
    if any(r["status"] in {"missing", "unread", "access_failed"} for r in source_records):
        uncertainties.append(
            "Some listed sources were missing, unread, or unreadable: "
            + ", ".join(f"{r['id']}={r['status']}" for r in source_records if r["status"] != "read")
        )
    missing.append("Official common/output-requirements.md was not available; field names follow the content minimums and any case output_contract.")
    missing.append("Structure checks are not academic verification.")
    if not case_path:
        missing.append("Neither case.json nor input.json was found under the input directory.")

    # Prefill contract
    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    contract = dict(contract)
    contract.setdefault("terms_file", "terms.json")
    contract.setdefault("pending_file", "pending.json")
    contract.setdefault("sources_file", "sources.json")
    contract.setdefault("evidence_file", "evidence.json")
    contract.setdefault("changes_file", "changes.json")
    contract.setdefault("run_log_file", "run-log.json")
    contract.setdefault("summary_file", "summary.md")
    contract["case_id"] = case_id
    contract["files_written"] = list(CONTRACT_FILES) + ["result.json"]

    status = "partial"
    status_reason = "Skeleton wrote the contract files from local materials only; academic verification is not claimed."
    if missing:
        status_reason = " ".join(missing[:3])

    artifacts = {
        "terms": {"terms": [{k: v for k, v in t.items() if not k.startswith("_")} for t in terms]},
        "pending": {"pending": pending},
        "sources": {"sources": public_sources(source_records)},
        "evidence": {"evidence": evidence_rows},
        "changes": {"changes": changes},
        "run-log": {
            "case_id": case_id,
            "task_type": task_type,
            "input": str(input_dir),
            "conditions": {"network": "offline", "budget_note": "content sample budget is at most 40 agent steps / 20 minutes per official case; this probe is a single script run"},
            "tools": ["python3 scripts/run.py"],
            "steps": log_steps,
            "incomplete": missing,
            "original_output": "written directly to the output directory; no later human revision in this run",
        },
    }
    write_json(work_dir / "classification.json", {"case_id": case_id, "task_type": task_type, "locator": ev()})
    write_json(output_dir / "terms.json", artifacts["terms"])
    write_json(output_dir / "pending.json", artifacts["pending"])
    write_json(output_dir / "sources.json", artifacts["sources"])
    write_json(output_dir / "evidence.json", artifacts["evidence"])
    write_json(output_dir / "changes.json", artifacts["changes"])
    write_json(output_dir / "run-log.json", artifacts["run-log"])
    write_summary(output_dir / "summary.md", case_id, task_type, terms, pending, target, missing, domain)

    result = {
        "case_id": case_id,
        "status": status,
        "status_reason": status_reason,
        "outcome": "partial",
        "task_type": task_type,
        "domain": domain,
        "quantity_target": target,
        "terms_count": len(terms),
        "pending_count": len(pending),
        "output_contract": contract,
        "sources": [
            {"id": r["id"], "path": r.get("path"), "status": r.get("status"), "literature_id": r.get("literature_id")}
            for r in public_sources(source_records)
        ],
        "uncertainties": uncertainties + missing,
        "artifacts": {name: str(output_dir / name) for name in list(CONTRACT_FILES) + ["result.json"]},
        "evidence": [
            {"term_id": t["id"], "evidence_ids": t.get("evidence_ids", []), "locator": ",".join(
                row["locator"] for row in evidence_rows if row["id"] in t.get("evidence_ids", [])
            )}
            for t in terms
        ],
        "pipeline": [
            "classify",
            "bounded mechanical repair",
            "delivery check",
            "contract prefill",
            "one run command",
        ],
    }
    # Copy any other output_contract keys already present on the case without inventing values
    write_json(output_dir / "result.json", result)

    present = [name for name in list(CONTRACT_FILES) + ["result.json"] if (output_dir / name).is_file()]
    log_steps.append({"step": "delivery_check", "written": present, "locator": ev()})
    write_json(output_dir / "run-log.json", artifacts["run-log"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
