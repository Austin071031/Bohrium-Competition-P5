#!/usr/bin/env python3
"""Run the synthetic comparability-gate example."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"


def pair_of(pairs, a, b):
    for item in pairs:
        if {item["left"], item["right"]} == {a, b}:
            return item
    raise AssertionError((a, b, pairs))


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "input"
        work = tmp_path / "work"
        out = tmp_path / "output"
        shutil.copytree(EXAMPLE, inp, ignore=shutil.ignore_patterns("output.sample", "README.md"))
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "scripts" / "run.py"),
                "--case",
                str(inp / "case.json"),
                "--input-root",
                str(inp),
                "--work",
                str(work),
                "--output",
                str(out),
            ]
        )
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-comparability-gate-001"
        ab = pair_of(result["pair_gates"], "P1", "P2")
        ac = pair_of(result["pair_gates"], "P1", "P3")
        assert ab["verdict"] == "comparable", ab
        assert ac["verdict"] == "noncomparable", ac
        assert "pollutant" in ac["differing_axes"] or "metric" in ac["differing_axes"], ac
        assert result["synthesis"]["performed"] is False
        pooled_ids = {row.get("source_document_id") for row in result["synthesis"]["pooled_values"]}
        assert "P3" not in pooled_ids
        blocked = [p for p in result["synthesis"]["blocked_pairs"] if "P3" in {p["left"], p["right"]}]
        assert blocked, result["synthesis"]
        assert (out / "gate_report.json").is_file()
        print("PASS comparability-gate synthetic", result["status"])
        return 0


if __name__ == "__main__":
    sys.exit(main())
