#!/usr/bin/env python3
"""Run the synthetic conversion example and assert formulas plus pending units."""
from __future__ import annotations

import csv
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
        for name in ("case.json", "task.md", "paper.md", "records.csv", "identities.json"):
            (inp / name).write_text((SYN / name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.check_call([
            sys.executable, str(ROOT / "scripts" / "run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ])
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-unit-gate-001", result["case_id"]
        with (out / "cleaned_table.csv").open(encoding="utf-8") as handle:
            rows = {r["row_id"]: r for r in csv.DictReader(handle)}
        assert rows["R1"]["canonical_value"] == "3.2"
        assert rows["R1"]["original_value"] == "3.20"
        assert rows["R2"]["canonical_value"] == "3.2"
        assert rows["R2"]["original_unit"] == "meV"
        assert "0.001" in rows["R2"]["formula"]
        assert rows["R5"]["canonical_value"] == "12000"
        assert rows["R5"]["canonical_unit"] == "nm"
        assert rows["R7"]["canonical_value"] == "1.25"
        pending = json.loads((out / "pending_review.json").read_text(encoding="utf-8"))
        kinds = {(p["row_id"], p["kind"]) for p in pending}
        assert ("R4", "missing_value") in kinds
        assert ("R6", "unknown_unit") in kinds
        assert ("R8", "unknown_unit") in kinds
        assert rows["R6"]["canonical_value"] == ""
        assert rows["R8"]["canonical_value"] == ""
        print("PASS unit-standardize-gate synthetic", result["status"], "rows", len(rows))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
