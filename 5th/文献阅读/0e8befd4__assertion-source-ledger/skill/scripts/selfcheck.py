#!/usr/bin/env python3
"""Run the synthetic ledger example and assert verbatim quotes plus split clauses."""
from __future__ import annotations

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
    paper = (SYN / "paper.md").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp, work, out = tmp_path / "input", tmp_path / "work", tmp_path / "output"
        inp.mkdir()
        for name in ("case.json", "task.md", "paper.md"):
            (inp / name).write_text((SYN / name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.check_call([
            sys.executable, str(ROOT / "scripts" / "run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ])
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        ledger = json.loads((out / "source_ledger.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-ledger-001", result["case_id"]
        assert result["assertions"], "expected ledger assertions"
        texts = [a["assertion_text"] for a in result["assertions"]]
        assert any("71%" in t for t in texts), texts
        assert any("90%" in t for t in texts), texts
        assert any("did not report" in t.lower() for t in texts), texts
        for row in result["assertions"]:
            quote = row["evidence_quote"]
            assert quote.rstrip(".") in paper or quote in paper, quote
            loc = row["evidence_locator"]["file_line"]
            assert loc and ":" in loc, loc
        assert any(r.get("split_from_compound") for r in ledger["rows"]), ledger
        assert result["provenance"]["year"] == 2023
        assert result["provenance"]["identifiers"] is None
        print("PASS assertion-source-ledger synthetic", result["status"], len(result["assertions"]))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
