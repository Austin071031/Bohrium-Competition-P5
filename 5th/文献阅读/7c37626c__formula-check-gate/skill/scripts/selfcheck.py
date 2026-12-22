#!/usr/bin/env python3
"""Run the synthetic check-gate example and a missing-formula branch."""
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
        result = run_case(inp, tmp_path / "work", tmp_path / "output")
        assert result["case_id"] == "synthetic-check-gate-001"
        defs = {row["symbol"]: row for row in result["variable_table"]}
        assert defs["m"]["definition_kind"] == "original"
        assert "mass" in (defs["m"]["definition"] or "")
        assert defs["E"]["unit"] == "J"
        ver = result["verification"]
        assert ver["attempted"] is True
        assert ver["match"] is True
        assert abs(float(ver["computed"]) - 9.0) < 1e-9
        steps = " ".join(s["text"] for s in result["derivation_steps"])
        assert "substitut" in steps.lower() or "Assuming" in steps
        print("PASS formula-check-gate synthetic", result["status"], "computed", ver["computed"])

        miss = tmp_path / "miss"
        miss.mkdir()
        (miss / "case.json").write_text(json.dumps({
            "case_id": "synthetic-check-missing-001",
            "output_contract": ["formulas", "verification", "status"],
        }), encoding="utf-8")
        (miss / "task.md").write_text("accuracy = 0.91. No formula is given.\n", encoding="utf-8")
        missing = run_case(miss, tmp_path / "mw", tmp_path / "mo")
        assert missing["formulas"] == []
        assert missing["verification"]["attempted"] is False
        assert missing["verification"]["computed"] is None
        assert missing["status"] == "insufficient_evidence"
        print("PASS formula-check-gate missing-formula", missing["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
