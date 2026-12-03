#!/usr/bin/env python3
"""Quality-report completeness check (runs on examples/minimal, which has duplicates).

Usage: python3 checks/check_quality.py <version_dir>

Exit 0 when quality_report.json contains duplicate_groups and impact_scope and
the duplicate-group count matches the dropped-row count; non-zero otherwise.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "minimal"


def main(version_dir: str) -> int:
    run = Path(version_dir) / "scripts" / "run.py"
    tmp = tempfile.mkdtemp(prefix="chk-qual-")
    proc = subprocess.run(
        ["python3", str(run), "--input", str(FIXTURE),
         "--work", f"{tmp}/work", "--output", f"{tmp}/out"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(f"run.py exited {proc.returncode}: {proc.stderr[-500:]}")
        return 1
    qp = Path(tmp) / "out" / "quality_report.json"
    if not qp.exists():
        print("quality_report.json missing")
        return 1
    report = json.loads(qp.read_text(encoding="utf-8"))
    has_groups = "duplicate_groups" in report
    has_scope = "impact_scope" in report
    groups = report.get("duplicate_groups") or []
    dropped_in_groups = sum(len(g.get("dropped_locators") or []) for g in groups)
    dropped_total = report.get("duplicate_rows_dropped", 0)
    ok = has_groups and has_scope and dropped_in_groups == dropped_total and dropped_total > 0
    print(f"duplicate_groups={has_groups} impact_scope={has_scope} group_dropped={dropped_in_groups} total_dropped={dropped_total} ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
