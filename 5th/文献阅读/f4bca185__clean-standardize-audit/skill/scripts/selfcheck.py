#!/usr/bin/env python3
"""Run the synthetic integrated example and assert identity gates plus audit."""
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
        assert result["case_id"] == "synthetic-clean-audit-001", result["case_id"]
        with (out / "cleaned_table.csv").open(encoding="utf-8") as handle:
            rows = {r["row_id"]: r for r in csv.DictReader(handle)}
        assert rows["R1"]["original_value"] == "3.20"
        assert rows["R2"]["canonical_value"] == "3.2"
        assert rows["R2"]["disposition"] == "duplicate_extraction"
        assert rows["R1"]["identity"] != rows["R3"]["identity"]
        assert rows["R7"]["identity"] != rows["R9"]["identity"]
        report = {item["identity"]: item for item in json.loads((out / "identity_report.json").read_text(encoding="utf-8"))}
        assert report[rows["R1"]["identity"]]["decision"] == "duplicate_extraction"
        pending = json.loads((out / "pending_review.json").read_text(encoding="utf-8"))
        kinds = {p["kind"] for p in pending}
        assert "missing_value" in kinds
        assert "unknown_unit" in kinds
        assert "duplicate_extraction" in kinds
        audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
        assert audit["passed"] is True, audit
        print("PASS clean-standardize-audit synthetic", result["status"], "rows", len(rows))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
