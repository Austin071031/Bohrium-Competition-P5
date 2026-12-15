#!/usr/bin/env python3
"""Assert-based self-check for the prevention-guard skill (v2.0.0).

Positive run on the synthetic example, then planted-defect audits for F1-F7,
table detection, JSON evidence parsing, range detection, English output, and
missing-input failure handling. Exit 0 only when every assertion holds.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import guard  # noqa: E402
import run  # noqa: E402

EXAMPLE = SKILL / "examples" / "synthetic"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def call_runner(input_dir: Path, work: Path, out: Path, audit: Path | None = None) -> dict:
    cmd = [sys.executable, str(HERE / "run.py"), "--input", str(input_dir),
           "--work", str(work), "--output", str(out)]
    if audit is not None:
        cmd += ["--audit", str(audit)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, f"run.py failed: {proc.stderr}"
    result = json.loads(read(out / "result.json"))
    assert (out / "discussion.md").is_file(), "discussion.md missing"
    assert result.get("case_id"), "result.json missing case_id"
    assert "output_contract" in result and "status" in result, "result.json contract fields missing"
    return result


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="b54a152b-selfcheck-"))
    try:
        work, out = tmp / "work", tmp / "out"
        result = call_runner(EXAMPLE, work, out)
        assert result["status"] == "complete", result["status_reason"]
        assert result["target_product"]["audit_passed"] is True
        assert result["target_product"]["word_min"] == 350
        assert result["target_product"]["word_max"] == 500
        assert 350 <= result["target_product"]["word_count"] <= 500, result["target_product"]
        draft = read(out / "discussion.md")
        assert len(re.split(r"\n\s*\n", draft.strip())) >= 3, "expected multi-paragraph draft"
        assert "|" not in draft, "table leaked into body"
        plan = json.loads(read(work / "prevention_plan.json"))
        statuses = sorted({r["status"] for r in plan["rows"]})
        assert "unverified" in statuses and "future" in statuses and "negative" in statuses
        assert "两厂的补料流速是否存在差异" in draft and "？" in draft, "open question not kept as question"
        print("ok 1: synthetic example complete, 350-500 range, no findings")

        materials = "\n".join(read(p) for p in sorted((EXAMPLE / "materials").glob("*")) if p.is_file())
        rows = plan["rows"]
        unverified = [r["text"] for r in rows if r["status"] == "unverified"]
        boundaries = [r["text"] for r in rows if r["status"] == "boundary"]
        negatives = [r["text"] for r in rows if r["status"] == "negative"]
        records = []
        for p in sorted((EXAMPLE / "materials").glob("*")):
            if p.is_file():
                records.extend(r["text"] for r in run.numbered_lines(p))

        def audit_once(text: str, task: str = "") -> tuple[str, list[dict]]:
            return guard.audit(text, materials, unverified, boundaries, negatives,
                               records, "zh", task_text=task)

        # F1: unverified item written as a stated defect.
        planted_f1 = draft + "\n\n此外，两厂的补料流速未被控制，这是一处设计缺陷。\n"
        fixed, findings = audit_once(planted_f1)
        assert any(f["code"] == "F1" for f in findings), findings
        assert "设计缺陷" not in fixed, "F1 defect statement survived"
        assert "补料流速" in fixed and "？" in fixed
        assert guard.passed(findings), findings
        print("ok 2: F1 defect inflation repaired to open question")

        # F2: unsupported caveat absent from materials.
        planted_f2 = draft + "\n\n由于样本量较小，结果可能受多种因素影响，仍有待进一步研究。\n"
        fixed, findings = audit_once(planted_f2)
        assert any(f["code"] == "F2" for f in findings), findings
        for phrase in ("由于样本量较小", "结果可能受多种因素影响", "有待进一步研究"):
            assert phrase not in fixed, f"F2 caveat survived: {phrase}"
        print("ok 3: F2 unsupported caveat removed")

        # F3: dropped negative result restored after removing every mention of it.
        dropped_neg = re.sub(r"[^。]*未达到显著[^。]*。", "", draft)
        fixed, findings = audit_once(dropped_neg)
        codes = {f["code"] for f in findings}
        assert "F3" in codes, findings
        assert "未达到显著" in fixed
        assert guard.passed(findings)
        print("ok 4: F3 dropped negative result restored")

        # F4: hedged mechanism restated as flat proof.
        flat = draft.replace(
            "产物浓度差异可能部分与甲厂较高的溶氧水平有关。",
            "产物浓度的差异证明甲厂较高的溶氧水平导致了这一差异。")
        fixed, findings = audit_once(flat)
        assert any(f["code"] == "F4" for f in findings), findings
        assert "可能" in fixed and "证明" not in fixed
        print("ok 5: F4 strength inflation restored to source hedging")

        # F5: fabricated number sentence dropped.
        planted_f5 = draft + "\n\n甲厂产物浓度达到 55.8 g/L。\n"
        fixed, findings = audit_once(planted_f5)
        assert any(f["code"] == "F5" for f in findings), findings
        assert "55.8" not in fixed
        print("ok 6: F5 fabricated number removed")

        # F6: negative result flipped to positive claim.
        flipped = re.sub(r"[^。\n]*未达到显著[^。]*。", "两厂菌体浓度差异显著，甲厂显著高于乙厂。", draft)
        fixed, findings = audit_once(flipped)
        assert any(f["code"] == "F6" for f in findings), findings
        assert "未达到显著" in fixed and "显著高于" not in fixed
        print("ok 7: F6 polarity reversal restored")

        # F7: task-requested coverage point missing, donor sentence appended.
        task = "起草讨论，交代实验设计边界、阴性结果与机制。"
        short = "研究记录显示，甲厂产物浓度点估计 42.6 g/L（95% CI 39.8–45.4），乙厂 31.2 g/L（95% CI 28.5–33.9）。"
        fixed, findings = audit_once(short, task=task)
        assert any(f["code"] == "F7" for f in findings), findings
        print("ok 8: F7 missing coverage handled")

        # Audit mode on a third-party bad draft.
        bad = tmp / "bad.md"
        bad.write_text(planted_f1, encoding="utf-8")
        result = call_runner(EXAMPLE, tmp / "work2", tmp / "out2", audit=bad)
        assert result["prevention_report"]["passed"] is True
        assert result["prevention_report"]["counts"]["F1"] >= 1
        print("ok 9: --audit mode repairs an external draft")

        # Table detection.
        assert run.has_table("正文。\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
        assert run.has_table("正文。\n来源表：...")
        assert not run.has_table(draft)
        print("ok 10: table detection")

        # Range detection from the case.json task field and task.md.
        min_, max_ = run.detect_range({}, task)
        assert (min_, max_) == (None, None)
        min_, max_ = run.detect_range({}, "起草350—500字中文讨论")
        assert (min_, max_) == (350, 500), (min_, max_)
        min_, max_ = run.detect_range({}, "Between 90 and 400 words.")
        assert (min_, max_) == (90, 400), (min_, max_)
        print("ok 11: range detection from case.task and task.md")

        # JSON evidence parsing with declared statuses.
        items = run.parse_evidence_json(EXAMPLE / "materials" / "evidence.json")
        declared = {i["declared"] for i in items if i.get("declared")}
        assert "unverified" in declared and "negative" in declared and "fact" in declared, declared
        print("ok 12: JSON evidence statuses parsed")

        # English example (inline, no extra files).
        en_dir = tmp / "en"
        (en_dir / "materials").mkdir(parents=True)
        (en_dir / "case.json").write_text(json.dumps({
            "case_id": "SYN-EN-01",
            "task": "Draft a discussion in 60-200 words from the research record.",
            "materials": ["materials/record.md", "materials/outline.md"],
        }, ensure_ascii=False), encoding="utf-8")
        (en_dir / "materials" / "record.md").write_text(
            "# Record (synthetic)\n"
            "- Treated median reaction time 1.8 s; control 2.4 s.\n"
            "- The accuracy difference did not reach significance (p = 0.21).\n"
            "- A treated-arm gain may depend on the morning-only session condition.\n",
            encoding="utf-8")
        (en_dir / "materials" / "outline.md").write_text(
            "- Established: treated median reaction time 1.8 s vs control 2.4 s.\n"
            "- Negative result: the accuracy difference did not reach significance (p = 0.21).\n"
            "- Established: a treated-arm gain may depend on the morning-only session condition.\n"
            "- Unverified: whether an unmeasured factor also shaped reaction time.\n"
            "- Future: repeating the experiment across several centres.\n",
            encoding="utf-8")
        en_result = call_runner(en_dir, tmp / "en-work", tmp / "en-out")
        assert en_result["status"] == "complete", en_result["status_reason"]
        en_draft = read(tmp / "en-out" / "discussion.md")
        assert "may" in en_draft.lower() and "did not reach significance" in en_draft.lower()
        assert "whether" in en_draft.lower()
        print("ok 13: English example complete with hedges and open question kept")

        # Missing case.json: writes result.json honestly, non-zero not raised.
        empty = tmp / "empty"
        empty.mkdir()
        empty_result = call_runner(empty, tmp / "empty-work", tmp / "empty-out")
        assert empty_result["status"] in {"partial", "failed"}
        assert empty_result["case_id"] == "unknown"
        print("ok 14: missing input handled honestly")

        print("PASS 14/14")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
