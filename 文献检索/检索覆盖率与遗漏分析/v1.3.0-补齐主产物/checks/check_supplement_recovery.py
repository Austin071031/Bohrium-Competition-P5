#!/usr/bin/env python3
"""EXAMPLE development check (not part of the submitted Skill package).

Gate: a missed reference that has a real record in the organizer-local imports
(matched by identifier) must be recoverable by the supplementary search, even
when the local record's source/provider label differs from the query's source
list. A provider label (e.g. Crossref) is import provenance, not the paper's
index location, and must not cause the record to be rejected.

Usage:
    python3 checks/check_supplement_recovery.py <run.py> <fixture_dir>

Exit code 0: pass. Exit code 1: a real local record was wrongly left
unrecovered, or the run failed to produce result.json.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)


def norm_doi(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    m = DOI_RE.search(text)
    if m:
        return m.group(0).lower().rstrip(").,;")
    if text.lower().startswith("10."):
        return text.lower().rstrip(").,;")
    return None


def norm_title(value):
    text = str(value or "").lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def load_records(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return data.get("records") if isinstance(data, dict) else data


def doi_or_title(rec):
    doi = norm_doi(rec.get("doi") or rec.get("DOI"))
    if doi:
        return doi
    return norm_title(rec.get("title") or rec.get("Title"))


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_supplement_recovery.py <run.py> <fixture_dir>", file=sys.stderr)
        return 2
    run_py = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()
    refs = load_records(fixture / "materials" / "reference_set.json")
    results = load_records(fixture / "materials" / "search_results.json")
    local = load_records(fixture / "materials" / "local_records.json")

    local_ids = {doi_or_title(r) for r in local}
    local_ids.discard("")
    hit_ids = {doi_or_title(r) for r in results}
    hit_ids.discard("")
    # Missed references that have a real local record.
    expected = {doi_or_title(r) for r in refs if doi_or_title(r) in local_ids and doi_or_title(r) not in hit_ids}
    expected.discard("")

    with tempfile.TemporaryDirectory(prefix="rec-check-") as tmp:
        work = Path(tmp) / "work"
        out = Path(tmp) / "output"
        proc = subprocess.run(
            [sys.executable, str(run_py), "--input", str(fixture), "--work", str(work), "--output", str(out)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0 or not (out / "result.json").exists():
            print(f"FAIL: skill run did not produce result.json (exit={proc.returncode})\n{proc.stderr}", file=sys.stderr)
            return 1
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))

    supp = result.get("supplementary_search") or {}
    new_hits = supp.get("new_hits") or []
    hit_ids = set()
    for h in new_hits:
        ml = h.get("matched_local") or {}
        ident = doi_or_title(ml)
        if ident:
            hit_ids.add(ident)

    unrecovered = sorted(expected - hit_ids)

    if unrecovered:
        print("FAIL: real local record(s) left unrecovered by supplementary search:", file=sys.stderr)
        for u in unrecovered:
            print(f"  - {u!r}", file=sys.stderr)
        print(f"  miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} misses_decreased={supp.get('misses_decreased')}", file=sys.stderr)
        return 1
    print(
        f"PASS: all {len(expected)} missed reference(s) with a local record recovered; "
        f"miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} misses_decreased={supp.get('misses_decreased')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
