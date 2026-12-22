#!/usr/bin/env python3
"""Run the synthetic bilingual-alignment example and assert coverage."""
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
        assert result["case_id"] == "synthetic-bilingual-align-001", result["case_id"]
        rows = result["reading_result"]["paragraphs"]
        assert rows, "no paragraphs"
        ids = [row["para_id"] for row in rows]
        assert ids == ["P%03d" % i for i in range(1, len(ids) + 1)], ids
        assert result["alignment"]["complete"] is True, result["alignment"]
        md = (out / "bilingual.md").read_text(encoding="utf-8")
        html = (out / "bilingual.html").read_text(encoding="utf-8")
        for row in rows:
            assert row["source"] in md, row["para_id"]
            assert row["para_id"] in md
            assert row["translation"]
            assert row["locator"].startswith("p.")
            assert row["source_sentences"]
            assert len(row["source_sentences"]) == len(row["translation_sentences"])
        assert "Figure 1." in md
        assert "<table>" in html
        print("PASS bilingual-align-render synthetic", result["status"], "slots", len(rows))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
