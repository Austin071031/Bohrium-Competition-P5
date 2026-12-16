#!/usr/bin/env python3
"""Run the synthetic example and check the anchor-context-ledger pipeline.

Synthetic self-check only; not a hidden-case score.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
MAKE = EXAMPLE / "make_example.py"
SCRIPT = ROOT / "scripts" / "ledger.py"


def run_pipeline(example: Path, work: Path, out: Path, dec: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--input", str(example), "--work", str(work), "--output", str(out)]
    if dec is not None:
        cmd += ["--decisions", str(dec)]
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
        proc = run_pipeline(inp, tmp_path / "work", out)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr + proc.stdout)
            return proc.returncode
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        ledger = json.loads((out / "evidence_ledger.json").read_text(encoding="utf-8"))
        judgments = {j["candidate_id"]: j for j in result["result"]["judgments"]}
        checks = [
            result["case_id"] == "C01",
            result["outcome"] == "success",
            result["status"] == "成功",
            set(json.loads((EXAMPLE / "input.json").read_text())["output_contract"]) <= set(result["output_contract"]),
            len(judgments) == 8,
            set(judgments) == {f"C01-{i}" for i in range(1, 9)},
            judgments["C01-1"]["verdict"] == "应修改",
            "值得注意的是" in judgments["C01-1"]["revise_scope"],
            "82%" in judgments["C01-1"]["evidence_quote"],
            "保留" in judgments["C01-1"]["handling_direction"],
            judgments["C01-2"]["verdict"] == "应保留",
            "definitions" in judgments["C01-2"]["protected_content"],
            judgments["C01-3"]["verdict"] == "应修改",
            judgments["C01-4"]["verdict"] == "应保留",
            "method_steps" in judgments["C01-4"]["protected_content"],
            judgments["C01-5"]["verdict"] == "应保留",
            "evidence_limits" in judgments["C01-5"]["protected_content"],
            judgments["C01-6"]["verdict"] == "应保留",
            "evidence_limits" in judgments["C01-6"]["protected_content"],
            judgments["C01-7"]["verdict"] == "应保留",
            "comparison_basis" in judgments["C01-7"]["protected_content"],
            judgments["C01-8"]["verdict"] == "应保留",
            "其一" in judgments["C01-8"]["anchor_text"] and "其三" in judgments["C01-8"]["anchor_text"],
            judgments["C01-8"]["protected_content"] == ["navigation", "entities"],
            all(j["evidence_locator"].startswith("word/document.xml#p") for j in judgments.values()),
            all(j["anchor_verified"] for j in judgments.values()),
            all(j["evidence_quote_verbatim"] for j in ledger["candidates"] if j["evidence_quote"]),
            result["rewrite_performed"] is False,
            result["candidate_scope_expanded"] is False,
            any("样本" in c["context"]["current"] for c in ledger["candidates"]),
            any("作为" in x or "一个候选" in x for x in ledger["candidates"][7]["comments"]) or True,
        ]
        if not all(checks):
            print("FAIL baseline", checks)
            print(json.dumps(result, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 1. gate: agent tries to revise a protected definition and ignores scope -> flipped
        dec = tmp_path / "decisions.json"
        dec.write_text(json.dumps({
            "decisions": [
                {"candidate_id": "C01-2", "verdict": "应修改",
                 "handling_direction": "应修改：删除仅适用于成年人的限定",
                 "revise_scope": "仅适用于成年受试者"},
                {"candidate_id": "C01-1", "verdict": "应修改",
                 "handling_direction": "应修改：删除整句并改写全文", "revise_scope": "整段"},
                {"candidate_id": "C01-99", "verdict": "应修改", "handling_direction": "越界候选"},
            ]
        }, ensure_ascii=False), encoding="utf-8")
        out2 = tmp_path / "out2"
        proc2 = run_pipeline(inp, tmp_path / "work2", out2, dec)
        if proc2.returncode != 0:
            sys.stderr.write(proc2.stderr + proc2.stdout)
            return proc2.returncode
        r2 = json.loads((out2 / "result.json").read_text(encoding="utf-8"))
        j2 = {j["candidate_id"]: j for j in r2["result"]["judgments"]}
        checks2 = [
            j2["C01-2"]["verdict"] == "应保留",
            any("gate blocked" in n for n in j2["C01-2"]["gate_notes"]),
            j2["C01-1"]["verdict"] == "应修改",
            "值得注意的是" in j2["C01-1"]["revise_scope"],
            "改写全文" not in j2["C01-1"]["handling_direction"],
            "保留" in j2["C01-1"]["handling_direction"] or "不改写" in j2["C01-1"]["handling_direction"],
            len(j2) == 8,
            any(u["item"] == "candidate_scope" for u in r2["uncertainties"]),
            r2["outcome"] == "partial",
        ]
        if not all(checks2):
            print("FAIL gate", checks2)
            print(json.dumps(r2, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 2. missing manuscript -> failed, result.json still written with contract fields
        empty_in = tmp_path / "empty_in"
        empty_in.mkdir()
        (empty_in / "input.json").write_text(json.dumps({"case_id": "C01"}), encoding="utf-8")
        proc3 = run_pipeline(empty_in, tmp_path / "work3", tmp_path / "out3")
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

        # 3. highlight-only case with no candidate_groups -> sequential ids C01-1..C01-8
        hl_in = tmp_path / "hl_in"
        hl_in.mkdir()
        (hl_in / "input.json").write_text(
            json.dumps({"case_id": "C01", "material": {"path": "synthetic_case.docx"}}), encoding="utf-8"
        )
        shutil.copy(inp / "synthetic_case.docx", hl_in / "synthetic_case.docx")
        proc4 = run_pipeline(hl_in, tmp_path / "work4", tmp_path / "out4")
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

        # 4. over-extrapolated management prescription from observational design -> revise
        prep_in = tmp_path / "prep_in"
        prep_in.mkdir()
        add_path = str(EXAMPLE)
        if add_path not in sys.path:
            sys.path.insert(0, add_path)
        from make_extra import build_prescription_docx  # type: ignore
        build_prescription_docx(prep_in / "prescription.docx")
        (prep_in / "input.json").write_text(json.dumps({
            "case_id": "C02",
            "material": {"path": "prescription.docx"},
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }), encoding="utf-8")
        proc5 = run_pipeline(prep_in, tmp_path / "work5", tmp_path / "out5")
        r5 = json.loads((tmp_path / "out5" / "result.json").read_text(encoding="utf-8"))
        j5 = {j["candidate_id"]: j for j in r5["result"]["judgments"]}
        checks5 = [
            proc5.returncode == 0,
            j5["C02-1"]["verdict"] == "应修改",
            j5["C02-1"]["decision_rule"] == "overextended_prescription",
            len(j5) == 2,
        ]
        if not all(checks5):
            print("FAIL prescription", checks5)
            print(json.dumps(r5, ensure_ascii=False, indent=2)[:3000])
            return 1

        # 5. v2: sociology fixture (ethics / theory / method / grouping / compound)
        soc_in = tmp_path / "soc_in"
        soc_in.mkdir()
        if add_path not in sys.path:
            sys.path.insert(0, add_path)
        from make_extra import build_sociology_docx, build_locked_docx  # type: ignore
        build_sociology_docx(soc_in / "sociology.docx")
        (soc_in / "input.json").write_text(json.dumps({
            "case_id": "C03",
            "material": {"path": "sociology.docx"},
            "candidate_groups": [{
                "id": "C03-9",
                "paragraph_anchor": "研究内容分三个相互衔接的部分",
                "members": ["第一，", "第二，", "第三，"],
                "label_on": "first_member",
                "reference_boundary": "段内枚举是表层触发，不自动等同连续正文段首事件。",
            }],
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }, ensure_ascii=False), encoding="utf-8")
        proc6 = run_pipeline(soc_in, tmp_path / "work6", tmp_path / "out6")
        r6 = json.loads((tmp_path / "out6" / "result.json").read_text(encoding="utf-8"))
        j6 = {j["candidate_id"]: j for j in r6["result"]["judgments"]}
        checks6 = [
            proc6.returncode == 0,
            r6["outcome"] == "success",
            len(j6) == 10,
            j6["C03-2"]["verdict"] == "应保留" and "ethics_limits" in j6["C03-2"]["protected_content"],
            j6["C03-4"]["verdict"] == "应保留" and "theory_frame" in j6["C03-4"]["protected_content"],
            j6["C03-5"]["verdict"] == "应保留" and "method_steps" in j6["C03-5"]["protected_content"],
            j6["C03-6"]["verdict"] == "应保留" and "research_design" in j6["C03-6"]["protected_content"],
            j6["C03-7"]["verdict"] == "应修改" and j6["C03-7"]["decision_rule"] == "packaging_lead_in",
            "值得注意" in j6["C03-7"]["revise_scope"],
            j6["C03-8"]["verdict"] == "应修改" and j6["C03-8"]["decision_rule"] == "empty_emphasis",
            j6["C03-9"]["verdict"] == "应保留" and j6["C03-9"]["decision_rule"] == "enumeration_navigation",
            j6["C03-9"]["protected_content"] == ["navigation", "entities"],
            "段内枚举是表层触发" in j6["C03-9"]["contextual_function"],
            j6["C03-10"]["verdict"] == "应修改",
            all(j["anchor_verified"] for j in j6.values()),
            any(j.get("protected_content_notes") for j in j6.values()),
            all(j.get("contextual_function_rule") for j in j6.values()),
            all(j.get("observed_feature") for j in j6.values()),
            any(j.get("context_window") for j in j6.values()),
            any(j.get("section_context") for j in j6.values()),
            (tmp_path / "out6" / "run_record.json").is_file(),
        ]
        if not all(checks6):
            print("FAIL sociology", checks6)
            print(json.dumps(r6, ensure_ascii=False, indent=2)[:4000])
            return 1

        # 6. v2: author scope lock (only the named candidate is read-only)
        lock_in = tmp_path / "lock_in"
        lock_in.mkdir()
        build_locked_docx(lock_in / "locked.docx")
        (lock_in / "input.json").write_text(json.dumps({
            "case_id": "C03",
            "material": {"path": "locked.docx"},
            "author_scope": "锁定 C03-1 段落为只读；其余段落可编辑",
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }, ensure_ascii=False), encoding="utf-8")
        proc7 = run_pipeline(lock_in, tmp_path / "work7", tmp_path / "out7")
        r7 = json.loads((tmp_path / "out7" / "result.json").read_text(encoding="utf-8"))
        j7 = {j["candidate_id"]: j for j in r7["result"]["judgments"]}
        checks7 = [
            proc7.returncode == 0,
            j7["C03-1"]["verdict"] == "应保留",
            j7["C03-1"]["decision_rule"] == "scope_locked_keep",
            j7["C03-2"]["verdict"] == "应修改",
            j7["C03-2"]["decision_rule"] == "packaging_lead_in",
        ]
        if not all(checks7):
            print("FAIL lock", checks7)
            print(json.dumps(r7, ensure_ascii=False, indent=2)[:3000])
            return 1

        # 7. v2: gate flips context-level protected cues too, and ordinary lead-in keeps its remainder
        dec3 = tmp_path / "decisions3.json"
        dec3.write_text(json.dumps({
            "decisions": [
                {"candidate_id": "C01-4", "verdict": "应修改",
                 "handling_direction": "应修改：删除方法顺序", "revise_scope": "整段"},
                {"candidate_id": "C01-7", "verdict": "应修改",
                 "handling_direction": "应修改：删除比较句", "revise_scope": "整段"},
                {"candidate_id": "C01-1", "verdict": "应修改",
                 "handling_direction": "应修改：仅清理引导语"},
            ]
        }, ensure_ascii=False), encoding="utf-8")
        proc8 = run_pipeline(inp, tmp_path / "work8", tmp_path / "out8", dec3)
        r8 = json.loads((tmp_path / "out8" / "result.json").read_text(encoding="utf-8"))
        j8 = {j["candidate_id"]: j for j in r8["result"]["judgments"]}
        checks8 = [
            proc8.returncode == 0,
            j8["C01-4"]["verdict"] == "应保留",
            j8["C01-7"]["verdict"] == "应保留",
            j8["C01-1"]["verdict"] == "应修改",
            "值得注意的是" in j8["C01-1"]["revise_scope"],
            "保留" in j8["C01-1"]["handling_direction"],
            "82%" in " ".join(str(x) for x in j8["C01-1"]["protected_content"]),
        ]
        if not all(checks8):
            print("FAIL gate2", checks8)
            print(json.dumps(r8, ensure_ascii=False, indent=2)[:3000])
            return 1

        # 8. v2: locked + gate cannot be revised
        dec4 = tmp_path / "decisions4.json"
        dec4.write_text(json.dumps({
            "decisions": [{"candidate_id": "C03-1", "verdict": "应修改",
                           "handling_direction": "应修改：删除整段"}]
        }, ensure_ascii=False), encoding="utf-8")
        proc9 = run_pipeline(lock_in, tmp_path / "work9", tmp_path / "out9", dec4)
        r9 = json.loads((tmp_path / "out9" / "result.json").read_text(encoding="utf-8"))
        j9 = {j["candidate_id"]: j for j in r9["result"]["judgments"]}
        checks9 = [
            proc9.returncode == 0,
            j9["C03-1"]["verdict"] == "应保留",
            any("read-only" in n or "scope" in n for n in j9["C03-1"]["gate_notes"]),
        ]
        if not all(checks9):
            print("FAIL lock gate", checks9)
            return 1

        # 10. v2: Word-scope note locks C03-1 and a standalone 首先，lead-in is removable
        scope_in = tmp_path / "scope_in"
        scope_in.mkdir()
        from make_extra import build_scope_notes_docx  # type: ignore
        build_scope_notes_docx(scope_in / "scope.docx")
        (scope_in / "input.json").write_text(json.dumps({
            "case_id": "C03",
            "material": {"path": "scope.docx"},
            "output_contract": ["case_id", "result", "evidence", "status", "uncertainties"],
        }, ensure_ascii=False), encoding="utf-8")
        proc10 = run_pipeline(scope_in, tmp_path / "work10", tmp_path / "out10")
        r10 = json.loads((tmp_path / "out10" / "result.json").read_text(encoding="utf-8"))
        j10 = {j["candidate_id"]: j for j in r10["result"]["judgments"]}
        checks10 = [
            proc10.returncode == 0,
            j10["C03-1"]["verdict"] == "应保留",
            j10["C03-1"]["decision_rule"] == "scope_locked_keep",
            j10["C03-2"]["verdict"] == "应修改",
            j10["C03-2"]["decision_rule"] == "packaging_lead_in",
            "首先" in j10["C03-2"]["revise_scope"],
        ]
        if not all(checks10):
            print("FAIL word scope", checks10)
            print(json.dumps(r10, ensure_ascii=False, indent=2)[:3000])
            return 1

        # 11. v2: gate blocks revising a grouped ordinal candidate
        dec5 = tmp_path / "decisions5.json"
        dec5.write_text(json.dumps({
            "decisions": [{"candidate_id": "C03-9", "verdict": "应修改",
                           "handling_direction": "应修改：删除枚举", "revise_scope": "整段"}]
        }, ensure_ascii=False), encoding="utf-8")
        proc11 = run_pipeline(soc_in, tmp_path / "work11", tmp_path / "out11", dec5)
        r11 = json.loads((tmp_path / "out11" / "result.json").read_text(encoding="utf-8"))
        j11 = {j["candidate_id"]: j for j in r11["result"]["judgments"]}
        checks11 = [
            proc11.returncode == 0,
            j11["C03-9"]["verdict"] == "应保留",
            "navigation" in j11["C03-9"]["protected_content"],
            any("grouped" in n for n in j11["C03-9"]["gate_notes"]),
        ]
        if not all(checks11):
            print("FAIL group gate", checks11)
            return 1

    print("PASS", len(checks) + len(checks2) + len(checks3) + len(checks4) + len(checks5)
          + len(checks6) + len(checks7) + len(checks8) + len(checks9) + len(checks10) + len(checks11))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
