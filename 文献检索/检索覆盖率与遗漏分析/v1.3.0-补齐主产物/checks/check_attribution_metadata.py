#!/usr/bin/env python3
"""EXAMPLE development check (not part of the submitted Skill package).

Gate: a miss whose reference-set source is not among the searched sources must
be attributed `source_not_indexed`, and a miss whose reference-set year sits
outside every query window must be attributed `time_window_cutoff`. The
attribution must use the reference set's own metadata, not the local import's
(possibly divergent) source/year labels.

Usage:
    python3 checks/check_attribution_metadata.py <run.py> <fixture_dir>

Exit code 0: pass. Exit code 1: a miss was mis-attributed (source/year reason
missing) or the run failed to produce result.json.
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


def parse_year(value):
    if value is None or value == "":
        return None
    if isinstance(value, int):
        return value if 1400 < value < 2100 else None
    m = re.search(r"\b(19|20)\d{2}\b", str(value))
    return int(m.group(0)) if m else None


def query_source(q):
    return str(q.get("source") or q.get("database") or q.get("db") or q.get("provider") or "")


def query_window(q):
    w = q.get("time_window") or q.get("year_window") or q.get("date_range") or {}
    if isinstance(w, dict):
        return parse_year(w.get("start") or w.get("from") or w.get("begin")), parse_year(w.get("end") or w.get("to"))
    return parse_year(q.get("year_start") or q.get("from_year")), parse_year(q.get("year_end") or q.get("to_year"))


def rec_source(rec):
    return str(rec.get("source") or rec.get("database") or rec.get("db") or rec.get("provider") or rec.get("index") or "")


def load_records(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return data.get("records") if isinstance(data, dict) else data


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_attribution_metadata.py <run.py> <fixture_dir>", file=sys.stderr)
        return 2
    run_py = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()
    refs = load_records(fixture / "materials" / "reference_set.json")
    queries = load_records(fixture / "materials" / "queries.json")

    searched = {query_source(q).lower() for q in queries if query_source(q)}
    windows = [query_window(q) for q in queries if query_window(q) != (None, None)]
    # Expected attributions keyed by DOI (fallback: title).
    expect = {}
    for ref in refs:
        ident = norm_doi(ref.get("doi") or ref.get("DOI")) or (str(ref.get("title") or "").strip().lower())
        src = rec_source(ref).lower()
        year = parse_year(ref.get("year") or ref.get("publication_year") or ref.get("published") or ref.get("date"))
        want = set()
        if src and searched and src not in searched:
            want.add("source_not_indexed")
        if year and windows and all((s and year < s) or (e and year > e) for s, e in windows):
            want.add("time_window_cutoff")
        if want:
            expect[ident] = want

    with tempfile.TemporaryDirectory(prefix="attr-check-") as tmp:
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

    got = {}
    for m in result.get("miss_classifications") or []:
        rec = m.get("record") or {}
        ident = norm_doi(rec.get("doi")) or (str(rec.get("title") or "").strip().lower())
        got[ident] = {r.get("code") for r in m.get("reasons") or []}

    failures = []
    for ident, want in expect.items():
        missing = want - got.get(ident, set())
        if missing:
            failures.append(f"reference {ident!r} expected {sorted(want)} but got {sorted(got.get(ident, set()))}")

    if failures:
        print("FAIL: miss attribution did not use reference-set metadata:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print(f"PASS: {len(expect)} reference(s) with source/year signals were attributed using reference-set metadata")
    return 0


if __name__ == "__main__":
    sys.exit(main())
