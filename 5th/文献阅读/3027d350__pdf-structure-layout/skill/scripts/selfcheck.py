#!/usr/bin/env python3
"""Run the synthetic structure example and assert sections, table, formula."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "input"
        work = tmp_path / "work"
        out = tmp_path / "output"
        inp.mkdir()
        (inp / "case.json").write_text((ROOT / "examples/synthetic/case.json").read_text(encoding="utf-8"), encoding="utf-8")
        (inp / "task.md").write_text((ROOT / "examples/synthetic/task.md").read_text(encoding="utf-8"), encoding="utf-8")
        pdf = inp / "paper.pdf"
        subprocess.check_call([sys.executable, str(ROOT / "examples/synthetic/make_pdf.py"), "--out", str(pdf)])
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
        titles = [s["title"] for s in result["sections"]]
        assert result["case_id"] == "synthetic-structure-layout-001"
        assert any("Introduction" in t for t in titles), titles
        assert any("Results" in t for t in titles), titles
        assert result["tables"], result
        cells = result["tables"][0]["cells"]
        flat = " ".join(c for row in cells for c in row)
        assert "Control" in flat and "Treatment" in flat, cells
        assert result["formulas"], result
        assert "E = m c^2" in result["formulas"][0]["text"]
        assert (out / "structure.md").is_file()
        print("PASS pdf-structure-layout synthetic example")
        print("status", result["status"], "tables", len(result["tables"]), "formulas", len(result["formulas"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
