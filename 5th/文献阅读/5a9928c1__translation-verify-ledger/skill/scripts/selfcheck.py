#!/usr/bin/env python3
"""Run the synthetic verify-ledger example and assert fact checks."""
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
        assert result["case_id"] == "synthetic-verify-ledger-001", result["case_id"]
        paras = result["reading_result"]["paragraphs"]
        assert paras, "no paragraphs"
        joined_src = " ".join(row["source"] for row in paras)
        joined_zh = " ".join(row["translation"] for row in paras)
        assert "0.12" in joined_zh and "12.4%" in joined_zh and "[3]" in joined_zh
        assert "$E = \\sum_i h_i$" in joined_zh
        assert result["alignment"]["complete"] is True
        assert result["review_queue"] == [], result["review_queue"]
        locked = 0
        negated = 0
        for row in paras:
            if re.search(r"graph neural network", row["source"], flags=re.I):
                locked += 1
                assert "图神经网络" in row["translation"], row
            if re.search(r"did not", row["source"], flags=re.I):
                negated += 1
                assert re.search(r"[不未无没]", row["translation"]), row
            assert row["issues"] == [], row
        assert locked >= 4, locked
        assert negated >= 2, negated
        md = (out / "bilingual.md").read_text(encoding="utf-8")
        assert "P001" in md and "checks" in md
        assert (out / "review_queue.json").is_file()
        print("PASS translation-verify-ledger synthetic", result["status"], "locked", locked, "negation", negated)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
