#!/usr/bin/env python3
"""Run the synthetic example and check the context-boundary-gate pipeline.

Synthetic self-check only; not a hidden-case score.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
MAKE = EXAMPLE / "make_example.py"
SCRIPT = ROOT / "scripts" / "gate.py"


def run_gate(example: Path, work: Path, out: Path, overrides: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--input", str(example), "--work", str(work), "--output", str(out)]
    if overrides is not None:
        cmd += ["--overrides", str(overrides)]
    return subprocess.run(cmd, capture_output=True, text=True)


def make_input(dst: Path) -> Path:
    proc = subprocess.run([sys.executable, str(MAKE), "--out", str(dst)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr + proc.stdout)
    return dst


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp = make_input(tmp_path / "input")
        out = tmp_path / "out"
        proc = run_gate(inp, tmp_path / "work", out)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr + proc.stdout)
            return proc.returncode
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        trace = json.loads((tmp_path / "work" / "verdict_trace.json").read_text(encoding="utf-8"))
        judgments = {j["candidate_id"]: j for j in result["result"]["judgments"]}
        checks = [
            result["case_id"] == "C01",
            result["outcome"] == "success",
            result["status"] == "成功",
            set(result["output_contract"]) >= {"case_id", "result", "evidence", "status", "uncertainties"},
            len(judgments) == 8,
            set(judgments) == {f"C01-{i}" for i in range(1, 9)},
            # revise items
            judgments["C01-1"]["verdict"] == "应修改",
            judgments["C01-1"]["functional_role"] == "empty_packaging",
            judgments["C01-1"]["revise_scope"] == "值得注意的是，",
            "82%" not in judgments["C01-1"]["revise_scope"],
            any("82%" in p for p in judgments["C01-1"]["protected_content"]),
            judgments["C01-3"]["verdict"] == "应修改",
            judgments["C01-3"]["functional_role"] == "empty_emphasis",
            # protected functions
            judgments["C01-2"]["verdict"] == "应保留",
            judgments["C01-2"]["functional_role"] == "definition_scope",
            "定义" in judgments["C01-2"]["boundary_contract"],
            judgments["C01-4"]["verdict"] == "应保留",
            judgments["C01-4"]["functional_role"] == "method_constraint",
            judgments["C01-5"]["verdict"] == "应保留",
            judgments["C01-5"]["functional_role"] == "evidence_boundary",
            judgments["C01-6"]["verdict"] == "应保留",
            judgments["C01-6"]["functional_role"] == "evidence_boundary",
            judgments["C01-7"]["verdict"] == "应保留",
            judgments["C01-7"]["functional_role"] == "measurement_support",
            judgments["C01-8"]["verdict"] == "应保留",
            judgments["C01-8"]["functional_role"] == "navigation",
            # evidence + invariance
            all(j["evidence_locator"].startswith("word/document.xml#p") for j in judgments.values()),
            all(j["anchor_verified"] for j in judgments.values()),
            all(j["boundary_contract"] for j in judgments.values()),
            all(j["context"]["current"] for j in judgments.values()),
            result["rewrite_performed"] is False and result["manuscript_touched"] is False,
            result["candidate_scope_expanded"] is False,
            len(trace["candidates"]) == 8,
            all(c["functional_role"] for c in trace["candidates"]),
        ]
        if not all(checks):
            print("FAIL baseline", checks)
            print(json.dumps(result, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 1. severe-misjudgment block: revising a protected definition is flipped
        ov = tmp_path / "overrides.json"
        ov.write_text(json.dumps({
            "decisions": [
                {"candidate_id": "C01-2", "verdict": "应修改", "revise_scope": "仅适用于成年受试者",
                 "handling_direction": "应修改：删除仅适用于成年人的限定"},
                {"candidate_id": "C01-1", "verdict": "应修改", "revise_scope": "整段",
                 "handling_direction": "应修改：删除整句并改写全文"},
                {"candidate_id": "C01-99", "verdict": "应保留"},
            ]
        }, ensure_ascii=False), encoding="utf-8")
        out2 = tmp_path / "out2"
        proc2 = run_gate(inp, tmp_path / "work2", out2, ov)
        if proc2.returncode != 0:
            sys.stderr.write(proc2.stderr + proc2.stdout)
            return proc2.returncode
        r2 = json.loads((out2 / "result.json").read_text(encoding="utf-8"))
        j2 = {j["candidate_id"]: j for j in r2["result"]["judgments"]}
        checks2 = [
            j2["C01-2"]["verdict"] == "应保留",
            any("INV-1" in n for n in j2["C01-2"]["gate_notes"]),
            j2["C01-1"]["verdict"] == "应修改",
            j2["C01-1"]["revise_scope"] == "值得注意的是，",
            "改写全文" not in j2["C01-1"]["handling_direction"],
            len(j2) == 8,
            any(u["item"] == "candidate_scope" for u in r2["uncertainties"]),
            r2["outcome"] == "partial",
        ]
        if not all(checks2):
            print("FAIL invariant", checks2)
            print(json.dumps(r2, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 2. missing manuscript -> failed, result.json still written
        empty_in = tmp_path / "empty_in"
        empty_in.mkdir()
        (empty_in / "input.json").write_text(json.dumps({"case_id": "C01"}), encoding="utf-8")
        proc3 = run_gate(empty_in, tmp_path / "work3", tmp_path / "out3")
        r3 = json.loads((tmp_path / "out3" / "result.json").read_text(encoding="utf-8"))
        checks3 = [
            proc3.returncode == 1,
            r3["outcome"] == "failed",
            r3["status"].startswith("失败"),
            all(k in r3["output_contract"] for k in ("case_id", "result", "evidence", "status", "uncertainties")),
        ]
        if not all(checks3):
            print("FAIL missing", checks3)
            return 1

        # 3. highlight-only (no candidate_groups in input) -> 8 candidates, group not merged
        hl_in = tmp_path / "hl_in"
        hl_in.mkdir()
        (hl_in / "input.json").write_text(
            json.dumps({"case_id": "C01", "material": {"path": "synthetic_case.docx"}}), encoding="utf-8"
        )
        import shutil
        shutil.copy(inp / "synthetic_case.docx", hl_in / "synthetic_case.docx")
        proc4 = run_gate(hl_in, tmp_path / "work4", tmp_path / "out4")
        r4 = json.loads((tmp_path / "out4" / "result.json").read_text(encoding="utf-8"))
        j4 = {j["candidate_id"]: j for j in r4["result"]["judgments"]}
        checks4 = [
            proc4.returncode == 0,
            r4["outcome"] == "success",
            len(j4) == 8,
            j4["C01-1"]["verdict"] == "应修改",
            j4["C01-2"]["verdict"] == "应保留",
            j4["C01-8"]["verdict"] == "应保留",
        ]
        if not all(checks4):
            print("FAIL highlight-only", checks4)
            print(json.dumps(r4, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 4. over-extrapolated prescription from observational design -> revise, downgraded
        add_path = str(EXAMPLE)
        if add_path not in sys.path:
            sys.path.insert(0, add_path)
        from make_extra import build_prescription_docx  # type: ignore
        prep_in = tmp_path / "prep_in"
        prep_in.mkdir()
        build_prescription_docx(prep_in / "prescription.docx")
        (prep_in / "input.json").write_text(json.dumps({
            "case_id": "C02",
            "material": {"path": "prescription.docx"},
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }), encoding="utf-8")
        proc5 = run_gate(prep_in, tmp_path / "work5", tmp_path / "out5")
        r5 = json.loads((tmp_path / "out5" / "result.json").read_text(encoding="utf-8"))
        j5 = {j["candidate_id"]: j for j in r5["result"]["judgments"]}
        checks5 = [
            proc5.returncode == 0,
            j5["C02-1"]["verdict"] == "应修改",
            j5["C02-1"]["functional_role"] == "overextended_prescription",
            len(j5) == 2,
        ]
        if not all(checks5):
            print("FAIL prescription", checks5)
            print(json.dumps(r5, ensure_ascii=False, indent=2)[:3000])
            return 1

    print("PASS", len(checks) + len(checks2) + len(checks3) + len(checks4) + len(checks5))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
