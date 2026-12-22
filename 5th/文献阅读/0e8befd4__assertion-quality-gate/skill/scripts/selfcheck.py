#!/usr/bin/env python3
"""Run the synthetic gate example and assert over-wide rejection."""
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
        for name in ("case.json", "task.md", "paper.md"):
            (inp / name).write_text((SYN / name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.check_call([
            sys.executable, str(ROOT / "scripts" / "run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ])
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        audit = json.loads((out / "quality_audit.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-gate-001", result["case_id"]
        rejected = result["rejected_spans"]
        assert rejected, "expected at least one gated rejection"
        assert any("Q1_overwide" in " ".join(r["reasons"]) for r in rejected), rejected
        accepted_text = " ".join(a["assertion_text"] for a in result["assertions"])
        assert "64%" in accepted_text, accepted_text
        assert "and selectivity" not in accepted_text
        assert audit["rows"], audit
        print("PASS assertion-quality-gate synthetic", result["status"],
              "accepted", len(result["assertions"]), "rejected", len(rejected))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
