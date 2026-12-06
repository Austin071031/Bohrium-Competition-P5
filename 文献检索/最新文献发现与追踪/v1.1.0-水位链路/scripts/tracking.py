#!/usr/bin/env python3
"""Deterministic incremental-tracking chain for the literature-tracking skill.

This module is the v1.1.0 tracking stage. It turns the parent probe's one-shot
snapshot diff into an executable chain:

* persistent tracking state (watermark, identity registry, delivery registry,
  run history) under the work directory;
* a window engine with UTC normalisation and an explicit ``[start, end)`` rule;
* explicit version chains with migration classification and rule ids;
* alert merging and cross-run suppression;
* a full run record so that any single increment can be recomputed offline.

Design rules: standard library only, no network access, no invented records,
stable ordering on every output, and never raising into the caller's fallback
path without a usable partial result.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

STATE_VERSION = 1
DEDUP_KEY_VERSION = "v2:doi>arxiv>title+first-author-surname"
WINDOW_RULE = "[start, end)"
METHOD_NAME = "local-increment-tracker-v2"
TRACKER_STATE_NAME = "tracker_state.json"
MAX_CHAIN_STATES = 8

RULE_NEW = "CHAIN-NEW"
RULE_VENUE = "CHAIN-VENUE"
RULE_VERSION = "CHAIN-VERSION"
RULE_RETRACT = "CHAIN-RETRACT"
RULE_CORRECT = "CHAIN-CORRECT"
RULE_EXCLUDE = "CHAIN-EXCLUDE"
RULE_AFTER = "WINDOW-AFTER"

KIND_ORDER = [
    "new_find",
    "venue_update",
    "version_update",
    "backfill",
    "retraction_notice",
    "correction_notice",
]

PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)
SPACE_RE = re.compile(r"\s+")
DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
ARXIV_RE = re.compile(r"(?:arxiv:)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
NOTICE_TITLE_RE = re.compile(
    r"^\s*(retraction|retracted article|retraction notice|withdrawal|author correction"
    r"|correction notice|erratum)\b\s*[:\-]",
    re.I,
)
CORRECTION_RE = re.compile(r"\b(correction|corrected|erratum|corrigendum)\b", re.I)
VERSION_NUM_RE = re.compile(r"(\d+)")

COMMON_OFFSETS = {
    "asia/shanghai": 8 * 60,
    "asia/hong_kong": 8 * 60,
    "asia/singapore": 8 * 60,
    "asia/tokyo": 9 * 60,
    "asia/kolkata": 330,
    "europe/london": 0,
    "europe/paris": 60,
    "europe/berlin": 60,
    "america/new_york": -300,
    "america/los_angeles": -480,
    "utc": 0,
    "gmt": 0,
}


# --------------------------------------------------------------------------- #
# small normalisers (duplicated on purpose: this stage never imports run.py)
# --------------------------------------------------------------------------- #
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
    if "," in text:
        text = text.split(",", 1)[0]
    parts = text.replace(".", " ").split()
    return normalize_title(parts[-1] if parts else text)


def author_surname(rec: dict[str, Any]) -> str:
    authors = rec.get("authors") or []
    if isinstance(authors, str):
        authors = [authors]
    return first_author_key(authors)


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


# --------------------------------------------------------------------------- #
# instants and windows
# --------------------------------------------------------------------------- #
def tzinfo_for(name: Any):
    if not name:
        return timezone.utc
    text = str(name).strip()
    if not text:
        return timezone.utc
    upper = text.upper()
    if upper in {"UTC", "Z", "GMT"}:
        return timezone.utc
    m = re.match(r"^(?:UTC|GMT)?\s*([+-])(\d{1,2})(?::?(\d{2}))?$", text, re.I)
    if m:
        sign = 1 if m.group(1) == "+" else -1
        return timezone(sign * timedelta(hours=int(m.group(2)), minutes=int(m.group(3) or 0)))
    try:  # optional; falls back when tzdata is unavailable (e.g. bare Windows)
        from zoneinfo import ZoneInfo

        return ZoneInfo(text)
    except Exception:  # noqa: BLE001 - a wrong offset must never break the run
        offset = COMMON_OFFSETS.get(text.lower())
        if offset is None:
            return timezone.utc
        return timezone(timedelta(minutes=offset))


def _add_months(dt: datetime, months: int) -> datetime:
    year = dt.year + (dt.month - 1 + months) // 12
    month = (dt.month - 1 + months) % 12 + 1
    return dt.replace(year=year, month=month, day=1)


def parse_instant(value: Any, default_tz=None) -> tuple[datetime | None, str | None]:
    """Return (utc datetime, precision) with precision in year/month/day/second."""
    if value is None or value == "":
        return None, None
    tz = default_tz or timezone.utc
    if isinstance(value, dict) and "date-parts" in value:
        parts = value["date-parts"]
        if parts and isinstance(parts[0], list) and parts[0]:
            nums = [int(x) for x in parts[0][:3]]
            if len(nums) == 1:
                return datetime(nums[0], 1, 1, tzinfo=tz).astimezone(timezone.utc), "year"
            if len(nums) == 2:
                return datetime(nums[0], nums[1], 1, tzinfo=tz).astimezone(timezone.utc), "month"
            return (
                datetime(nums[0], nums[1], nums[2], tzinfo=tz).astimezone(timezone.utc),
                "day",
            )
    text = str(value).strip()
    m = re.match(
        r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?$",
        text,
    )
    if m:
        y, mo, d, hh, mm = (int(m.group(i)) for i in range(1, 6))
        ss = int(m.group(6) or 0)
        offset = m.group(7)
        if offset:
            if offset.upper() == "Z":
                zone = timezone.utc
            else:
                sign = 1 if offset[0] == "+" else -1
                digits = offset[1:].replace(":", "")
                zone = timezone(
                    sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:4] or 0))
                )
        else:
            zone = tz
        return datetime(y, mo, d, hh, mm, ss, tzinfo=zone).astimezone(timezone.utc), "second"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", text)
    if m:
        y, mo, d = (int(m.group(i)) for i in range(1, 4))
        return datetime(y, mo, d, tzinfo=tz).astimezone(timezone.utc), "day"
    m = re.match(r"^(\d{4})-(\d{2})$", text)
    if m:
        return datetime(int(m.group(1)), int(m.group(2)), 1, tzinfo=tz).astimezone(timezone.utc), "month"
    m = re.match(r"^(\d{4})$", text)
    if m:
        return datetime(int(m.group(1)), 1, 1, tzinfo=tz).astimezone(timezone.utc), "year"
    m = re.search(r"(19|20)\d{2}", text)
    if m:
        return datetime(int(m.group(0)), 1, 1, tzinfo=tz).astimezone(timezone.utc), "year"
    return None, None


def instant_span(dt: datetime, precision: str) -> tuple[datetime, datetime, bool]:
    """Return (lo, hi, exact) for a UTC instant at the given precision."""
    if precision == "year":
        return dt, datetime(dt.year + 1, 1, 1, tzinfo=timezone.utc), False
    if precision == "month":
        return dt, _add_months(dt, 1), False
    if precision == "day":
        return dt, dt + timedelta(days=1), False
    return dt, dt, True


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_instant(rec: dict[str, Any], default_tz=None) -> tuple[datetime | None, str | None]:
    raw = rec.get("raw_date")
    dt, precision = parse_instant(raw, default_tz)
    if dt is None:
        dt, precision = parse_instant(rec.get("date"), default_tz)
    return dt, precision


def classify_in_window(rec: dict[str, Any], window: dict[str, Any]) -> str:
    """One of in / before / after / unknown for the explicit [start, end) rule."""
    start = window.get("_start_dt")
    end = window.get("_end_dt")
    if start is None and end is None:
        return "unspecified"
    tz = tzinfo_for(window.get("timezone"))
    dt, precision = record_instant(rec, tz)
    if dt is None:
        return "unknown"
    lo, hi, exact = instant_span(dt, precision or "second")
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


def _window_from_mapping(node: Any) -> dict[str, Any] | None:
    if not isinstance(node, dict):
        return None
    start = node.get("start") or node.get("from") or node.get("begin") or node.get("since")
    end = node.get("end") or node.get("to") or node.get("until") or node.get("before")
    if not start and not end:
        return None
    return {
        "start": start,
        "end": end,
        "timezone": node.get("timezone") or node.get("tz") or node.get("zone"),
    }


TASK_WINDOW_RE = re.compile(
    r"(?:窗口|时间窗|window|起止|from|between)[^\n]{0,80}?"
    r"((?:19|20)\d{2}-\d{2}(?:-\d{2})?)[^\n]{0,40}?((?:19|20)\d{2}-\d{2}(?:-\d{2})?)",
    re.I,
)


def _window_from_task(task_text: str) -> dict[str, Any] | None:
    if not task_text:
        return None
    for line in task_text.splitlines():
        m = TASK_WINDOW_RE.search(line)
        if m:
            return {"start": m.group(1), "end": m.group(2), "timezone": None}
    return None


def resolve_window(classified: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    case = classified.get("case") or {}
    raw = _window_from_mapping(case.get("window"))
    source = "case.json:window"
    if raw is None and isinstance(case.get("subscription"), dict):
        raw = _window_from_mapping(case["subscription"].get("window"))
        if raw is not None:
            source = "case.json:subscription.window"
    if raw is None:
        materials = case.get("materials") if isinstance(case.get("materials"), dict) else {}
        raw = _window_from_mapping(materials.get("window"))
        if raw is not None:
            source = "case.json:materials.window"
    if raw is None:
        raw = _window_from_task(classified.get("task_text") or "")
        if raw is not None:
            source = "task.md"
    watermark = (state.get("watermark") or {}).get("last_window_end")
    if raw is None and watermark:
        raw = {"start": watermark, "end": None, "timezone": None}
        source = "state:watermark"
    window: dict[str, Any] = {
        "raw": raw,
        "start": None,
        "end": None,
        "timezone": None,
        "source": source if raw is not None else "unknown",
        "start_precision": None,
        "end_precision": None,
        "_start_dt": None,
        "_end_dt": None,
    }
    if raw is None:
        return window
    tz_name = raw.get("timezone")
    tz = tzinfo_for(tz_name)
    window["timezone"] = str(tz_name) if tz_name else "UTC"
    start_dt, start_prec = parse_instant(raw.get("start"), tz)
    end_dt, end_prec = parse_instant(raw.get("end"), tz)
    window["start"] = iso(start_dt)
    window["end"] = iso(end_dt)
    window["start_precision"] = start_prec
    window["end_precision"] = end_prec
    window["_start_dt"] = start_dt
    window["_end_dt"] = end_dt
    return window


def public_window(window: dict[str, Any]) -> dict[str, Any]:
    return {
        "start": window.get("start"),
        "end": window.get("end"),
        "timezone": window.get("timezone"),
        "source": window.get("source"),
        "start_precision": window.get("start_precision"),
        "end_precision": window.get("end_precision"),
        "rule": WINDOW_RULE,
    }


def window_continuity(window: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    last_end = (state.get("watermark") or {}).get("last_window_end")
    result: dict[str, Any] = {
        "previous_window_end": last_end,
        "seamless": None,
        "gap": None,
        "overlap": None,
    }
    if not last_end:
        return result
    last_dt, _ = parse_instant(last_end, timezone.utc)
    if last_dt is None:
        return result
    if window.get("start") == last_end:
        result["seamless"] = True
        return result
    if window.get("_start_dt") is None:
        result["seamless"] = False
        return result
    result["seamless"] = False
    if window["_start_dt"] > last_dt:
        result["gap"] = {"from": last_end, "to": window.get("start")}
    else:
        result["overlap"] = {"from": window.get("start"), "to": last_end}
    return result


# --------------------------------------------------------------------------- #
# persistent state
# --------------------------------------------------------------------------- #
def empty_state() -> dict[str, Any]:
    return {
        "state_version": STATE_VERSION,
        "watermark": {"last_window_end": None, "per_source": {}},
        "identities": {},
        "delivery_registry": {},
        "run_history": [],
    }


def load_state(work_dir: Path) -> tuple[dict[str, Any], str]:
    path = Path(work_dir) / TRACKER_STATE_NAME
    if not path.exists():
        return empty_state(), "absent"
    try:
        loaded = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(loaded, dict):
            return empty_state(), "invalid"
    except (OSError, json.JSONDecodeError, UnicodeError, ValueError):
        return empty_state(), "invalid"
    state = empty_state()
    state.update(loaded)
    wm = state.get("watermark")
    state["watermark"] = wm if isinstance(wm, dict) else {"last_window_end": None, "per_source": {}}
    state["watermark"].setdefault("last_window_end", None)
    state["watermark"].setdefault("per_source", {})
    for key in ("identities", "delivery_registry"):
        if not isinstance(state.get(key), dict):
            state[key] = {}
    if not isinstance(state.get("run_history"), list):
        state["run_history"] = []
    return state, "loaded"


def save_state(work_dir: Path, state: dict[str, Any]) -> None:
    path = Path(work_dir) / TRACKER_STATE_NAME
    path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def file_digest(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return hashlib.sha256(data).hexdigest()[:12]


# --------------------------------------------------------------------------- #
# chain classification
# --------------------------------------------------------------------------- #
def version_number(rec: dict[str, Any]) -> int | None:
    for field in ("version", "arxiv"):
        value = rec.get(field)
        if not value:
            continue
        m = VERSION_NUM_RE.search(str(value))
        if m:
            return int(m.group(1))
    return None


def is_retracted(rec: dict[str, Any]) -> bool:
    if rec.get("retracted"):
        return True
    version = str(rec.get("version") or "").strip().lower()
    return version in {"retracted", "retraction"}


def is_correction(rec: dict[str, Any]) -> bool:
    version = str(rec.get("version") or "").strip().lower()
    if version in {"correction", "corrected", "corrigendum", "erratum"}:
        return True
    title = str(rec.get("title") or "").strip()
    return bool(CORRECTION_RE.search(title) and "correction" in title.lower()[:40])


def is_notice_record(rec: dict[str, Any]) -> bool:
    title = str(rec.get("title") or "").strip()
    return bool(NOTICE_TITLE_RE.match(title))


def notice_target_title(rec: dict[str, Any]) -> str:
    title = str(rec.get("title") or "")
    if ":" in title:
        return title.split(":", 1)[1].strip()
    m = re.match(r"^\s*[A-Za-z ]+?\bof\s+(.*)$", title, re.I)
    return m.group(1).strip() if m else ""


def chain_states(rec: dict[str, Any]) -> list[str]:
    states: list[str] = []
    if rec.get("arxiv") and not rec.get("doi"):
        states.append("preprint")
    elif rec.get("doi"):
        states.append("published")
    if rec.get("retracted"):
        states.append("retracted")
    if is_correction(rec):
        states.append("correction")
    if not states:
        states.append("published" if rec.get("journal") else "record")
    return states[:MAX_CHAIN_STATES]


def merge_chain(previous: list[str], current: list[str]) -> list[str]:
    merged = list(previous or [])
    for state in current or []:
        if not merged or merged[-1] != state:
            merged.append(state)
    return merged[:MAX_CHAIN_STATES]


def reconcile_chain(stored: list[str], computed: list[str]) -> list[str]:
    """Extend a stored chain only when the new run genuinely adds migration.

    Re-running the same window recomputes the same chain; without this the
    registry would grow a duplicate tail on every re-run.
    """
    stored = list(stored or [])
    computed = list(computed or [])
    if not stored:
        return computed
    if not computed:
        return stored
    if len(computed) >= len(stored) and computed[-len(stored):] == stored:
        return computed
    if len(stored) >= len(computed) and stored[-len(computed):] == computed:
        return stored
    return merge_chain(stored, computed)


def classify_migration(prior: dict[str, Any] | None, cur: dict[str, Any], changes: list[str]) -> dict[str, Any]:
    """Return the migration descriptor that drives the alert kind."""
    if prior is None:
        if is_notice_record(cur):
            return {
                "migration": "retraction_notice_record",
                "rule_id": RULE_RETRACT,
                "kind": None,
                "notice": True,
            }
        if is_retracted(cur):
            return {
                "migration": "excluded_retracted_on_arrival",
                "rule_id": RULE_EXCLUDE,
                "kind": None,
                "excluded": True,
                "reason": "retracted_on_arrival",
            }
        return {"migration": "new", "rule_id": RULE_NEW, "kind": "new_find"}
    prior_retracted = is_retracted(prior)
    cur_retracted = is_retracted(cur)
    if cur_retracted and not prior_retracted:
        return {"migration": "retracted", "rule_id": RULE_RETRACT, "kind": "retraction_notice"}
    if prior_retracted and not cur_retracted:
        return {"migration": "reinstate_recorded", "rule_id": RULE_RETRACT, "kind": None}
    if is_correction(cur) and not is_correction(prior):
        return {"migration": "corrected", "rule_id": RULE_CORRECT, "kind": "correction_notice"}
    venue_added = ("doi-added" in changes or "venue-added" in changes) and cur.get("doi")
    if venue_added and not prior.get("doi"):
        return {
            "migration": "preprint_to_published",
            "rule_id": RULE_VENUE,
            "kind": "venue_update",
        }
    prior_version = version_number(prior)
    cur_version = version_number(cur)
    if "version-changed" in changes and cur_version is not None and (
        prior_version is None or cur_version > prior_version
    ):
        return {"migration": "version_revised", "rule_id": RULE_VERSION, "kind": "version_update"}
    if "venue-added" in changes and not prior.get("journal") and cur.get("journal"):
        return {"migration": "preprint_to_published", "rule_id": RULE_VENUE, "kind": "venue_update"}
    return {"migration": "already_seen", "rule_id": None, "kind": None}


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #
def _source_inventory(classified: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    inventory: list[dict[str, Any]] = []
    counts: dict[str, int] = {"snapshot": 0, "current": 0, "metadata": 0}
    for rec in classified["buckets"].get("snapshot") or []:
        counts["snapshot"] += 1
    for rec in classified["buckets"].get("current") or []:
        counts["current"] += 1
    for rec in classified["buckets"].get("metadata") or []:
        counts["metadata"] += 1
    for path in classified.get("files") or []:
        p = Path(path)
        bucket = "material"
        for name, records in (
            ("snapshot", classified["buckets"].get("snapshot") or []),
            ("current", (classified["buckets"].get("current") or [])
             + (classified["buckets"].get("metadata") or [])),
        ):
            if any(r.get("source_file") == p.name for r in records):
                bucket = name
                break
        inventory.append(
            {
                "path": p.name,
                "sha256_12": file_digest(p),
                "bucket": bucket,
            }
        )
    inventory.sort(key=lambda item: item["path"])
    return inventory, counts


def _subscription(classified: dict[str, Any], window: dict[str, Any]) -> dict[str, Any]:
    case = classified.get("case") or {}
    declared = case.get("subscription")
    files = [Path(p).name for p in (classified.get("files") or [])]
    base: dict[str, Any] = {
        "query": None,
        "sources": sorted(files),
        "window_length": None,
        "timezone": window.get("timezone") or "UTC",
        "alert_policy": {
            "merge": "one alert per identity per kind per window",
            "suppress": "cross-run suppression through the delivery registry",
            "kinds": KIND_ORDER,
        },
        "configured_from": "default-template",
    }
    if isinstance(declared, dict):
        base.update(
            {
                "query": declared.get("query") or declared.get("q"),
                "sources": sorted(
                    {str(x) for x in (declared.get("sources") or files)}
                ),
                "window_length": declared.get("window_length") or declared.get("window"),
                "timezone": declared.get("timezone") or base["timezone"],
                "configured_from": "case.json:subscription",
            }
        )
        for key, value in declared.items():
            if key not in base:
                base[key] = value
    else:
        if isinstance(declared, str) and declared.strip():
            base["query"] = declared.strip()
            base["configured_from"] = "case.json:subscription(string)"
        case_query = case.get("query") or case.get("search_query")
        if not base["query"] and isinstance(case_query, str):
            base["query"] = case_query
            base["configured_from"] = "case.json:query"
        materials = case.get("materials") if isinstance(case.get("materials"), dict) else {}
        if not base["query"] and isinstance(materials.get("query"), str):
            base["query"] = materials["query"]
            base["configured_from"] = "case.json:materials.query"
    if window.get("_start_dt") and window.get("_end_dt"):
        base["window_length_seconds"] = int(
            (window["_end_dt"] - window["_start_dt"]).total_seconds()
        )
    return base


def _review_queue(
    classified: dict[str, Any],
    decisions: list[dict[str, Any]],
    degraded: list[dict[str, Any]],
    unlinked_notices: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    queue: list[dict[str, Any]] = []
    for item in degraded:
        queue.append(
            {
                "rule_id": "DEGRADE-SOURCE",
                "reason": "source could not be read or its record shape drifted",
                "detail": item.get("reason"),
                "evidence": item.get("path"),
            }
        )
    for item in unlinked_notices:
        queue.append(
            {
                "rule_id": "NOTICE-UNLINKED",
                "reason": "retraction or correction notice could not be linked to a tracked identity",
                "title": item.get("title"),
                "evidence": item.get("source_locator"),
            }
        )
    identity_view: list[dict[str, Any]] = []
    for d in decisions:
        rec = d["record"]
        identity_view.append(
            {
                "key": d["key"],
                "title_key": rec.get("title_key"),
                "doi": rec.get("doi"),
                "year": (rec.get("date") or "")[:4],
                "surname": author_surname(rec),
                "evidence": d.get("evidence"),
            }
        )
    seen_pairs: set[tuple[str, str]] = set()
    for i, a in enumerate(identity_view):
        for b in identity_view[i + 1 :]:
            pair = tuple(sorted((a["key"], b["key"])))
            if pair in seen_pairs:
                continue
            mismatches: list[str] = []
            if a["doi"] and a["doi"] == b["doi"] and a["title_key"] != b["title_key"]:
                mismatches.append("same DOI, different normalized title")
            if a["title_key"] and a["title_key"] == b["title_key"]:
                if a["surname"] != b["surname"]:
                    mismatches.append("same normalized title, different first author")
                elif a["year"] and b["year"] and a["year"] != b["year"]:
                    mismatches.append("same normalized title and author, different year")
            if mismatches:
                seen_pairs.add(pair)
                queue.append(
                    {
                        "rule_id": "IDENTITY-REVIEW",
                        "reason": "; ".join(mismatches),
                        "keys": [a["key"], b["key"]],
                        "evidence": [a["evidence"], b["evidence"]],
                    }
                )
    for d in decisions:
        rec = d["record"]
        critical = []
        if not rec.get("title"):
            critical.append("title")
        if not rec.get("doi") and not rec.get("arxiv") and not rec.get("date"):
            critical.append("identifier-and-date")
        if critical:
            queue.append(
                {
                    "rule_id": "MISSING-FIELDS",
                    "reason": f"record lacks {', '.join(critical)}",
                    "key": d["key"],
                    "evidence": d.get("evidence"),
                }
            )
    queue.sort(key=lambda item: (item["rule_id"], str(item.get("key") or item.get("evidence") or "")))
    return queue


def _degraded_sources(classified: dict[str, Any]) -> list[dict[str, Any]]:
    degraded: list[dict[str, Any]] = []
    for entry in classified["buckets"].get("unparsed") or []:
        reason = str(entry.get("error") or "unparsed")
        has_error = bool(entry.get("error"))
        degraded.append(
            {
                "path": entry.get("file"),
                "reason": reason,
                "rule_id": "DEGRADE-PARSE" if has_error else "DEGRADE-SHAPE",
                "kind": "unreadable-or-shape-drift",
            }
        )
    seen = {item["path"] for item in degraded}
    for path in classified.get("files") or []:
        name = Path(path).name
        if name in seen:
            continue
        contributed = any(
            rec.get("source_file") == name
            for bucket in ("snapshot", "current", "metadata")
            for rec in classified["buckets"].get(bucket) or []
        )
        if not contributed and Path(path).suffix.lower() in {".json", ".jsonl", ".csv", ".tsv"}:
            degraded.append(
                {
                    "path": name,
                    "reason": "record shape drifted: no bibliographic records found at known paths",
                    "rule_id": "DEGRADE-SHAPE",
                    "kind": "shape-drift",
                }
            )
    degraded.sort(key=lambda item: str(item.get("path")))
    return degraded


def build(
    classified: dict[str, Any],
    decided: dict[str, Any],
    work_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    work_dir = Path(work_dir)
    state, state_status = load_state(work_dir)
    window = resolve_window(classified, state)
    continuity = window_continuity(window, state)
    decisions: list[dict[str, Any]] = list(decided.get("decisions") or [])
    inventory, source_counts = _source_inventory(classified)
    degraded = _degraded_sources(classified)

    run_seq = len(state.get("run_history") or []) + 1
    digest_material = hashlib.sha256(
        json.dumps(
            {
                "window": public_window(window),
                "sources": [(i["path"], i["sha256_12"]) for i in inventory],
                "seq": run_seq,
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:12]
    run_id = f"run-{run_seq:04d}-{digest_material}"

    target_gets_notice: dict[str, list[str]] = {}
    linked_notice_keys: set[str] = set()
    unlinked_notices: list[dict[str, Any]] = []
    for d in decisions:
        rec = d["record"]
        if d.get("snapshot_record") is not None or not is_notice_record(rec):
            continue
        target_title = normalize_title(notice_target_title(rec))
        match_key = None
        if target_title:
            for other in decisions:
                if other["key"] == d["key"]:
                    continue
                if normalize_title(other["record"].get("title")) == target_title:
                    match_key = other["key"]
                    break
        if match_key:
            target_gets_notice.setdefault(match_key, []).append(d["key"])
            linked_notice_keys.add(d["key"])
        else:
            unlinked_notices.append(rec)

    increments: dict[str, Any] = {
        "new": [],
        "updates": [],
        "backfill": [],
        "suppressed_duplicates": [],
        "already_seen": [],
        "exclusions": [],
    }
    chains: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    merged_in_window = 0
    excluded_keys: set[str] = set()
    backfill_keys: set[str] = set()

    for d in decisions:
        rec = d["record"]
        prior = d.get("snapshot_record")
        changes = list(d.get("changes") or [])
        migration = classify_migration(prior, rec, changes)
        window_flag = classify_in_window(rec, window)

        prior_states = chain_states(prior) if prior else []
        current_states = chain_states(rec)
        if migration["migration"] == "version_revised" and "revised" not in current_states:
            current_states = current_states + ["revised"]
        chain = merge_chain(prior_states, current_states) if prior else current_states

        if d.get("duplicate_in_window") and d.get("member_count", 1) > 1:
            merged_in_window += d["member_count"] - 1
            increments["suppressed_duplicates"].append(
                {
                    "key": d["key"],
                    "member_count": d["member_count"],
                    "sources": list(d.get("duplicate_sources") or []),
                    "rule_id": "MERGE-SAME-IDENTITY",
                }
            )

        kind = migration.get("kind")
        if is_notice_record(rec) and prior is None:
            # A notice record itself is never offered as a discovered paper.
            migration = dict(migration)
            migration["kind"] = None
            migration["excluded"] = True
            migration["reason"] = (
                "retraction_notice_record_linked"
                if d["key"] in linked_notice_keys
                else "unlinked_retraction_notice"
            )
            kind = None
        elif d["key"] in target_gets_notice and not kind:
            migration = dict(migration)
            migration["kind"] = "retraction_notice"
            migration["rule_id"] = RULE_RETRACT
            migration["migration"] = "retraction_notice_linked"
            kind = "retraction_notice"
        if migration.get("excluded"):
            excluded_keys.add(d["key"])
            increments["exclusions"].append(
                {
                    **public_record(rec),
                    "reason": migration.get("reason"),
                    "rule_id": migration.get("rule_id") or RULE_EXCLUDE,
                    "evidence": d.get("evidence"),
                }
            )

        if kind == "new_find" and window_flag == "before":
            kind = "backfill"
            backfill_keys.add(d["key"])
        elif kind == "new_find" and window_flag == "after":
            # [start, end) puts an entry dated exactly at end into the next window.
            migration = dict(migration)
            migration["excluded"] = True
            migration["reason"] = "dated at or after the window end; belongs to the next window"
            migration["rule_id"] = RULE_AFTER
            kind = None
            excluded_keys.add(d["key"])
            increments["exclusions"].append(
                {
                    **public_record(rec),
                    "reason": migration["reason"],
                    "rule_id": RULE_AFTER,
                    "evidence": d.get("evidence"),
                }
            )

        entry_public = public_record(rec)
        if d["decision"] == "update":
            entry_public = dict(entry_public) | {"changes": changes}
            increments["updates"].append(entry_public)
        elif d["decision"] == "already_seen":
            increments["already_seen"].append(entry_public)
        elif kind == "backfill":
            increments["backfill"].append(
                dict(entry_public)
                | {
                    "window_flag": window_flag,
                    "rule_id": migration["rule_id"],
                    "reason": "dated before the current window and absent from the snapshot",
                }
            )
        elif not migration.get("excluded"):
            increments["new"].append(entry_public)

        chain_entry = {
            "dedup_key": d["key"],
            "title": rec.get("title"),
            "authors": rec.get("authors") or [],
            "doi": rec.get("doi"),
            "arxiv": rec.get("arxiv"),
            "chain": chain,
            "previous_chain": prior_states,
            "migration": migration["migration"],
            "rule_id": migration.get("rule_id"),
            "open_alert_kind": kind,
            "window_flag": window_flag,
            "evidence": d.get("evidence"),
            "previous_evidence": d.get("snapshot_evidence"),
        }
        chains.append(chain_entry)

        if kind:
            candidates.append(
                {
                    "key": d["key"],
                    "kind": kind,
                    "rule_id": migration.get("rule_id"),
                    "title": rec.get("title"),
                    "doi": rec.get("doi"),
                    "arxiv": rec.get("arxiv"),
                    "reason": d.get("reason"),
                    "evidence": d.get("evidence"),
                    "previous_evidence": d.get("snapshot_evidence"),
                    "chain": chain,
                    "sources": list(d.get("duplicate_sources") or []),
                    "note": "Alert is a tracking notice, not a scientific conclusion.",
                }
            )

    # deterministic candidate order
    candidates.sort(key=lambda c: (KIND_ORDER.index(c["kind"]) if c["kind"] in KIND_ORDER else 99, c["key"]))

    # cross-run delivery suppression
    registry = state.setdefault("delivery_registry", {})
    delivered: list[dict[str, Any]] = []
    suppressed: list[dict[str, Any]] = []
    for cand in candidates:
        reg_key = f"{cand['key']}:{cand['kind']}"
        first = registry.get(reg_key)
        if first:
            suppressed.append(
                {
                    **{k: cand[k] for k in ("key", "kind", "rule_id", "title", "doi", "arxiv", "evidence")},
                    "dedup_key": cand["key"],
                    "first_delivered_run": first.get("run_id"),
                    "first_delivered_window": first.get("window"),
                    "rule_id_suppression": "SUPPRESS-DUPLICATE-DELIVERY",
                }
            )
            continue
        delivered.append(cand)

    alerts_by_kind: dict[str, Any] = {}
    for kind in KIND_ORDER:
        items = [c for c in delivered if c["kind"] == kind]
        alerts_by_kind[kind] = {"count": len(items), "items": items}

    alerts_suppressed_count = merged_in_window + len(suppressed)

    # state identity registry + delivery registry updates
    identities = state.setdefault("identities", {})
    window_label = f"{window.get('start') or 'unknown'}..{window.get('end') or 'unknown'}"
    seen_at = window.get("end") or window.get("start") or iso(datetime.now(timezone.utc))
    for chain_entry in chains:
        key = chain_entry["dedup_key"]
        record = identities.get(key)
        if not isinstance(record, dict):
            record = {"first_seen": seen_at, "chain": chain_entry["chain"], "last_alert_run": None}
        else:
            record["chain"] = reconcile_chain(record.get("chain") or [], chain_entry["chain"])
        record.setdefault("first_seen", seen_at)
        identities[key] = record
    for cand in delivered:
        registry[f"{cand['key']}:{cand['kind']}"] = {"run_id": run_id, "window": window_label}
        rec = identities.get(cand["key"])
        if isinstance(rec, dict):
            rec["last_alert_run"] = run_id

    counts = {
        "snapshot": int(decided.get("snapshot_count") or 0),
        "current_identities": int(decided.get("current_count") or 0),
        "new": len(increments["new"]),
        "updates": len(increments["updates"]),
        "backfill": len(increments["backfill"]),
        "already_seen": len(increments["already_seen"]),
        "exclusions": len(increments["exclusions"]),
        "alerts": len(delivered),
        "alerts_suppressed": alerts_suppressed_count,
        "merged_duplicates": merged_in_window,
        "source_records": source_counts,
    }
    counts["identity_total_check"] = (
        counts["new"]
        + counts["updates"]
        + counts["backfill"]
        + counts["already_seen"]
        + counts["exclusions"]
    )

    empty_window = (
        not increments["new"]
        and not increments["updates"]
        and not increments["backfill"]
        and not delivered
        and int(decided.get("current_count") or 0) > 0
    )

    review_queue = _review_queue(classified, decisions, degraded, unlinked_notices)

    extra_uncertainty: list[dict[str, Any]] = []
    if window.get("source") == "unknown":
        extra_uncertainty.append(
            {
                "rule_id": "WINDOW-UNKNOWN",
                "issue": "no window could be resolved from case.json, task.md or state; snapshot diff only",
                "evidence": "case.json|task.md",
            }
        )
    if continuity.get("gap"):
        extra_uncertainty.append(
            {
                "rule_id": "WINDOW-GAP",
                "issue": f"window start is after the previous watermark end; uncovered interval {continuity['gap']['from']}..{continuity['gap']['to']}",
                "evidence": "tracker_state.json",
            }
        )
    if continuity.get("overlap"):
        extra_uncertainty.append(
            {
                "rule_id": "WINDOW-OVERLAP",
                "issue": f"window overlaps the previous window: {continuity['overlap']['from']}..{continuity['overlap']['to']}",
                "evidence": "tracker_state.json",
            }
        )
    for d in decisions:
        tz = tzinfo_for(window.get("timezone"))
        dt, precision = record_instant(d["record"], tz)
        if dt is not None and precision in {"year", "month"}:
            extra_uncertainty.append(
                {
                    "rule_id": "DATE-PRECISION",
                    "key": d["key"],
                    "issue": f"date precision is {precision}; window edge membership is coarse",
                    "evidence": d.get("evidence"),
                }
            )
    extra_uncertainty.sort(key=lambda item: (item["rule_id"], str(item.get("key") or "")))

    # run record
    subscription = _subscription(classified, window)
    run_record = {
        "run_id": run_id,
        "run_at": iso(datetime.now(timezone.utc)),
        "state_version": STATE_VERSION,
        "state_status": state_status,
        "dedup_key_version": DEDUP_KEY_VERSION,
        "subscription": subscription,
        "window": public_window(window),
        "window_rule": WINDOW_RULE,
        "window_continuity": continuity,
        "source_files": inventory,
        "source_counts": source_counts,
        "counts": counts,
        "run_history_length_before": len(state.get("run_history") or []),
        "live_remote": False,
    }

    delivery_log = {
        "run_id": run_id,
        "window": window_label,
        "delivered": [
            {
                "seq": i + 1,
                "kind": c["kind"],
                "dedup_key": c["key"],
                "rule_id": c["rule_id"],
                "evidence": c["evidence"],
            }
            for i, c in enumerate(delivered)
        ],
        "suppressed": [
            {
                "kind": s["kind"],
                "dedup_key": s["key"],
                "first_delivered_run": s["first_delivered_run"],
                "first_delivered_window": s["first_delivered_window"],
            }
            for s in suppressed
        ],
        "merged_in_window": merged_in_window,
        "delivered_count": len(delivered),
    }

    # persist state
    state["watermark"]["last_window_end"] = window.get("end") or state["watermark"].get("last_window_end")
    per_source = state["watermark"].setdefault("per_source", {})
    for item in inventory:
        if item.get("sha256_12"):
            per_source[item["path"]] = item["sha256_12"]
    state["run_history"] = (state.get("run_history") or []) + [
        {
            "run_id": run_id,
            "window": {"start": window.get("start"), "end": window.get("end")},
            "counts": {
                "new": counts["new"],
                "updates": counts["updates"],
                "backfill": counts["backfill"],
                "alerts": counts["alerts"],
            },
            "source_counts": source_counts,
        }
    ]
    state["run_history"] = state["run_history"][-200:]
    save_state(work_dir, state)

    search_additions = {
        "subscription": subscription,
        "window": public_window(window),
        "window_rule": WINDOW_RULE,
        "increments": increments,
        "alerts": delivered,
        "alerts_by_kind": alerts_by_kind,
        "alerts_suppressed_count": alerts_suppressed_count,
        "suppressed_duplicate_delivery": suppressed,
        "exclusions": increments["exclusions"],
        "review_queue": review_queue,
        "human_review_item_count": len(review_queue),
        "counts": counts,
        "delivery_log": delivery_log,
        "run_record": run_record,
    }
    evidence_additions = {
        "chains": chains,
        "method": {
            "name": METHOD_NAME,
            "boundary": {
                "not": [
                    "not an online retrieval service",
                    "makes no global latest-publication claim",
                    "does not read full texts",
                    "an alert is not a scientific conclusion",
                ],
                "comparison_objects": [
                    "one-shot topic search",
                    "email alert subscription service",
                    "reference manager watch folder",
                ],
                "limits": [
                    "responsible only for the local response files and the organizer-local incremental import state",
                    "gray-zone identity pairs are arbitrated, never merged automatically",
                    "window and version-chain decisions follow the conventions in resources/dedup_rules.md",
                ],
            },
        },
        "dedup_key_version": DEDUP_KEY_VERSION,
    }
    status_additions = {
        "degraded_sources": degraded,
        "window_continuity": continuity,
        "empty_window": empty_window,
        "tracking_state": {
            "state_status": state_status,
            "state_path": str(work_dir / TRACKER_STATE_NAME),
            "state_version": STATE_VERSION,
        },
        "delivery_registry_size": len(registry),
    }
    return {
        "search_additions": search_additions,
        "evidence_additions": evidence_additions,
        "status_additions": status_additions,
        "extra_uncertainty": extra_uncertainty,
        "run_record": run_record,
        "delivery_log": delivery_log,
        "degraded_sources": degraded,
        "window": public_window(window),
    }


# --------------------------------------------------------------------------- #
# apply
# --------------------------------------------------------------------------- #
def _sync_aliases(payload: dict[str, Any], canonical: str, value: Any) -> None:
    alias_map = {
        "检索结果": ["search_results", "retrieval_results", "results", "main_result"],
        "证据记录": ["evidence", "evidence_record", "sources_detail"],
        "状态说明": ["status_notes", "status_detail", "notes"],
    }
    for alias in alias_map.get(canonical, []):
        if alias in payload and payload[alias] is not value:
            payload[alias] = value


def apply(payload: dict[str, Any], extra: dict[str, Any], parent_status: str = "partial") -> dict[str, Any]:
    out = dict(payload)
    for canonical, key in (
        ("检索结果", "search_additions"),
        ("证据记录", "evidence_additions"),
        ("状态说明", "status_additions"),
    ):
        target = out.get(canonical)
        if isinstance(target, dict):
            target.update(extra.get(key) or {})
        else:
            out[canonical] = dict(extra.get(key) or {})
            _sync_aliases(out, canonical, out[canonical])
    out["run_record"] = extra.get("run_record")
    out["delivery_log"] = extra.get("delivery_log")
    unc = out.get("uncertainty")
    unc = list(unc) if isinstance(unc, list) else []
    unc.extend(extra.get("extra_uncertainty") or [])
    out["uncertainty"] = unc
    for alias in ("uncertainties",):
        if alias in out:
            out[alias] = unc

    status = parent_status or "partial"
    if status != "failed" and extra.get("degraded_sources"):
        status = "partial"
    out["status"] = status
    notes = out.get("状态说明")
    if isinstance(notes, dict):
        notes["status"] = status
    for alias in ("outcome", "run_status"):
        if alias in out:
            out[alias] = status
    return out
