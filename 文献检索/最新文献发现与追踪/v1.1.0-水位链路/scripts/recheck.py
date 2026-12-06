#!/usr/bin/env python3
"""Independent replay check for the literature-tracking skill.

Reads the produced ``result.json`` together with the untouched raw inputs and
re-derives, with its own parser and its own arithmetic, every identity
decision, every increment bucket and every count. It then asserts that the
artifact agrees, that the count identity
(``new + updates + backfill + already_seen + exclusions == current_identities``)
holds, and that every delivered alert has a matching entry in the tracker's
delivery registry.

Usage::

    python3 /skills/weekly-skill/scripts/recheck.py
    python3 scripts/recheck.py --result /app/output/result.json --input /input --work /app/work

Prints ``PASS`` or ``FAIL`` plus a diff list. Exit code is 0 on PASS, 1 on FAIL.
Standard library only; no network access.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
ARXIV_RE = re.compile(r"(?:arxiv:)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)
SPACE_RE = re.compile(r"\s+")
SNAPSHOT_HINTS = ("snapshot", "previous", "prev", "last", "baseline", "prior", "seen")
CURRENT_HINTS = ("current", "import", "incoming", "window", "latest", "new", "increment")
MATERIAL_SUFFIXES = {".json", ".jsonl", ".csv", ".tsv", ".xml", ".ris", ".bib"}
MARKER_KEYS = {
    "doi", "title", "arxiv", "pmid", "pmcid", "authors", "author", "journal",
    "container-title", "version", "date", "issued", "published",
}


# --------------------------------------------------------------------------- #
# own normalisers
# --------------------------------------------------------------------------- #
def norm_doi(value: Any) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    m = DOI_RE.search(text)
    return m.group(0).lower().rstrip(" .)") if m else None


def norm_arxiv(value: Any) -> str | None:
    if not value:
        return None
    m = ARXIV_RE.search(str(value))
    return m.group(1) if m else None


def norm_title(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return SPACE_RE.sub(" ", PUNCT_RE.sub(" ", text)).strip()


def surname(authors: Any) -> str:
    if not authors:
        return ""
    first = authors[0] if isinstance(authors, list) else authors
    if isinstance(first, dict):
        return norm_title(first.get("family") or first.get("last") or first.get("name") or "")
    text = str(first)
    if "," in text:
        text = text.split(",", 1)[0]
    parts = text.replace(".", " ").split()
    return norm_title(parts[-1] if parts else text)


def version_num(value: Any) -> int | None:
    if not value:
        return None
    m = re.search(r"(\d+)", str(value))
    return int(m.group(1)) if m else None


def is_retracted(rec: dict[str, Any]) -> bool:
    if rec.get("retracted") or rec.get("retraction"):
        return True
    return str(rec.get("version") or "").strip().lower() in {"retracted", "retraction"}


def date_text(rec: dict[str, Any]) -> str | None:
    for field in ("date", "issued", "published", "publication_date", "year"):
        value = rec.get(field)
        if value in (None, ""):
            continue
        if isinstance(value, dict) and "date-parts" in value:
            parts = value["date-parts"]
            if parts and parts[0]:
                nums = [int(x) for x in parts[0][:3]]
                return "-".join(f"{n:02d}" for n in nums) if len(nums) > 1 else f"{nums[0]:04d}"
            return None
        return str(value)
    return None


def parse_utc(value: Any, default_offset_minutes: int = 0) -> tuple[datetime | None, str | None]:
    if value in (None, ""):
        return None, None
    text = str(value).strip()
    m = re.match(
        r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?$",
        text,
    )
    if m:
        y, mo, d, hh, mi = (int(m.group(i)) for i in range(1, 6))
        se = int(m.group(6) or 0)
        off = m.group(7)
        if off:
            if off.upper() == "Z":
                zone = timezone.utc
            else:
                sign = 1 if off[0] == "+" else -1
                digits = off[1:].replace(":", "")
                zone = timezone(sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:4] or 0)))
        else:
            zone = timezone(timedelta(minutes=default_offset_minutes))
        return datetime(y, mo, d, hh, mi, se, tzinfo=zone).astimezone(timezone.utc), "second"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", text)
    if m:
        y, mo, d = (int(m.group(i)) for i in range(1, 4))
        return datetime(y, mo, d, tzinfo=timezone(timedelta(minutes=default_offset_minutes))).astimezone(
            timezone.utc
        ), "day"
    m = re.match(r"^(\d{4})-(\d{2})$", text)
    if m:
        return datetime(
            int(m.group(1)), int(m.group(2)), 1, tzinfo=timezone(timedelta(minutes=default_offset_minutes))
        ).astimezone(timezone.utc), "month"
    m = re.match(r"^(\d{4})$", text)
    if m:
        return datetime(
            int(m.group(1)), 1, 1, tzinfo=timezone(timedelta(minutes=default_offset_minutes))
        ).astimezone(timezone.utc), "year"
    m = re.search(r"(19|20)\d{2}", text)
    if m:
        return datetime(int(m.group(0)), 1, 1, tzinfo=timezone.utc), "year"
    return None, None


def span(dt: datetime, precision: str) -> tuple[datetime, datetime]:
    if precision == "year":
        return dt, datetime(dt.year + 1, 1, 1, tzinfo=timezone.utc)
    if precision == "month":
        year = dt.year + (dt.month // 12)
        month = dt.month % 12 + 1
        return dt, datetime(year, month, 1, tzinfo=timezone.utc)
    if precision == "day":
        return dt, dt + timedelta(days=1)
    return dt, dt


# --------------------------------------------------------------------------- #
# own record extraction
# --------------------------------------------------------------------------- #
def read_json(path: Path) -> Any:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "utf-16"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeDecodeError, ValueError):
            continue
    return json.loads(raw.decode("utf-8", errors="replace"))


def load_records(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    try:
        if suffix == ".jsonl":
            out = []
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if line:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        out.append(obj)
            return out
        if suffix in {".csv", ".tsv"}:
            delim = "\t" if suffix == ".tsv" else ","
            with path.open(encoding="utf-8-sig", newline="") as fh:
                return [dict(row) for row in csv.DictReader(fh, delimiter=delim)]
        if suffix == ".json":
            return walk(read_json(path))
        return []
    except (OSError, json.JSONDecodeError, csv.Error, UnicodeError, ValueError):
        return []


def walk(node: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def visit(cur: Any) -> None:
        if isinstance(cur, list):
            if cur and all(isinstance(x, dict) for x in cur):
                out.extend(dict(x) for x in cur)
            else:
                for item in cur:
                    visit(item)
            return
        if not isinstance(cur, dict):
            return
        if isinstance(cur.get("message"), dict) and "items" in cur["message"]:
            visit(cur["message"]["items"])
            return
        if isinstance(cur.get("items"), list):
            visit(cur["items"])
            return
        for key in ("records", "papers", "documents", "entries", "results", "candidates", "works"):
            if isinstance(cur.get(key), list):
                visit(cur[key])
                return
        if {str(k).lower() for k in cur} & MARKER_KEYS:
            out.append(dict(cur))
            return
        for key, value in cur.items():
            if key in {"comment", "label", "description"}:
                continue
            if isinstance(value, (list, dict)):
                visit(value)

    visit(node)
    return out


def record_view(rec: dict[str, Any]) -> dict[str, Any]:
    title = rec.get("title") or ""
    if isinstance(title, list):
        title = title[0] if title else ""
    doi = norm_doi(rec.get("doi") or rec.get("DOI"))
    arxiv = norm_arxiv(rec.get("arxiv") or rec.get("arXiv") or rec.get("arxiv_id")) or norm_arxiv(title)
    authors = rec.get("authors") or rec.get("author") or []
    if isinstance(authors, str):
        authors = [authors]
    journal = rec.get("journal") or rec.get("container-title") or rec.get("venue")
    if isinstance(journal, list):
        journal = journal[0] if journal else None
    version = rec.get("version") or rec.get("status") or rec.get("type")
    title_key = norm_title(title)
    author_key = surname(authors)
    if doi:
        key = f"doi:{doi}"
    elif arxiv:
        key = f"arxiv:{arxiv}"
    elif title_key and author_key:
        key = f"title-author:{title_key}|{author_key}"
    elif title_key:
        key = f"title:{title_key}"
    else:
        key = f"row:{title_key or 'unnamed'}"
    return {
        "key": key,
        "doi": doi,
        "arxiv": arxiv,
        "title": str(title).strip() if title else None,
        "title_key": title_key,
        "author_key": author_key,
        "journal": journal,
        "version": str(version) if version else None,
        "date": date_text(rec),
        "retracted": is_retracted(rec),
    }


def identity_ids(rec: dict[str, Any]) -> set[str]:
    ids = {rec["key"]}
    if rec.get("doi"):
        ids.add(f"doi:{rec['doi']}")
    if rec.get("arxiv"):
        ids.add(f"arxiv:{rec['arxiv']}")
    if rec.get("title_key") and rec.get("author_key"):
        ids.add(f"title-author:{rec['title_key']}|{rec['author_key']}")
    return ids


def token_of(doi: Any, arxiv: Any, title: Any, authors: Any) -> str:
    """Content-addressed identity token used to compare artifact against input.

    It deliberately ignores the artifact's internal dedup-key spelling so that
    the check tests identity content, not key formatting.
    """
    d = norm_doi(doi)
    if d:
        return f"doi:{d}"
    a = norm_arxiv(arxiv)
    if a:
        return f"arxiv:{a}"
    t = norm_title(title)
    if isinstance(authors, list) and authors and isinstance(authors[0], dict):
        s = surname(authors)
    else:
        s = surname(authors)
    if t and s:
        return f"title-author:{t}|{s}"
    if t:
        return f"title:{t}"
    return "row:unnamed"


def token_view(rec: dict[str, Any]) -> str:
    return token_of(rec.get("doi"), rec.get("arxiv"), rec.get("title"), rec.get("author_key"))


def token_entry(entry: dict[str, Any]) -> str:
    return token_of(entry.get("doi"), entry.get("arxiv"), entry.get("title"), entry.get("authors"))


def group(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Union-find over shared identifiers; returns one merged view per group."""
    parent: dict[str, str] = {}

    def find(k: str) -> str:
        while parent.get(k, k) != k:
            parent[k] = parent.get(parent[k], parent[k])
            k = parent[k]
        return k

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for rec in records:
        ids = sorted(identity_ids(rec))
        for i in ids:
            parent.setdefault(i, i)
        for other in ids[1:]:
            union(ids[0], other)

    groups: dict[str, dict[str, Any]] = {}
    for rec in records:
        root = find(rec["key"])
        entry = groups.setdefault(root, {"members": []})
        entry["members"].append(rec)
    merged: dict[str, dict[str, Any]] = {}
    for root, entry in groups.items():
        base = dict(sorted(entry["members"], key=lambda r: r["key"])[0])
        for extra in entry["members"]:
            for field in ("doi", "arxiv", "journal", "version", "date"):
                if not base.get(field) and extra.get(field):
                    base[field] = extra[field]
            if extra.get("retracted"):
                base["retracted"] = True
        base["member_count"] = len(entry["members"])
        base["key"] = root if root in {r["key"] for r in entry["members"]} else entry["members"][0]["key"]
        merged[base["key"]] = base
    return merged


# --------------------------------------------------------------------------- #
# input assembly
# --------------------------------------------------------------------------- #
def bucket_of(path: Path, case: dict[str, Any]) -> str:
    declared = case.get("materials") if isinstance(case.get("materials"), dict) else {}
    for key in ("previous_snapshot", "snapshot", "last_snapshot", "baseline"):
        for candidate in _flat(case.get(key)) + _flat(declared.get(key)):
            if Path(str(candidate)).name.lower() == path.name.lower():
                return "snapshot"
    for key in ("current_import", "current", "imports", "incoming"):
        for candidate in _flat(case.get(key)) + _flat(declared.get(key)):
            if Path(str(candidate)).name.lower() == path.name.lower():
                return "current"
    name = path.name.lower()
    if any(h in name for h in SNAPSHOT_HINTS):
        return "snapshot"
    if any(h in name for h in CURRENT_HINTS):
        return "current"
    return "current"


def _flat(node: Any) -> list[Any]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        out: list[Any] = []
        for item in node:
            out.extend(_flat(item))
        return out
    if isinstance(node, dict):
        out = []
        for value in node.values():
            out.extend(_flat(value))
        return out
    return []


def window_bounds(case: dict[str, Any]) -> tuple[datetime | None, datetime | None]:
    node = case.get("window")
    if not isinstance(node, dict) and isinstance(case.get("subscription"), dict):
        node = case["subscription"].get("window")
    if not isinstance(node, dict):
        return None, None
    offset = 0
    tz = node.get("timezone") or node.get("tz")
    if tz:
        m = re.match(r"^(?:UTC|GMT)?\s*([+-])(\d{1,2})(?::?(\d{2}))?$", str(tz), re.I)
        if m:
            offset = (1 if m.group(1) == "+" else -1) * (int(m.group(2)) * 60 + int(m.group(3) or 0))
        else:
            offset = {"asia/shanghai": 480, "asia/hong_kong": 480, "utc": 0}.get(str(tz).lower(), 0)
    start, _ = parse_utc(node.get("start") or node.get("from") or node.get("begin"), offset)
    end, _ = parse_utc(node.get("end") or node.get("to") or node.get("until"), offset)
    return start, end


def window_flag(rec: dict[str, Any], start: datetime | None, end: datetime | None) -> str:
    if start is None and end is None:
        return "unspecified"
    dt, precision = parse_utc(rec.get("date"))
    if dt is None:
        return "unknown"
    lo, hi = span(dt, precision or "second")
    exact = precision == "second"
    if exact:
        if start is not None and dt < start:
            return "before"
        if end is not None and dt >= end:
            return "after"
        return "in"
    if start is not None and hi <= start:
        return "before"
    if end is not None and lo >= end:
        return "after"
    if (start is None or lo >= start) and (end is None or hi <= end):
        return "in"
    return "unknown"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def resolve_dirs() -> tuple[Path, Path, Path]:
    cwd = Path.cwd()

    def pick(env: str, default: str, alt: Path) -> Path:
        if os.environ.get(env):
            return Path(os.environ[env])
        base = Path(default)
        if base.exists():
            return base
        return alt

    return (
        pick("INPUT_DIR", "/input", cwd / "input"),
        pick("WORK_DIR", "/app/work", cwd / "work"),
        pick("OUTPUT_DIR", "/app/output", cwd / "output"),
    )


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    overrides: dict[str, str] = {}
    for i, token in enumerate(args):
        if token in {"--result", "--input", "--work"} and i + 1 < len(args):
            overrides[token] = args[i + 1]
    input_dir, work_dir, output_dir = resolve_dirs()
    result_path = Path(overrides.get("--result") or (output_dir / "result.json"))
    if overrides.get("--input"):
        input_dir = Path(overrides["--input"])
    if overrides.get("--work"):
        work_dir = Path(overrides["--work"])

    diffs: list[str] = []
    checks = 0

    def check(condition: bool, label: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            diffs.append(label)

    if not result_path.exists():
        print(f"FAIL: result file not found: {result_path}")
        return 1
    try:
        result = read_json(result_path)
    except (OSError, json.JSONDecodeError, UnicodeError, ValueError) as exc:
        print(f"FAIL: result file unreadable: {type(exc).__name__}: {exc}")
        return 1

    case: dict[str, Any] = {}
    case_path = input_dir / "case.json"
    if case_path.exists():
        try:
            loaded = read_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
        except (OSError, json.JSONDecodeError, UnicodeError, ValueError):
            case = {}

    snapshot_records: list[dict[str, Any]] = []
    current_records: list[dict[str, Any]] = []
    files = []
    if input_dir.exists():
        files = sorted(
            p for p in input_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in MATERIAL_SUFFIXES and p.name not in {"case.json"}
        )
    for path in files:
        views = [record_view(r) for r in load_records(path)]
        target = snapshot_records if bucket_of(path, case) == "snapshot" else current_records
        target.extend(views)

    snapshot_groups = group(snapshot_records)
    current_groups = group(current_records)
    start, end = window_bounds(case)

    expected: dict[str, set[str]] = {"new": set(), "updates": set(), "backfill": set(), "already_seen": set(), "exclusions": set()}
    for key, item in current_groups.items():
        token = token_view(item)
        prior = None
        ids = identity_ids(item)
        for snap_key, snap in snapshot_groups.items():
            if ids & identity_ids(snap):
                prior = snap
                break
        flag = window_flag(item, start, end)
        if prior is None:
            if item.get("retracted"):
                expected["exclusions"].add(token)
                continue
            if flag == "before":
                expected["backfill"].add(token)
            elif flag == "after":
                expected["exclusions"].add(token)
            else:
                expected["new"].add(token)
            continue
        changes = []
        if not prior.get("doi") and item.get("doi"):
            changes.append("doi-added")
        if (prior.get("version") or "") != (item.get("version") or "") and (item.get("version") or prior.get("version")):
            changes.append("version-changed")
        if not prior.get("journal") and item.get("journal"):
            changes.append("venue-added")
        if item.get("retracted") and not prior.get("retracted"):
            changes.append("retracted")
        expected["updates" if changes else "already_seen"].add(token)

    search = result.get("检索结果") if isinstance(result.get("检索结果"), dict) else {}
    increments = search.get("increments") if isinstance(search.get("increments"), dict) else {}
    counts = search.get("counts") if isinstance(search.get("counts"), dict) else {}

    for bucket in ("new", "updates", "backfill", "already_seen", "exclusions"):
        actual = {
            token_entry(entry)
            for entry in (increments.get(bucket) or [])
            if isinstance(entry, dict)
        }
        check(
            actual == expected[bucket],
            f"increments.{bucket} mismatch: artifact={sorted(actual)} replayed={sorted(expected[bucket])}",
        )

    check(
        search.get("window_rule") == "[start, end)",
        f"window_rule missing or unexpected: {search.get('window_rule')!r}",
    )

    total = (
        int(counts.get("new") or 0)
        + int(counts.get("updates") or 0)
        + int(counts.get("backfill") or 0)
        + int(counts.get("already_seen") or 0)
        + int(counts.get("exclusions") or 0)
    )
    check(
        total == int(counts.get("current_identities") or 0),
        f"count identity broken: {total} != current_identities {counts.get('current_identities')}",
    )
    check(
        int(counts.get("new") or 0) == len(increments.get("new") or []),
        "counts.new does not match the length of increments.new",
    )
    check(
        int(counts.get("alerts") or 0) == len(search.get("alerts") or []),
        "counts.alerts does not match the delivered alert list",
    )

    chains = (result.get("证据记录") or {}).get("chains") if isinstance(result.get("证据记录"), dict) else []
    chain_tokens = {token_entry(c) for c in (chains or []) if isinstance(c, dict)}
    input_tokens = {token_view(item) for item in current_groups.values()}
    check(
        chain_tokens == input_tokens,
        f"chain coverage mismatch: only-in-artifact={sorted(chain_tokens - input_tokens)} "
        f"only-in-input={sorted(input_tokens - chain_tokens)}",
    )

    state: dict[str, Any] = {}
    state_path = work_dir / "tracker_state.json"
    if state_path.exists():
        try:
            loaded = read_json(state_path)
            if isinstance(loaded, dict):
                state = loaded
        except (OSError, json.JSONDecodeError, UnicodeError, ValueError):
            state = {}
    registry = state.get("delivery_registry") if isinstance(state.get("delivery_registry"), dict) else {}
    run_id = (search.get("run_record") or {}).get("run_id")
    for alert in search.get("alerts") or []:
        if not isinstance(alert, dict):
            continue
        reg_key = f"{alert.get('key')}:{alert.get('kind')}"
        entry = registry.get(reg_key)
        check(bool(entry), f"alert {reg_key} has no delivery registration in tracker_state.json")
        if entry and run_id:
            check(
                entry.get("run_id") == run_id,
                f"alert {reg_key} registered under {entry.get('run_id')} but this run is {run_id}",
            )
    for item in search.get("suppressed_duplicate_delivery") or []:
        if not isinstance(item, dict):
            continue
        reg_key = f"{item.get('key')}:{item.get('kind')}"
        entry = registry.get(reg_key)
        check(bool(entry), f"suppressed alert {reg_key} has no earlier registration")
        if entry and run_id:
            check(
                entry.get("run_id") != run_id,
                f"suppressed alert {reg_key} points at the same run it was suppressed in",
            )

    if diffs:
        print(f"FAIL ({len(diffs)} of {checks} checks)")
        for line in diffs:
            print(f"  - {line}")
        return 1
    print(f"PASS ({checks} checks) :: {result_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
