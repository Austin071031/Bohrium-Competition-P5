#!/usr/bin/env python3
"""Run the synthetic integrated comparison example."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        inp, work, out = base / "input", base / "work", base / "output"
        shutil.copytree(EXAMPLE, inp, ignore=shutil.ignore_patterns("output.sample", "README.md"))
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "scripts" / "run.py"),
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
        assert result["case_id"] == "synthetic-compare-align-001"
        cards = result["evidence_cards"]
        assert cards, "no cards"
        paper = {
            "A1": (inp / "docs" / "A1.txt").read_text(encoding="utf-8"),
            "A2": (inp / "docs" / "A2.txt").read_text(encoding="utf-8"),
            "B1": (inp / "docs" / "B1.txt").read_text(encoding="utf-8"),
        }
        for card in cards:
            assert card["quote"] in paper[card["source_document_id"]], card
            assert card["value"] in card["quote"], card
            assert card["paragraph_id"]
        groups = result["comparability"]["groups"]
        comparable = [g for g in groups if g.get("comparable")]
        assert any(set(g["source_document_ids"]) == {"A1", "A2"} for g in comparable), groups
        assert result["synthesis"]["pooled_unlike"] is False
        b1_groups = [g for g in result["synthesis"]["groups"] if "B1" in g["source_document_ids"] and g.get("comparable")]
        assert not b1_groups, b1_groups
        assert any("B1" in c["pair"] for c in result["conflicts"])
        assert (out / "evidence_cards.json").is_file()
        print("PASS compare-align-audit synthetic", result["status"], "cards", len(cards))
        return 0


if __name__ == "__main__":
    sys.exit(main())
