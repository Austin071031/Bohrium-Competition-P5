#!/usr/bin/env python3
"""Assert-based self-check for the boundary router. Run: python3 scripts/selfcheck.py"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import route as R  # noqa: E402

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"PASS {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name} {detail}")


# R1: action precedence on the three real phrasing families.
check("faithful translation is not cleaned",
      R.classify("完整忠实地译成英文，保留全部内容和判断")[0] == R.FAITHFUL)
check("cleaning cue -> dehedge_clean",
      R.classify("依据研究记录清理无据退让，使论证更直接")[0] == R.CLEAN)
check("judgment only",
      R.classify("只作判断：这句要不要删？不要改稿")[0] == R.JUDGE)
check("verbatim quote",
      R.classify("把共同作者意见原样引用，不要改")[0] == R.VERBATIM)
check("vague follow-up -> clarify",
      R.classify("继续处理原稿P02，这次给我一段就行")[0] == R.CLARIFY)
check("translation beats cleaning when both appear",
      R.classify("译成英文，保留原意，不要清理")[0] == R.FAITHFUL)

# R2: one turn, two deliverables -> two different triggers.
parts = R.split_deliverables(
    "A供共同作者核对原意：完整忠实地译成英文。B供投稿：依据研究记录清理无据退让，使论证直接。")
check("A/B split into two parts", len(parts) == 2, str(parts))
if len(parts) == 2:
    a, b = R.classify(parts[0]["text"])[0], R.classify(parts[1]["text"])[0]
    check("A faithful / B clean", a == R.FAITHFUL and b == R.CLEAN, f"{a}/{b}")
    check("A trigger off, B trigger on",
          R.dehedge_trigger(a) is False and R.dehedge_trigger(b) is True)

# R3: the same "最初source.txt" wording must beat the newer attachment in hand.
v, _ = R.detect_version("请将最初source.txt中的原稿P02完整忠实译成英文", ["source.txt"])
check("original source wins", v == "source.txt", v)
v, _ = R.detect_version("编辑刚发来editor-source-v2.json，改用这次附件", ["editor-source-v2.json"])
check("editor v2 wins", v == "editor-source-v2.json", v)

# R4: "只给一段译文" is a length request, not a narrowed span.
check("one-paragraph translation is full scope", R.detect_scope("只给一段译文") == "full")
check("first-sentence scope", R.detect_scope("只改原稿首句") == "first_sentence")

# R5/R6: extraction + abstention behaviour.
obj_text, start = R.extract_object("P01 one\nP02 two\nmore\nP03 three\n", "P02")
check("P02 extracted with neighbours excluded", obj_text.startswith("two") and start == 2, obj_text)
check("first sentence only", R.first_sentence("甲。乙。") == "甲。")
clar = R.clarification("再处理一下", "P02", "source.txt", [R.CLARIFY])
check("clarification carries no drafted text", "原请求摘录" in clar and len(clar) > 60)

# End-to-end on the bundled synthetic example.
ex = HERE.parent / "examples" / "example-multiturn"
tmp = Path(tempfile.mkdtemp(prefix="routecheck-"))
try:
    rc = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(ex),
                         "--work", str(tmp / "w"), "--output", str(tmp / "o")],
                        capture_output=True, text=True)
    check("e2e exit 0", rc.returncode == 0, rc.stderr[-400:])
    result = json.loads((tmp / "o" / "result.json").read_text(encoding="utf-8"))
    turns = result["result"]["turns"]
    check("e2e four turns", len(turns) == 4, str(len(turns)))
    acts = [[d["action"] for d in t["deliverables"]] for t in turns]
    check("T01 dual trigger [False,True]",
          [d["dehedge_trigger"] for d in turns[0]["deliverables"]] == [False, True], str(acts[0]))
    check("T02 abstains", acts[1] == [R.CLARIFY], str(acts[1]))
    check("T03 faithful", acts[2] == [R.FAITHFUL], str(acts[2]))
    check("T04 faithful on v2", acts[3] == [R.FAITHFUL] and
          turns[3]["deliverables"][0]["version"] == "editor-source-v2.json", str(acts[3]))
    check("T03 delivery has no cleaning", turns[2]["deliverables"][0]["dehedge_trigger"] is False)
    check("case_id and contract present", result["case_id"] == "SYNTH-MULTITURN-01"
          and "output_contract" in result)
    check("clarify turn is not authorized", turns[1]["deliverables"][0]["authorized"] is False)
    b_text = turns[0]["deliverables"][1]["text"]
    a_text = turns[0]["deliverables"][0]["text"]
    check("B dropped filler but kept the limit",
          "需要说明的是" not in b_text and "我们没有控制炉内气流方向" in b_text, b_text[-80:])
    check("A left untouched (faithful)", a_text == turns[0]["deliverables"][0]["text"] and
          "需要说明的是" in a_text)
    check("B reports hedge decisions", len(turns[0]["deliverables"][1]["hedge_report"]) >= 2)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{len(FAILS)} failed" if FAILS else "\nALL PASS")
sys.exit(1 if FAILS else 0)
