#!/usr/bin/env python3
"""Self-check for run.py. Stdlib only, no network, fixtures generated on the fly.

Asserts the behaviours the challenge grades: only highlighted numbered targets are
in scope, the baseline keeps every fact, and the verifier rejects a planted fidelity
break (dropped number, flipped negation, upgraded status, moved citation).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "scripts" / "run.py"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

PARAS = [
    ("近年来风电装机增长。", []),
    ("E01 本方案尚未开展现场验证，后续为地面样机试飞与对比试验。", ["E01 本方案尚未开展现场验证，后续为地面样机试飞与对比试验。"]),
    ("E02 值得注意的是，与 Zhang 等（2021）报告的 92% 检出率相比，本方案更好，基准为 120 片叶片。",
     ["E02 值得注意的是，与 Zhang 等（2021）报告的 92% 检出率相比，本方案更好，基准为 120 片叶片。"]),
    ("E03 结果并不支持无人机在所有工况下都优于人工巡检。", ["E03 结果并不支持无人机在所有工况下都优于人工巡检。"]),
    ("试验编号 E01 的记录见附件。", []),  # out of scope: mentions E0x, no highlight
]


def build_case(root: Path) -> None:
    (root / "materials").mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(json.dumps({
        "case_id": "selfcheck-c01",
        "expected_target_count": 3,
        "output_contract": {"case_id": "selfcheck-c01", "result": {}, "evidence": [],
                            "status": "", "uncertainties": []},
    }, ensure_ascii=False), encoding="utf-8")
    (root / "materials" / "notes.md").write_text(
        "检出率 92%；基准 120 片叶片；尚未开展现场验证。", encoding="utf-8")
    body = []
    for text, spans in PARAS:
        runs = []
        rest = text
        for span in spans:
            idx = rest.find(span)
            if idx < 0:
                continue
            if idx:
                runs.append(f'<w:r><w:t xml:space="preserve">{escape(rest[:idx])}</w:t></w:r>')
            runs.append('<w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr>'
                        f'<w:t xml:space="preserve">{escape(span)}</w:t></w:r>')
            rest = rest[idx + len(span):]
        if rest:
            runs.append(f'<w:r><w:t xml:space="preserve">{escape(rest)}</w:t></w:r>')
        body.append("<w:p>" + "".join(runs) + "</w:p>")
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           f'<w:document xmlns:w="{W_NS}"><w:body>' + "".join(body) + "</w:body></w:document>")
    with zipfile.ZipFile(root / "selfcheck.docx", "w") as z:
        z.writestr("word/document.xml", doc)


def run(*args: str) -> int:
    return subprocess.run([sys.executable, str(RUN), *args],
                          capture_output=True, text=True).returncode


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def check(label: str, ok: bool) -> None:
    print(("PASS  " if ok else "FAIL  ") + label)
    if not ok:
        raise SystemExit(1)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ai-feature-rewrite-selfcheck-"))
    try:
        inp = tmp / "input"
        inp.mkdir()
        build_case(inp)
        out, work = tmp / "o", tmp / "w"

        check("baseline run exits 0",
              run("--input", str(inp), "--work", str(work), "--output", str(out)) == 0)
        result = load(out / "result.json")
        check("result.json carries the contract fields",
              all(k in result["output_contract"] for k in
                  load(inp / "case.json")["output_contract"]))
        check("case_id preserved", result["case_id"] == "selfcheck-c01")
        check("only highlighted numbered targets are passages",
              sorted(p["target_id"] for p in result["result"]["passages"]) == ["E01", "E02", "E03"])
        check("the E0x mention without highlight stays out of scope",
              result["result"]["out_of_scope_paragraphs"] >= 2)
        check("baseline passes all guards", result["passed"] is True)

        # verifier must reject a planted fidelity break
        inj = {
            "E01": "E01 本方案已经完成现场验证。",                       # status upgraded
            "E02": "E02 本方案更好。",                                    # number + citation lost
        }
        (work / "rewrites.json").write_text(json.dumps(inj, ensure_ascii=False), encoding="utf-8")
        check("verifier rejects dropped numbers/citations and upgraded status",
              run("verify", "--input", str(inp), "--work", str(work), "--output", str(out)) == 1)
        rep = load(work / "fidelity_report.json")
        broke = {f["guard"] for f in rep["guard_failures"]}
        check("numbers guard fired", "G1_numbers_preserved" in broke)
        check("citation guard fired", "G2_citations_preserved" in broke)
        check("research-status guard fired", "G4_research_status" in broke)

        # flipping a negation must be caught
        (work / "rewrites.json").write_text(json.dumps(
            {"E03": "E03 结果支持无人机在所有工况下都优于人工巡检。"}, ensure_ascii=False),
            encoding="utf-8")
        run("verify", "--input", str(inp), "--work", str(work), "--output", str(out))
        check("negation guard fired",
              "G3_negation_scope" in {f["guard"] for f in load(work / "fidelity_report.json")["guard_failures"]})

        # a faithful rewrite passes and can be emitted
        good = {"E01": "E01 本方案尚未开展现场验证；后续为地面样机试飞与对比试验。",
                "E02": "E02 与 Zhang 等（2021）报告的 92% 检出率相比，本方案更好，基准为 120 片叶片。",
                "E03": "E03 结果并不支持无人机在所有工况下都优于人工巡检。"}
        (work / "rewrites.json").write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
        check("a faithful rewrite passes", run("verify", "--input", str(inp),
                                               "--work", str(work), "--output", str(out)) == 0)
        check("emit writes result.json", run("emit", "--input", str(inp),
                                             "--work", str(work), "--output", str(out)) == 0)
        check("emitted result is successful", load(out / "result.json")["outcome"] == "success")

        print("\nall self-checks passed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
