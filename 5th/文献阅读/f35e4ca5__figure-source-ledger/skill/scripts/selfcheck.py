#!/usr/bin/env python3
"""Run the synthetic source-ledger example and assert verbatim tables."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "input"
        work = tmp_path / "work"
        out = tmp_path / "output"
        artifacts = inp / "artifacts"
        artifacts.mkdir(parents=True)
        for name in ("case.json", "task.md", "material.json", "organizer-supplied-scope.json"):
            (inp / name).write_text((ROOT / "examples/synthetic" / name).read_text(encoding="utf-8"), encoding="utf-8")
        fig = artifacts / "synth-fig1.png"
        subprocess.check_call([sys.executable, str(ROOT / "examples/synthetic/make_figure.py"), "--out", str(fig)])
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "scripts/run.py"),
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
        assert result["case_id"] == "synthetic-source-ledger-001", result["case_id"]
        assert result["status"] in {"answered", "partial"}, result["status"]
        tables = result["result"]["tables"]
        assert tables, "no tables"
        table = tables[0]
        assert table["headers"] == ["Specimen", "Strength", "Modulus MPa"], table["headers"]
        assert table["rows"][0] == ["A1", "12.3", "410"], table["rows"]
        assert "Strength" in table["unlabeled_headers"]
        gaps = [g["object"] for g in result["result"]["gaps"]]
        assert any("2" in g for g in gaps), gaps
        fig_rec = result["result"]["figures"][0]
        assert fig_rec["quantitative_axes"] == "not_applicable", fig_rec
        assert fig.stat().st_size > 0
        print("PASS figure-source-ledger synthetic", result["status"], "gaps", gaps)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
