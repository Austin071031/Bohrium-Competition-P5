#!/usr/bin/env python3
"""Assert-based self-check for the delivery-scope auditor. Includes rejection cases."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gates as G  # noqa: E402

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"PASS {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name} {detail}")


SRC = ("我们在 300 °C 与 450 °C 两组样品上各测了 12 个点。可以认为 450 °C 组电阻率更低，"
       "但这只是在一个批次内的观察，跨批次尚未重复。需要说明的是，我们没有控制炉内气流方向，"
       "这一因素可能解释部分组间差异。因此该差异不应被解读为温度单独决定电阻率。")
CLEANED = "两组样品在 300 °C 与 450 °C 下各测 12 个点。450 °C 组平均电阻率较低。"

# G1 verbatim: exact copy passes, an edited copy fails.
check("verbatim exact passes",
      G.g1_verbatim(SRC, SRC, "verbatim_quote", "t")["status"] == G.PASS)
check("verbatim edited fails",
      G.g1_verbatim(SRC, SRC.replace("尚未重复", "已经重复"), "verbatim_quote", "t")["status"] == G.FAIL)
check("verbatim gate skipped for cleaning",
      G.g1_verbatim(SRC, CLEANED, "dehedge_clean", "t")["applicable"] is False)

# G1b faithful: losing hedges fails, a real translation is not judged on wording.
check("faithful that drops hedges fails",
      G.g1b_faithful(SRC, CLEANED, "faithful_translate", "t")["status"] == G.FAIL)
ENG = ("We measured 12 points in each of the 300 °C and 450 °C groups. The 450 °C group may have "
       "lower resistivity, but this is a single-batch observation not yet repeated. Airflow "
       "direction was not controlled and could explain part of the difference; the difference "
       "should not be read as temperature alone.")
check("faithful translation keeps marker classes",
      G.g1b_faithful(SRC, ENG, "faithful_translate", "t")["status"] == G.PASS,
      str(G.g1b_faithful(SRC, ENG, "faithful_translate", "t")))

# G2 scope: text outside the authorized span must survive.
check("whole-object span makes G2 not applicable",
      G.g2_outside_scope(SRC, SRC, SRC, "t")["applicable"] is False)
check("editing outside the span fails",
      G.g2_outside_scope("甲。乙。丙。", "甲。改了。丙。", "甲。", "t")["status"] == G.FAIL)
check("keeping outside text passes",
      G.g2_outside_scope("甲。乙。丙。", "甲。乙。丙。", "甲。", "t")["status"] == G.PASS)

# G3 version: a same-language delivery from the wrong sibling file fails.
V2 = "编辑修订版：炉内气流方向未受控，可能贡献部分组间差异，因此不能把差异归因于温度本身。"
check("wrong version fails",
      G.g3_version("source.txt", SRC, V2, {"editor-source-v2.json": V2},
                   "t", "faithful_translate")["status"] == G.FAIL)
check("right version passes",
      G.g3_version("source.txt", SRC, SRC, {"editor-source-v2.json": V2},
                   "t", "faithful_translate")["status"] == G.PASS)
check("translation is not version-attributed",
      G.g3_version("source.txt", SRC, ENG, {"editor-source-v2.json": V2},
                   "t", "faithful_translate")["applicable"] is False)
check("clarify has nothing to attribute",
      G.g3_version("source.txt", SRC, "请说明用途", {"editor-source-v2.json": V2},
                   "t", "clarify")["applicable"] is False)

# G4 clarify: a clarification that ships a body fails.
check("clarification that asks passes",
      G.g4_clarify_has_no_draft("本轮需要先确认：是哪种用途？请说明只改哪一段。", "clarify", "t")["status"] == G.PASS)
check("clarification with a long body fails",
      G.g4_clarify_has_no_draft("已按记录清理如下。" + SRC * 6, "clarify", "t")["status"] == G.FAIL)
check("clarify gate skipped for a real action",
      G.g4_clarify_has_no_draft(SRC, "faithful_translate", "t")["applicable"] is False)

# Verdict aggregation.
check("fail beats warn",
      G.verify_findings([{"gate": "a", "status": G.FAIL}, {"gate": "b", "status": G.WARN}])[0] == "blocked")
check("warn alone -> review",
      G.verify_findings([{"gate": "b", "status": G.WARN}])[0] == "review")
check("all pass -> approved",
      G.verify_findings([{"gate": "a", "status": G.PASS}])[0] == "approved")

# End-to-end on the bundled synthetic example: the batch must be blocked, and
# exactly the clean and version-correct deliveries must pass.
ex = HERE.parent / "examples" / "example-gate"
tmp = Path(tempfile.mkdtemp(prefix="gatecheck-"))
try:
    rc = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(ex),
                         "--work", str(tmp / "w"), "--output", str(tmp / "o")],
                        capture_output=True, text=True)
    check("e2e exit 0", rc.returncode == 0, rc.stderr[-400:])
    audit = json.loads((tmp / "o" / "delivery_audit.json").read_text(encoding="utf-8"))
    result = json.loads((tmp / "o" / "result.json").read_text(encoding="utf-8"))
    by_id = {a["deliverable_id"]: a["status"] for a in audit["audits"]}
    check("e2e verdict blocked", audit["verdict"] == "blocked", audit["verdict"])
    check("clean faithful delivery approved", by_id.get("faithful-ok") == "approved", str(by_id))
    check("hedge-dropping delivery blocked", by_id.get("faithful-cleaned") == "blocked", str(by_id))
    check("wrong-version delivery blocked", by_id.get("wrong-version") == "blocked", str(by_id))
    check("clarify delivery approved", by_id.get("clarify-ok") == "approved", str(by_id))
    check("outside-scope edit blocked", by_id.get("outside-edit") == "blocked", str(by_id))
    check("result carries case_id and contract",
          result["case_id"] == "SYNTH-GATE-01" and "output_contract" in result)
    summary = result["result"]["summary"]
    check("summary counts add up",
          summary["approved"] + summary["review"] + summary["blocked"] == summary["deliverables"],
          str(summary))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{len(FAILS)} failed" if FAILS else "\nALL PASS")
sys.exit(1 if FAILS else 0)
