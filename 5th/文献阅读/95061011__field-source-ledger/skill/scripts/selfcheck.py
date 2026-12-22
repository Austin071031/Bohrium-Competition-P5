#!/usr/bin/env python3
"""Run the synthetic field-ledger example and assert verbatim cells."""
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
        tmp_path = Path(tmp)
        inp = tmp_path / "input"
        work = tmp_path / "work"
        out = tmp_path / "output"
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
        assert result["case_id"] == "synthetic-field-ledger-001", result["case_id"]
        matrix = {row["field"]: row["cells"] for row in result["comparison_matrix"]}
        docs = {cell["source_document_id"] for cell in matrix["metric"]}
        assert docs == {"DOC-A", "DOC-B", "DOC-C"}, docs
        by_id = {cell["source_document_id"]: cell for cell in matrix["main_conclusion"]}
        assert "92%" in (by_id["DOC-A"]["value"] or ""), by_id["DOC-A"]
        assert by_id["DOC-A"]["value"] in by_id["DOC-A"]["quote"]
        assert by_id["DOC-A"]["paragraph_id"]
        pollutant = {cell["source_document_id"]: cell for cell in matrix["pollutant"]}
        assert pollutant["DOC-C"]["value"] == "Rhodamine B", pollutant["DOC-C"]
        budget = {cell["source_document_id"]: cell for cell in matrix["budget"]}
        assert budget["DOC-C"]["status"] == "unreported", budget["DOC-C"]
        assert result["synthesis"]["performed"] is False
        for row in result["comparison_matrix"]:
            for cell in row["cells"]:
                if cell["status"] == "reported":
                    assert cell["value"] in cell["quote"], cell
                    assert cell["source_document_id"] and cell["paragraph_id"]
        assert (out / "field_ledger.json").is_file()
        print("PASS field-source-ledger synthetic", result["status"])
        return 0


if __name__ == "__main__":
    sys.exit(main())
