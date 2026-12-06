#!/usr/bin/env python3
"""Latest-literature tracking probe: snapshot diff, dedup, contract prefill.

One command. Stdlib only. No live remote claims.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
ARXIV_RE = re.compile(r"(?:arxiv:)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)
SPACE_RE = re.compile(r"\s+")
SNAPSHOT_HINTS = ("snapshot", "previous", "prev", "last", "baseline", "prior", "seen")
CURRENT_HINTS = ("current", "import", "incoming", "window", "latest", "new", "increment")


def _first_existing(*candidates: Path | None) -> Path | None:
    for c in candidates:
        if c is not None and c.exists():
            return c
    return None


def resolve_dirs() -> tuple[Path, Path, Path]:
    cwd = Path.cwd()
    input_dir = _first_existing(
        Path(os.environ["INPUT_DIR"]) if os.environ.get("INPUT_DIR") else None,
        Path("/input"),
        cwd / "input",
        cwd.parent / "input",
    )
    if input_dir is None:
        input_dir = Path("/input")
    work_dir = Path(os.environ["WORK_DIR"]) if os.environ.get("WORK_DIR") else Path("/app/work")
    if not work_dir.exists():
        alt = cwd / "work"
        work_dir = alt if alt.exists() or not Path("/app").exists() else work_dir
    output_dir = Path(os.environ["OUTPUT_DIR"]) if os.environ.get("OUTPUT_DIR") else Path("/app/output")
    if not output_dir.exists():
        alt = cwd / "output"
        if Path("/app").exists():
            pass
        else:
            output_dir = alt
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return input_dir, work_dir, output_dir


def load_json(path: Path) -> Any:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeDecodeError, UnicodeError):
            continue
    return json.loads(raw.decode("utf-8", errors="replace"))


def locate_input_file(input_dir: Path, name: str) -> Path | None:
    raw = Path(name)
    candidates = []
    if raw.is_absolute():
        candidates.append(raw)
    else:
        candidates.extend(
            [
                input_dir / raw,
                input_dir / raw.name,
                Path("/input") / raw,
                Path("/input") / raw.name,
            ]
        )
    return _first_existing(*candidates)


def line_of(path: Path, needle: str | None) -> str:
    if not needle or not path.exists() or path.suffix.lower() not in {".json", ".jsonl", ".txt", ".md", ".csv", ".tsv"}:
        return f"{path.name}"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return f"{path.name}"
    key = needle.strip()
    if not key:
        return f"{path.name}"
    lowered = key.casefold()
    for i, line in enumerate(text.splitlines(), 1):
        if key in line or lowered in line.casefold():
            return f"{path.name}:{i}"
    return f"{path.name}"


def normalize_doi(value: Any) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    m = DOI_RE.search(text)
    return m.group(0).lower().rstrip(" .)") if m else None


def normalize_arxiv(value: Any) -> str | None:
    if not value:
        return None
    m = ARXIV_RE.search(str(value))
    return m.group(1) if m else None


def normalize_title(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.casefold()
    text = PUNCT_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def first_author_key(authors: Any) -> str:
    if not authors:
        return ""
    first = authors[0] if isinstance(authors, list) else authors
    if isinstance(first, dict):
        family = first.get("family") or first.get("last") or first.get("name") or ""
        return normalize_title(family)
    text = str(first)
    # "Ada Li" -> li ; "Li, Ada" -> li
    if "," in text:
        text = text.split(",", 1)[0]
    parts = text.replace(".", " ").split()
    return normalize_title(parts[-1] if parts else text)


def parse_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and 1900 < value < 2100:
        return f"{int(value):04d}"
    if isinstance(value, dict) and "date-parts" in value:
        parts = value["date-parts"]
        if parts and isinstance(parts[0], list) and parts[0]:
            nums = [int(x) for x in parts[0][:3]]
            if len(nums) == 1:
                return f"{nums[0]:04d}"
            if len(nums) == 2:
                return f"{nums[0]:04d}-{nums[1]:02d}"
            return f"{nums[0]:04d}-{nums[1]:02d}-{nums[2]:02d}"
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m", "%Y"):
        try:
            dt = datetime.strptime(text[: len("2000-01-01") if fmt == "%Y-%m-%d" else len(fmt) + 2], fmt)
            if fmt == "%Y":
                return f"{dt.year:04d}"
            if fmt == "%Y-%m":
                return f"{dt.year:04d}-{dt.month:02d}"
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = re.search(r"(19|20)\d{2}", text)
    return m.group(0) if m else None


def as_record_list(payload: Any, source: Path, breadcrumbs: str = "$") -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, list):
            if node and all(isinstance(x, dict) for x in node):
                for i, item in enumerate(node):
                    rec = dict(item)
                    rec.setdefault("_source_file", str(source))
                    rec.setdefault("_source_path", f"{path}[{i}]")
                    records.append(rec)
            else:
                for i, item in enumerate(node):
                    walk(item, f"{path}[{i}]")
            return
        if not isinstance(node, dict):
            return
        # Crossref-style wrapper
        if isinstance(node.get("message"), dict) and "items" in node["message"]:
            walk(node["message"]["items"], f"{path}.message.items")
            return
        if isinstance(node.get("items"), list):
            walk(node["items"], f"{path}.items")
            return
        for key in ("records", "papers", "documents", "entries", "results", "candidates", "works"):
            if isinstance(node.get(key), list):
                walk(node[key], f"{path}.{key}")
                return
        if looks_like_record(node):
            rec = dict(node)
            rec.setdefault("_source_file", str(source))
            rec.setdefault("_source_path", path)
            records.append(rec)
            return
        for k, v in node.items():
            if k in {"comment", "label", "description"}:
                continue
            if isinstance(v, (list, dict)):
                walk(v, f"{path}.{k}")

    walk(payload, breadcrumbs)
    return records


def looks_like_record(node: dict[str, Any]) -> bool:
    keys = {str(k).lower() for k in node.keys()}
    markers = {
        "doi",
        "title",
        "arxiv",
        "pmid",
        "pmcid",
        "authors",
        "author",
        "journal",
        "container-title",
        "version",
        "date",
        "issued",
        "published",
    }
    return bool(keys & markers)


def iter_material_files(input_dir: Path, case: dict[str, Any]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path | None) -> None:
        if path is None or not path.exists() or not path.is_file():
            return
        resolved = path.resolve()
        if resolved in seen or resolved.name in {"case.json", "task.md"}:
            return
        if resolved.suffix.lower() in {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".zip"}:
            return
        seen.add(resolved)
        files.append(resolved)

    def harvest(node: Any) -> None:
        if isinstance(node, str) and any(sep in node for sep in ("/", ".json", ".jsonl", ".csv", ".tsv", ".xml", ".ris", ".bib", ".md", ".txt", ".pdf")):
            add(locate_input_file(input_dir, node))
        elif isinstance(node, list):
            for item in node:
                harvest(item)
        elif isinstance(node, dict):
            for v in node.values():
                harvest(v)

    harvest(case.get("materials"))
    harvest(case.get("snapshot"))
    harvest(case.get("previous_snapshot"))
    harvest(case.get("current_import"))
    harvest(case.get("imports"))
    harvest(case.get("sources"))
    if input_dir.exists():
        for path in sorted(input_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".json", ".jsonl", ".csv", ".tsv", ".xml", ".ris", ".bib"}:
                add(path)
    return files


def classify_bucket(path: Path, case_hint: str | None) -> str:
    if case_hint in {"snapshot", "current", "metadata"}:
        return case_hint
    name = path.name.lower()
    if any(h in name for h in SNAPSHOT_HINTS):
        return "snapshot"
    if "crossref" in name or "europepmc" in name or "publisher" in name or "metadata" in name or "response" in name:
        return "metadata"
    if any(h in name for h in CURRENT_HINTS):
        return "current"
    return "current"


def hinted_paths(case: dict[str, Any]) -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = {"snapshot": set(), "current": set(), "metadata": set()}

    def remember(node: Any, bucket: str) -> None:
        if isinstance(node, str):
            mapping[bucket].add(Path(node).name.lower())
            mapping[bucket].add(node.lower())
        elif isinstance(node, list):
            for item in node:
                remember(item, bucket)
        elif isinstance(node, dict):
            for v in node.values():
                remember(v, bucket)

    materials = case.get("materials") if isinstance(case.get("materials"), dict) else {}
    for key, bucket in (
        ("previous_snapshot", "snapshot"),
        ("snapshot", "snapshot"),
        ("last_snapshot", "snapshot"),
        ("baseline", "snapshot"),
        ("current_import", "current"),
        ("current", "current"),
        ("imports", "current"),
        ("incoming", "current"),
        ("crossref_responses", "metadata"),
        ("europepmc_responses", "metadata"),
        ("publisher_responses", "metadata"),
        ("metadata", "metadata"),
    ):
        if key in case:
            remember(case.get(key), bucket)
        if key in materials:
            remember(materials.get(key), bucket)
    return mapping


def load_tabular(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if path.suffix.lower() == ".jsonl":
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                obj.setdefault("_source_file", str(path))
                obj.setdefault("_source_path", f"$.{i}")
                records.append(obj)
        return records
    if path.suffix.lower() in {".csv", ".tsv"}:
        delim = "\t" if path.suffix.lower() == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for i, row in enumerate(csv.DictReader(fh, delimiter=delim), 1):
                rec = dict(row)
                rec["_source_file"] = str(path)
                rec["_source_path"] = f"row[{i}]"
                records.append(rec)
        return records
    if path.suffix.lower() == ".json":
        return as_record_list(load_json(path), path)
    # Other text: do not invent records from labels.
    return records


def flatten_authors(rec: dict[str, Any]) -> list[str]:
    raw = rec.get("authors") or rec.get("author") or []
    names: list[str] = []
    if isinstance(raw, str):
        return [part.strip() for part in re.split(r";|, and | and ", raw) if part.strip()]
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                given = item.get("given") or item.get("first") or ""
                family = item.get("family") or item.get("last") or item.get("name") or ""
                names.append(f"{given} {family}".strip() or str(family))
            else:
                names.append(str(item))
    return names


def normalize_record(rec: dict[str, Any], bucket: str) -> dict[str, Any]:
    source = Path(str(rec.get("_source_file") or rec.get("source") or "unknown"))
    title = rec.get("title")
    if isinstance(title, list):
        title = title[0] if title else ""
    doi = normalize_doi(rec.get("doi") or rec.get("DOI"))
    arxiv = normalize_arxiv(rec.get("arxiv") or rec.get("arXiv") or rec.get("arxiv_id"))
    if not arxiv:
        arxiv = normalize_arxiv(title) or normalize_arxiv(rec.get("id") or rec.get("identifier"))
    identifiers = rec.get("identifiers") or rec.get("id")
    if not doi and isinstance(identifiers, list):
        for ident in identifiers:
            if isinstance(ident, dict):
                doi = doi or normalize_doi(ident.get("value") or ident.get("id"))
                arxiv = arxiv or normalize_arxiv(ident.get("value") or ident.get("id"))
            else:
                doi = doi or normalize_doi(ident)
                arxiv = arxiv or normalize_arxiv(ident)
    raw_date = (
        rec.get("date")
        or rec.get("issued")
        or rec.get("published")
        or rec.get("publication_date")
        or rec.get("year")
    )
    date_value = parse_date(raw_date)
    authors = flatten_authors(rec)
    title_key = normalize_title(title)
    author_key = first_author_key(authors or rec.get("author"))
    if doi:
        key = f"doi:{doi}"
        key_rule = "doi"
    elif arxiv:
        key = f"arxiv:{arxiv}"
        key_rule = "arxiv"
    elif title_key and author_key:
        key = f"title-author:{title_key}|{author_key}"
        key_rule = "title+first-author"
    elif title_key:
        key = f"title:{title_key}"
        key_rule = "title"
    else:
        key = f"row:{source.name}:{rec.get('_source_path')}"
        key_rule = "row-fallback"
    locator_needle = doi or arxiv or (str(title)[:80] if title else None)
    locator = line_of(source, locator_needle)
    journal = rec.get("journal") or rec.get("container-title") or rec.get("venue")
    if isinstance(journal, list):
        journal = journal[0] if journal else None
    version = rec.get("version") or rec.get("status") or rec.get("type")
    retracted = bool(rec.get("retracted") or rec.get("retraction") or (str(version).lower() == "retracted"))
    return {
        "key": key,
        "key_rule": key_rule,
        "doi": doi,
        "arxiv": arxiv,
        "title": str(title).strip() if title else None,
        "title_key": title_key or None,
        "authors": authors,
        "journal": str(journal) if journal else None,
        "date": date_value,
        "raw_date": raw_date,
        "version": str(version) if version else None,
        "retracted": retracted,
        "bucket": bucket,
        "source_file": source.name,
        "source_locator": locator,
        "raw_source_path": rec.get("_source_path"),
    }


def merge_identity(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Collapse records that share DOI, arXiv, or title+author into one key."""
    groups: dict[str, dict[str, Any]] = {}
    alias: dict[str, str] = {}

    def root(k: str) -> str:
        seen = set()
        while k in alias and k not in seen:
            seen.add(k)
            k = alias[k]
        return k

    def unite(a: str, b: str) -> str:
        ra, rb = root(a), root(b)
        if ra == rb:
            return ra
        alias[rb] = ra
        if rb in groups:
            groups[ra]["members"].extend(groups.pop(rb)["members"])
        return ra

    for rec in records:
        ids = [rec["key"]]
        if rec.get("doi"):
            ids.append(f"doi:{rec['doi']}")
        if rec.get("arxiv"):
            ids.append(f"arxiv:{rec['arxiv']}")
        if rec.get("title_key") and rec.get("authors"):
            ids.append(f"title-author:{rec['title_key']}|{first_author_key(rec['authors'])}")
        primary = ids[0]
        if primary not in groups and root(primary) not in groups:
            groups[primary] = {"members": []}
        target = root(primary)
        if target not in groups:
            groups[target] = {"members": []}
        for other in ids[1:]:
            if other in groups or other in alias or any(m.get("key") == other for m in groups[target]["members"]):
                target = unite(target, other)
            else:
                alias[other] = target
        groups[target]["members"].append(rec)

    merged: dict[str, dict[str, Any]] = {}
    for key, group in groups.items():
        members = group["members"]
        base = dict(members[0])
        for extra in members[1:]:
            for field in ("doi", "arxiv", "title", "journal", "date", "version"):
                if not base.get(field) and extra.get(field):
                    base[field] = extra[field]
            if extra.get("retracted"):
                base["retracted"] = True
            for a in extra.get("authors") or []:
                if a not in base["authors"]:
                    base["authors"].append(a)
        base["members"] = members
        base["key"] = key
        merged[key] = base
    return merged


def in_window(rec: dict[str, Any], window: dict[str, Any] | None) -> str:
    if not window:
        return "unspecified"
    start = parse_date(window.get("start") or window.get("from") or window.get("begin"))
    end = parse_date(window.get("end") or window.get("to") or window.get("until"))
    current = rec.get("date")
    if not current:
        return "unknown"
    # Compare on the shared precision (year / month / day) by padding only to the shortest.
    def key(s: str) -> str:
        return s

    if start and key(current) < key(start)[: len(current)]:
        return "before"
    if end and key(current) > key(end)[: len(current)] and not (len(current) < len(end) and end.startswith(current)):
        # year-only 2024 vs end 2024-03-31 should still count as in-window / unknown-precision
        if len(current) < len(end) and end.startswith(current):
            return "unknown"
        if len(current) >= len(end) and current[: len(end)] > end:
            return "after"
        if len(current) >= len(end):
            return "after" if current[: len(end)] > end else "in"
        return "unknown"
    return "in"


def classify_and_load(input_dir: Path) -> dict[str, Any]:
    missing: list[str] = []
    case_path = locate_input_file(input_dir, "case.json") or (input_dir / "case.json")
    task_path = locate_input_file(input_dir, "task.md") or (input_dir / "task.md")
    case: dict[str, Any] = {}
    if case_path.exists():
        try:
            loaded = load_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
            else:
                missing.append("case.json is not an object")
        except (OSError, json.JSONDecodeError, UnicodeError, ValueError) as exc:
            missing.append(f"case.json could not be read ({type(exc).__name__})")
    else:
        missing.append("case.json not found under the input directory")
    try:
        task_text = task_path.read_text(encoding="utf-8-sig", errors="replace") if task_path.exists() else ""
    except OSError:
        task_text = ""
    if not task_path.exists():
        missing.append("task.md not found under the input directory")
    hints = hinted_paths(case)
    files = iter_material_files(input_dir, case)
    buckets = {"snapshot": [], "current": [], "metadata": [], "unparsed": []}
    for path in files:
        hinted = None
        lname = path.name.lower()
        for bucket, names in hints.items():
            if lname in names or str(path).lower() in names:
                hinted = bucket
                break
        bucket = classify_bucket(path, hinted)
        try:
            recs = load_tabular(path)
        except (OSError, json.JSONDecodeError, csv.Error, UnicodeError) as exc:
            buckets["unparsed"].append({"file": path.name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        if not recs:
            if path.suffix.lower() not in {".pdf", ".md", ".txt", ".xml", ".ris", ".bib"}:
                buckets["unparsed"].append({"file": path.name, "error": "no bibliographic records parsed"})
            continue
        for rec in recs:
            buckets[bucket].append(normalize_record(rec, bucket))
    return {
        "case": case,
        "case_path": case_path,
        "task_path": task_path,
        "task_text": task_text,
        "files": files,
        "buckets": buckets,
        "missing": missing,
    }


def decide(classified: dict[str, Any]) -> dict[str, Any]:
    snapshot = merge_identity(classified["buckets"]["snapshot"])
    current = merge_identity(classified["buckets"]["current"] + classified["buckets"]["metadata"])
    window = classified["case"].get("window") if isinstance(classified["case"].get("window"), dict) else None
    decisions: list[dict[str, Any]] = []
    used_snapshot: set[str] = set()

    def match_snapshot(item: dict[str, Any]) -> dict[str, Any] | None:
        keys = {item["key"]}
        if item.get("doi"):
            keys.add(f"doi:{item['doi']}")
        if item.get("arxiv"):
            keys.add(f"arxiv:{item['arxiv']}")
        if item.get("title_key") and item.get("authors"):
            keys.add(f"title-author:{item['title_key']}|{first_author_key(item['authors'])}")
        for snap_key, snap in snapshot.items():
            snap_ids = {snap_key}
            if snap.get("doi"):
                snap_ids.add(f"doi:{snap['doi']}")
            if snap.get("arxiv"):
                snap_ids.add(f"arxiv:{snap['arxiv']}")
            if snap.get("title_key") and snap.get("authors"):
                snap_ids.add(f"title-author:{snap['title_key']}|{first_author_key(snap['authors'])}")
            if keys & snap_ids:
                used_snapshot.add(snap_key)
                return snap
        return None

    for key, item in current.items():
        prior = match_snapshot(item)
        prior_public = {k: v for k, v in prior.items() if k != "members"} if prior else None
        members = item.get("members") or [item]
        duplicate_sources = sorted({m.get("source_locator") or m.get("source_file") for m in members if m.get("source_locator") or m.get("source_file")})
        window_flag = in_window(item, window)
        change_bits = []
        if prior:
            if prior.get("doi") != item.get("doi") and item.get("doi") and prior.get("doi"):
                change_bits.append("doi-changed")
            if not prior.get("doi") and item.get("doi"):
                change_bits.append("doi-added")
            if prior.get("arxiv") and item.get("doi") and (prior.get("version") or "") != (item.get("version") or ""):
                change_bits.append("version-changed")
            if (prior.get("version") or "") != (item.get("version") or "") and (item.get("version") or prior.get("version")):
                if "version-changed" not in change_bits:
                    change_bits.append("version-changed")
            if prior.get("retracted") != item.get("retracted") and item.get("retracted"):
                change_bits.append("retracted")
            if prior.get("journal") != item.get("journal") and item.get("journal") and not prior.get("journal"):
                change_bits.append("venue-added")
            decision = "update" if change_bits else "already_seen"
            reason = (
                f"matched snapshot via {item['key_rule']}; changes: {', '.join(change_bits)}"
                if change_bits
                else f"already present in previous snapshot under {item['key_rule']}"
            )
        else:
            decision = "new"
            reason = f"no snapshot match for {item['key_rule']} {item['key']}"
            if window_flag == "before":
                reason += "; date is before the stated window (possible delayed import or late index)"
        if len(members) > 1:
            reason += f"; collapsed {len(members)} local records"
        decisions.append(
            {
                "key": key,
                "decision": decision,
                "reason": reason,
                "window": window_flag,
                "changes": change_bits,
                "duplicate_in_window": len(members) > 1,
                "duplicate_sources": duplicate_sources,
                "record": {k: v for k, v in item.items() if k != "members"},
                "member_count": len(members),
                "evidence": item.get("source_locator"),
                "snapshot_evidence": (prior or {}).get("source_locator"),
                "snapshot_record": prior_public,
            }
        )

    # Prefer a stable order: new, update, already_seen; then key.
    rank = {"new": 0, "update": 1, "already_seen": 2}
    decisions.sort(key=lambda d: (rank.get(d["decision"], 9), d["key"]))
    return {
        "snapshot_count": len(snapshot),
        "current_count": len(current),
        "decisions": decisions,
        "unused_snapshot": [snapshot[k] for k in snapshot if k not in used_snapshot],
        "window": window,
    }


def public_record(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": rec.get("title"),
        "authors": rec.get("authors") or [],
        "doi": rec.get("doi"),
        "arxiv": rec.get("arxiv"),
        "journal": rec.get("journal"),
        "date": rec.get("date"),
        "version": rec.get("version"),
        "source_locator": rec.get("source_locator"),
        "dedup_key": rec.get("key"),
    }


def contract_field_names(case: dict[str, Any]) -> list[str]:
    defaults = [
        "case_id",
        "检索结果",
        "证据记录",
        "状态说明",
        "status",
        "sources",
        "uncertainty",
        "change_records",
    ]
    oc = case.get("output_contract")
    names: list[str] = []
    if isinstance(oc, list):
        names = [str(x) for x in oc]
    elif isinstance(oc, dict):
        if isinstance(oc.get("fields"), list):
            names = [str(x) for x in oc["fields"]]
        elif oc and all(not isinstance(v, (dict, list)) or v == {} for v in oc.values()) or (
            oc and set(map(type, oc.values())) <= {dict, type(None), str, list}
            and "fields" not in oc
        ):
            names = [str(k) for k in oc.keys()]
    # Keep declared names first, then required defaults if absent.
    ordered = []
    seen = set()
    for name in names + defaults:
        if name not in seen:
            ordered.append(name)
            seen.add(name)
    return ordered


def pick_status(missing: list[str], decided: dict[str, Any], classified: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    completed = []
    incomplete = list(missing)
    if classified["buckets"]["snapshot"]:
        completed.append("loaded previous snapshot")
    else:
        incomplete.append("no previous snapshot records found")
    if classified["buckets"]["current"] or classified["buckets"]["metadata"]:
        completed.append("loaded current or local metadata records")
    else:
        incomplete.append("no current import records found")
    if decided["decisions"]:
        completed.append("wrote incremental decisions")
    if classified["buckets"]["unparsed"]:
        incomplete.append("some material files could not be parsed into records")
    if "case.json not found under the input directory" in missing:
        return "failed", completed, incomplete
    if incomplete:
        return "partial", completed, incomplete
    return "success", completed, incomplete


def prefill_payload(classified: dict[str, Any], decided: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    case = classified["case"]
    case_id = case.get("case_id") or case.get("id") or "unknown"
    decisions = decided["decisions"]
    new_items = [d for d in decisions if d["decision"] == "new"]
    updates = [d for d in decisions if d["decision"] == "update"]
    seen = [d for d in decisions if d["decision"] == "already_seen"]
    alerts = []
    for d in new_items + updates:
        kind = "new_find" if d["decision"] == "new" else "version_update"
        if "retracted" in d["changes"]:
            kind = "retraction_or_correction"
        alerts.append(
            {
                "kind": kind,
                "title": d["record"].get("title"),
                "doi": d["record"].get("doi"),
                "arxiv": d["record"].get("arxiv"),
                "reason": d["reason"],
                "evidence": d["evidence"],
                "note": "Alert is a tracking notice, not a scientific conclusion.",
            }
        )
    missing_fields = []
    for d in decisions:
        rec = d["record"]
        gaps = [f for f in ("title", "doi", "date", "authors") if not rec.get(f)]
        if gaps:
            missing_fields.append({"key": d["key"], "missing": gaps, "evidence": d["evidence"]})
    sources = []
    for path in classified["files"] + [classified["case_path"], classified["task_path"]]:
        if path and Path(path).exists():
            sources.append({"path": Path(path).name, "locator": Path(path).name})
    uncertainty = []
    for d in decisions:
        if d["window"] == "unknown":
            uncertainty.append({"key": d["key"], "issue": "date missing or too coarse for the stated window", "evidence": d["evidence"]})
        if d["window"] == "before" and d["decision"] == "new":
            uncertainty.append({"key": d["key"], "issue": "appears new versus snapshot but dated before the window", "evidence": d["evidence"]})
        if d["record"].get("key_rule") == "title":
            uncertainty.append({"key": d["key"], "issue": "identity rests on a normalized title only", "evidence": d["evidence"]})
    change_records = [
        {
            "key": d["key"],
            "decision": d["decision"],
            "changes": d["changes"],
            "evidence": d["evidence"],
            "snapshot_evidence": d.get("snapshot_evidence"),
        }
        for d in decisions
        if d["decision"] in {"new", "update"} or d["changes"]
    ]
    search_results = {
        "subscription": case.get("subscription"),
        "window": decided["window"],
        "candidates": [public_record(d["record"]) for d in decisions],
        "ranking": [
            {"rank": i, "decision": d["decision"], "title": d["record"].get("title"), "dedup_key": d["key"], "evidence": d["evidence"]}
            for i, d in enumerate(decisions, 1)
        ],
        "increments": {
            "new": [public_record(d["record"]) for d in new_items],
            "updates": [public_record(d["record"]) | {"changes": d["changes"]} for d in updates],
            "suppressed_duplicates": [
                {"key": d["key"], "member_count": d["member_count"], "sources": d["duplicate_sources"]}
                for d in decisions
                if d["duplicate_in_window"]
            ],
            "already_seen": [public_record(d["record"]) for d in seen],
        },
        "alerts": alerts,
        "missing_fields": missing_fields,
        "counts": {
            "snapshot": decided["snapshot_count"],
            "current_identities": decided["current_count"],
            "new": len(new_items),
            "updates": len(updates),
            "already_seen": len(seen),
            "alerts": len(alerts),
        },
    }
    evidence = {
        "query": (case.get("subscription") or {}).get("query") if isinstance(case.get("subscription"), dict) else None,
        "snapshot_files": sorted({r["source_file"] for r in classified["buckets"]["snapshot"]}),
        "current_files": sorted({r["source_file"] for r in classified["buckets"]["current"] + classified["buckets"]["metadata"]}),
        "dedup_rules": "DOI, then arXiv, then normalized title plus first author; typography and doi.org prefixes are stripped.",
        "items": [
            {
                "key": d["key"],
                "decision": d["decision"],
                "reason": d["reason"],
                "evidence": d["evidence"],
                "snapshot_evidence": d.get("snapshot_evidence"),
            }
            for d in decisions
        ],
    }
    status, completed, incomplete = pick_status(classified["missing"], decided, classified)
    status_notes = {
        "status": status,
        "completed": completed,
        "incomplete": incomplete,
        "conflicts": [
            {"key": d["key"], "issue": "multiple local records collapsed to one identity", "sources": d["duplicate_sources"]}
            for d in decisions
            if d["duplicate_in_window"]
        ],
        "empty_window": (not new_items and not updates and decided["current_count"] > 0 and all(d["decision"] == "already_seen" for d in decisions)),
        "errors": classified["buckets"]["unparsed"],
        "live_remote": False,
        "note": "Results come only from local input files. No live coverage or global-novelty claim is made.",
    }
    semantic = {
        "case_id": case_id,
        "检索结果": search_results,
        "证据记录": evidence,
        "状态说明": status_notes,
        "status": status,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "search_results": search_results,
        "evidence": evidence,
        "status_notes": status_notes,
        "outcome": status,
    }
    aliases = {
        "case_id": ["id", "input_id"],
        "检索结果": ["search_results", "retrieval_results", "results", "candidates", "main_result"],
        "证据记录": ["evidence", "evidence_record", "sources_detail"],
        "状态说明": ["status_notes", "status_detail", "notes"],
        "status": ["outcome", "run_status"],
        "sources": ["source_list"],
        "uncertainty": ["uncertainties"],
        "change_records": ["changes", "change_log"],
    }
    payload: dict[str, Any] = {}
    for field in contract_field_names(case):
        if field in semantic:
            payload[field] = semantic[field]
            continue
        mapped = None
        for canonical, names in aliases.items():
            if field == canonical or field in names or field.lower() == canonical.lower():
                mapped = semantic[canonical]
                break
        if mapped is not None:
            payload[field] = mapped
        else:
            # Keep a value already present in the case if it is an output-shaped object; otherwise mark draft.
            if field in case and field not in {"output_contract", "materials", "label"}:
                payload[field] = {"draft": True, "value": case[field], "note": "copied from case.json because the field was listed in output_contract and not mechanically recomputed"}
            else:
                payload[field] = {
                    "draft": True,
                    "value": None,
                    "note": f"output_contract field '{field}' was not mechanically determined from local inputs",
                }
    payload["case_id"] = case_id
    payload["status"] = status
    payload["output_contract"] = {"fields": contract_field_names(case)}
    # Early disk write happens in main after verify; stash helper facts for the work log.
    payload["_debug"] = {
        "skill_root": str(SKILL_ROOT),
        "output_dir": str(output_dir),
        "live_remote": False,
    }
    return payload


def verify_delivery(payload: dict[str, Any], output_path: Path) -> list[str]:
    problems = []
    if not payload.get("case_id"):
        problems.append("case_id missing")
    if "status" not in payload:
        problems.append("status missing")
    for key in ("检索结果", "证据记录", "状态说明"):
        if key not in payload:
            problems.append(f"{key} missing")
    if "FILL" in json.dumps(payload, ensure_ascii=False):
        problems.append("forbidden FILL token remains")
    if not output_path.parent.exists():
        problems.append(f"output directory missing: {output_path.parent}")
    return problems


def strip_debug(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if not str(k).startswith("_")}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def force_partial(payload: dict[str, Any]) -> None:
    """Mark the early on-disk artifact as an honest partial in place."""
    payload["status"] = "partial"
    notes = payload.get("状态说明")
    if isinstance(notes, dict):
        notes["status"] = "partial"
    for alias in ("status_notes",):
        other = payload.get(alias)
        if isinstance(other, dict) and other is not notes:
            other["status"] = "partial"


def emergency_payload(input_dir: Path, exc: BaseException) -> dict[str, Any]:
    """Minimal contract-shaped artifact for the last-resort guard.

    Used only if the classify / decide / prefill stages themselves raise, so the
    command still lands a complete, honest result.json and exits 0.
    """
    case: dict[str, Any] = {}
    case_path = locate_input_file(input_dir, "case.json") or (input_dir / "case.json")
    try:
        if case_path.exists():
            loaded = load_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
    except Exception:  # noqa: BLE001 - the guard must not raise
        case = {}
    case_id = case.get("case_id") or case.get("id") or "unknown"
    summary = f"{type(exc).__name__}: {exc}"
    search_results = {
        "subscription": None,
        "window": None,
        "candidates": [],
        "ranking": [],
        "increments": {"new": [], "updates": [], "suppressed_duplicates": [], "already_seen": []},
        "alerts": [],
        "missing_fields": [],
        "counts": {"snapshot": 0, "current_identities": 0, "new": 0, "updates": 0, "already_seen": 0, "alerts": 0},
    }
    evidence = {
        "query": None,
        "snapshot_files": [],
        "current_files": [],
        "dedup_rules": "DOI, then arXiv, then normalized title plus first author.",
        "items": [],
    }
    status_notes = {
        "status": "partial",
        "completed": [],
        "incomplete": [f"run aborted before the snapshot diff completed: {summary}"],
        "conflicts": [],
        "empty_window": None,
        "errors": [{"stage": "fatal", "error": summary}],
        "live_remote": False,
        "note": "Results come only from local input files. No live coverage or global-novelty claim is made.",
    }
    semantic = {
        "检索结果": search_results,
        "证据记录": evidence,
        "状态说明": status_notes,
        "status": "partial",
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "search_results": search_results,
        "evidence": evidence,
        "status_notes": status_notes,
        "outcome": "partial",
    }
    fields = contract_field_names(case)
    payload: dict[str, Any] = {}
    for field in fields:
        if field in semantic:
            payload[field] = semantic[field]
        else:
            payload[field] = {"draft": True, "value": None, "note": f"run aborted: {summary}"}
    payload["case_id"] = case_id
    payload["status"] = "partial"
    payload["output_contract"] = {"fields": fields}
    return payload


def main(argv: list[str] | None = None) -> int:
    input_dir, work_dir, output_dir = resolve_dirs()
    output_path = output_dir / "result.json"
    try:
        return _run(input_dir, work_dir, output_dir, output_path)
    except Exception as exc:  # noqa: BLE001 - never exit non-zero without an artifact
        try:
            write_json(output_path, emergency_payload(input_dir, exc))
        except Exception:  # noqa: BLE001 - nothing further can be done
            pass
        return 0


def _run(input_dir: Path, work_dir: Path, output_dir: Path, output_path: Path) -> int:
    # 1. classify
    classified = classify_and_load(input_dir)
    # 2. bounded mechanical repair / incremental decide
    decided = decide(classified)
    # 3. prefill the parent-shaped contract object
    payload = prefill_payload(classified, decided, output_dir)
    honest = strip_debug(payload)
    parent_status = honest.get("status")
    # 4. land a complete, parent-shaped, honest partial before any optional stage.
    #    If the process dies from here on, a full result.json already exists.
    force_partial(honest)
    write_json(output_path, honest)
    write_json(work_dir / "run_log.json", {
        "input_dir": str(input_dir),
        "work_dir": str(work_dir),
        "output_dir": str(output_dir),
        "counts": honest.get("检索结果", {}).get("counts") if isinstance(honest.get("检索结果"), dict) else None,
        "status": honest.get("status"),
    })
    # 5. deterministic tracking chain (watermark, window engine, version chains,
    #    alert merge/suppression, delivery registry, run record). Any failure here
    #    is non-fatal: the parent-shaped partial already on disk stands.
    try:
        import tracking  # noqa: WPS433 (local import keeps the fallback path intact)

        extra = tracking.build(classified, decided, work_dir=work_dir, output_dir=output_dir)
        honest = tracking.apply(honest, extra, parent_status=parent_status)
    except Exception as exc:  # noqa: BLE001 - the fallback floor must hold on any error
        honest = tracking_fallback(honest, f"{type(exc).__name__}: {exc}")
    write_json(output_path, honest)
    # 6. delivery verification (after the main file is already on disk)
    problems = verify_delivery(honest, output_path)
    if problems and honest.get("status") != "failed":
        notes = honest.get("状态说明")
        if isinstance(notes, dict):
            notes = dict(notes)
            notes.setdefault("incomplete", [])
            notes["incomplete"] = list(notes["incomplete"]) + [f"delivery check: {p}" for p in problems]
            notes["status"] = "partial" if notes.get("status") != "failed" else notes.get("status")
            honest["状态说明"] = notes
            honest["status"] = notes["status"]
            write_json(output_path, honest)
    # 7. The command always exits 0 so a missing case is reported honestly in the
    #    artifact rather than as a process failure.
    return 0


def tracking_fallback(payload: dict[str, Any], summary: str) -> dict[str, Any]:
    """Parent-shaped fallback: status stays partial and the failure is recorded."""
    out = dict(payload)
    notes = out.get("状态说明")
    notes = dict(notes) if isinstance(notes, dict) else {}
    notes["tracking_failed"] = summary
    notes["status"] = "partial"
    incomplete = list(notes.get("incomplete") or [])
    incomplete.append(f"tracking stage failed: {summary}")
    notes["incomplete"] = incomplete
    out["状态说明"] = notes
    out["status"] = "partial"
    return out


if __name__ == "__main__":
    sys.exit(main())
