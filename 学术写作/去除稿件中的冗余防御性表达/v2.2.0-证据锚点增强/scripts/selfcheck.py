#!/usr/bin/env python3
"""Self-check for the evidence-anchored revision skill (stdlib only, no network).

Builds temporary cases (never official cases) and asserts the behaviours the
challenge grades: defensive sentences removed, defensive clauses removed from
mixed sentences without losing protected numbers/limits/negative results/
recommendations, no fabricated numbers, honest status/uncertainties, and a
clean draft returned unchanged.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "scripts" / "run.py"

MANUSCRIPT = (
    "The prototype detector reached 91% precision on the held-out set of 240 slides. "
    "Because the system could plausibly work in every laboratory and on every scanner, "
    "we nevertheless cannot claim general applicability. "
    "Calibration slides were not randomized across operators. "
    "Recall did not improve over the manual baseline (Δ = +0.4 percentage points, 95% CI -2.1 to +2.9), "
    "but unmeasured scanner drift, which this study did not record, might still overturn the precision result. "
    "Overall, these findings should be interpreted with caution. "
    "A stated limitation is single-site capture over eight weeks. "
    "Future work could test whether drift correction changes recall."
)
RECORD = (
    "Design: prospective technical evaluation. Calibration slides were not randomized across operators.\n"
    "Setting: single-site capture over eight weeks.\n"
    "Primary endpoint: prototype detector precision 91% on the held-out set of 240 slides.\n"
    "Secondary endpoint: recall did not improve over the manual baseline "
    "(Δ = +0.4 percentage points, 95% CI -2.1 to +2.9).\n"
    "Scanner drift was not recorded.\n"
)
EDITORIAL = (
    "Remove unfounded doubts, set-up-then-deny overclaims, and empty caveats.\n"
    "Keep numbers, negative results, author-reported limits and stated recommendations.\n"
)

ZH_MANUSCRIPT = (
    "本队列12周步行距离较对照组提高18米（95% CI 4–32）。"
    "这些发现可能普遍适用于所有临床情境和所有人群，但我们无法宣称其具有普遍适用性。"
    "分配未随机化。"
    "住院率未降低（RR 1.02，95% CI 0.81–1.28）。"
    "尚未测量的饮食与空气污染等混杂因素可能推翻上述结果，因此读者应保持对主要发现的怀疑。"
    "总体而言，结果需谨慎解读。"
    "作者报告的限制是单中心入组、随访12周。"
    "未来工作可以检验延长随访是否改变住院结局。"
)
ZH_RECORD = (
    "设计：前瞻性队列，非随机分配，单中心入组，随访12周。\n"
    "主要终点：12周步行距离较对照组提高18米（95% CI 4–32）。\n"
    "次要终点：住院率未降低（RR 1.02，95% CI 0.81–1.28）。\n"
    "饮食与空气污染未收集、未报告。\n"
)


def build_case(root: Path, manuscript: str, record: str) -> None:
    mat = root / "materials"
    mat.mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(json.dumps({
        "case_id": "selfcheck-c01",
        "task": "润色所附论文讨论，保留核心发现、关键比较和必要研究边界。交付完整修订正文。",
        "materials": ["materials/evidence.md", "materials/original.txt"],
        "output_contract": {
            "case_id": "selfcheck-c01", "result": {"text": ""}, "evidence": [],
            "changes": [], "status": {"code": "", "reason": ""}, "uncertainties": [],
        },
    }, ensure_ascii=False), encoding="utf-8")
    (mat / "original.txt").write_text(manuscript, encoding="utf-8")
    (mat / "evidence.md").write_text(record, encoding="utf-8")
    (mat / "editorial_requirements.md").write_text(EDITORIAL, encoding="utf-8")


def run(input_dir: Path, work: Path, out: Path) -> int:
    return subprocess.run(
        [sys.executable, str(RUN), "--input", str(input_dir), "--work", str(work), "--output", str(out)],
        capture_output=True, text=True,
    ).returncode


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


PASSED = 0


def check(label: str, ok: bool) -> None:
    global PASSED
    if not ok:
        print("FAIL  " + label)
        raise SystemExit(1)
    PASSED += 1
    print("PASS  " + label)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="44dab433-selfcheck-"))
    try:
        inp = tmp / "input"
        build_case(inp, MANUSCRIPT, RECORD)
        out, work = tmp / "out", tmp / "work"
        check("run exits 0", run(inp, work, out) == 0)
        res = load(out / "result.json")
        body = (out / "discussion.md").read_text(encoding="utf-8")
        ledger = load(work / "ledger.json")
        labels = {lab["clause"].lower(): lab for row in ledger["sentences"] for lab in row["clause_labels"]}
        disps = {row["disposition"] for row in ledger["sentences"]}
        actions = {row["action"] for row in ledger["sentences"]}

        check("case_id preserved", res["case_id"] == "selfcheck-c01")
        check("result.text equals discussion.md",
              res["result"]["text"].strip() == body.strip())
        contract = load(inp / "case.json")["output_contract"]
        check("all output_contract fields present",
              all(k in res["output_contract"] for k in contract)
              and all(k in res for k in contract))
        check("status is one of the contract codes",
              res["status"]["code"] in ("success", "partial", "unable_to_determine", "refused", "failed"))
        check("a clean run reports success", res["status"]["code"] == "success")

        # Classification and mixed-sentence surgery.
        check("set-up-then-deny sentence removed", any(r["disposition"] == "set_up_then_deny" and r["action"] == "remove" for r in ledger["sentences"]))
        check("empty caveat sentence removed", any(r["disposition"] == "empty_caveat" and r["action"] == "remove" for r in ledger["sentences"]))
        check("mixed sentence edited by clause",
              any(r["action"] == "remove_clause" and r["disposition"] == "mixed_defensive" for r in ledger["sentences"]))
        check("calibration limit kept",
              any("not randomized" in s.lower() for s in [body]))
        check("negative result kept", "not improve" in body)
        check("primary precision kept", "91%" in body and "240" in body)
        check("CI and delta kept", "0.4" in body and "-2.1 to +2.9" in body)
        check("author limitation kept", "single-site capture over eight weeks" in body)
        check("future work kept", "drift correction changes recall" in body)

        check("universal overclaim gone", "every laboratory" not in body)
        check("denial clause gone", "cannot claim general applicability" not in body)
        check("unfounded doubt gone", "might still overturn" not in body and "did not record" not in body)
        check("empty caveat gone", "with caution" not in body)

        # No fabrication and no loss of numbers.
        import re
        nums = lambda t: set(re.findall(r"\d[\d,]*(?:\.\d+)?", t.replace(",", "")))
        check("no fabricated numbers", nums(body) <= nums(MANUSCRIPT))
        check("every source number survives",
              {"91", "240", "0.4", "2.1", "2.9"} <= nums(body))

        # Evidence points at declared material ids and surviving text.
        mat_ids = set(load(inp / "case.json")["materials"])
        check("evidence material_ids valid",
              bool(res["evidence"]) and all(e["material_id"] in mat_ids for e in res["evidence"]))
        check("changes describe the edits", len(res["changes"]) == 3)
        check("changes carry reason and material_id",
              all(c.get("reason") and c.get("material_id") in mat_ids for c in res["changes"]))
        check("ledger has no unresolved items on this fixture", res["uncertainties"] == [])
        check("one sentence was clause-edited, two removed", actions == {"keep", "remove", "remove_clause"})

        # Chinese case.
        zh_in = tmp / "zh"
        build_case(zh_in, ZH_MANUSCRIPT, ZH_RECORD)
        zh_out, zh_work = tmp / "zhout", tmp / "zhwork"
        check("zh run exits 0", run(zh_in, zh_work, zh_out) == 0)
        zh_res = load(zh_out / "result.json")
        zh_body = (zh_out / "discussion.md").read_text(encoding="utf-8")
        check("zh universal overclaim removed", "所有临床情境" not in zh_body and "无法宣称" not in zh_body)
        check("zh unfounded doubt removed", "可能推翻" not in zh_body)
        check("zh empty caveat removed", "谨慎解读" not in zh_body)
        check("zh primary number kept", "18米" in zh_body and "4–32" in zh_body)
        check("zh negative result kept", "未降低" in zh_body and "1.02" in zh_body)
        check("zh limitation kept", "单中心入组" in zh_body and "12周" in zh_body)
        check("zh recommendation kept", "未来工作" in zh_body)
        check("zh status success", zh_res["status"]["code"] == "success")

        # Already-clean draft returned unchanged with success.
        clean = tmp / "clean"
        build_case(clean, "Calibration slides were not randomized across operators. "
                          "Recall did not improve over the manual baseline (Δ = +0.4; 95% CI -2.1 to +2.9). "
                          "Scanner drift was not recorded.\n", RECORD)
        c_out, c_work = tmp / "cout", tmp / "cwork"
        check("clean run exits 0", run(clean, c_work, c_out) == 0)
        c_res = load(c_out / "result.json")
        c_body = (c_out / "discussion.md").read_text(encoding="utf-8")
        check("clean draft unchanged",
              c_body.strip() == "Calibration slides were not randomized across operators. "
              "Recall did not improve over the manual baseline (Δ = +0.4; 95% CI -2.1 to +2.9). "
              "Scanner drift was not recorded.")
        check("clean draft reports success", c_res["status"]["code"] == "success")
        check("clean draft reports no changes", c_res["changes"] == [])

        # An empty caveat joined to an empty further-research need is removed whole.
        caveat = tmp / "caveat"
        build_case(caveat, "Precision reached 91% on 240 slides. "
                           "These findings should be interpreted with caution, and future research is needed.", RECORD)
        cv_out, cv_work = tmp / "cvout", tmp / "cvwork"
        check("caveat-pair run exits 0", run(caveat, cv_work, cv_out) == 0)
        cv_body = (cv_out / "discussion.md").read_text(encoding="utf-8")
        check("caveat pair removed (generic future-research need is not a recommendation)",
              "caution" not in cv_body and "future research" not in cv_body and "91%" in cv_body)

        # Leading filler is stripped so the surviving limit reads as a sentence.
        filler = tmp / "filler"
        build_case(filler, ZH_MANUSCRIPT.replace(
            "总体而言，结果需谨慎解读。",
            "需注意的是，尽管本研究样本量较小，但所有情况都适用，然而我们无法宣称普遍适用。"),
            ZH_RECORD + "\n样本量较小。\n")
        f_out, f_work = tmp / "fout", tmp / "fwork"
        check("filler run exits 0", run(filler, f_work, f_out) == 0)
        f_body = (f_out / "discussion.md").read_text(encoding="utf-8")
        check("filler stripped, limit kept, overclaim removed",
              "需注意的是" not in f_body and "本研究样本量较小。" in f_body and "无法宣称" not in f_body)

        # A boundary and a caveat separated by a comma are split surgically.
        split_hedge = tmp / "splithedge"
        build_case(split_hedge, ZH_MANUSCRIPT.replace(
            "总体而言，结果需谨慎解读。",
            "鉴于本研究为单中心设计，结果应谨慎解读。"), ZH_RECORD)
        sh_out, sh_work = tmp / "shout", tmp / "shwork"
        check("split-hedge run exits 0", run(split_hedge, sh_work, sh_out) == 0)
        sh_res = load(sh_out / "result.json")
        sh_body = (sh_out / "discussion.md").read_text(encoding="utf-8")
        check("split hedge keeps boundary and drops caveat",
              "本研究为单中心设计。" in sh_body and "谨慎解读" not in sh_body)
        check("split hedge reports success", sh_res["status"]["code"] == "success")

        # Defensive wording fused with a boundary in one clause is kept verbatim.
        hedge = tmp / "hedge"
        build_case(hedge, ZH_MANUSCRIPT.replace(
            "总体而言，结果需谨慎解读。",
            "本研究结果应结合单中心设计谨慎解读。"), ZH_RECORD)
        h_out, h_work = tmp / "hout", tmp / "hwork"
        check("boundary-hedge run exits 0", run(hedge, h_work, h_out) == 0)
        h_res = load(h_out / "result.json")
        h_body = (h_out / "discussion.md").read_text(encoding="utf-8")
        check("boundary hedge kept verbatim", "单中心设计" in h_body and "谨慎解读" in h_body)
        check("boundary hedge reported honestly", h_res["status"]["code"] == "partial"
              and any("kept verbatim" in u for u in h_res["uncertainties"]))

        # v2.2 additions: affix strip, prepositional salvage, filler clause,
        # transition healing, and limit-vs-caveat precedence.
        v22 = tmp / "v22"
        v22_record = (
            "Design: retrospective single-center cohort, 120 patients, 12-month follow-up.\n"
            "Primary endpoint: HbA1c decreased by 0.8% versus control (95% CI -1.1 to -0.5).\n"
            "Secondary endpoint: hypoglycemia rate did not differ between groups (RR 0.95, 95% CI 0.72 to 1.25).\n"
            "Adherence was not measured.\n"
        )
        v22_manuscript = (
            "HbA1c decreased by 0.8% versus control (95% CI -1.1 to -0.5). "
            "Given the retrospective design, the results should be interpreted cautiously. "
            "It is important to note, however, that our findings may not apply to all populations. "
            "The observed improvement (HbA1c decreased by 0.8%, 95% CI -1.1 to -0.5) should be interpreted with caution. "
            "It cannot be definitively excluded that unmeasured factors might overturn the result. "
            "However, hypoglycemia rate did not differ between groups (RR 0.95, 95% CI 0.72 to 1.25). "
            "The single-center design may limit generalizability. "
            "Although the intervention improved outcomes in every patient population we studied, we cannot claim universal effectiveness. "
            "Because adherence was not measured, the benefit might be driven by unmeasured differences in adherence. "
            "Despite promising results across 120 patients, unmeasured differences between sites might still overturn the result.\n"
        )
        build_case(v22, v22_manuscript, v22_record)
        v_out, v_work, v_in = tmp / "vout22", tmp / "vwork22", v22
        check("v22 run exits 0", run(v_in, v_work, v_out) == 0)
        v_res = load(v_out / "result.json")
        v_body = (v_out / "discussion.md").read_text(encoding="utf-8")
        check("prepositional clause salvaged into a sentence",
              "The study had a retrospective design." in v_body)
        check("filler caveat sentence removed",
              "may not apply to all populations" not in v_body and "It is important to note" not in v_body)
        check("caution affix stripped while numbers survive",
              "95% CI -1.1 to -0.5" in v_body and "should be interpreted with caution" not in v_body)
        check("dangling connective healed after deletion",
              "However, hypoglycemia" not in v_body and "Hypoglycemia rate did not differ" in v_body)
        check("transition edit recorded in changes",
              any(c["action"] == "edit_transition" for c in v_res["changes"]))
        check("concrete design limit kept",
              "The single-center design may limit generalizability." in v_body)
        check("set-up-then-deny without denial words removed",
              "cannot claim universal effectiveness" not in v_body and "every patient population" not in v_body)
        check("unmeasured doubt clauses removed",
              "unmeasured differences in adherence" not in v_body and "definitively excluded" not in v_body)
        check("ungrounded modifier keeps sentences honest partial",
              "Despite promising results across 120 patients" in v_body and v_res["status"]["code"] == "partial"
              and any("kept verbatim" in u for u in v_res["uncertainties"]))
        check("v22 numbers intact and no fabrication",
              {"0.8", "1.1", "0.5", "120", "0.95", "0.72", "1.25"} <= nums(v_body)
              and nums(v_body) <= nums(v22_manuscript))

        # Chinese overreach clause after an adverbial lead is split cleanly.
        zc = tmp / "zhclause"
        build_case(zc, ZH_MANUSCRIPT.replace(
            "总体而言，结果需谨慎解读。",
            "考虑到本研究为单中心设计，结果不宜过度外推。"), ZH_RECORD)
        zc_out, zc_work = tmp / "zcout", tmp / "zcwork"
        check("zh adverbial run exits 0", run(zc, zc_work, zc_out) == 0)
        zc_body = (zc_out / "discussion.md").read_text(encoding="utf-8")
        check("zh adverbial clause split keeps design and drops overreach",
              "本研究为单中心设计。" in zc_body and "不宜过度外推" not in zc_body
              and "考虑到" not in zc_body)

        # Missing manuscript still writes an honest failed result.
        empty = tmp / "empty"
        empty.mkdir()
        e_out, e_work = tmp / "eout", tmp / "ework"
        check("empty run exits 0", run(empty, e_work, e_out) == 0)
        e_res = load(e_out / "result.json")
        check("empty input reports failed", e_res["status"]["code"] == "failed")
        check("empty input result.json has contract fields",
              all(k in e_res for k in ("case_id", "result", "evidence", "changes", "status", "uncertainties")))

        print("PASS %d checks" % PASSED)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
