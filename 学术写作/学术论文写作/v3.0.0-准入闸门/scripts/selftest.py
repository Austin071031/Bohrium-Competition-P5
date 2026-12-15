#!/usr/bin/env python3
"""Run the synthetic example and check the admission gate. Not a hidden test."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
ADMIT = ROOT / "scripts" / "admit.py"


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        out = tmp_path / "out"
        proc = subprocess.run(
            [sys.executable, str(ADMIT), "--input", str(EXAMPLE), "--work", str(tmp_path / "work"), "--output", str(out)],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr)
            return proc.returncode
        manuscript = (out / "manuscript.md").read_text(encoding="utf-8")
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        ledger = json.loads((out / "admission_ledger.json").read_text(encoding="utf-8"))
        checks = [
            result["case_id"] == "SYNTHETIC-ADMISSION-01",
            result["status"] == "partial",
            set(json.loads((EXAMPLE / "case.json").read_text())["output_contract"]) <= set(result["output_contract"]),
            "180" not in manuscript,
            "caused" not in manuscript.lower(),
            "Kim" not in manuscript,
            "[CONFLICT]" in manuscript,
            "151" in manuscript and "149" in manuscript,
            "800 °C" in manuscript,
            "Lee, 2020" in manuscript,
            "[MISSING]" in manuscript,
            any(row["action"] == "hold" for row in ledger),
            "合成示例" in (EXAMPLE / "README.md").read_text(encoding="utf-8"),
        ]
        if not all(checks):
            print("FAIL", checks)
            print(manuscript)
            return 1
    print("PASS", len(checks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
