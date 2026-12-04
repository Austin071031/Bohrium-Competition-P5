#!/usr/bin/env python3
"""EXAMPLE development check (not part of the submitted Skill package).

Gate: the supplementary search must run one directed local query per miss
primary class (separate `passes`, each with its own `designed_from_code`), not
one mixed query. Each new hit must carry its pass's `query_id`, and the
same-reference-set comparison must keep `denominator_before` equal to
`denominator_after`.

Usage:
    python3 checks/check_directed_supplement.py <run.py> <fixture_dir>

Exit code 0: pass. Exit code 1: the mixed-query shape is still present, the
directed passes are missing, or the run failed to produce result.json.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_directed_supplement.py <run.py> <fixture_dir>", file=sys.stderr)
        return 2
    run_py = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()

    with tempfile.TemporaryDirectory(prefix="dir-check-") as tmp:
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
    passes = supp.get("passes") or []
    query_passes = [p for p in passes if p.get("query_id")]
    codes = {p.get("designed_from_code") for p in query_passes}

    if len(query_passes) < 2:
        print(f"FAIL: expected >=2 directed query passes, got {len(query_passes)} (parent mixed shape has 0 passes)", file=sys.stderr)
        return 1
    if len(codes) < 2:
        print(f"FAIL: expected >=2 distinct designed_from_code, got {sorted(codes)}", file=sys.stderr)
        return 1
    if not ({"query_terms_missed_synonym", "source_not_indexed"} <= codes):
        print(f"FAIL: expected query_terms_missed_synonym + source_not_indexed, got {sorted(codes)}", file=sys.stderr)
        return 1

    pass_ids = {p.get("query_id") for p in query_passes}
    new_hits = supp.get("new_hits") or []
    for h in new_hits:
        if h.get("query_id") not in pass_ids:
            print(f"FAIL: new_hit query_id {h.get('query_id')!r} is not among pass ids {sorted(pass_ids)}", file=sys.stderr)
            return 1
    if len(new_hits) < 2:
        print(f"FAIL: expected >=2 new hits with their own query_id, got {len(new_hits)}", file=sys.stderr)
        return 1

    cmp = supp.get("same_reference_set_comparison") or {}
    if cmp.get("denominator_before") != cmp.get("denominator_after"):
        print(
            f"FAIL: denominator_before={cmp.get('denominator_before')} != denominator_after={cmp.get('denominator_after')}",
            file=sys.stderr,
        )
        return 1
    if cmp.get("explained_by_new_hits") is not True:
        print(f"FAIL: explained_by_new_hits={cmp.get('explained_by_new_hits')}", file=sys.stderr)
        return 1

    print(
        f"PASS: {len(query_passes)} directed passes ({sorted(codes)}), {len(new_hits)} new hits each with its own query_id, "
        f"denominator_before==denominator_after=={cmp.get('denominator_before')}, explained_by_new_hits=True"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
