#!/usr/bin/env python3
"""Synthetic self-check for sentence-function-review. Not a hidden-case score."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
SCRIPT = ROOT / "scripts" / "review.py"


def run(inp: Path, work: Path, out: Path, decisions: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--input", str(inp), "--work", str(work), "--output", str(out)]
    if decisions is not None:
        cmd += ["--decisions", str(decisions)]
    return subprocess.run(cmd, capture_output=True, text=True)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        inp = root / "input"
        proc = subprocess.run(
            [sys.executable, str(EXAMPLE / "make_example.py"), "--out", str(inp)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr + proc.stdout)
            return proc.returncode
        out = root / "out"
        ran = run(inp, root / "work", out)
        if ran.returncode != 0:
            sys.stderr.write(ran.stderr + ran.stdout)
            return ran.returncode
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        judgments = {j["candidate_id"]: j for j in result["result"]["judgments"]}
        checks = [
            result["case_id"] == "C01",
            result["status"] == "成功",
            len(judgments) == 8,
            judgments["C01-1"]["verdict"] == "应修改",
            "值得注意的是" in judgments["C01-1"]["revise_scope"],
            "82%" in judgments["C01-1"]["evidence_quote"],
            judgments["C01-2"]["verdict"] == "应保留",
            "definitions" in judgments["C01-2"]["protected_content"],
            judgments["C01-3"]["verdict"] == "应修改",
            judgments["C01-4"]["verdict"] == "应保留",
            "method_steps" in judgments["C01-4"]["protected_content"],
            judgments["C01-5"]["verdict"] == "应保留",
            judgments["C01-6"]["verdict"] == "应保留",
            judgments["C01-7"]["verdict"] == "应保留",
            judgments["C01-8"]["verdict"] == "应保留",
            "其一" in judgments["C01-8"]["anchor_text"],
            all("原句" in j["contextual_function"] or j["evidence_quote"] in j["contextual_function"] for j in judgments.values()),
            all(j["evidence_locator"].startswith("word/document.xml#p") for j in judgments.values()),
            result["rewrite_performed"] is False,
        ]
        if not all(checks):
            print("FAIL baseline", checks)
            print(json.dumps(result, ensure_ascii=False, indent=2)[:4000])
            return 1

        decisions = root / "decisions.json"
        decisions.write_text(json.dumps({"decisions": [
            {"candidate_id": "C01-2", "verdict": "应修改", "handling_direction": "删除定义句", "revise_scope": "整句"},
            {"candidate_id": "C01-8", "verdict": "应修改", "handling_direction": "删除序数"},
            {"candidate_id": "C01-99", "verdict": "应修改"},
        ]}, ensure_ascii=False), encoding="utf-8")
        out2 = root / "out2"
        ran2 = run(inp, root / "work2", out2, decisions)
        result2 = json.loads((out2 / "result.json").read_text(encoding="utf-8"))
        j2 = {j["candidate_id"]: j for j in result2["result"]["judgments"]}
        checks2 = [
            ran2.returncode == 0,
            j2["C01-2"]["verdict"] == "应保留",
            j2["C01-8"]["verdict"] == "应保留",
            any(u.get("item") == "candidate_scope" for u in result2["uncertainties"]),
            result2["status"] == "部分完成",
            len(j2) == 8,
        ]
        if not all(checks2):
            print("FAIL gate", checks2)
            print(json.dumps(result2, ensure_ascii=False, indent=2)[:3000])
            return 1

        empty = root / "empty"
        empty.mkdir()
        (empty / "input.json").write_text(json.dumps({"case_id": "C01"}), encoding="utf-8")
        ran3 = run(empty, root / "work3", root / "out3")
        result3 = json.loads((root / "out3" / "result.json").read_text(encoding="utf-8"))
        checks3 = [
            ran3.returncode == 1,
            result3["status"].startswith("失败"),
            all(k in result3 for k in ("case_id", "result", "evidence", "status", "uncertainties")),
        ]
        if not all(checks3):
            print("FAIL missing", checks3, result3.get("status"))
            return 1

        hl = root / "hl"
        hl.mkdir()
        (hl / "input.json").write_text(json.dumps({"case_id": "C01", "material": {"path": "synthetic_case.docx"}}), encoding="utf-8")
        shutil.copy(inp / "synthetic_case.docx", hl / "synthetic_case.docx")
        ran4 = run(hl, root / "work4", root / "out4")
        result4 = json.loads((root / "out4" / "result.json").read_text(encoding="utf-8"))
        j4 = {j["candidate_id"]: j for j in result4["result"]["judgments"]}
        checks4 = [ran4.returncode == 0, len(j4) == 8, j4["C01-1"]["verdict"] == "应修改", j4["C01-8"]["verdict"] == "应保留"]
        if not all(checks4):
            print("FAIL highlight-only", checks4, sorted(j4))
            return 1

        sys.path.insert(0, str(EXAMPLE))
        from make_extra import build_lock_docx, build_prescription_docx  # type: ignore

        prep = root / "prep"
        prep.mkdir()
        build_prescription_docx(prep / "prescription.docx")
        (prep / "input.json").write_text(json.dumps({
            "case_id": "C02",
            "material": {"path": "prescription.docx"},
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }), encoding="utf-8")
        ran5 = run(prep, root / "work5", root / "out5")
        result5 = json.loads((root / "out5" / "result.json").read_text(encoding="utf-8"))
        j5 = {j["candidate_id"]: j for j in result5["result"]["judgments"]}
        checks5 = [ran5.returncode == 0, j5["C02-1"]["verdict"] == "应修改", j5["C02-2"]["verdict"] == "应保留"]
        if not all(checks5):
            print("FAIL prescription", checks5)
            print(json.dumps(result5, ensure_ascii=False, indent=2)[:2500])
            return 1

        lock = root / "lock"
        lock.mkdir()
        build_lock_docx(lock / "lock.docx")
        (lock / "input.json").write_text(json.dumps({
            "case_id": "C01",
            "material": {"path": "lock.docx"},
        }), encoding="utf-8")
        ran6 = run(lock, root / "work6", root / "out6")
        result6 = json.loads((root / "out6" / "result.json").read_text(encoding="utf-8"))
        j6 = {j["candidate_id"]: j for j in result6["result"]["judgments"]}
        checks6 = [ran6.returncode == 0, "C01-1" in j6, j6["C01-1"]["verdict"] == "应保留", "锁定" in j6["C01-1"]["decision_basis"] or j6["C01-1"]["decision_rule"] == "author_lock"]
        if not all(checks6):
            print("FAIL lock", checks6)
            print(json.dumps(result6, ensure_ascii=False, indent=2)[:2500])
            return 1

    print("PASS", len(checks) + len(checks2) + len(checks3) + len(checks4) + len(checks5) + len(checks6))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
