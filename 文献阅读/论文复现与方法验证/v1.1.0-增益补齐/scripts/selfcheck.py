#!/usr/bin/env python3
"""Run the synthetic execution example and assert run, table, attribution, and grade."""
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
        assert result["case_id"] == "synthetic-run-compare-001", result["case_id"]
        reading = result["reading_result"]
        runs = reading["runs"]
        assert len(runs) == 2, runs
        assert all(r.get("returncode") == 0 for r in runs), runs
        measured = {r["script"]: r["measured"] for r in runs}
        assert abs(measured["method_a.py"] - 0.81) < 1e-9, measured
        assert abs(measured["method_b.py"] - 0.55) < 1e-9, measured
        comps = {row["method"]: row for row in reading["comparisons"]}
        assert comps["method_a.py"]["within_tolerance"] is True, comps
        assert comps["method_b.py"]["within_tolerance"] is False, comps
        table = {row["name"]: row for row in reading["parameter_table"]}
        assert table["alpha"]["conflict"] is True, table
        assert table["alpha"]["paper"]["value"] == 0.25
        assert table["alpha"]["code"]["value"] == 0.5
        assert reading["missing_materials"], reading["missing_materials"]
        assert any(str(s.get("locator", "")).startswith("paper.md:") for s in result["sources"]), result["sources"]
        cats = {row["category"] for row in reading["attribution"]}
        assert "implementation_or_protocol_difference" in cats, cats
        assert "parameter_conflict" in cats, cats
        assert reading["conclusion"]["grade"] == "partially_reproducible", reading["conclusion"]
        env = json.loads((out / "environment.json").read_text(encoding="utf-8"))
        assert env.get("python"), env
        assert (out / "runs" / "method_a.log").is_file()
        print("PASS method-run-compare synthetic", result["status"], measured, reading["conclusion"]["grade"])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
