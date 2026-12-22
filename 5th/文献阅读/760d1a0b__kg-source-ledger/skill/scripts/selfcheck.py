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

        assert result["case_id"] == "synthetic-kg-source-ledger-001"
        labels = {e["label"] for e in result["entities"]}
        assert "Lin Wei" in labels
        assert "Chen Hao" in labels
        dois = {p.get("doi") for p in result["papers"]}
        assert "10.0000/synthetic.kg.a" in dois
        assert "10.0000/synthetic.kg.b" in dois
        paper_b = next(p for p in result["papers"] if p["source_id"] == "syn-paper-b")
        assert paper_b.get("doi") != "10.0000/synthetic.kg.a"
        kept = result["alignment"]["kept_apart"]
        kept_labels = {row["label"] for row in kept}
        assert "xrd" in kept_labels or "tio2" in kept_labels
        assert len(result["queries"]) >= 3
        for ent in result["entities"]:
            assert ent.get("source_id") and ent.get("paragraph_id") and ent.get("quote")
        cited = [e for e in result["entities"] if e.get("voice") == "cited_other"]
        assert cited, "citation of Chen Hao in paper A should be marked cited_other"
        assert (out / "source_ledger.json").is_file()

        print("PASS kg-source-ledger synthetic", result["status"])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
