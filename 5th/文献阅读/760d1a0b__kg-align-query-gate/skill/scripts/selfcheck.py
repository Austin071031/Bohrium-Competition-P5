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

        assert result["case_id"] == "synthetic-kg-align-query-gate-001"
        alignment = result["alignment"]
        assert alignment["merged"], alignment
        assert alignment["kept_apart"], alignment
        assert alignment["rejected_merges"], alignment
        labels = {row["label"] for row in alignment["kept_apart"]}
        assert "xrd" in labels or "tio2" in labels
        assert len(result["queries"]) >= 3
        for q in result["queries"]:
            if q["status"] == "answered":
                assert q["evidence"], q
        paper_b = next(p for p in result["papers"] if p["source_id"] == "syn-paper-b")
        assert paper_b.get("doi") == "10.0000/synthetic.kg.b"
        assert (out / "alignment_gate.json").is_file()

        print("PASS kg-align-query-gate synthetic", result["status"])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
