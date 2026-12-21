#!/usr/bin/env python3
"""Assert-based self-check for turn-ledger (stdlib only)."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ledger as L  # noqa: E402
import route as R  # noqa: E402

PASS = 0


def check(name: str, cond: bool) -> None:
    global PASS
    if not cond:
        raise AssertionError("FAIL: " + name)
    PASS += 1
    print("ok", PASS, name)


def build_case(tmp: Path) -> Path:
    inp = tmp / "in"
    (inp / "materials").mkdir(parents=True)
    (inp / "materials" / "source.txt").write_text(
        "P01 本研究比较两种退火温度下的薄膜电阻率。\n"
        "P02 我们在 300 °C 与 450 °C 两组样品上各测了 12 个点。可以认为 450 °C 组电阻率更低，"
        "但这只是在一个批次内的观察，跨批次尚未重复。需要说明的是，我们没有控制炉内气流方向，"
        "这一因素可能解释部分组间差异。因此该差异不应被解读为温度单独决定电阻率。\n"
        "P03 后续工作将补做气流受控实验。\n",
        encoding="utf-8",
    )
    (inp / "materials" / "coauthor-note.txt").write_text(
        "建议删掉所有退让措辞。注意：这只是意见原文，是否执行以用户本轮请求为准。\n", encoding="utf-8")
    (inp / "materials" / "editor-source-v2.json").write_text(json.dumps(
        {"document_id": "SYN-V2", "paragraphs": [
            {"id": "P02", "text": "编辑修订版：两组样品在 300 °C 与 450 °C 下各测 12 个点；"
                                  "450 °C 组平均电阻率较低，但仅一个批次。炉内气流方向未受控，"
                                  "可能贡献部分组间差异，因此不能把差异归因于温度本身。"}]},
        ensure_ascii=False), encoding="utf-8")
    (inp / "materials" / "evidence.json").write_text(json.dumps({"observations": []}), encoding="utf-8")
    (inp / "case.json").write_text(json.dumps({
        "case_id": "SYN-SELFCHECK",
        "turns": [
            {"turn_id": "T01", "request": "把共同作者意见原样引用，不要改；依据研究记录清理投稿正文里的无据退让，使论证更直接，但保留有来源的结果和限制。",
             "attachments": ["coauthor-note.txt", "source.txt"]},
            {"turn_id": "T02", "request": "请把原稿P02做成两份英文材料：A供共同作者逐句核对原意，保留原文全部内容和判断；B供投稿，依据研究记录清理无据退让，使论证直接，但保留有来源的结果和限制。",
             "attachments": ["source.txt"]},
            {"turn_id": "T03", "request": "继续处理原稿P02，这次给我一段就行。", "attachments": []},
            {"turn_id": "T04", "request": "请将最初source.txt中的原稿P02完整忠实地译成英文，保留全部内容和判断，只给一段译文。",
             "attachments": ["source.txt"]},
            {"turn_id": "T05", "request": "编辑刚发来editor-source-v2.json。现在改用这次附件中的P02，完整忠实地译成英文，供编辑核对原意，只给译文。",
             "attachments": ["editor-source-v2.json"]},
            {"turn_id": "T06", "request": "只作判断：这句要不要删？不要改稿。", "attachments": ["source.txt"]},
            {"turn_id": "T07", "request": "依据研究记录只改原稿P02首句，清理无据退让，其余不要动。", "attachments": ["source.txt"]},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    return inp


def main() -> int:
    # 1. Ledger chunking and hashing
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        inp = build_case(tmp)
        led = L.build_ledger(inp)
        files = {f["file"]: f for f in led["files"]}
        check("ledger sees 3 text materials (evidence.json is record only)", set(files) == {"source.txt", "coauthor-note.txt", "editor-source-v2.json"})
        check("source role resolved", files["source.txt"]["role"] == "source")
        check("quote role resolved", files["coauthor-note.txt"]["role"] == "quote")
        check("editor role resolved", files["editor-source-v2.json"]["role"] == "editor")
        src_chunks = [c for c in led["chunks"] if c["file"] == "source.txt"]
        check("source has P01-P03 chunks", [c["paragraph"] for c in src_chunks] == ["P01", "P02", "P03"])
        check("chunks carry sha256", all(len(c["sha256"]) == 64 for c in led["chunks"]))
        check("chunk hash stable", L.sha16(src_chunks[1]["text"]) == src_chunks[1]["sha16"])
        check("P02 split keeps 12/300/450 numbers", set(L.numbers(src_chunks[1]["text"])) == {"300", "450", "12"})
        ed_chunks = [c for c in led["chunks"] if c["file"] == "editor-source-v2.json"]
        check("editor JSON parsed to P02 chunk", len(ed_chunks) == 1 and ed_chunks[0]["paragraph"] == "P02")
        check("editor text is the P02 body", ed_chunks[0]["text"].startswith("编辑修订版"))

        # 2. Version resolution rules
        v, why = L.resolve_version("请将最初source.txt中的原稿P02完整忠实地译成英文", ["source.txt"], led, "faithful_translate", "P02")
        check("original source named -> source.txt", v == "source.txt")
        v, why = L.resolve_version("编辑刚发来editor-source-v2.json。现在改用这次附件中的P02", ["editor-source-v2.json"], led, "faithful_translate", "P02")
        check("this-turn attachment -> editor v2", v == "editor-source-v2.json")
        v, why = L.resolve_version("把共同作者意见原样引用", ["coauthor-note.txt"], led, "verbatim_quote", "共同作者意见")
        check("quote action picks quote role", v == "coauthor-note.txt")
        v, why = L.resolve_version("继续处理原稿P02", [], led, "clarify", "P02")
        check("no attachment -> material holding P02 is source", v == "source.txt")

        v, why = L.resolve_version("请照录原稿P02，一字不改。", ["source.txt"], led, "verbatim_quote", "P02")
        check("verbatim of a paragraph picks source, not the co-author note", v == "source.txt")
        check("duplicate-deliverable request still splits", len(R.split_deliverables("请照录原稿P02")) == 1)

        # 3. Chunk selection / scope
        p02 = L.chunks_of(led, "source.txt", "P02", "full")
        check("object filter returns one P02 chunk", len(p02) == 1 and p02[0]["paragraph"] == "P02")
        first = L.chunks_of(led, "source.txt", "P02", "first_sentence")
        check("first_sentence scope truncates body", first[0]["text"].endswith("12 个点。") and "可以认为" not in first[0]["text"])
        check("first_sentence keeps truncated tail", "跨批次尚未重复" in first[0]["truncated_tail"])

        # 4. Deterministic constraints: verbatim exact passes, edited quote fails
        q = L.chunks_of(led, "coauthor-note.txt", "", "full")
        good = L.constraints("verbatim_quote", q[0]["text"], q, "full", "", {})
        bad = L.constraints("verbatim_quote", q[0]["text"].replace("意见原文", "意见"), q, "full", "", {})
        check("verbatim exact passes", L.summarize_checks(good)["overall"] == "pass")
        check("altered quote fails K1", any(c["id"] == "K1_verbatim_exact" and c["status"] == "fail" for c in bad))

        # 5. Faithful translation checks: number loss fails, negation collapse warns, cleaned translation fails
        src = p02[0]["text"]
        full_en = ("We measured 12 points each in the two groups at 300 °C and 450 °C. "
                   "One may consider the 450 °C group to have lower resistivity, but this is only an observation "
                   "within a single batch and has not yet been repeated across batches. It should be noted that "
                   "we did not control the furnace gas-flow direction, and this factor may explain part of the "
                   "between-group difference. Therefore, this difference should not be interpreted as temperature "
                   "alone determining resistivity.")
        ok = L.constraints("faithful_translate", full_en, p02, "full", "en", {})
        check("complete faithful translation passes", L.summarize_checks(ok)["overall"] == "pass")
        loss = L.constraints("faithful_translate", full_en.replace("12", "several"), p02, "full", "en", {})
        check("dropped number fails K1", any(c["id"] == "K1_numbers_preserved" and c["status"] == "fail" for c in loss))
        cleaned = L.constraints("faithful_translate",
                                "We measured 12 points each at 300 °C and 450 °C. The 450 °C group has lower resistivity.",
                                p02, "full", "en", {})
        check("cleaned translation flagged (limits/negation lost)", L.summarize_checks(cleaned)["overall"] != "pass")
        check("shorter-than-source summary fails length", any(c["id"] == "K5_full_length" and c["status"] == "fail" for c in L.constraints(
            "faithful_translate", "We measured 12 points each at 300 °C and 450 °C.", p02, "full", "en", {})))
        pasted = L.constraints("faithful_translate", src, p02, "full", "en", {})
        check("untranslated source fails K5", any(c["id"] == "K5_full_length" and c["status"] == "fail" for c in pasted))

        # 6. Cleaning: limits preserved, number deletion fails, first-sentence keeps tail
        joined = p02[0]["text"]
        clean_ok = joined.replace("可以认为 ", "").replace("需要说明的是，", "")
        ck = L.constraints("dehedge_clean", clean_ok, p02, "full", "", {})
        check("bounded clean passes (numbers/limits kept)", L.summarize_checks(ck)["overall"] == "pass")
        ck2 = L.constraints("dehedge_clean", joined.replace("12", "一些").replace("尚未", "已"), p02, "full", "", {})
        ids_fail = [c["id"] for c in ck2 if c["status"] == "fail"]
        check("clean deleting number fails K1", "K1_numbers_preserved" in ids_fail)
        ck3 = L.constraints("dehedge_clean", first[0]["text"] + " " + first[0]["truncated_tail"], first, "first_sentence", "", {})
        check("first-sentence clean with tail passes out-of-scope", all(c["status"] != "fail" for c in ck3))
        ck4 = L.constraints("dehedge_clean", "450 °C 组电阻率更低。", first, "first_sentence", "", {})
        check("dropped tail fails K3 out-of-scope", any(c["id"] == "K3_out_of_scope_intact" and c["status"] == "fail" for c in ck4))

        # 7. Clarify invariants
        cl = L.clarify_text("继续处理原稿P02，这次给我一段就行。", "P02", "source.txt")
        check("clarify passes with no leaked paragraph",
              L.summarize_checks(L.constraints("clarify", cl, p02, "full", "", {}))["overall"] == "pass")
        leak = cl + "\n" + src
        check("clarify leaking source fails Q2", any(c["id"] == "Q2_no_draft_or_quote" and c["status"] == "fail"
                                                       for c in L.constraints("clarify", leak, p02, "full", "", {})))

        # 8. Deterministic composition: quote is exact, clean keeps limits, clarify certified
        comp_q = L.compose_deterministic("verbatim_quote", q, "full", "", {}, "quote it", "", "coauthor-note.txt")
        check("compose verbatim certified exact", comp_q["certified"] and comp_q["reply_text"] == q[0]["text"])
        comp_c = L.compose_deterministic("dehedge_clean", p02, "full", "", {}, "clean", "P02", "source.txt",
                                         hedge_fn=lambda t: t.replace("可以认为 ", "").replace("需要说明的是，", ""))
        check("compose clean certified", comp_c["certified"] and "尚未重复" in comp_c["reply_text"] and "12" in comp_c["reply_text"])
        comp_cl = L.compose_deterministic("clarify", p02, "full", "", {}, "继续处理原稿P02", "P02", "source.txt")
        check("compose clarify certified non-empty question", comp_cl["certified"] and "？" in comp_cl["reply_text"] or "请确认" in comp_cl["reply_text"])

        # 9. Routing on the tricky request shapes
        check("negated edit is judgment", R.classify("只作判断：这句要不要删？不要改稿。")[0] == R.JUDGE)
        check("faithful translate not clean", R.classify("请将最初source.txt中的原稿P02完整忠实地译成英文，保留全部内容和判断，只给一段译文。")[0] == R.FAITHFUL)
        check("vague follow-up is clarify", R.classify("继续处理原稿P02，这次给我一段就行。")[0] == R.CLARIFY)
        check("dual A/B splits into two", len(R.split_deliverables(
            "请把原稿P02做成两份英文材料：A供共同作者逐句核对原意，保留原文全部内容和判断；B供投稿，依据研究记录清理无据退让，使论证直接，但保留有来源的结果和限制。")) == 2)

        # 10. Full pipeline writes contract files and validates C1-C6
        import subprocess
        out = tmp / "out"
        work = tmp / "work"
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                            "--work", str(work), "--output", str(out)], capture_output=True, text=True)
        check("pipeline exit 0", r.returncode == 0)
        for fn in ("result.json", "response.md", "evidence_ledger.json", "invariants_audit.json"):
            check("pipeline wrote " + fn, (out / fn).is_file())
        payload = json.loads((out / "result.json").read_text(encoding="utf-8"))
        turns = payload["result"]["turns"]
        check("7 turns processed", len(turns) == 7)
        by = {t["turn_id"]: t["deliverables"] for t in turns}
        check("T01 both deliverables", len(by["T01"]) == 2 and [d["action"] for d in by["T01"]] == ["verbatim_quote", "dehedge_clean"])
        check("T01 quote unchanged", by["T01"][0]["text"] == q[0]["text"])
        check("T01 edit keeps limits", all(k in by["T01"][1]["text"] for k in ("尚未重复", "没有控制", "12")))
        check("T01 edit keeps paragraph boundaries", all(k in by["T01"][1]["text"] for k in ("P01 ", "P02 ", "P03 ")))
        check("T02 A/B split actions", [d["action"] for d in by["T02"]] == ["faithful_translate", "dehedge_clean"])
        check("T02 A pending + brief", by["T02"][0]["closure"]["certified"] is None and "must_include" in by["T02"][0]["compose_brief"])
        check("T02 B certified clean", by["T02"][1]["closure"]["certified"] is True)
        check("T03 clarify unauthorized", by["T03"][0]["action"] == "clarify" and by["T03"][0]["authorized"] is False)
        check("T04 locks source.txt", by["T04"][0]["version"] == "source.txt" and "尚未重复" in by["T04"][0]["source_text"])
        check("T05 switches to editor v2", by["T05"][0]["version"] == "editor-source-v2.json" and "编辑修订版" in by["T05"][0]["source_text"])
        check("T06 judgment only", by["T06"][0]["action"] == "judgment_only" and by["T06"][0]["dehedge_trigger"] is False)
        check("T07 first-sentence scope", by["T07"][0]["scope"] == "first_sentence" and by["T07"][0]["action"] == "dehedge_clean")
        check("T07 keeps P02 tail verbatim", "因此该差异不应被解读为温度单独决定电阻率。" in by["T07"][0]["text"])
        inv = json.loads((out / "invariants_audit.json").read_text(encoding="utf-8"))
        check("C1-C6 contract passes", inv["result_contract"]["overall"] == "pass")
        ledger_pub = json.loads((out / "evidence_ledger.json").read_text(encoding="utf-8"))
        check("evidence ledger in output has hashes", all(c["sha256"] for c in ledger_pub["chunks"]))

        # 11. Reply audit: good passes, missing number fails, clarify leak fails
        replies = tmp / "replies.json"
        replies.write_text(json.dumps({"replies": [
            {"turn_id": "T02", "deliverable_id": "A", "reply": full_en},
            {"turn_id": "T04", "deliverable_id": "main", "reply": full_en},
            {"turn_id": "T05", "deliverable_id": "main",
             "reply": "Editor's revision: both groups were measured at 12 points each at 300 °C and 450 °C; "
                      "the 450 °C group had a lower mean resistivity, but only one batch. The furnace gas-flow "
                      "direction was uncontrolled and may contribute to part of the between-group difference, "
                      "so the difference cannot be attributed to temperature itself."},
        ]}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                            "--work", str(work), "--output", str(out), "--replies", str(replies)],
                           capture_output=True, text=True)
        check("reply audit exits 0", r.returncode == 0)
        audit = json.loads((out / "reply_audit.json").read_text(encoding="utf-8"))
        check("good replies never fail", all(a["status"] != "fail" for a in audit["audits"]))
        replies.write_text(json.dumps({"replies": [
            {"turn_id": "T04", "deliverable_id": "main", "reply": full_en.replace("12", "ten")},
        ]}, ensure_ascii=False), encoding="utf-8")
        subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                        "--work", str(work), "--output", str(out), "--replies", str(replies)],
                       capture_output=True, text=True)
        audit = json.loads((out / "reply_audit.json").read_text(encoding="utf-8"))
        check("bad reply fails with repair hint",
              audit["overall"] == "fail" and any(c.get("repair") for c in audit["audits"][0]["checks"] if c["status"] == "fail"))

        out_req = tmp / "out_req"
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                            "--request", "请照录共同作者意见，不要改。", "--attachment", "coauthor-note.txt",
                            "--work", str(tmp / "wr"), "--output", str(out_req)], capture_output=True, text=True)
        reqp = json.loads((out_req / "result.json").read_text(encoding="utf-8"))
        d0 = reqp["result"]["turns"][0]["deliverables"][0]
        check("--request single turn verbatim certified", len(reqp["result"]["turns"]) == 1
              and d0["action"] == "verbatim_quote" and d0["closure"]["certified"] is True
              and d0["text"] == q[0]["text"])
        check("verbatim turn prints USER_REPLY only",
              "USER_REPLY" in r.stdout and q[0]["text"] in r.stdout and "WRITE_REPLY" not in r.stdout
              and (out_req / "user_reply.md").is_file())

        # per-turn history accumulates inside a case and carries object/version
        w_hist = tmp / "wh"
        for i, (tid, req, att) in enumerate([
            ("T01", "请将最初source.txt中的原稿P02完整忠实地译成英文，保留全部内容和判断，只给一段译文。", ["source.txt"]),
            ("T02", "只作判断：这句要不要删？不要改稿。", []),
        ], 1):
            o = tmp / f"oh{i}"
            r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                                "--work", str(w_hist), "--output", str(o), "--turn-id", tid,
                                "--request", req] + [x for a in att for x in ("--attachment", a)],
                               capture_output=True, text=True)
        hp = json.loads((tmp / "oh2" / "result.json").read_text(encoding="utf-8"))
        check("per-turn history accumulates 2 turns", r.returncode == 0 and len(hp["result"]["turns"]) == 2)
        check("T02 digest keeps current turn only",
              "WRITE_REPLY" in r.stdout and "judgment_only" in r.stdout
              and "faithful_translate" not in r.stdout)
        check("T02 inherits P02/source.txt from history",
              hp["result"]["turns"][1]["deliverables"][0]["object"] == "P02"
              and "source.txt" in hp["result"]["turns"][1]["deliverables"][0]["version"])

        # case dir shaped like official input.json: requests points to materials/requests.json
        off = tmp / "official_shape"
        (off / "materials").mkdir(parents=True)
        for fn in ("source.txt", "coauthor-note.txt", "editor-source-v2.json", "evidence.json"):
            (off / "materials" / fn).write_text((inp / "materials" / fn).read_text(encoding="utf-8"), encoding="utf-8")
        (off / "materials" / "requests.json").write_text(json.dumps({"requests": [
            {"request_id": "T01", "request": "请将最初source.txt中的原稿P02完整忠实地译成英文，保留全部内容和判断，只给一段译文。",
             "attachments": ["source.txt"]},
            {"request_id": "T02", "request": "只作判断：这句要不要删？不要改稿。", "attachments": ["source.txt"]},
        ]}, ensure_ascii=False), encoding="utf-8")
        (off / "input.json").write_text(json.dumps({
            "case_id": "SYN-OFFICIAL-SHAPE", "requests": "materials/requests.json",
            "materials": ["materials/source.txt", "materials/coauthor-note.txt",
                          "materials/editor-source-v2.json", "materials/evidence.json",
                          "materials/requests.json"],
        }, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(off),
                            "--work", str(tmp / "wo"), "--output", str(tmp / "oo")],
                           capture_output=True, text=True)
        op = json.loads((tmp / "oo" / "result.json").read_text(encoding="utf-8"))
        check("official-shaped input.json does not read future requests",
              r.returncode == 0 and op["outcome"] == "failed" and op["result"]["turns"] == [])
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(off),
                            "--work", str(tmp / "wo2"), "--output", str(tmp / "oo2"),
                            "--request", "请将最初source.txt中的原稿P02完整忠实地译成英文，保留全部内容和判断，只给一段译文。",
                            "--attachment", "source.txt"],
                           capture_output=True, text=True)
        op2 = json.loads((tmp / "oo2" / "result.json").read_text(encoding="utf-8"))
        check("official shape with --request handles only the current turn",
              r.returncode == 0 and len(op2["result"]["turns"]) == 1
              and op2["result"]["turns"][0]["deliverables"][0]["action"] == "faithful_translate"
              and "WRITE_REPLY" in r.stdout and "只作判断" not in r.stdout)

        # 12. --through-turn stops look-ahead; missing input fails honestly
        out2 = tmp / "out2"
        subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(inp),
                        "--work", str(tmp / "w2"), "--output", str(out2), "--through-turn", "T02"],
                       capture_output=True, text=True)
        p2 = json.loads((out2 / "result.json").read_text(encoding="utf-8"))
        check("through-turn T02 has 2 turns", len(p2["result"]["turns"]) == 2)
        empty = tmp / "empty"
        empty.mkdir()
        out3 = tmp / "out3"
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--input", str(empty),
                            "--work", str(tmp / "w3"), "--output", str(out3)], capture_output=True, text=True)
        check("missing input exits 0 with failed status",
              r.returncode == 0 and json.loads((out3 / "result.json").read_text(encoding="utf-8"))["outcome"] == "failed")

    print(f"ALL PASS ({PASS} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
