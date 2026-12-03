#!/usr/bin/env python3
"""EXAMPLE development check (not part of the submitted Skill package).

Gate: every supplementary hit written into result.json must be backed by a
record that is actually present in the fixture's organizer-local imports
(materials/local_records.json). A "hit" that only re-matches the missed
reference against its own terms is a fabricated hit and fails this gate.

Usage:
    python3 checks/check_supplementary_hits.py <run.py> <fixture_dir>

Exit code 0: all supplementary hits are backed by local records.
Exit code 1: at least one supplementary hit has no local-record backing, or
             the run itself failed to produce result.json.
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
    match = DOI_RE.search(text)
    if match:
        return match.group(0).lower().rstrip(").,;")
    if text.lower().startswith("10."):
        return text.lower().rstrip(").,;")
    return None


def norm_title(value):
    text = str(value or "").lower()
    text = re.sub(r"[^a-z0-9一-鿿]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def local_identity(local_records_path: Path):
    data = json.loads(local_records_path.read_text(encoding="utf-8-sig"))
    records = data.get("records") if isinstance(data, dict) else data
    dois, titles = set(), set()
    for rec in records or []:
        if not isinstance(rec, dict):
            continue
        doi = norm_doi(rec.get("doi") or rec.get("DOI"))
        if doi:
            dois.add(doi)
        title = norm_title(rec.get("title") or rec.get("Title"))
        if title:
            titles.add(title)
    return dois, titles


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_supplementary_hits.py <run.py> <fixture_dir>", file=sys.stderr)
        return 2
    run_py = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()
    local_path = fixture / "materials" / "local_records.json"
    local_dois, local_titles = local_identity(local_path)

    with tempfile.TemporaryDirectory(prefix="supp-check-") as tmp:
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
    fabricated = []
    for hit in new_hits:
        matched = hit.get("matched_local") or {}
        doi = norm_doi(matched.get("doi"))
        title = norm_title(matched.get("title"))
        backed = (doi and doi in local_dois) or (title and title in local_titles)
        if not backed:
            fabricated.append(
                {
                    "reference": (hit.get("record") or {}).get("title"),
                    "matched_local_title": matched.get("title"),
                    "matched_local_locator": matched.get("locator"),
                }
            )
    if fabricated:
        print("FAIL: supplementary_search.new_hits contains hit(s) with no backing record in the local imports:", file=sys.stderr)
        for item in fabricated:
            print(f"  - reference={item['reference']!r} matched_local={item['matched_local_title']!r} locator={item['matched_local_locator']!r}", file=sys.stderr)
        print(
            f"  fixture local imports hold {len(local_dois)} DOI(s) and {len(local_titles)} title(s); "
            f"miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} "
            f"misses_decreased={supp.get('misses_decreased')}",
            file=sys.stderr,
        )
        return 1
    print(
        f"PASS: {len(new_hits)} supplementary hit(s) all backed by local imports; "
        f"miss_count_before={supp.get('miss_count_before')} miss_count_after={supp.get('miss_count_after')} "
        f"misses_decreased={supp.get('misses_decreased')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
