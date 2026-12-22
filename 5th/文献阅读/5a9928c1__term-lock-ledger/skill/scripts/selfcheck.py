#!/usr/bin/env python3
"""Run the synthetic term-lock example and assert one rendering per term."""
from __future__ import annotations

import json
import os
import re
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
        inp.mkdir()
        for name in ("case.json", "task.md", "paper.txt"):
            (inp / name).write_text((ROOT / "examples/synthetic" / name).read_text(encoding="utf-8"), encoding="utf-8")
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
        assert result["case_id"] == "synthetic-term-lock-001", result["case_id"]
        paras = result["reading_result"]["paragraphs"]
        assert paras, "no paragraphs"
        locked_hits = 0
        for row in paras:
            if re.search(r"graph neural network", row["source"], flags=re.I):
                locked_hits += 1
                assert "图神经网络" in row["translation"], row
                assert "graph neural network" not in row["translation"].lower()
        assert locked_hits >= 4, locked_hits
        table = result["term_table"]
        gnn = [item for item in table if item["source"].lower() == "graph neural network"]
        assert gnn and gnn[0]["locked_zh"] == "图神经网络", table
        assert gnn[0]["count"] >= 4, gnn
        joined = " ".join(row["translation"] for row in paras)
        assert "0.12" in joined and "12.4%" in joined.replace(" ", "") and "[3]" in joined
        assert (out / "term_ledger.json").is_file()
        print("PASS term-lock-ledger synthetic", result["status"], "locked_hits", locked_hits)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
