#!/usr/bin/env python3
"""Regression harness for the citation-and-fact audit skill.

It builds the shipped example in a temporary directory, runs the full chain,
injects one good batch, checks the gate, injects each negative fixture, tests
determinism, and exercises degraded inputs. Exit code 0 means every assertion
passed. It writes only to a temporary directory.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLE = ROOT / "examples" / "minimal"


def run(cmd, cwd=None):
    return subprocess.run([str(x) for x in cmd], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, timeout=120)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")


def assert_true(cond, msg):
    if not cond:
        raise AssertionError(msg)


def prepare(inp, work):
    return run([sys.executable, SCRIPTS / "prepare_case.py", "--input", inp,
                "--work", work])


def check(work, output, expect=0):
    r = run([sys.executable, SCRIPTS / "check_evidence.py", "--work", work,
             "--input", work.parent / "input", "--output", output, "--strict"])
    if expect == 0:
        assert_true(r.returncode == 0, "check should pass: %s\n%s" % (r.stdout, r.stderr))
    else:
        assert_true(r.returncode == 1, "check should fail: %s\n%s" % (r.stdout, r.stderr))
    return r


def finalize(inp, work, out):
    return run([sys.executable, SCRIPTS / "finalize_result.py", "--input", inp,
                "--work", work, "--output", out])


def claim_with(claims, needle):
    for c in claims:
        if needle in c.get("quote", ""):
            return c
    raise AssertionError("claim not found: " + needle)


def queue_for_claim(queue, claim_id, kind=None):
    for q in queue:
        if q.get("claim_id") == claim_id and (kind is None or q.get("kind") == kind):
            return q
    for q in queue:
        if q.get("claim_id") == claim_id:
            return q
    raise AssertionError("queue item not found for " + claim_id)


def queue_for_linkage(queue, linkage):
    for q in queue:
        if q.get("linkage") == linkage:
            return q
    raise AssertionError("linkage queue item not found: " + linkage)


def make_good_batch(inp, work):
    claims = read_json(work / "claims.json", {}).get("claims", [])
    qdoc = read_json(work / "queue.json", {})
    queue = qdoc.get("queue", [])
    tier = [q for q in queue if q.get("tier") == 1]
    case_id = read_json(work / "input_inventory.json", {}).get("case_id")
    promises = read_json(work / "promises.json", {}).get("promises", [])
    p_id = promises[0]["promise_id"] if promises else "P-01"

    src_line = next(i for i, line in enumerate(
        (work.parent / "input" / "paper.md").read_text(encoding="utf-8").splitlines(), 1)
        if "no significant change" in line)
    src_loc = "paper.md:L%d" % src_line

    cited = claim_with(claims, "Smith et al.")
    orphan = claim_with(claims, "Prior work has linked adherence")
    retract = claim_with(claims, "retracted for data errors")
    causal = claim_with(claims, "intervention drives")
    promise = claim_with(claims, "We will test whether")

    findings = [
        {  # cited source reports the opposite of the citing sentence
            "finding_id": "F-001", "issue_type": "citation_overreach",
            "category": "citation_support", "rule_id": "CIT-02",
            "claim_id": cited["claim_id"], "stance": "cited_view",
            "locator": cited["locator"], "quote": cited["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "contradictory", "severity": "major",
            "severity_basis": "主结论受影响=是，引用句把“降低复发”当作支持；可修正=改一句或换来源；影响可复现=否",
            "revision": '把 “reduces relapse” 改为 “reports no significant change in children”',
            "basis": "The in-input source abstract reports no significant change, while the citing sentence states a reduction.",
            "counter_evidence_checked": True, "status": "confirmed", "confidence": "high",
            "recheck": "打开 paper.md:L11 与 paper.md:L61，对照引用句与来源摘要",
            "citation": {
                "verdict": "partially_supported",
                "support_gap": "来源报告无显著变化，引用句写成降低",
                "source": {"work": "ref[3] Smith J. Example trial of relapse.",
                           "access": "in_input", "locator": src_loc,
                           "quote": "Reported no significant change in relapse among children (source abstract)."}}},
        {  # marker with no matching reference entry
            "finding_id": "F-002", "issue_type": "orphan_citation",
            "category": "citation_support", "rule_id": "CIT-03",
            "claim_id": orphan["claim_id"], "stance": "cited_view",
            "locator": orphan["locator"], "quote": orphan["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "absent", "severity": "minor",
            "severity_basis": "主结论受影响=否；可修正=改一处标记；影响可复现=否",
            "revision": '把 “[7][8]” 改为参考文献表里实际存在的编号',
            "basis": "The markers [7] and [8] have no matching entry in the reference list.",
            "counter_evidence_checked": True, "status": "confirmed", "confidence": "high",
            "recheck": "打开 paper.md:L13 与参考文献表核对该标记"},
        {  # cited analysis was retracted
            "finding_id": "F-003", "issue_type": "source_status",
            "category": "citation_support", "rule_id": "SRC-01",
            "claim_id": retract["claim_id"], "stance": "author_claim",
            "locator": retract["locator"], "quote": retract["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "contradictory", "severity": "major",
            "severity_basis": "主结论受影响=是，被引来源已撤稿；可修正=补替代来源或删句；影响可复现=否",
            "revision": '将该句改为“该分析已撤稿，不再作为依据”，并补一条未撤稿的替代来源',
            "basis": "The cited analysis was retracted for data errors and cannot support the claim.",
            "counter_evidence_checked": True, "status": "confirmed", "confidence": "high",
            "recheck": "打开 paper.md:L15，核对撤稿信号与被引来源",
            "citation": {"verdict": "undetermined",
                         "support_gap": "source_not_in_input：被引分析已撤稿，不再可判",
                         "source": {"work": "retracted analysis of one cited trial",
                                    "access": "not_in_input"}}},
        {  # causal verb on a cross-sectional design
            "finding_id": "F-004", "issue_type": "causality_confusion",
            "category": "argument", "rule_id": "RSN-04",
            "claim_id": causal["claim_id"], "stance": "author_claim",
            "locator": causal["locator"], "quote": causal["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "present_insufficient", "severity": "major",
            "severity_basis": "主结论受影响=是，因果句是讨论主张；可修正=改一句为关联；影响可复现=否",
            "revision": '把 “drives the observed difference” 改为 “is associated with the observed difference”',
            "basis": "The design is a cross-sectional survey; a causal drive is not supported by this design.",
            "counter_evidence_checked": True, "status": "confirmed", "confidence": "high",
            "recheck": "打开 paper.md:L47，核对照设计与因果动词"},
        {  # promised dose test never delivered
            "finding_id": "F-005", "issue_type": "linkage_break",
            "category": "argument", "rule_id": "LNK-01",
            "claim_id": promise["claim_id"], "stance": "author_claim",
            "locator": promise["locator"], "quote": promise["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "absent", "severity": "major",
            "severity_basis": "主结论受影响=是，剂量检验是研究问题承诺；可修正=补充剂量分析；影响可复现=是",
            "revision": "补充分层剂量数据与剂量效应检验",
            "basis": "The introduction promises a dose test; methods and results contain no dose grouping or dose analysis.",
            "counter_evidence_checked": True, "status": "confirmed", "confidence": "high",
            "recheck": "打开 paper.md:L17，检索方法与结果有无剂量分组"},
    ]
    used = set()
    for i, f in enumerate(findings):
        q = tier[i]
        f["queue_id"] = q["queue_id"]
        f["case_id"] = case_id
        used.add(q["queue_id"])

    clean = []
    for q in tier:
        if q["queue_id"] in used:
            continue
        clean.append({"queue_id": q["queue_id"], "claim_id": q.get("claim_id"),
                      "category": q.get("category"),
                      "locator": q.get("locator") or "paper.md:L5",
                      "basis": "已读被引行段；该句是范围说明或没有达到 finding 门槛。"})
    batch = {
        "batch_id": "B01",
        "case_id": case_id,
        "queue_ids": [q["queue_id"] for q in tier],
        "findings": findings,
        "checked_clean": clean,
        "linkage": {
            "promises": [{"promise_id": p_id, "state": "not_delivered",
                          "delivered_at": None}],
            "citation_support": "issue", "citation_binding": "issue",
            "cross_section_numbers": "issue",
        },
        "downgraded": [],
    }
    write_json(work / "findings" / "batch_01.json", batch)
    return batch


def negative_case(base_work, base_out, name, mutate, expect_code):
    work = base_work.parent / ("neg_" + name)
    shutil.copytree(base_work, work)
    batch_path = work / "findings" / "batch_01.json"
    batch = read_json(batch_path)
    mutate(batch)
    write_json(batch_path, batch)
    r = check(work, base_out, expect=1)
    assert_true(expect_code in (r.stdout + r.stderr),
               "expected %s in gate output, got: %s %s" % (expect_code, r.stdout, r.stderr))


def make_pdf(path):
    data = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\n"
            b"xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n"
            b"0000000058 00000 n \ntrailer<</Root 1 0 R/Size 3>>\nstartxref\n110\n%%EOF\n")
    path.write_bytes(data)


def degraded_cases(tmp):
    base = tmp / "degraded"
    base.mkdir()
    results = []

    scanned = base / "scanned"
    shutil.copytree(EXAMPLE, scanned)
    (scanned / "paper.md").unlink()
    make_pdf(scanned / "paper.pdf")
    work, out = base / "w_scan", base / "o_scan"
    prepare(scanned, work)
    finalize(scanned, work, out)
    r = read_json(out / "result.json", {})
    assert_true(r.get("status") == "failed", "scanned PDF should fail without text")
    results.append("scanned=failed")

    abstract = base / "abstract"
    abstract.mkdir()
    shutil.copy(EXAMPLE / "case.json", abstract / "case.json")
    shutil.copy(EXAMPLE / "task.md", abstract / "task.md")
    (abstract / "paper.md").write_text(
        "EXAMPLE — illustrative only, not an official case\n\n# Abstract\n\n"
        "Relapse is common. We proved that the intervention causes a 32% reduction (n = 128).\n",
        encoding="utf-8")
    work, out = base / "w_abs", base / "o_abs"
    prepare(abstract, work)
    finalize(abstract, work, out)
    r = read_json(out / "result.json", {})
    assert_true(r.get("status") == "partial", "abstract-only should be partial")
    results.append("abstract=partial")

    nodisc = base / "nodisc"
    shutil.copytree(EXAMPLE, nodisc)
    text = (nodisc / "paper.md").read_text(encoding="utf-8")
    text = text.split("# Discussion")[0] + "# References\n\n1. Example reference.\n"
    (nodisc / "paper.md").write_text(text, encoding="utf-8")
    work, out = base / "w_nd", base / "o_nd"
    prepare(nodisc, work)
    finalize(nodisc, work, out)
    r = read_json(out / "result.json", {})
    assert_true("discussion" in r["coverage"]["text_completeness"]["sections_missing"],
                "missing discussion should be recorded")
    results.append("nodisc=partial")

    nocontract = base / "nocontract"
    shutil.copytree(EXAMPLE, nocontract)
    case = read_json(nocontract / "case.json")
    case.pop("output_contract", None)
    write_json(nocontract / "case.json", case)
    work, out = base / "w_nc", base / "o_nc"
    prepare(nocontract, work)
    finalize(nocontract, work, out)
    r = read_json(out / "result.json", {})
    assert_true("output_contract" in r, "no-contract case still writes output_contract")
    results.append("nocontract=partial")
    return results


def interval_conflict_fixture(tmp):
    """The added capability: one estimate printed under two different intervals.

    A same-value scan sees the estimate twice and calls it a repeat; only
    aligning the estimate with its own interval exposes that the two places
    disagree. The negative half keeps a genuine repeat (same estimate, same
    interval) out of the report, so the check cannot pass by over-reporting.
    """
    base = tmp / "interval"
    base.mkdir()
    (base / "case.json").write_text(json.dumps({
        "case_id": "INT-001", "materials": ["m.md"],
        "output_contract": {"status": "s"}}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    (base / "task.md").write_text(
        "Review this manuscript. Check whether numbers agree across sections.\n",
        encoding="utf-8")
    # Abstract interval and table interval disagree for the same estimate; the
    # third line repeats one of them verbatim, which must NOT be a new conflict.
    (base / "m.md").write_text(
        "# Abstract\n\nThe total effect was 1.42 (1.20, 1.69) for the top group.\n\n"
        "# Results\n\nThe overall estimate was 1.42 (1.28, 1.58) in the pooled model.\n\n"
        "Table 1. Rate by group.\n\n| Group | OR | 95% CI |\n| A | 1.42 | 1.20, 1.69 |\n",
        encoding="utf-8")
    work = tmp / "w_int"
    r = prepare(base, work)
    assert_true(r.returncode == 0, "interval prepare failed: " + r.stderr)
    conf = read_json(work / "interval_conflicts.json", {}).get("conflicts", [])
    assert_true(len(conf) == 1, "expected one interval conflict, got %d" % len(conf))
    assert_true(abs(conf[0]["estimate"] - 1.42) < 1e-6,
                "wrong estimate flagged: %s" % conf[0].get("estimate"))
    assert_true(len({tuple(x) for x in conf[0]["intervals"]}) >= 2,
                "conflict needs two distinct intervals")
    q = read_json(work / "queue.json", {})
    assert_true(any(x["kind"] == "interval_conflict" for x in q["queue"]),
                "interval conflict not queued")
    # A true repeat with an identical interval is not a conflict.
    base2 = tmp / "interval_repeat"
    base2.mkdir()
    (base2 / "m2.md").write_text(
        "# Abstract\n\nThe odds ratio was 1.42 (1.20, 1.69).\n\n"
        "# Results\n\nThe odds ratio was 1.42 (1.20, 1.69).\n",
        encoding="utf-8")
    (base2 / "task.md").write_text(
        "Review this manuscript. Check whether numbers agree across sections.\n",
        encoding="utf-8")
    (base2 / "case.json").write_text(json.dumps({
        "case_id": "INT-002", "materials": ["m2.md"],
        "output_contract": {"status": "s"}}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    work2 = tmp / "w_int2"
    prepare(base2, work2)
    conf2 = read_json(work2 / "interval_conflicts.json", {}).get("conflicts", [])
    assert_true(not conf2, "identical intervals must not be a conflict: %s" % conf2)

    # A subgroup reuse of the same estimate is not a conflict with the pooled
    # estimate. Without the stratum key, 1.42 (1.35, 1.50) would be merged into
    # the abstract-vs-pooled pair and reported as a third place disagreeing.
    base3 = tmp / "interval_stratum"
    base3.mkdir()
    (base3 / "m3.md").write_text(
        "# Abstract\n\nThe total effect was 1.42 (1.20, 1.69).\n\n"
        "# Results\n\nTable 1. Whole cohort.\n\n"
        "Total effect 1.42 (1.28, 1.58) 1.60 (1.40, 1.83)\n\n"
        "Table 2. By hospital level.\n\n"
        "Total effect Primary-level 1.90 (1.70, 2.12) Secondary 1.42 (1.35, 1.50)\n",
        encoding="utf-8")
    (base3 / "task.md").write_text(
        "Review this manuscript. Check whether numbers agree across sections.\n",
        encoding="utf-8")
    (base3 / "case.json").write_text(json.dumps({
        "case_id": "INT-003", "materials": ["m3.md"],
        "output_contract": {"status": "s"}}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    work3 = tmp / "w_int3"
    prepare(base3, work3)
    conf3 = read_json(work3 / "interval_conflicts.json", {}).get("conflicts", [])
    pooled = [c for c in conf3 if abs(c["estimate"] - 1.42) < 1e-6]
    assert_true(len(pooled) == 1,
                "the subgroup reuse must not add a conflict: %s" % conf3)
    assert_true(pooled[0].get("stratum") == "overall",
                "pooled conflict mislabelled: %s" % pooled[0].get("stratum"))
    assert_true({(round(a, 3), round(b, 3)) for a, b in pooled[0]["intervals"]} ==
                {(1.20, 1.69), (1.28, 1.58)},
                "subgroup interval leaked into the pooled conflict: %s"
                % pooled[0]["intervals"])
    return "interval_conflict=ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", help="run preparation and assertions on another case directory")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="citation-audit-selftest-"))
    try:
        if args.case:
            inp = Path(args.case).resolve()
            work = tmp / "work"
            r = prepare(inp, work)
            assert_true(r.returncode == 0, "prepare failed: " + r.stderr)
            inv = read_json(work / "input_inventory.json", {})
            q = read_json(work / "queue.json", {})
            assert_true((q.get("tier1") or 0) > 0, "no tier-1 queue")
            print("case ok: tier1=%s claims=%s" % (q.get("tier1"),
                                                  inv.get("counts", {}).get("claims")))
            return 0

        inp = tmp / "input"
        shutil.copytree(EXAMPLE, inp)
        work, out = tmp / "work", tmp / "out"
        r = prepare(inp, work)
        assert_true(r.returncode == 0, "prepare failed: " + r.stderr)
        for name in ("input_inventory.json", "claims.json", "citations.json",
                     "promises.json", "anchors.json", "requirements.json", "queue.json"):
            assert_true((work / name).exists(), "missing " + name)
        inv = read_json(work / "input_inventory.json", {})
        assert_true(inv["text_completeness"]["truncated"] is False,
                    "clean fixture must not be truncated")
        claims = read_json(work / "claims.json", {})["claims"]
        hyp = claim_with(claims, "We hypothesized")
        ctl = claim_with(claims, "control group received")
        cit = claim_with(claims, "Smith et al.")
        assert_true(hyp["stance"] == "hypothesis", "hypothesis stance")
        assert_true(ctl["stance"] == "control_design", "control stance")
        assert_true(cit["stance"] == "cited_view", "cited stance")
        citdoc = read_json(work / "citations.json", {})
        assert_true(any(o["marker"] == "[7]" for o in citdoc["orphan_citations"]),
                    "orphan marker [7] not detected")
        assert_true(any(u["ref_id"] == "ref[1]" for u in citdoc["uncited_references"]),
                    "uncited ref[1] not detected")
        q = read_json(work / "queue.json", {})
        cats = {x["category"] for x in q["queue"] if x["tier"] == 1}
        assert_true(q["tier1"] >= 8, "tier1 too small")
        assert_true(cats == {"fact", "citation_support", "method", "statistics",
                             "argument", "norms"}, "six categories missing: %s" % cats)
        links = {x["linkage"] for x in q["queue"] if x["linkage"]}
        assert_true({"citation_support", "citation_binding", "promise_delivery",
                     "cross_numbers"} <= links, "citation linkage missing: %s" % links)

        make_good_batch(inp, work)
        # The scan must never hand a sentence its own line back as its source.
        ctx = read_json(work / "citation_contexts.json", {}).get("contexts", [])
        for c in ctx:
            assert_true(all(p["locator"] != c["citing_locator"]
                            for p in c.get("in_input_passages", [])),
                        "citing line used as its own source")
        absent = [a for a in read_json(work / "absence_scan.json", {})["elements"]
                  if a["state"] == "absent"]
        assert_true(not absent, "the fixture declares every element: %s"
                    % [a["element_id"] for a in absent])
        check(work, out, expect=0)
        finalize(inp, work, out)
        result = read_json(out / "result.json", {})
        assert_true(result.get("case_id") == "EXAMPLE-CASE-001", "case id")
        assert_true(len(result.get("findings", [])) == 5, "findings count")
        assert_true(not any(f.get("issue_type") == "contradiction"
                            for f in result.get("findings", [])), "trap contradiction")
        assert_true(set(result["coverage"]["categories"]) ==
                    {"fact", "citation_support", "method", "statistics", "argument", "norms"},
                    "six coverage keys")
        assert_true(set(result["coverage"]["linkage"]) ==
                    {"citation_support", "citation_binding", "promise_delivery",
                     "cross_numbers"}, "four linkage keys")
        for k in ("review_report", "basis", "status"):
            assert_true(k in result, "contract key missing: " + k)
        report = (out / "review_report.md").read_text(encoding="utf-8")
        head = report.split("## 引用判定")[0]
        rows = sum(1 for line in head.splitlines() if line.startswith("| F-"))
        assert_true(rows == len(result["findings"]), "report row count")

        negative_case(work, out, "quote", lambda b: b["findings"][0].__setitem__(
            "quote", b["findings"][0]["quote"].replace("reduces", "ZZZ")),
            "quote_unverified")
        negative_case(work, out, "locator", lambda b: b["findings"][0].__setitem__(
            "locator", "paper.md:§Discussion"), "locator_invalid")
        negative_case(work, out, "stance", lambda b: b["findings"][0].update({
            "issue_type": "contradiction", "counter_locator": ctl["locator"],
            "counter_quote": ctl["quote"], "counter_stance": "hypothesis"}),
            "stance_defense")
        negative_case(work, out, "revision", lambda b: b["findings"][0].__setitem__(
            "revision", "建议加强论证"), "revision_unexecutable")
        negative_case(work, out, "counter", lambda b: b["findings"][0].update({
            "counter_locator": "paper.md:L9999", "counter_quote": "not there"}),
            "counter_locator_invalid")
        negative_case(work, out, "citsource", lambda b: b["findings"][0]["citation"].update(
            {"verdict": "unsupported", "support_gap": "x",
             "source": {"work": "w", "access": "in_input", "locator": "paper.md:L2",
                        "quote": "not in the input"}}),
            "citation_source_quote_unverified")
        def claim_reported_absent(b):
            # Move a reported element from the clean list to a finding that claims
            # zero hits: the scan says otherwise, so the gate must reject it.
            moved = next(c for c in b["checked_clean"]
                         if c.get("queue_id") == "Q-014")
            b["checked_clean"] = [c for c in b["checked_clean"]
                                  if c.get("queue_id") != "Q-014"]
            b["findings"].append({
                **{k: "x" for k in ("finding_id", "issue_type", "rule_id", "stance",
                                    "severity", "revision", "basis", "severity_basis",
                                    "status", "confidence", "recheck", "locator",
                                    "quote", "category")},
                "finding_id": "F-ABS", "queue_id": "Q-014", "issue_type": "norms_issue",
                "category": "norms", "rule_id": "NRM-01", "stance": "author_claim",
                "severity": "minor", "locator": "paper.md:L21", "quote": moved["basis"],
                "basis": "x", "severity_basis": "主结论不受影响；可修正；不影响复现。",
                "revision": "补上声明句。", "recheck": "核对。", "status": "confirmed",
                "confidence": "high", "evidence_status": "absent",
                "counter_evidence_checked": True,
                "absence": {"verified": True, "hits": 0}})
        negative_case(work, out, "absence", claim_reported_absent,
                      "absence_false_claim")
        negative_case(work, out, "cleanabs", lambda b: b["checked_clean"].append(
            {"queue_id": "Q-014", "claim_id": None, "category": "norms",
             "locator": "paper.md:L21", "basis": "x"}), "queue_multi_result")

        snapshots = []
        for _ in range(3):
            finalize(inp, work, out)
            snapshots.append(((out / "result.json").read_bytes(),
                              (out / "review_report.md").read_bytes()))
        assert_true(snapshots[0] == snapshots[1] == snapshots[2],
                    "finalize outputs are not deterministic")

        bad_out = tmp / "badout"
        shutil.copytree(out, bad_out)
        bad = read_json(bad_out / "result.json")
        bad["changes"][0]["adjudicated"] += 1
        write_json(bad_out / "result.json", bad)
        rr = check(work, bad_out, expect=1)
        assert_true("changes_adjudicated_mismatch" in (rr.stdout + rr.stderr),
                    "changes mismatch not caught")

        # Missing manuscript -> failed result, still valid JSON.
        miss = tmp / "missing"
        shutil.copytree(EXAMPLE, miss)
        (miss / "paper.md").unlink()
        mw, mo = tmp / "mw", tmp / "mo"
        prepare(miss, mw)
        finalize(miss, mw, mo)
        mr = read_json(mo / "result.json", {})
        assert_true(mr.get("status") == "failed", "missing paper should fail")

        # Truncated variant: no discussion and a mid-sentence ending.
        trunc = tmp / "trunc"
        shutil.copytree(EXAMPLE, trunc)
        tx = (trunc / "paper.md").read_text(encoding="utf-8")
        tx = tx.split("# Discussion")[0]
        tx = re.sub(r"# References[\s\S]*$", "", tx)
        tx = re.sub(r"The absolute difference was 8 percentage points\.[\s\S]*$", "", tx)
        tx = re.sub(r"Relapse occurred in 32%[\s\S]*$", "Relapse occurred in 32% of the", tx)
        (trunc / "paper.md").write_text(tx.rstrip() + "\n", encoding="utf-8")
        tw, to = tmp / "tw", tmp / "to"
        prepare(trunc, tw)
        ti = read_json(tw / "input_inventory.json", {})
        assert_true(ti["text_completeness"]["truncated"] is True, "truncation not detected")
        finalize(trunc, tw, to)
        tr = read_json(to / "result.json", {})
        assert_true(tr.get("status") == "partial", "truncated should be partial")
        assert_true(tr["coverage"]["text_completeness"]["truncated"] is True,
                    "truncated flag in result")
        assert_true(any(x.get("reason") == "truncated"
                        for x in tr["coverage"]["not_checked"]),
                    "truncated reason missing")
        assert_true("全文" not in (to / "result.json").read_text(encoding="utf-8"),
                    "full-text phrase in truncated result")

        deg = degraded_cases(tmp)
        intc = interval_conflict_fixture(tmp)
        print("selftest: PASS")
        print("fixture: tier1=%d claims=%d findings=5 status=%s"
              % (q["tier1"], len(claims), result.get("status")))
        print("negative: quote, locator, stance, revision, counter, citation-source, changes all rejected")
        print("degraded: " + ", ".join(deg))
        print("added: " + intc)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        print("selftest: FAIL: " + str(e), file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print("selftest: ERROR: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        sys.exit(1)
