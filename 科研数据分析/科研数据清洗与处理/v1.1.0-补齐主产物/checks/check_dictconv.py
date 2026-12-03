#!/usr/bin/env python3
"""Dictionary-driven unit conversion check (failure fixture: examples/fixture-dictconv).

Usage: python3 checks/check_dictconv.py <version_dir>

Exit 0 when row D1 (0.004 ug/mL) is converted to 4 ug/L using the dictionary's
own conversion table; non-zero otherwise.
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "fixture-dictconv"


def main(version_dir: str) -> int:
    run = Path(version_dir) / "scripts" / "run.py"
    tmp = tempfile.mkdtemp(prefix="chk-dict-")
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
        rows = {r.get("record_id"): r for r in csv.DictReader(fh)}
    d1 = rows.get("D1", {})
    value = d1.get("value", "").strip()
    unit = d1.get("unit", "").strip()
    ok = (value in ("4", "4.0")) and unit == "μg/L"
    print(f"D1 value={value!r} unit={unit!r} ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
