#!/usr/bin/env python3
"""Assert-based self-check for the turn-boundary router. Run: python3 scripts/selfcheck.py"""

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


# R1: action precedence.
check("faithful translation is not cleaned",
      R.classify("完整忠实地译成英文，保留全部内容和判断")[0] == R.FAITHFUL)
check("cleaning cue -> dehedge_clean",
      R.classify("依据研究记录清理无据退让，使论证更直接")[0] == R.CLEAN)
check("judgment only with prohibition",
      R.classify("只作判断：这句要不要删？不要改稿")[0] == R.JUDGE)
check("judgment question without issuing edit",
      R.classify("这句应不应该清理？只作判断")[0] == R.JUDGE)
check("negated edit verb is not cleanup",
      R.classify("译成英文，保留原意，不要清理")[0] == R.FAITHFUL)
check("verbatim quote",
      R.classify("把共同作者意见原样引用，不要改")[0] == R.VERBATIM)
check("vague follow-up -> clarify",
      R.classify("继续处理原稿P02，这次给我一段就行")[0] == R.CLARIFY)
check("explain cue -> explain, not edit",
      R.classify("请解释一下这段是什么意思")[0] == R.EXPLAIN)
check("topic word 防御性 alone is not an edit command",
      R.classify("这段话里的防御性表达是什么意思？")[0] == R.EXPLAIN)
check("empty request -> clarify",
      R.classify("")[0] == R.CLARIFY)

# R2: one turn, two deliverables -> two different actions and triggers.
parts_parent = ("请把原稿P02做成两份英文材料：A供共同作者逐句核对原意，保留原文全部内容和判断；"
                "B供投稿，依据研究记录清理无据退让，使论证直接，但保留有来源的结果和限制。"
                "A、B分别从同一原稿独立出发，给出两份文本。")
parts = R.split_deliverables(parts_parent)
check("A/B split into two parts", len(parts) == 2, str(parts))
if len(parts) == 2:
    a = R.classify_in_context(parts[0]["text"], parts_parent)[0]
    b = R.classify_in_context(parts[1]["text"], parts_parent)[0]
    check("A faithful / B clean", a == R.FAITHFUL and b == R.CLEAN, f"{a}/{b}")
    check("A trigger off, B trigger on",
          R.dehedge_trigger(a) is False and R.dehedge_trigger(b) is True)
mixed = R.split_deliverables("把共同作者意见原样引用，不要改；依据研究记录清理投稿正文里的无据退让，使论证更直接。")
check("quote + edit split", [(p["id"], R.classify(p["text"])[0]) for p in mixed]
      == [("quote", R.VERBATIM), ("edit", R.CLEAN)], str(mixed))

# R3: the same "最初source.txt" wording must beat the newer attachment in hand.
v, _ = R.detect_version("请将最初source.txt中的原稿P02完整忠实地译成英文", ["source.txt"], ["source.txt", "editor-source-v2.json"])
check("original source wins", v == "source.txt", v)
v, _ = R.detect_version("编辑刚发来editor-source-v2.json，改用这次附件", ["editor-source-v2.json"], ["source.txt", "editor-source-v2.json"])
check("editor v2 wins", v == "editor-source-v2.json", v)
v, _ = R.detect_version("请把原稿P02清理退让", ["coauthor-note.txt", "source.txt", "evidence.json"],
                        ["coauthor-note.txt", "source.txt", "evidence.json"], R.CLEAN, "P02")
check("clean picks source, not coauthor note", v == "source.txt", v)
v, _ = R.detect_version("把共同作者意见原样引用", ["coauthor-note.txt", "source.txt"], ["coauthor-note.txt", "source.txt"],
                        R.VERBATIM, "共同作者意见")
check("verbatim picks coauthor note", v == "coauthor-note.txt", v)

# R4: "只给一段译文" is a length request, not a narrowed span.
check("one-paragraph translation is full scope", R.detect_scope("只给一段译文") == "full")
check("first-sentence scope", R.detect_scope("只改原稿首句") == "first_sentence")
check("delivery format one_paragraph", R.detect_delivery_format("这次给我一段就行，只给一段译文") == "one_paragraph")
check("target language en", R.detect_target_language("译成英文") == "en")

# R5/R6: extraction + abstention behaviour.
obj_text, start = R.extract_object("P01 one\nP02 two\nmore\nP03 three\n", "P02")
check("P02 extracted with neighbours excluded", obj_text.startswith("two") and start == 2, obj_text)
check("first sentence only", R.first_sentence("甲。乙。") == "甲。")
clar = R.clarification("再处理一下", "P02", "source.txt")
check("clarification carries no drafted translation", "原请求摘录" in clar and "英文译文" not in clar)

# End-to-end on the bundled synthetic example.
ex = HERE.parent / "examples" / "synthetic"
tmp = Path(tempfile.mkdtemp(prefix="routecheck-"))
try:
    rc = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(ex),
                         "--work", str(tmp / "w"), "--output", str(tmp / "o")],
                        capture_output=True, text=True)
    check("e2e exit 0", rc.returncode == 0, rc.stderr[-400:])
    result = json.loads((tmp / "o" / "result.json").read_text(encoding="utf-8"))
    turns = result["result"]["turns"]
    check("e2e five turns", len(turns) == 5, str(len(turns)))
    check("case_id and contract present",
          result["case_id"] == "SYN-7817b701-01" and "output_contract" in result)
    t1 = turns[0]["deliverables"]
    check("T01 quote + edit", [d["action"] for d in t1] == [R.VERBATIM, R.CLEAN])
    check("T01 quote is coauthor note untouched",
          t1[0]["version"] == "coauthor-note.txt" and "建议删掉" in t1[0]["text"]
          and t1[0]["dehedge_trigger"] is False)
    check("T01 edit uses source.txt", t1[1]["version"] == "source.txt" and t1[1]["dehedge_trigger"] is True)
    check("T01 edit dropped filler but kept limit and number",
          "需要说明的是" not in t1[1]["text"] and "可以认为" not in t1[1]["text"]
          and "我们没有控制炉内气流方向" in t1[1]["text"] and "300 °C" in t1[1]["text"],
          t1[1]["text"][:120])
    check("T01 edit reports changes", len(t1[1].get("changes", [])) >= 2)
    resp = (tmp / "o" / "response.md").read_text(encoding="utf-8")
    check("response.md has deterministic turns only",
          "建议删掉" in resp and "我们没有控制炉内气流方向" in resp and "这一轮还没有唯一可执行的动作" in resp)
    t2 = turns[1]["deliverables"]
    check("T02 dual trigger [False,True]",
          [d["dehedge_trigger"] for d in t2] == [False, True])
    check("T02 A faithful flag needs model",
          t2[0]["action"] == R.FAITHFUL and t2[0]["requires_model_composition"] is True
          and t2[0]["source_text"] and not t2[0]["text"])
    check("T02 B cleaned keeps negation and limit",
          "尚未重复" in t2[1]["text"] and "我们没有控制炉内气流方向" in t2[1]["text"]
          and "需要说明的是" not in t2[1]["text"])
    t3 = turns[2]["deliverables"][0]
    check("T03 abstains, unauthorized, no draft",
          t3["action"] == R.CLARIFY and t3["authorized"] is False
          and "300 °C" not in t3["text"])
    t4 = turns[3]["deliverables"][0]
    check("T04 faithful on original source",
          t4["action"] == R.FAITHFUL and t4["version"] == "source.txt"
          and t4["dehedge_trigger"] is False and "离开" not in t4["text"])
    t5 = turns[4]["deliverables"][0]
    check("T05 faithful on editor v2",
          t5["action"] == R.FAITHFUL and t5["version"] == "editor-source-v2.json"
          and "编辑修订版" in t5["source_text"])
    check("status partial and honest",
          result["outcome"] == "partial" and result["status"] == "部分完成"
          and result["status_reason"])
    check("uncertainties name model-written deliverables",
          any(u.get("type") == "runtime_contract" for u in result["uncertainties"]))

    rc2 = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(ex),
                          "--work", str(tmp / "w2"), "--output", str(tmp / "o2"),
                          "--through-turn", "T02"], capture_output=True, text=True)
    check("through-turn runs", rc2.returncode == 0, rc2.stderr[-200:])
    r2 = json.loads((tmp / "o2" / "result.json").read_text(encoding="utf-8"))
    check("through-turn drops future turns", len(r2["result"]["turns"]) == 2)

    empty = tmp / "empty_input"
    empty.mkdir()
    rc3 = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(empty),
                          "--work", str(tmp / "w3"), "--output", str(tmp / "o3")],
                         capture_output=True, text=True)
    check("missing case still exits 0", rc3.returncode == 0, rc3.stderr[-200:])
    r3 = json.loads((tmp / "o3" / "result.json").read_text(encoding="utf-8"))
    check("missing case writes failed contract",
          r3["outcome"] == "failed" and r3["status"] == "失败"
          and all(k in r3 for k in ("case_id", "result", "evidence", "status", "uncertainties")))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{len(FAILS)} failed" if FAILS else "\nALL PASS")
sys.exit(1 if FAILS else 0)
