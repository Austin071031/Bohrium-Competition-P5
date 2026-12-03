#!/usr/bin/env python3
"""EXAMPLE development check (not part of the submitted Skill package).

Gate: references flagged unavailable (retracted / withdrawn / no_full_text /
full_text_unavailable / unavailable) must never be recovered as a
supplementary hit, and must be classified as "unavailable_record" in the miss
analysis — not attributed to a query, field, or source.

Usage:
    python3 checks/check_unavailable_records.py <run.py> <fixture_dir>

Exit code 0: every unavailable reference is correctly isolated.
Exit code 1: an unavailable reference was recovered as a supplementary hit,
             or was mis-attributed, or the run failed to produce result.json.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
UNAVAILABLE_FLAGS = {
    "retracted",
    "withdrawn",
    "unavailable",
    "no_full_text",
    "full_text_unavailable",
    "identifier_conflict",
}


def norm_doi(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    match = DOI_RE.search(text)
    if match:
        return match.group(0).lower().rstrip(").,;")
    if text.lower().startswith("10."):
        return text.lower().rstrip(").,;")
    return None


def norm_title(value):
    text = str(value or "").lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def flags_of(record):
    raw = []
    for key in ("flags", "availability", "status", "notes", "unavailable_reason", "inclusion_status"):
        val = record.get(key)
        if isinstance(val, list):
            raw.extend(val)
        elif val is not None:
            raw.append(val)
    out = set()
    for item in raw:
        if isinstance(item, dict):
            item = item.get("code") or item.get("reason") or item.get("status") or ""
        token = re.sub(r"[^a-z0-9_]+", "_", str(item).strip().lower())
        if token:
            out.add(token)
    return out


def unavailable_reason(record):
    flags = flags_of(record)
    hit = flags & UNAVAILABLE_FLAGS
    if hit:
        return sorted(hit)[0]
    if record.get("retracted") or record.get("unavailable"):
        return "unavailable"
    return None


def unavailable_refs(fixture: Path):
    ref_path = fixture / "materials" / "reference_set.json"
    data = json.loads(ref_path.read_text(encoding="utf-8-sig"))
    records = data.get("records") if isinstance(data, dict) else data
    out = []
    for rec in records or []:
        if not isinstance(rec, dict):
            continue
        reason = unavailable_reason(rec)
        if reason:
            out.append((rec, reason))
    return out


def identity(rec):
    return (norm_doi(rec.get("doi") or rec.get("DOI")), norm_title(rec.get("title") or rec.get("Title")))


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_unavailable_records.py <run.py> <fixture_dir>", file=sys.stderr)
        return 2
    run_py = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()
    unav = unavailable_refs(fixture)

    with tempfile.TemporaryDirectory(prefix="unav-check-") as tmp:
        work = Path(tmp) / "work"
        out = Path(tmp) / "output"
        proc = subprocess.run(
            [sys.executable, str(run_py), "--input", str(fixture), "--work", str(work), "--output", str(out)],
            capture_output=True,
            text=True,
        )
        result_path = out / "result.json"
        if proc.returncode != 0 or not result_path.exists():
            print(f"FAIL: skill run did not produce result.json (exit={proc.returncode})\n{proc.stderr}", file=sys.stderr)
            return 1
        result = json.loads(result_path.read_text(encoding="utf-8"))

    supp = result.get("supplementary_search") or {}
    new_hits = supp.get("new_hits") or []
    hit_ids = {identity(h.get("record") or {}) for h in new_hits}
    hit_ids.discard((None, None))

    miss_classes = {}
    for m in result.get("miss_classifications") or []:
        rec = m.get("record") or {}
        miss_classes[identity(rec)] = m.get("primary")

    violations = []
    for rec, reason in unav:
        ident = identity(rec)
        title = rec.get("title")
        if ident in hit_ids:
            violations.append(f"unavailable reference {title!r} was recovered as a supplementary hit")
        primary = miss_classes.get(ident)
        if primary is not None and primary != "unavailable_record":
            violations.append(
                f"unavailable reference {title!r} ({reason}) was mis-attributed as {primary!r} instead of 'unavailable_record'"
            )

    if violations:
        print("FAIL: unavailable references not isolated:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        print(
            f"  fixture has {len(unav)} unavailable reference(s); "
            f"miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} "
            f"misses_decreased={supp.get('misses_decreased')}",
            file=sys.stderr,
        )
        return 1
    print(
        f"PASS: {len(unav)} unavailable reference(s) correctly isolated (not recovered, not mis-attributed); "
        f"miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} "
        f"misses_decreased={supp.get('misses_decreased')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
