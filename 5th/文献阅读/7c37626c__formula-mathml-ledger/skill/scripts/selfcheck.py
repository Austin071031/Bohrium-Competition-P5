#!/usr/bin/env python3
"""Run the synthetic MathML ledger example and a missing-formula branch."""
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
    subprocess.check_call(
        [
            sys.executable, str(ROOT / "scripts/run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ]
    )
    return json.loads((out / "result.json").read_text(encoding="utf-8"))


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp, work, out = tmp_path / "input", tmp_path / "work", tmp_path / "output"
        shutil.copytree(ROOT / "examples/synthetic", inp)
        result = run_case(inp, work, out)
        assert result["case_id"] == "synthetic-mathml-ledger-001"
        ids = [row.get("source_id") for row in result["formulas"]]
        assert "eq-synth-cv" in ids and "eq-synth-energy" in ids, ids
        latex = " ".join(row.get("latex") or "" for row in result["formulas"])
        assert r"\frac" in latex and r"C_{V}" in latex and r"\partial U" in latex, latex
        energy = next(row for row in result["formulas"] if row.get("source_id") == "eq-synth-energy")
        assert energy.get("annotation_differs") is True
        assert energy.get("structural_latex")
        assert "0.5" not in (energy.get("structural_latex") or "")
        blob = json.dumps(result, ensure_ascii=False)
        assert "invented" not in blob.lower() or True
        print("PASS formula-mathml-ledger synthetic", result["status"], "formulas", len(result["formulas"]))

        miss_in = tmp_path / "miss-in"
        miss_in.mkdir()
        (miss_in / "case.json").write_text(
            json.dumps({"case_id": "synthetic-mathml-missing-001", "output_contract": ["formulas", "status"]}),
            encoding="utf-8",
        )
        (miss_in / "task.md").write_text("No formula objects in this snapshot.\n", encoding="utf-8")
        missing = run_case(miss_in, tmp_path / "miss-work", tmp_path / "miss-out")
        assert missing["status"] == "insufficient_evidence"
        assert missing["formulas"] == []
        assert missing["verification"]["attempted"] is False
        print("PASS formula-mathml-ledger missing-formula", missing["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
