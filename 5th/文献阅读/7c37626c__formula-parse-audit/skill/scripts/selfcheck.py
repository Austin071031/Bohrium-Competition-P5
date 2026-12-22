#!/usr/bin/env python3
"""Run the synthetic integrated example and a missing-formula branch."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_case(inp: Path, work: Path, out: Path) -> dict:
    subprocess.check_call([
        sys.executable, str(ROOT / "scripts/run.py"),
        "--case", str(inp / "case.json"),
        "--input-root", str(inp),
        "--work", str(work),
        "--output", str(out),
    ])
    return json.loads((out / "result.json").read_text(encoding="utf-8"))


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "input"
        shutil.copytree(ROOT / "examples/synthetic", inp)
        result = run_case(inp, tmp_path / "work", tmp_path / "out")
        assert result["case_id"] == "synthetic-parse-audit-001"
        latex = " ".join(row.get("latex") or "" for row in result["formulas"])
        assert r"C_{V}" in latex and r"\partial U" in latex and r"\frac{1}{2}" in latex, latex
        energy = next(row for row in result["formulas"] if row.get("source_id") == "eq-synth-ke")
        assert energy["annotation_differs"] is True
        assert "0.5" not in energy["structural_latex"]
        defs = {row["symbol"]: row for row in result["variable_table"]}
        assert defs["m"]["definition_kind"] == "original"
        ver = result["verification"]
        assert ver["attempted"] is True and ver["match"] is True
        assert abs(float(ver["computed"]) - 9.0) < 1e-9
        print("PASS formula-parse-audit synthetic", result["status"], "computed", ver["computed"])

        miss = tmp_path / "miss"
        miss.mkdir()
        (miss / "case.json").write_text(json.dumps({
            "case_id": "synthetic-parse-missing-001",
            "output_contract": ["formulas", "status"],
        }), encoding="utf-8")
        (miss / "task.md").write_text("No formula objects.\n", encoding="utf-8")
        missing = run_case(miss, tmp_path / "mw", tmp_path / "mo")
        assert missing["status"] == "insufficient_evidence"
        assert missing["formulas"] == []
        print("PASS formula-parse-audit missing-formula", missing["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
