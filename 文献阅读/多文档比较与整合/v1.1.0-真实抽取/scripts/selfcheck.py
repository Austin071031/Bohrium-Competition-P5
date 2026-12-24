#!/usr/bin/env python3
"""Guard the labeled synthetic ledger and check unlabeled example papers."""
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


def run_case(inp: Path, work: Path, out: Path) -> dict:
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
    return json.loads((out / "result.json").read_text(encoding="utf-8"))


def check_labeled(result: dict) -> None:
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
    assert result["comparability"]["pollutant"]["verdict"] == "noncomparable"
    assert result["comparability"]["pollutant"]["pool"] is False


def write_unlabeled(root: Path) -> None:
    (root / "papers").mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(
        json.dumps(
            {
                "case_id": "synthetic-unlabeled-001",
                "output_contract": {
                    "required": [
                        "comparison_matrix",
                        "reading_result",
                        "evidence",
                        "sources",
                        "uncertainty",
                        "change_records",
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "task.md").write_text("Compare the unlabeled example papers.\n", encoding="utf-8")
    (root / "comparison-workorder.json").write_text(
        json.dumps(
            {
                "case_id": "synthetic-unlabeled-001",
                "documents": [
                    {"source_document_id": "P1", "path": "papers/P1.txt"},
                    {"source_document_id": "P2", "path": "papers/P2.txt"},
                ],
                "common_fields": [
                    "research_object",
                    "data_source",
                    "method",
                    "conditions",
                    "task",
                    "metric",
                    "units",
                    "material",
                    "pollutant",
                    "budget",
                    "main_conclusion",
                    "limitations",
                ],
            }
        ),
        encoding="utf-8",
    )
    (root / "papers" / "P1.txt").write_text(
        "Activated carbon adsorption of methylene blue from water\n\n"
        "Abstract\n"
        "This study examines methylene blue removal by activated carbon in batch flasks. "
        "The removal efficiency reached 92% at pH 7 and 25 C after 120 min. "
        "Only one initial concentration was tested.\n\n"
        "Methods\n"
        "Batch adsorption experiments used activated carbon as the adsorbent and methylene blue as the pollutant. "
        "The dataset is batch flask set AC-MB-1. The metric is removal efficiency reported in percent. "
        "The budget was 48 flasks.\n\n"
        "Conclusion\n"
        "Activated carbon removed 92% of methylene blue under pH 7.\n",
        encoding="utf-8",
    )
    (root / "papers" / "P2.txt").write_text(
        "Biochar uptake of rhodamine B\n\n"
        "Abstract\n"
        "Biochar was tested for rhodamine B uptake. Adsorption capacity reached 118 mg/g at pH 6. "
        "Removal percent was not reported.\n\n"
        "Methods\n"
        "Batch isotherm experiments used biochar and Rhodamine B. Dataset isotherm set BC-RB-1. "
        "Metric adsorption capacity in mg/g. Budget was not reported.\n\n"
        "Conclusion\n"
        "Biochar reached 118 mg/g rhodamine B capacity at pH 6.\n",
        encoding="utf-8",
    )


def check_unlabeled(result: dict) -> None:
    matrix = {row["field"]: row["cells"] for row in result["comparison_matrix"]}
    conc = {cell["source_document_id"]: cell for cell in matrix["main_conclusion"]}
    assert conc["P1"]["status"] == "reported", conc["P1"]
    assert "92%" in (conc["P1"]["value"] or ""), conc["P1"]
    assert conc["P1"]["value"] in conc["P1"]["quote"]
    assert conc["P2"]["status"] == "reported", conc["P2"]
    assert "118 mg/g" in (conc["P2"]["value"] or ""), conc["P2"]
    pollutant = {cell["source_document_id"]: cell for cell in matrix["pollutant"]}
    assert pollutant["P1"]["status"] == "reported", pollutant["P1"]
    assert "methylene blue" in (pollutant["P1"]["value"] or "").lower()
    budget = {cell["source_document_id"]: cell for cell in matrix["budget"]}
    assert budget["P1"]["status"] == "reported", budget["P1"]
    assert "48" in (budget["P1"]["value"] or ""), budget["P1"]
    assert budget["P2"]["status"] == "unreported", budget["P2"]
    units = {cell["source_document_id"]: cell for cell in matrix["units"]}
    assert units["P1"]["status"] == "reported", units["P1"]
    assert units["P2"]["status"] == "reported", units["P2"]
    metric = {cell["source_document_id"]: cell for cell in matrix["metric"]}
    companions = metric["P1"].get("companions") or units["P1"].get("companions") or {}
    assert companions or units["P1"]["value"], metric["P1"]
    assert result["synthesis"]["performed"] is False
    assert result["comparability"]["pollutant"]["pool"] is False


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "labeled"
        shutil.copytree(EXAMPLE, inp, ignore=shutil.ignore_patterns("output.sample", "README.md"))
        labeled = run_case(inp, tmp_path / "work-l", tmp_path / "out-l")
        check_labeled(labeled)
        unlabeled_in = tmp_path / "unlabeled"
        write_unlabeled(unlabeled_in)
        unlabeled = run_case(unlabeled_in, tmp_path / "work-u", tmp_path / "out-u")
        check_unlabeled(unlabeled)
        print("PASS field-source-ledger labeled", labeled["status"], "unlabeled", unlabeled["status"])
        return 0


if __name__ == "__main__":
    sys.exit(main())
