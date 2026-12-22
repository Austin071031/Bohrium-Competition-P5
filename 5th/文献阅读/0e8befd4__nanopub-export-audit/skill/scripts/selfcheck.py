#!/usr/bin/env python3
"""Run the synthetic export example and assert JSON-LD plus TriG."""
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
        jsonld = json.loads((out / "nanopubs.jsonld").read_text(encoding="utf-8"))
        trig = (out / "nanopubs.trig").read_text(encoding="utf-8")
        audit = json.loads((out / "export_audit.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-export-001", result["case_id"]
        assert result["assertions"], result
        texts = [a["assertion_text"] for a in result["assertions"]]
        assert any("55%" in t for t in texts), texts
        assert any("88%" in t for t in texts), texts
        assert len(jsonld["@graph"]) == len(result["assertions"])
        assert "np:Nanopublication" in trig or "a np:Nanopublication" in trig
        for row in result["assertions"]:
            quote = row["evidence_quote"]
            assert quote.rstrip(".") in paper or quote in paper, quote
        assert audit["jsonld_count"] == len(result["assertions"])
        print("PASS nanopub-export-audit synthetic", result["status"], len(result["assertions"]))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
