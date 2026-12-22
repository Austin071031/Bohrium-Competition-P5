#!/usr/bin/env python3
"""Run the synthetic source-ledger example and assert locator-backed claims."""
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
        assert result["case_id"] == "synthetic-param-ledger-001", result["case_id"]
        reading = result["reading_result"]
        claims = reading["claims"]
        assert len(claims) >= 2, claims
        assert all(c.get("locator") and c.get("basis") == "paper_explicit" for c in claims)
        assert any(abs(c["value"] - 0.82) < 1e-9 for c in claims)
        conflicts = reading["parameter_conflicts"]
        assert conflicts, "paper alpha 0.25 vs code ALPHA 0.5 should conflict"
        assert conflicts[0]["kept"] == "both"
        missing = reading["missing_materials"]
        assert missing, "missing original repository must be registered"
        assert (out / "source_ledger.json").is_file()
        print("PASS param-source-ledger synthetic", result["status"], "claims", len(claims), "conflicts", len(conflicts))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
