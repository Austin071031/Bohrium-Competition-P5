#!/usr/bin/env python3
"""Run the synthetic two-column example and assert reading order."""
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
        left = text.find("LEFTCOL alpha")
        right = text.find("RIGHTCOL beta")
        assert result["case_id"] == "synthetic-column-order-001", result["case_id"]
        assert left != -1 and right != -1, text
        assert left < right, "left column must precede right column"
        assert "LEFTCOL continues" in text
        headers = result["pages"][0]["headers"]
        footers = result["pages"][0]["footers"]
        assert any("SYNTHETIC-HEADER" in h for h in headers), headers
        assert any("SYNTHETIC-FOOTER" in f for f in footers), footers
        assert "SYNTHETIC-HEADER" not in result["pages"][0]["text"]
        assert result["pages"][0]["columns"] == 2
        print("PASS pdf-column-order synthetic example")
        print("status", result["status"], "pages", len(result["pages"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
