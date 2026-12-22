#!/usr/bin/env python3
"""Run the synthetic audit example and assert the fail-closed gate."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "examples" / "synthetic"


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp, work, out = tmp_path / "input", tmp_path / "work", tmp_path / "output"
        inp.mkdir()
        for name in ("case.json", "task.md", "paper.md", "data.csv", "method_a.py", "method_b.py"):
            (inp / name).write_text((SYN / name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.check_call([
            sys.executable, str(ROOT / "scripts" / "run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ])
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-verify-audit-001", result["case_id"]
        reading = result["reading_result"]
        audit = {row["method"]: row for row in reading["audit"]}
        assert audit["method_a.py"]["accepted"] is True, audit
        assert audit["method_b.py"]["accepted"] is False, audit
        assert reading["missing_materials"], reading
        assert reading["parameter_conflicts"], reading
        assert reading["conclusion"]["grade"] == "partially_reproducible", reading["conclusion"]
        assert (out / "audit.json").is_file()
        print("PASS repro-verify-audit synthetic", result["status"], reading["conclusion"])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
