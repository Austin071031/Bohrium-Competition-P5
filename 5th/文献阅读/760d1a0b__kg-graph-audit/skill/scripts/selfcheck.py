#!/usr/bin/env python3
"""Run the synthetic graph example and assert the skill contract."""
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
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp, work, out = tmp_path / "input", tmp_path / "work", tmp_path / "output"
        inp.mkdir()
        for name in ("case.json", "task.md", "corpus-manifest.json", "primary-material.json", "secondary-material.json", "material.json", "secondary-publisher.xml"):
            (inp / name).write_text((SYN / name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.check_call([
            sys.executable, str(ROOT / "scripts" / "run.py"),
            "--case", str(inp / "case.json"),
            "--input-root", str(inp),
            "--work", str(work),
            "--output", str(out),
        ])
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))

        assert result["case_id"] == "synthetic-kg-graph-audit-001"
        assert result["entities"]
        assert result["alignment"]["kept_apart"]
        assert result["alignment"]["merged"]
        assert len(result["queries"]) >= 3
        for ent in result["entities"]:
            assert ent.get("source_id") and ent.get("paragraph_id") and ent.get("quote")
        paper_b = next(p for p in result["papers"] if p["source_id"] == "syn-paper-b")
        assert paper_b.get("doi") == "10.0000/synthetic.kg.b"
        assert (out / "audit.json").is_file()
        assert (out / "source_ledger.json").is_file()
        cited = [e for e in result["entities"] if e.get("voice") == "cited_other"]
        assert cited

        print("PASS kg-graph-audit synthetic", result["status"])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
