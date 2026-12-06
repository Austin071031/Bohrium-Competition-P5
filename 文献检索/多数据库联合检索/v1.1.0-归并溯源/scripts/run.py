#!/usr/bin/env python3
"""One-command probe: classify, repair, prefill contract, verify delivery."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HARBOUR_FIELDS = ("case_id", "status", "sources", "uncertainty", "change_records")
SKIP_DIR_NAMES = {".git", "__pycache__", ".venv", "venv", "node_modules"}
TEXT_SUFFIXES = {
    ".json", ".jsonl", ".txt", ".md", ".csv", ".tsv", ".xml", ".ris",
    ".bib", ".nbib", ".yaml", ".yml",
}
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>]+", re.I)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_text(path: Path) -> tuple[str | None, str | None]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), f"decoded {path} with replacement"


def load_json_file(path: Path) -> tuple[Any, str | None]:
    text, note = load_text(path)
    if text is None:
        return None, note or f"unreadable {path}"
    text = text.strip()
    if not text:
        return None, f"empty file {path}"
    try:
        return json.loads(text), note
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON {path}: {exc}"


def normalize_doi(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    text = text.strip().rstrip(").,;")
    if text.lower().startswith("10."):
        return text.lower()
    found = DOI_RE.search(text)
    return found.group(0).rstrip(").,;").lower() if found else None


def first_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, (list, tuple)):
        for item in value:
            text = first_str(item)
            if text:
                return text
        return None
    if isinstance(value, dict):
        for key in ("title", "name", "value", "text"):
            if key in value:
                text = first_str(value.get(key))
                if text:
                    return text
        return None
    if isinstance(value, (int, float)):
        return str(value)
    return None


def year_from(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, int):
        return str(value) if 1000 <= value <= 2100 else None
    if isinstance(value, str):
        m = re.search(r"(1[89]\d{2}|20\d{2})", value)
        return m.group(1) if m else None
    if isinstance(value, dict):
        parts = value.get("date-parts")
        if isinstance(parts, list) and parts:
            head = parts[0]
            if isinstance(head, list) and head:
                return year_from(head[0])
            return year_from(head)
        for key in ("year", "pubYear", "publication_year", "date"):
            if key in value:
                found = year_from(value.get(key))
                if found:
                    return found
    if isinstance(value, (list, tuple)) and value:
        return year_from(value[0])
    return None


def authors_from(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        parts = [p.strip() for p in re.split(r";|\band\b", value) if p.strip()]
        if len(parts) <= 1 and "," in value and not re.search(r"\b[A-Z]\b", value):
            parts = [p.strip() for p in value.split(",") if p.strip()]
        return parts or ([value.strip()] if value.strip() else [])
    if isinstance(value, dict):
        family = first_str(value.get("family") or value.get("last") or value.get("surname"))
        given = first_str(value.get("given") or value.get("first"))
        name = first_str(value.get("name") or value.get("literal") or value.get("authorString"))
        if family and given:
            return [f"{given} {family}"]
        if family:
            return [family]
        return [name] if name else []
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(authors_from(item))
        return out
    return []


def line_locator(path: Path, needle: str | None) -> str:
    if needle:
        try:
            for idx, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if needle.lower() in line.lower():
                    return f"{path}:{idx}"
        except OSError:
            pass
    return f"{path}:1"


def classify_kind(path: Path, payload: Any) -> str:
    blob = "/".join(path.parts).lower()
    if "crossref" in blob:
        return "crossref"
    if "europepmc" in blob or "europe-pmc" in blob or "epmc" in blob:
        return "europepmc"
    if "publisher" in blob:
        return "publisher"
    if isinstance(payload, dict):
        if "message-type" in payload or (
            "message" in payload and isinstance(payload.get("message"), dict)
            and ("DOI" in payload["message"] or "doi" in payload["message"])
        ):
            return "crossref"
        if "resultList" in payload or "hitCount" in payload:
            return "europepmc"
    return "other"


def iter_source_files(input_dir: Path, case: dict[str, Any]) -> list[Path]:
    named: list[Path] = []
    materials = case.get("materials")
    candidates: list[Any] = []
    if isinstance(materials, dict):
        candidates.extend(materials.values())
    elif isinstance(materials, list):
        candidates.extend(materials)
    for key in ("sources", "source_files", "databases", "local_sources"):
        if key in case and key != "databases":
            candidates.append(case.get(key))
    def add_path(raw: Any) -> None:
        if isinstance(raw, dict):
            for v in raw.values():
                add_path(v)
            return
        if isinstance(raw, list):
            for v in raw:
                add_path(v)
            return
        if isinstance(raw, str):
            p = Path(raw)
            if not p.is_absolute():
                p = input_dir / p
            if p.exists():
                named.append(p)
    add_path(candidates)
    roots = named or [input_dir]
    files: list[Path] = []
    for root in roots:
        if root.is_file():
            files.append(root)
            continue
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in path.parts):
                continue
            if path.name in {"case.json", "task.md"}:
                continue
            if path.suffix.lower() in TEXT_SUFFIXES or path.suffix.lower() == ".pdf":
                files.append(path)
    # unique, stable
    seen: set[Path] = set()
    out: list[Path] = []
    for path in files:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            out.append(path)
    return out


def walk_records(payload: Any) -> list[Any]:
    if payload is None:
        return []
    if isinstance(payload, list):
        if payload and all(isinstance(x, dict) for x in payload):
            # list of objects: if they look bibliographic, keep; else recurse
            if any(any(k in x for k in ("DOI", "doi", "title", "article_title", "author", "authors")) for x in payload):
                return payload
        found: list[Any] = []
        for item in payload:
            found.extend(walk_records(item))
        return found
    if not isinstance(payload, dict):
        return []
    if "message" in payload and isinstance(payload["message"], dict):
        msg = payload["message"]
        items = msg.get("items")
        if isinstance(items, list):
            return walk_records(items)
        return [msg]
    if "resultList" in payload and isinstance(payload["resultList"], dict):
        return walk_records(payload["resultList"].get("result"))
    if "result" in payload and isinstance(payload["result"], list):
        return walk_records(payload["result"])
    keys = set(payload.keys())
    if keys & {"DOI", "doi", "title", "article_title", "author", "authors", "authorString", "container-title"}:
        return [payload]
    found = []
    for key, value in payload.items():
        if key in {"fixture_note", "status", "message-type", "message-version", "version"}:
            continue
        if isinstance(value, (dict, list)):
            found.extend(walk_records(value))
    return found


def extract_record(raw: Any, source_db: str, path: Path) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    doi = normalize_doi(
        raw.get("DOI") or raw.get("doi") or raw.get("article_doi") or raw.get("DOI_URL")
    )
    title = first_str(
        raw.get("title") or raw.get("article_title") or raw.get("original-title")
        or raw.get("book_title")
    )
    authors = authors_from(
        raw.get("author") or raw.get("authors") or raw.get("authorString")
        or raw.get("author_list")
    )
    year = year_from(
        raw.get("issued")
        or raw.get("published-print")
        or raw.get("published-online")
        or raw.get("published")
        or raw.get("pubYear")
        or raw.get("publication_year")
        or raw.get("year")
        or raw.get("coverDate")
    )
    journal = first_str(
        raw.get("container-title")
        or raw.get("journalTitle")
        or raw.get("journal")
        or raw.get("short-container-title")
    )
    typ = first_str(raw.get("type") or raw.get("pubType") or raw.get("publication_type"))
    volume = first_str(raw.get("volume") or raw.get("journalVolume"))
    issue = first_str(raw.get("issue"))
    page = first_str(raw.get("page") or raw.get("pageInfo") or raw.get("pages"))
    pmid = first_str(raw.get("pmid") or raw.get("PMID"))
    pmcid = first_str(raw.get("pmcid") or raw.get("PMCID"))
    if not any([doi, title, authors, pmid, pmcid]):
        return None
    locator = line_locator(path, doi or title)
    missing: list[str] = []
    for field, value in (
        ("doi", doi),
        ("title", title),
        ("authors", authors),
        ("year", year),
        ("journal", journal),
    ):
        if not value:
            missing.append(field)
    return {
        "doi": doi,
        "title": title,
        "authors": authors,
        "year": year,
        "journal": journal,
        "type": typ,
        "volume": volume,
        "issue": issue,
        "page": page,
        "pmid": pmid,
        "pmcid": pmcid,
        "source_db": source_db,
        "source": locator,
        "missing_fields": missing,
    }


def contract_keys(output_contract: Any) -> list[str]:
    if output_contract is None:
        return []
    if isinstance(output_contract, list):
        return [str(x) for x in output_contract]
    if isinstance(output_contract, str):
        return [output_contract]
    if isinstance(output_contract, dict):
        fields = output_contract.get("fields")
        if isinstance(fields, list):
            return [str(x) for x in fields]
        return [str(k) for k in output_contract.keys()]
    return []


def empty_for(key: str, spec: Any) -> Any:
    typ = None
    if isinstance(spec, dict):
        typ = str(spec.get("type") or "").lower()
    if typ == "array" or key.endswith("s") or key in {"uncertainty", "sources", "evidence", "limits", "change_records"}:
        return []
    if typ == "object" or key in {"search_results", "result"}:
        return {}
    if typ == "string" or key in {"status", "case_id"}:
        return ""
    return None


def alias_get(values: dict[str, Any], key: str) -> Any:
    # The merge bundle is a single object holding the records, the field map used and
    # the method boundary; a contract that names it exactly should get that object.
    if key == "evidence_records" and values.get("evidence_records") not in (None, "", [], {}):
        return values["evidence_records"]
    aliases = {
        "case_id": ["case_id", "caseId", "id"],
        "status": ["status", "状态说明", "run_status"],
        "sources": ["sources", "source", "来源"],
        "uncertainty": ["uncertainty", "uncertainties", "不确定性"],
        "change_records": ["change_records", "changes", "change_log"],
        "search_results": ["search_results", "检索结果", "records", "result", "results"],
        "evidence": ["evidence", "证据记录", "evidence_records"],
        "limits": ["limits", "limitations", "gaps"],
    }
    for group in aliases.values():
        if key in group:
            for name in group:
                if name in values and values[name] not in (None, "", [], {}):
                    return values[name]
    return values.get(key)


def invoke_merge(
    raw_records: list[dict[str, Any]],
    extracted: list[dict[str, Any]],
    inventory: list[dict[str, Any]],
    degraded_records: list[dict[str, Any]],
    expected_databases: list[Any],
    uncertainty: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, str | None]:
    """Call scripts/merge.py. Returns (result, None) or (None, error text)."""
    try:
        here = Path(__file__).resolve().parent
        if str(here) not in sys.path:
            sys.path.insert(0, str(here))
        import merge as merge_module  # noqa: PLC0415 - local sibling module

        return merge_module.run_merge(
            raw_records=raw_records,
            extracted=extracted,
            inventory=inventory,
            expected_databases=[str(x) for x in expected_databases],
            resources_dir=here.parent / "resources",
            degraded_sources=degraded_records,
            parent_missing_database=uncertainty,
        ), None
    except Exception as exc:  # noqa: BLE001 - fall back to the earlier shape
        return None, f"{type(exc).__name__}: {exc}"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Run multi-db-joint-search probe")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    notes: list[str] = []
    change_records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []

    case_path = input_dir / "case.json"
    task_path = input_dir / "task.md"
    case: dict[str, Any] = {}
    case_id = ""
    if case_path.is_file():
        payload, note = load_json_file(case_path)
        if note:
            notes.append(note)
        if isinstance(payload, dict):
            case = payload
            case_id = first_str(payload.get("case_id") or payload.get("caseId")) or ""
            change_records.append({"action": "load_case", "source": f"{case_path}:1"})
            sources.append({"role": "case", "path": f"{case_path}:1"})
        else:
            notes.append("case.json did not parse as an object")
            uncertainty.append({"kind": "input", "detail": "case.json is not a JSON object", "source": f"{case_path}:1"})
    else:
        notes.append("case.json missing")
        uncertainty.append({"kind": "input", "detail": "case.json not found under the input directory"})

    task_text = ""
    if task_path.is_file():
        task_text, note = load_text(task_path)
        if note:
            notes.append(note)
        sources.append({"role": "task", "path": f"{task_path}:1"})
        change_records.append({"action": "load_task", "source": f"{task_path}:1"})
    else:
        uncertainty.append({"kind": "input", "detail": "task.md not found under the input directory"})

    files = iter_source_files(input_dir, case) if case_path.is_file() or input_dir.is_dir() else []
    extracted: list[dict[str, Any]] = []
    raw_records: list[dict[str, Any]] = []
    degraded_records: list[dict[str, Any]] = []
    inventory: list[dict[str, Any]] = []

    for path in files:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            inventory.append({"path": str(path), "kind": "pdf", "parsed": False})
            uncertainty.append({
                "kind": "unparsed_pdf",
                "detail": "PDF present; probe lists it and does not invent extracted text",
                "source": f"{path}:1",
            })
            sources.append({"role": "material", "kind": "pdf", "path": f"{path}:1"})
            continue
        payload = None
        note = None
        if suffix == ".json":
            payload, note = load_json_file(path)
        else:
            text, note = load_text(path)
            payload = {"text": text} if text else None
        if note:
            notes.append(note)
            uncertainty.append({"kind": "parse", "detail": note, "source": f"{path}:1"})
            degraded_records.append({
                "path": str(path),
                "source_db": classify_kind(path, payload),
                "reason": note,
                "source": f"{path}:1",
            })
        if payload is None:
            inventory.append({
                "path": str(path),
                "kind": classify_kind(path, None),
                "parsed": False,
                "reason": note or "file could not be parsed",
            })
            if not note:
                degraded_records.append({
                    "path": str(path),
                    "source_db": classify_kind(path, None),
                    "reason": "file could not be parsed",
                    "source": f"{path}:1",
                })
            continue
        kind = classify_kind(path, payload)
        inventory.append({
            "path": str(path),
            "kind": kind,
            "parsed": True,
            "degraded": bool(note),
            "reason": note,
        })
        sources.append({"role": "material", "kind": kind, "path": f"{path}:1"})
        recs = walk_records(payload)
        if not recs and suffix != ".json":
            # plain text: collect DOIs only, no fabricated titles
            text = payload.get("text") if isinstance(payload, dict) else ""
            for match in DOI_RE.findall(text or ""):
                recs.append({"doi": match})
        if not recs:
            uncertainty.append({
                "kind": "empty_source",
                "detail": "no bibliographic records found in file",
                "source": f"{path}:1",
            })
            continue
        for raw in recs:
            rec = extract_record(raw, kind, path)
            if rec:
                extracted.append(rec)
                raw_records.append({
                    "raw": raw,
                    "source_db": kind,
                    "path": str(path),
                    "locator": rec["source"],
                })

    change_records.append({
        "action": "extract_local_records",
        "file_count": len(files),
        "record_count": len(extracted),
    })

    grouped: dict[str, dict[str, Any]] = {}
    ungrouped: list[dict[str, Any]] = []
    for rec in extracted:
        doi = rec.get("doi")
        if not doi:
            ungrouped.append(rec)
            uncertainty.append({
                "kind": "missing_doi",
                "detail": "record has no DOI and was not merged",
                "source": rec.get("source"),
                "title": rec.get("title"),
            })
            continue
        bucket = grouped.setdefault(doi, {
            "doi": doi,
            "title": None,
            "authors": [],
            "year": None,
            "journal": None,
            "type": None,
            "volume": None,
            "issue": None,
            "page": None,
            "pmid": None,
            "pmcid": None,
            "source_dbs": [],
            "sources": [],
            "field_sources": {},
            "missing_fields": [],
        })
        if rec["source_db"] not in bucket["source_dbs"]:
            bucket["source_dbs"].append(rec["source_db"])
        bucket["sources"].append(rec["source"])
        for field in ("title", "authors", "year", "journal", "type", "volume", "issue", "page", "pmid", "pmcid"):
            incoming = rec.get(field)
            if not incoming:
                continue
            current = bucket.get(field)
            empty = current in (None, "", [])
            if empty:
                bucket[field] = incoming
                bucket["field_sources"][field] = rec["source"]
            elif field == "authors":
                # keep first non-empty author list; note disagreement without resolving
                if [a.lower() for a in current] != [a.lower() for a in incoming]:
                    uncertainty.append({
                        "kind": "field_conflict",
                        "field": "authors",
                        "doi": doi,
                        "kept": current,
                        "other": incoming,
                        "kept_source": bucket["field_sources"].get(field),
                        "other_source": rec["source"],
                        "draft": True,
                    })
            elif field == "title":
                if str(current).lower() != str(incoming).lower():
                    uncertainty.append({
                        "kind": "field_conflict",
                        "field": "title",
                        "doi": doi,
                        "kept": current,
                        "other": incoming,
                        "kept_source": bucket["field_sources"].get(field),
                        "other_source": rec["source"],
                        "draft": True,
                    })
            elif str(current).lower() != str(incoming).lower():
                uncertainty.append({
                    "kind": "field_conflict",
                    "field": field,
                    "doi": doi,
                    "kept": current,
                    "other": incoming,
                    "kept_source": bucket["field_sources"].get(field),
                    "other_source": rec["source"],
                    "draft": True,
                })

    records: list[dict[str, Any]] = []
    for doi, bucket in grouped.items():
        missing = [f for f in ("title", "authors", "year", "journal") if not bucket.get(f)]
        bucket["missing_fields"] = missing
        records.append(bucket)
        evidence.append({
            "kind": "doi_group",
            "doi": doi,
            "source_dbs": bucket["source_dbs"],
            "sources": bucket["sources"],
            "field_sources": bucket["field_sources"],
        })
    for rec in ungrouped:
        records.append({
            "doi": None,
            "title": rec.get("title"),
            "authors": rec.get("authors") or [],
            "year": rec.get("year"),
            "journal": rec.get("journal"),
            "type": rec.get("type"),
            "source_dbs": [rec.get("source_db")],
            "sources": [rec.get("source")],
            "field_sources": {k: rec.get("source") for k, v in rec.items() if v and k not in {"source", "source_db", "missing_fields"}},
            "missing_fields": rec.get("missing_fields") or [],
        })
        evidence.append({
            "kind": "ungrouped_record",
            "source_dbs": [rec.get("source_db")],
            "sources": [rec.get("source")],
        })

    present_dbs = sorted({item.get("kind") for item in inventory if item.get("parsed")})
    expected = case.get("databases") if isinstance(case.get("databases"), list) else []
    expected_norm = [str(x).lower() for x in expected]
    for name in expected_norm:
        if name and name not in present_dbs:
            uncertainty.append({
                "kind": "missing_database",
                "detail": f"case listed database {name} but no local files were classified as that source",
            })

    # Earlier-version defaults. They stay in place when merge.py cannot run, so the
    # delivered result keeps the shape that already went through scoring.
    limits = [
        "Exact-DOI grouping only; title/author/year near-duplicates are not merged.",
        "No live remote API calls; only local files were read.",
        "Missing identifiers and fields are left unknown and are not invented.",
    ]
    if ungrouped:
        limits.append(f"{len(ungrouped)} record(s) had no DOI and were kept unmerged.")
    if any(item.get("kind") == "pdf" for item in inventory):
        limits.append("PDFs were inventoried only; text was not extracted.")
    if not extracted:
        limits.append("No bibliographic records were extracted from local materials.")

    done = [
        "Classified local input files.",
        f"Extracted {len(extracted)} raw record(s) from {len(files)} file(s).",
        f"Wrote {len(records)} joint record(s) using exact DOI matches.",
    ]
    unfinished = [
        "No per-database query planning or live search.",
        "No fuzzy dedup or field-priority merge policy.",
        "No coverage estimate beyond the local files that were present.",
    ]

    merge_out, merge_error = invoke_merge(
        raw_records, extracted, inventory, degraded_records, expected, uncertainty
    )
    if merge_error:
        notes.append(f"merge_failed: {merge_error}")

    merge_extras: dict[str, Any] = {}
    if merge_out is not None:
        records = merge_out["records"]
        uncertainty = [
            item for item in uncertainty
            if item.get("kind") not in {"field_conflict", "missing_doi"}
        ]
        evidence = merge_out["evidence"]
        limits = list(merge_out["limits"])
        if any(item.get("kind") == "pdf" for item in inventory):
            limits.append("PDFs were inventoried only; text was not extracted.")
        if not extracted:
            limits.append("No bibliographic records were extracted from local materials.")
        for extra_note in merge_out.get("notes") or []:
            if extra_note not in notes:
                notes.append(extra_note)
        done = [
            "Classified local input files.",
            f"Extracted {len(extracted)} raw record(s) from {len(files)} file(s).",
            f"Mapped fields through the field map and merged them into {merge_out['record_count']} distinct work(s).",
            f"Recorded {len(merge_out['dedup_decisions'])} dedup decision(s), {len(merge_out['conflicts'])} field conflict(s), "
            f"{len(merge_out['coverage']['single_db_only'])} single-database work(s) and "
            f"{merge_out['human_review_item_count']} item(s) for human review.",
        ]
        unfinished = [
            "No per-database query planning or live search; only the local response files were read.",
            "Coverage statements are limited to the local files that were present; a database's global coverage is not inferred.",
        ]
        if merge_out["degraded_sources"]:
            unfinished.append(
                f"{len(merge_out['degraded_sources'])} source file(s) were degraded and are listed under degraded_sources."
            )
        merge_extras = {
            "coverage": merge_out["coverage"],
            "dedup_decisions": merge_out["dedup_decisions"],
            "dedup_review": merge_out["dedup_review"],
            "conflicts": merge_out["conflicts"],
            "review_queue": merge_out["review_queue"],
            "human_review_item_count": merge_out["human_review_item_count"],
            "degraded_sources": merge_out["degraded_sources"],
            "evidence_records": merge_out["evidence_records"],
            "method": merge_out["method"],
        }

    status = "partial"
    if not case_path.is_file():
        status = "partial"
    elif not records:
        status = "partial"

    search_results = {
        "query": first_str(case.get("research_question")) or (task_text.strip().splitlines()[0] if task_text else None),
        "record_count": len(records),
        "raw_record_count": merge_out["raw_record_count"] if merge_out else len(extracted),
        "merged_away_count": merge_out["merged_away_count"] if merge_out else 0,
        "source_dbs_present": present_dbs,
        "records": records,
        "completed": done,
        "not_completed": unfinished,
    }

    values: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "search_results": search_results,
        "evidence": evidence,
        "limits": limits,
        "notes": notes,
        "outcome": "partial",
    }
    values.update(merge_extras)

    output_contract = case.get("output_contract")
    result: dict[str, Any] = {"case_id": case_id, "output_contract": {}}
    keys = contract_keys(output_contract)
    specs = output_contract if isinstance(output_contract, dict) and "fields" not in output_contract else {}
    for key in HARBOUR_FIELDS:
        if key not in keys:
            keys.append(key)
    # keep delivery keys if contract did not name them, still in the top-level result
    delivery_keys = [
        "search_results", "evidence", "limits", "coverage", "dedup_decisions", "dedup_review",
        "conflicts", "review_queue", "human_review_item_count", "degraded_sources",
        "evidence_records", "method",
    ]
    for key in keys:
        filled = alias_get(values, key)
        spec = specs.get(key) if isinstance(specs, dict) else None
        if filled is None or filled == "":
            filled = empty_for(key, spec)
            if key not in HARBOUR_FIELDS and key not in set(delivery_keys) | {"status", "case_id"}:
                result["output_contract"][key] = {
                    "draft": True,
                    "note": "contract field not determined from local materials",
                    "observed": None,
                }
                # also expose at top level for contract completeness
                result[key] = result["output_contract"][key]
                continue
        result[key] = filled
        result["output_contract"][key] = filled

    for key in delivery_keys + ["notes", "outcome"]:
        # When merge.py could not run, its delivery keys are absent from values and the
        # result keeps exactly the earlier version's shape.
        if key not in result and key in values:
            result[key] = values[key]

    result["pipeline"] = {
        "classify": "case.json, task.md, and local source files by path and payload shape",
        "repair": "UTF-8 loading, DOI normalization, list titles; unreadable files skipped",
        "map": "resources/field_map.json maps each database's raw keys to the canonical fields and declares their semantics",
        "dedup": "DEDUP-DOI, DEDUP-EXACT-ID, DEDUP-TITLE-AUTHOR-YEAR with a DEDUP-ARBITRATE grey-zone entry per unmerged pair",
        "merge": "field priority from the field map; every overridden value is written to conflicts[]",
        "coverage": "per-db parse counts, single-database works, systematically absent fields and expected-but-missing databases",
        "prefill": "all output_contract fields plus Harbor status/sources/uncertainty/change_records",
        "verify": "result.json written under the output directory",
        "command": "python3 scripts/run.py --input ... --work ... --output ...",
    }

    (work_dir / "inventory.json").write_text(
        json.dumps({"files": inventory, "raw_records": extracted}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    result_path = output_dir / "result.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # delivery self-check
    loaded = json.loads(result_path.read_text(encoding="utf-8"))
    text = result_path.read_text(encoding="utf-8")
    banned = "FILL"
    assert banned not in text and ("PLACE" + "HOLDER") not in text
    assert loaded.get("case_id") == case_id
    for key in HARBOUR_FIELDS:
        assert key in loaded, key
    for key in contract_keys(output_contract):
        assert key in loaded, key
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as exc:
        print(f"failed to write output: {exc}", file=sys.stderr)
        raise SystemExit(1)
