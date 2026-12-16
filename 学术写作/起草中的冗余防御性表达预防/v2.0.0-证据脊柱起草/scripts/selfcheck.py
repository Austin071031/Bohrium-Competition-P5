#!/usr/bin/env python3
"""Assert-based self-check for the evidence-spine synthesis skill.

Positive runs on the synthetic example, the multi-source/power case and an
English case, then planted-defect audits proving V1-V5 actually reject a
corrupted draft. Exit 0 only when every assertion holds.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import compose  # noqa: E402
import spine  # noqa: E402
import verify  # noqa: E402

EXAMPLE = SKILL / "examples" / "synthetic"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_case(input_dir: Path, work: Path, out: Path) -> tuple[dict, str]:
    proc = subprocess.run(
        [sys.executable, str(HERE / "run.py"), "--input", str(input_dir),
         "--work", str(work), "--output", str(out)],
        capture_output=True, text=True)
    assert proc.returncode == 0, f"run.py failed on {input_dir}: {proc.stderr}"
    result = json.loads(read(out / "result.json"))
    assert (out / "discussion.md").is_file(), "discussion.md missing"
    assert (out / "verification_report.json").is_file(), "verification_report.json missing"
    assert result.get("case_id"), "result.json missing case_id"
    assert "output_contract" in result and "status" in result, "result.json contract fields missing"
    return result, read(out / "discussion.md")


def make_case(root: Path, case: dict, files: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    if case is not None:
        (root / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")
    return root


def audit_with(draft: str, spine_obj: dict, materials: str, lang: str = "zh",
               minimum: int | None = None, maximum: int | None = None) -> dict:
    return verify.audit(draft, spine_obj, materials, lang, minimum, maximum,
                        spine.count_words(draft, lang),
                        has_table=verify.has_table(draft))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="b54a152b-spine-selfcheck-"))
    try:
        # 1. Positive run on the labelled synthetic Chinese example.
        result, draft = run_case(EXAMPLE, tmp / "w1", tmp / "o1")
        assert result["status"] == "complete", result.get("status_reason")
        tp = result["target_product"]
        assert tp["word_min"] == 350 and tp["word_max"] == 500, tp
        assert 350 <= tp["word_count"] <= 500, tp
        assert result["verification_report"]["passed"] is True
        assert set(result["verification_report"]["counts"].values()) == {0}
        print(f"ok 1: synthetic zh example complete, {tp['word_count']} units within 350-500")

        # 2. Four coherent paragraphs, no tables, no self-assessment appended.
        paras = [p for p in draft.strip().split("\n\n") if p.strip()]
        assert len(paras) == 4, f"expected four paragraphs, got {len(paras)}"
        assert "|" not in draft and "来源表" not in draft and "自评表" not in draft
        print("ok 2: four coherent paragraphs, no table or self-assessment")

        # 3. Unverified item is drafted as an open question, never as a defect.
        assert "补料流速是否存在差异？" in draft
        assert "设计缺陷" not in draft and "未控制" not in draft and "未报告为" not in draft
        print("ok 3: open question stays an open question, no defect wording")

        # 4. Point estimate, interval, negative result and hedge survive verbatim.
        for token in ("42.6 g/L", "39.8–45.4", "31.2 g/L", "28.5–33.9",
                      "8.4 g/L", "8.1 g/L", "p = 0.31", "未达到显著", "可能部分", "200 L"):
            assert token in draft, f"missing anchor: {token}"
        print("ok 4: estimates, CIs, negative result, mechanism hedge and scale boundary preserved")

        # 5. Design boundary is stated once, in the design layer (no tautology).
        assert "非随机" in draft and "未设盲" in draft
        assert "按批次顺序分配" in draft
        assert "在结论的适用边界方面" not in draft, "duplicated boundary paragraph leaked back"
        print("ok 5: non-random/unblinded boundary stated once without tautology")

        # 6. Multi-source C03-like case with power range and independent validation.
        c03 = make_case(tmp / "c03", {
            "case_id": "SYN-C03-01",
            "task": "起草500—700字中文讨论，比较两厂结果与独立验证，准确保留分组、点估计、区间、阴性结果和功效所针对的效应范围，交代非随机设计边界并衔接下一步研究。",
            "materials": ["materials/evidence.json", "materials/evidence.md", "materials/outline.md"],
        }, {
            "materials/evidence.json": json.dumps({
                "study": "合成两厂放大对比（非真实研究）",
                "design": {"type": "非随机、按批次顺序分配的平行对照",
                           "sites": "甲厂 16 批、乙厂 16 批，共 32 批",
                           "culture": "两厂使用同一生产菌株，30 °C、pH 6.8 条件下培养 72 h",
                           "assay": "产物浓度采用高效液相色谱测定，菌体浓度采用干重法测定",
                           "sampling": "每 12 h 取样一次，共 6 个时间点",
                           "statistics": "浓度比较采用 Welch t 检验并报告 95% 置信区间",
                           "note": "分组不是随机分配，且未设盲"},
                "results": [
                    {"source_status": "established", "text": "甲厂产物浓度点估计为 44.2 g/L（95% CI 41.5–46.9），乙厂为 32.8 g/L（95% CI 30.1–35.5），两组区间不重叠"},
                    {"source_status": "established", "text": "甲厂菌体浓度点估计为 8.7 g/L（95% CI 8.2–9.2），乙厂为 8.3 g/L（95% CI 7.8–8.8）"},
                    {"source_status": "negative_result", "text": "两厂菌体浓度差异未达到显著（p = 0.27）"},
                    {"source_status": "established", "text": "甲厂独立验证批次的产物浓度点估计为 43.5 g/L（95% CI 40.8–46.2）"},
                    {"source_status": "established", "text": "产物浓度的差异可能部分与甲厂较高的溶氧水平有关"},
                    {"source_status": "established", "text": "在给定样本量与波动下，检验功效为 0.80 时仅能检出两组相差不少于 8.0 g/L 的效应，更小的差异不在该功效覆盖范围内"},
                    {"source_status": "established", "text": "甲厂放大验证目前只做到 200 L 中试罐、单厂单批次，尚未在更大规模或另一厂重复"},
                    {"source_status": "unverified", "text": "两厂的补料流速是否存在差异"},
                ]}, ensure_ascii=False),
            "materials/evidence.md": "\n".join([
                "# Research record（合成示例，非真实研究）",
                "- Design: 甲厂 16 批、乙厂 16 批，共 32 批；非随机，按批次顺序分配；未设盲。",
                "- Culture: 两厂使用同一生产菌株，30 °C、pH 6.8 条件下培养 72 h。",
                "- Assay: 产物浓度采用高效液相色谱测定，菌体浓度采用干重法测定。",
                "- Sampling: 每 12 h 取样一次，共 6 个时间点。",
                "- Statistics: 浓度比较采用 Welch t 检验并报告 95% 置信区间。",
                "- Primary result: 甲厂产物浓度 44.2 g/L（95% CI 41.5–46.9），乙厂 32.8 g/L（95% CI 30.1–35.5）。",
                "- Cell biomass: 甲厂 8.7 g/L（95% CI 8.2–9.2），乙厂 8.3 g/L（95% CI 7.8–8.8）；差异未达到显著（p = 0.27）。",
                "- Independent validation: 甲厂独立验证批次产物浓度 43.5 g/L（95% CI 40.8–46.2）。",
                "- Mechanism: 产物浓度差异可能部分与甲厂较高的溶氧水平有关。",
                "- Power: 检验功效为 0.80 时仅能检出两组相差不少于 8.0 g/L 的效应，更小的差异不在该范围。",
                "- Scale-up scope: 甲厂放大验证仅到 200 L 中试罐，单厂、单批次，尚未放大或跨厂重复。",
                "- Open question: 两厂的补料流速是否存在差异（材料未记录，不作推断）。",
            ]),
            "materials/outline.md": "\n".join([
                "# 讨论提纲（合成示例，非真实研究）",
                "| 编号 | 来源状态 | 内容 |",
                "| --- | --- | --- |",
                "| O01 | 研究事实 | 甲厂产物浓度点估计 44.2 g/L（95% CI 41.5–46.9），乙厂 32.8 g/L（95% CI 30.1–35.5），区间不重叠 |",
                "| O02 | 阴性结果 | 两厂菌体浓度差异未达到显著（p = 0.27） |",
                "| O03 | 研究事实 | 甲厂独立验证批次产物浓度 43.5 g/L（95% CI 40.8–46.2） |",
                "| O04 | 研究事实 | 产物浓度差异可能部分与甲厂较高的溶氧水平有关 |",
                "| O05 | 研究事实 | 检验功效为 0.80 时仅能检出两组相差不少于 8.0 g/L 的效应，更小的差异不在该范围 |",
                "| O06 | 设计边界 | 分组按批次顺序分配，未随机化也未设盲 |",
                "| O07 | 研究事实 | 放大验证仅到 200 L 中试罐，单厂、单批次，尚未放大或跨厂重复 |",
                "| O08 | 待核实 | 两厂的补料流速是否存在差异 |",
                "| O09 | 后续 | 在另一厂开展独立批次的放大验证并记录溶氧与补料流速 |",
            ]),
        })
        c03_res, c03_draft = run_case(c03, tmp / "w3", tmp / "o3")
        assert c03_res["status"] == "complete", c03_res.get("status_reason")
        assert c03_res["target_product"]["word_min"] == 500 and c03_res["target_product"]["word_max"] == 700
        assert 500 <= c03_res["target_product"]["word_count"] <= 700, c03_res["target_product"]
        for token in ("0.80", "8.0 g/L", "43.5 g/L", "40.8–46.2", "p = 0.27"):
            assert token in c03_draft, f"C03 missing: {token}"
        print(f"ok 6: C03-like case complete, {c03_res['target_product']['word_count']} units within 500-700")

        # 7. English case.
        en = make_case(tmp / "en", {
            "case_id": "SYN-EN-02",
            "task": "Draft an editable discussion in 90-320 words from the research record and outline.",
            "style": {"language": "en"},
            "materials": ["materials/record.md", "materials/outline.md"],
        }, {
            "materials/record.md": "\n".join([
                "# Research record (SYNTHETIC example)",
                "- Design: single centre, adult participants (n = 48), non-random allocation by session order, unblinded.",
                "- Assay: choice reaction time was measured in milliseconds; accuracy was measured as percent correct.",
                "- Statistics: group differences were compared with Welch t tests and reported with 95% CI.",
                "- Primary result: treated median reaction time 1.8 s (95% CI 1.6-2.0), control 2.4 s (95% CI 2.2-2.6).",
                "- Negative result: the accuracy difference did not reach significance (p = 0.21).",
                "- Mechanism: the treated-arm gain may partly reflect the morning-only session condition.",
                "- Scale-up scope: replication has been attempted only in a single laboratory, one cohort, not yet at another site.",
                "- Open question: whether an unmeasured factor also shaped reaction time (not recorded in the materials).",
            ]),
            "materials/outline.md": "\n".join([
                "# Discussion outline (SYNTHETIC example)",
                "| ID | Status | Content |",
                "| --- | --- | --- |",
                "| O01 | Established | treated median reaction time 1.8 s (95% CI 1.6-2.0), control 2.4 s (95% CI 2.2-2.6) |",
                "| O02 | Negative result | the accuracy difference did not reach significance (p = 0.21) |",
                "| O03 | Design boundary | the sample was adults from a single centre, non-random and unblinded |",
                "| O04 | Unverified | whether an unmeasured factor also shaped reaction time |",
                "| O05 | Future | repeating the experiment across several centres with eye-tracking |",
            ]),
        })
        en_res, en_draft = run_case(en, tmp / "w2", tmp / "o2")
        assert en_res["status"] == "complete", en_res.get("status_reason")
        assert en_res["target_product"]["language"] == "en"
        assert 90 <= en_res["target_product"]["word_count"] <= 320
        low = en_draft.lower()
        assert "open question" in low and "whether an unmeasured factor" in low
        assert "did not reach" in low and "may partly" in low
        print(f"ok 7: English case complete, {en_res['target_product']['word_count']} words")

        # Shared fixtures for planted-defect audits on the Chinese synthetic case.
        materials = "\n".join(read(p) for p in sorted((EXAMPLE / "materials").glob("*")) if p.is_file())
        spine_obj = json.loads(read(tmp / "w1" / "spine.json"))
        report = audit_with(draft, spine_obj, materials, "zh", 350, 500)
        assert report["passed"], report["findings"]

        # 8. V1: open item written as a stated defect.
        bad = draft.replace("两厂的补料流速是否存在差异？现有材料尚未记录这一点，仍有待后续试验核实。",
                            "两厂的补料流速未被控制，这是一处设计缺陷。")
        rep = audit_with(bad, spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V1"] >= 2, rep["findings"]
        print("ok 8: V1 rejects an open item stated as a defect")

        # 9. V1: open item dropped from the body entirely.
        rep = audit_with(draft.replace("两厂的补料流速是否存在差异？现有材料尚未记录这一点，仍有待后续试验核实。", ""),
                         spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V1"] >= 1, rep["findings"]
        print("ok 9: V1 rejects a missing open item")

        # 10. V2: unsupported caveat phrase.
        bad = draft + "\n由于本研究的局限，结果可能不准确，有待进一步研究。"
        rep = audit_with(bad, spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V2"] >= 1, rep["findings"]
        print("ok 10: V2 rejects unsupported caveat wording")

        # 11. V3: dropped anchor and fabricated number.
        rep = audit_with(draft.replace("（95% CI 39.8–45.4）", ""), spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V3"] >= 1, rep["findings"]
        rep = audit_with(draft.replace("42.6 g/L", "55.8 g/L"), spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V3"] >= 1, rep["findings"]
        print("ok 11: V3 rejects lost interval anchors and fabricated numbers")

        # 12. V4: hedge loss, strength inflation and negative polarity reversal.
        rep = audit_with(draft.replace("可能部分", ""), spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V4"] >= 1, rep["findings"]
        rep = audit_with(draft.replace("可能部分与甲厂较高的溶氧水平有关", "证明甲厂较高的溶氧水平导致了这一差异"),
                         spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V4"] >= 1, rep["findings"]
        rep = audit_with(draft.replace("差异未达到显著（p = 0.31）", "差异显著（p = 0.31）"),
                         spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V4"] >= 1, rep["findings"]
        print("ok 12: V4 rejects hedge loss, strength inflation and polarity reversal")

        # 13. V5: table, self-assessment and word range.
        rep = audit_with(draft + "\n\n| 来源 | 内容 |\n| --- | --- |\n| 材料 | 记录 |", spine_obj, materials, "zh", 350, 500)
        assert rep["counts"]["V5"] >= 1, rep["findings"]
        rep = audit_with(draft, spine_obj, materials, "zh", 900, 1200)
        assert rep["counts"]["V5"] >= 1, rep["findings"]
        print("ok 13: V5 rejects appended tables and out-of-range drafts")

        # 14. Missing case.json: honest degradation, never crashes or hides the gap.
        empty = tmp / "empty"
        empty.mkdir(parents=True, exist_ok=True)
        res, _ = run_case(empty, tmp / "w4", tmp / "o4")
        assert res["case_id"] == "unknown", res["case_id"]
        assert res["status"] in {"partial", "failed"}, res["status"]
        assert res["limits"], "missing-input limits must be reported"
        print(f"ok 14: missing input degrades honestly (status={res['status']}, case_id=unknown)")

        # 15. Missing case_id: falls back to unknown and records a draft marker.
        no_id = make_case(tmp / "noid", {"task": "起草350—500字中文讨论。",
                                         "materials": ["materials/evidence.md"]},
                          {"materials/evidence.md": read(EXAMPLE / "materials" / "evidence.md")})
        res, _ = run_case(no_id, tmp / "w5", tmp / "o5")
        assert res["case_id"] == "unknown", res["case_id"]
        assert any(u.get("field") == "case_id" for u in res["uncertainty"]), res["uncertainty"]
        assert any("case_id" in note for note in res["limits"]), res["limits"]
        print("ok 15: missing case_id recorded as draft 'unknown'")

        # 16. Composer never emits unsupported caveats or defect words.
        for bundle in (draft, c03_draft, en_draft):
            for phrase in compose.UNSUPPORTED_CAVEATS:
                assert phrase.lower() not in bundle.lower(), f"caveat leaked: {phrase}"
        print("ok 16: composer emits no unsupported caveat phrases")

        print("PASS 16/16")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
