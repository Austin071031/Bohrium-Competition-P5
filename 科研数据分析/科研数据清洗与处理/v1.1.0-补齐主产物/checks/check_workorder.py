#!/usr/bin/env python3
"""Workorder directive check (failure fixture: examples/fixture-workorder).

Usage: python3 checks/check_workorder.py <version_dir>

Exit 0 when the workorder's drop_rows directive removes the flag=reject row,
leaving two records; non-zero otherwise.
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "fixture-workorder"


def main(version_dir: str) -> int:
    run = Path(version_dir) / "scripts" / "run.py"
    tmp = tempfile.mkdtemp(prefix="chk-wo-")
    proc = subprocess.run(
        ["python3", str(run), "--input", str(FIXTURE),
         "--work", f"{tmp}/work", "--output", f"{tmp}/out"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(f"run.py exited {proc.returncode}: {proc.stderr[-500:]}")
        return 1
    out_csv = Path(tmp) / "out" / "cleaned_table.csv"
    if not out_csv.exists():
        print("cleaned_table.csv missing")
        return 1
    with out_csv.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    total = len(rows)
    reject = sum(1 for r in rows if (r.get("flag") or "").strip() == "reject")
    ok = total == 2 and reject == 0
    print(f"total={total} reject_rows={reject} ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
