#!/usr/bin/env python3
"""Run the synthetic integrated example and assert order, structure, and audit."""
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
        text = result["document"]["reading_text"]
        assert result["case_id"] == "synthetic-parse-audit-001"
        assert text.find("LEFTCOL audited") < text.find("RIGHTCOL audited")
        assert result["pages"][0]["columns"] == 2
        titles = [s["title"] for s in result["sections"]]
        assert any("Introduction" in t for t in titles), titles
        assert result["formulas"], result
        assert result["audit"]["failed"] == 0, result["audit"]
        assert result["audit"]["checked"] > 0
        print("PASS pdf-parse-audit synthetic example")
        print("status", result["status"], "audit", result["audit"]["checked"], "tables", len(result["tables"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
