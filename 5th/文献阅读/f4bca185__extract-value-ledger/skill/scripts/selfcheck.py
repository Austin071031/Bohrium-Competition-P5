#!/usr/bin/env python3
"""Run the synthetic source-ledger example and assert original cells stay intact."""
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
        assert result["case_id"] == "synthetic-extract-ledger-001", result["case_id"]
        ledger = json.loads((out / "source_ledger.json").read_text(encoding="utf-8"))["rows"]
        by_id = {row["row_id"]: row for row in ledger}
        assert by_id["R1"]["original_value"] == "3.20"
        assert by_id["R1"]["original_unit"] == "eV"
        assert by_id["R2"]["original_value"] == "3200"
        assert by_id["R2"]["original_unit"] == "meV"
        assert by_id["R1"]["canonical_field"] == "band_gap"
        assert by_id["R2"]["canonical_field"] == "band_gap"
        assert by_id["R4"]["missing"] is True
        assert by_id["R4"]["original_value"] == ""
        assert "paper.md:3" in by_id["R1"]["locator"]
        pending = json.loads((out / "pending_review.json").read_text(encoding="utf-8"))
        assert any(p["row_id"] == "R4" and p["kind"] == "missing_value" for p in pending)
        with (out / "cleaned_table.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == 9
        print("PASS extract-value-ledger synthetic", result["status"], "rows", len(ledger))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
