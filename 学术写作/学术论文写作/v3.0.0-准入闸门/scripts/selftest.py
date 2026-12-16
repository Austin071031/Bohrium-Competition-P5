#!/usr/bin/env python3
"""Run the synthetic example and regression cases for the admission gate. Not a hidden test."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
ADMIT = ROOT / "scripts" / "admit.py"


def run_case(case: dict, task: str, files: dict[str, str | bytes]) -> tuple[int, dict, str]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = tmp_path / "in"
        out = tmp_path / "out"
        (inp / "materials").mkdir(parents=True)
        (inp / "case.json").write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
        (inp / "task.md").write_text(task, encoding="utf-8")
        for rel, data in files.items():
            path = inp / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, bytes):
                path.write_bytes(data)
            else:
                path.write_text(data, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(ADMIT), "--input", str(inp), "--work", str(tmp_path / "work"), "--output", str(out)],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return proc.returncode, {}, proc.stderr
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        manuscript = (out / "manuscript.md").read_text(encoding="utf-8")
        return 0, result, manuscript


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        out = tmp_path / "out"
        proc = subprocess.run(
            [sys.executable, str(ADMIT), "--input", str(EXAMPLE), "--work", str(tmp_path / "work"), "--output", str(out)],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr)
            return proc.returncode
        manuscript = (out / "manuscript.md").read_text(encoding="utf-8")
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        ledger = json.loads((out / "admission_ledger.json").read_text(encoding="utf-8"))
        checks = [
            result["case_id"] == "SYNTHETIC-ADMISSION-01",
            result["status"] == "partial",
            set(json.loads((EXAMPLE / "case.json").read_text())["output_contract"]) <= set(result["output_contract"]),
            "180" not in manuscript,
            "caused" not in manuscript.lower(),
            "Kim" not in manuscript,
            "[CONFLICT]" in manuscript,
            "151" in manuscript and "149" in manuscript,
            "800 °C" in manuscript,
            "Lee, 2020" in manuscript,
            "[MISSING]" in manuscript,
            any(row["action"] == "hold" for row in ledger),
            "合成示例" in (EXAMPLE / "README.md").read_text(encoding="utf-8"),
            "Synthetic or evaluation materials are rendered" not in manuscript,
        ]
        if not all(checks):
            print("FAIL", checks)
            print(manuscript)
            return 1

    base = {"case_id": "T", "required_sections": ["Methods", "Results"], "output_contract": {"case_id": "", "deliverable": "", "status": ""}}

    code, res, man = run_case(base, "x", {"materials/notes.md": "## Methods\nThe sample was heated at 800 °C for 2 h.\n\n## Results\nThe capacity was 151 mAh/g.\n"})
    checks = [code == 0, res.get("target_product", {}).get("sections_present") == ["Methods", "Results"], "heated at 800" in man]
    if not all(checks):
        print("FAIL heading-without-blank", checks)
        return 1

    code, res, man = run_case(
        {"case_id": "T", "required_sections": ["Methods"], "output_contract": base["output_contract"]},
        "x",
        {"materials/notes.md": "# Methods\n\nThe slurry was mixed at an 8:1:1 mass ratio and 1.0 M LiPF6 was used.\n"},
    )
    checks = [code == 0, res.get("target_product", {}).get("sections_present") == ["Methods"], "8:1:1" in man]
    if not all(checks):
        print("FAIL ratio-molarity", checks)
        return 1

    code, res, man = run_case(
        {"case_id": "T", "required_sections": ["Methods"], "output_contract": base["output_contract"]},
        "x",
        {
            "materials/notes.md": "# Methods\n\nPrior work (Smith, 2020; Ghost, 2021) reported this.\n",
            "materials/refs.bib": "@article{Smith2020,\n  author = {Smith, J.},\n  year = {2020},\n  title = {T}\n}\n",
        },
    )
    checks = [code == 0, "Ghost" not in man, any("Ghost 2021" in item.get("detail", "") for item in res.get("uncertainty", []))]
    if not all(checks):
        print("FAIL ghost-citation", checks)
        return 1

    code, res, man = run_case(
        {"case_id": "T", "required_sections": ["Results"], "output_contract": base["output_contract"]},
        "x",
        {"materials/results.csv": "sample,capacity\nS1,151\n", "materials/meta.csv": "sample,lot\nS1,L1\n"},
    )
    checks = [code == 0, "151" in man and "L1" in man]
    if not all(checks):
        print("FAIL multi-csv", checks)
        return 1

    code, res, man = run_case(
        {"case_id": "T", "required_sections": ["Methods"], "output_contract": base["output_contract"]},
        "x",
        {"materials/notes.md": "# Methods\n\nMethods\nThe sample was heated at 800 °C for 2 h.\n"},
    )
    checks = [code == 0, res.get("target_product", {}).get("sections_present") == ["Methods"]]
    if not all(checks):
        print("FAIL plain-heading", checks)
        return 1

    print("PASS all regression checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
