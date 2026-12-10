#!/usr/bin/env python3
"""Regression harness for the logic-and-argument audit skill.

It builds the shipped example in a temporary directory, runs the full chain,
injects one good batch, checks the gate, injects each negative fixture, tests
determinism, and exercises five degraded inputs. Exit code 0 means every
assertion passed. It writes only to a temporary directory.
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

# A clean RCT: every number is a genuinely different quantity. The scan must
# report zero conflicts here. Deliberately includes the exact shapes that fooled
# v2: a threshold (130 mmHg), a baseline (148), per-time-point effects (6, 5),
# a control-arm effect (3, 9), a serious-adverse-event substratum (4, 3), and a
# normal enrol-vs-analysed flow (320 vs 318).
FP_CLEAN_PAPER = """# Abstract

**Methods.** In this randomised controlled trial, 320 patients were enrolled and randomised.
**Results.** The intervention reduced systolic blood pressure by 8 mmHg versus 3 mmHg in controls (p=0.004). Adverse-event rate was 12% versus 9%. At 6 months, 64% achieved control versus 51%.
**Conclusions.** The intervention lowered blood pressure and was well tolerated.

# Methods

Eligible patients were randomised 1:1 to intervention or usual care. Target was <130 mmHg. Follow-up lasted 12 months.

# Results

A total of 318 patients were analysed. Mean baseline systolic pressure was 148 mmHg in both arms. At 3 months the difference was 6 mmHg; at 12 months it was 5 mmHg. Serious adverse events occurred in 4% and 3%.

# Discussion

These findings indicate the intervention reduces blood pressure.
"""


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
    tier = [q for q in qdoc.get("queue", []) if q.get("tier") == 1]
    abstract = claim_with(claims, "We proved that")
    causal = claim_with(claims, "intervention drives")
    promise = claim_with(claims, "We will test whether")
    q_abs = queue_for_linkage(qdoc.get("queue", []), "abstract_body")
    q_causal = queue_for_claim(qdoc.get("queue", []), causal["claim_id"])
    q_prom = queue_for_linkage(qdoc.get("queue", []), "promise_delivery")
    selected = {q_abs["queue_id"], q_causal["queue_id"], q_prom["queue_id"]}
    findings, clean = [], []
    specs = [
        (q_abs, "SEC-01", "linkage_break", "argument", abstract, "author_claim",
         "The abstract says the result is proved; the result section says only that the data suggest a possible reduction.",
         "把摘要“We proved”改为“The data suggest”"),
        (q_causal, "RSN-04", "causality_confusion", "argument", causal, "author_claim",
         "The design is a cross-sectional survey; a causal drive is not supported by this design.",
         "把“drives”改为“is associated with”"),
        (q_prom, "LNK-01", "linkage_break", "argument", promise, "author_claim",
         "The introduction promises a dose test; methods and results contain no dose grouping or dose analysis.",
         "补充分层剂量数据与剂量效应检验"),
    ]
    for q, rule, itype, cat, c, stance, basis, revision in specs:
        findings.append({
            "finding_id": "F-%03d" % (len(findings) + 1),
            "queue_id": q["queue_id"], "issue_type": itype, "category": cat,
            "rule_id": rule, "claim_id": c["claim_id"], "stance": stance,
            "locator": c["locator"], "quote": c["quote"],
            "counter_locator": None, "counter_quote": None, "counter_stance": None,
            "evidence_status": "present_insufficient", "severity": "major",
            "severity_basis": "主结论受影响=是；可修正=改一句表述；影响可复现=否",
            "revision": revision, "basis": basis, "counter_evidence_checked": True,
            "status": "confirmed", "confidence": "high",
            "recheck": "打开 %s，核对原文、设计与结论强度" % c["locator"],
            "case_id": read_json(work / "input_inventory.json", {}).get("case_id"),
        })
    for q in tier:
        if q["queue_id"] in selected:
            continue
        clean.append({"queue_id": q["queue_id"], "claim_id": q.get("claim_id"),
                      "category": q.get("category"), "locator": q.get("locator") or "paper.md:L1",
                      "basis": "已读被引行段；该句是范围说明或没有达到 finding 门槛。"})
    batch = {
        "batch_id": "B01",
        "case_id": read_json(work / "input_inventory.json", {}).get("case_id"),
        "queue_ids": [q["queue_id"] for q in tier],
        "findings": findings,
        "checked_clean": clean,
        "linkage": {
            "promises": [{"promise_id": "P-01", "state": "not_delivered",
                          "delivered_at": None}],
            "abstract_vs_body": "issue", "figure_table": "checked",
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


# v4 cross-discipline fixture: an experimental (non-biomedical) paper. The
# efficiency is 92% in the abstract and 88% in results — a real same-quantity
# conflict. The conversion rate (61%) is a different quantity and must not join
# that bucket. The design is a controlled experiment, not a clinical trial.
XD_PAPER = """# Abstract

The catalyst efficiency reaches 92 percent overall.

# Introduction

We will investigate the scaling law.

# Methods

This is a controlled experiment across three batches annealed at 350 K.

# Results

The catalyst efficiency was 88 percent at 350 K. The conversion rate rose to 61 percent.

# Discussion

Because efficiency rose, the annealing drives the improvement.
"""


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
    for n in ("paper.md",):
        (scanned / n).unlink()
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
    text = text.split("# 4. Discussion")[0] + "# References\n\n1. Example reference.\n"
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", help="run preparation and assertions on another case directory")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="logic-audit-selftest-"))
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
        for name in ("input_inventory.json", "claims.json", "promises.json",
                     "anchors.json", "requirements.json", "queue.json"):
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
        q = read_json(work / "queue.json", {})
        cats = {x["category"] for x in q["queue"] if x["tier"] == 1}
        assert_true(q["tier1"] >= 8, "tier1 too small")
        assert_true(cats == {"fact", "citation_support", "method", "statistics",
                             "argument", "norms"}, "six categories missing: %s" % cats)

        make_good_batch(inp, work)
        check(work, out, expect=0)
        finalize(inp, work, out)
        result = read_json(out / "result.json", {})
        assert_true(result.get("case_id") == "EXAMPLE-CASE-001", "case id")
        assert_true(len(result.get("findings", [])) == 3, "findings count")
        assert_true(not any(f.get("issue_type") == "contradiction"
                            for f in result.get("findings", [])), "trap contradiction")
        assert_true(set(result["coverage"]["categories"]) ==
                    {"fact", "citation_support", "method", "statistics", "argument", "norms"},
                    "six coverage keys")
        assert_true(set(result["coverage"]["linkage"]) ==
                    {"promise_delivery", "abstract_body", "figure_text", "cross_numbers"},
                    "four linkage keys")
        # v4 regression: a tier-2 scan hint sharing a linkage tag must not drag
        # that group to not_checked — tier-2 is a hint and is never adjudicated,
        # so only the tier-1 representative decides coverage. Without the fix
        # finalize counted the hint and reported a checked group as not_checked,
        # which failed the cross-section linkage dimension in the real A/B.
        qdoc2 = read_json(work / "queue.json", {})
        qdoc2["queue"].append({"queue_id": "Q-HINT", "tier": 2, "kind": "alignment",
                               "category": "fact", "rule_id": "NUM-01", "item": "hint",
                               "locator": "paper.md:L1", "line": None, "line_end": None,
                               "claim_id": None, "source": "number_conflict",
                               "requirement_id": None, "linkage": "cross_numbers",
                               "quote": "x"})
        write_json(work / "queue.json", qdoc2)
        finalize(inp, work, out)
        hint_result = read_json(out / "result.json", {})
        assert_true(hint_result["coverage"]["linkage"]["cross_numbers"] != "not_checked",
                    "tier-2 linkage hint must not force not_checked")
        assert_true("claim_alignment" in result["coverage"], "claim_alignment coverage")
        assert_true(bool((result.get("evidence") or {}).get("claim_alignment")),
                    "claim_alignment evidence")
        ca = result["evidence"]["claim_alignment"]
        assert_true(len(ca.get("author_claims") or []) > 0, "author_claims scanned")
        assert_true(ca.get("design") in {"rct", "cohort", "case_control", "cross_sectional",
                                         "observational", "in_vitro", "animal", "unknown"},
                    "design label")
        for k in ("review_report", "basis", "status"):
            assert_true(k in result, "contract key missing: " + k)
        rows = sum(1 for line in (out / "review_report.md").read_text(encoding="utf-8").splitlines()
                   if line.startswith("| F-"))
        assert_true(rows == len(result["findings"]), "report row count")

        # v3 false-positive gate: the deterministic scan must stay silent on a
        # paper that has no same-quantity conflict. v2 shipped without this test
        # and reported "4 mmHg effect vs 140 mmHg threshold" as a conflict.
        fp = tmp / "fp_clean"
        fp.mkdir()
        (fp / "paper.md").write_text(FP_CLEAN_PAPER, encoding="utf-8")
        write_json(fp / "case.json", {"case_id": "FP-CLEAN-001",
                                      "materials": ["paper.md"], "output_contract": {}})
        (fp / "task.md").write_text("Review logic and argument.\n", encoding="utf-8")
        fw = tmp / "w_fp"
        r = prepare(fp, fw)
        assert_true(r.returncode == 0, "fp prepare failed: " + r.stderr)
        fscan = read_json(fw / "consistency_scan.json", {})
        assert_true(not (fscan.get("number_conflicts") or []),
                    "clean paper produced number_conflicts: %r" %
                    (fscan.get("number_conflicts"),))
        fq = read_json(fw / "queue.json", {})["queue"]
        assert_true(not [x for x in fq if x["tier"] == 1 and x["kind"] == "alignment"],
                    "alignment must not occupy a tier-1 slot")
        print("fp gate: 0 conflicts, 0 tier-1 alignment")

        # v4 cross-discipline gate: the quantity key must work without the
        # biomedical vocabulary. The same paper must (a) fire the real 92 vs 88
        # catalyst-efficiency conflict across abstract/results, and (b) keep
        # "conversion rate 61%" out of that bucket. v3 bucketed every percent
        # into one `unspecified` key, so it could not tell these apart.
        xd = tmp / "xd"
        xd.mkdir()
        (xd / "paper.md").write_text(XD_PAPER, encoding="utf-8")
        write_json(xd / "case.json", {"case_id": "XD-001",
                                      "materials": ["paper.md"], "output_contract": {}})
        (xd / "task.md").write_text("Review logic and argument.\n", encoding="utf-8")
        r = prepare(xd, tmp / "w_xd")
        assert_true(r.returncode == 0, "xd prepare failed: " + r.stderr)
        xscan = read_json(tmp / "w_xd" / "consistency_scan.json", {})
        xconf = xscan.get("number_conflicts") or []
        assert_true(any(sorted(c["values"]) == ["88", "92"] for c in xconf),
                    "cross-discipline 92/88 conflict missed: %r" % (xconf,))
        assert_true(not any("61" in c["values"] for c in xconf),
                    "conversion rate wrongly merged into efficiency bucket: %r" % (xconf,))
        assert_true(xscan.get("design") == "controlled_experiment",
                    "experimental design not labelled: %r" % xscan.get("design"))
        print("xd gate: 92/88 caught, 61 separated, design=controlled_experiment")

        # v4 comparison tool: the base and skill results must be scored on the
        # five platform dimensions, and mismatched inputs must abort.
        import compare_runs as CR
        good = {"findings": [{"locator": "p.txt:L5", "quote": "q"}],
                "evidence": {"checked_clean": [], "claim_alignment": {"design": "rct"}},
                "coverage": {"categories": {c: "findings" for c in CR.SIX},
                             "linkage": {k: "pass" for k in CR.LINK}},
                "requirements": [{"state": "pass"}]}
        weak = {"findings": [{"locator": "p.txt:L5", "quote": "q"}],
                "evidence": {"checked_clean": []},
                "coverage": {"categories": {c: "not_checked" for c in CR.SIX},
                             "linkage": {k: "not_checked" for k in CR.LINK}},
                "requirements": [{"state": "not_checked"}]}
        docs = {"p.txt": ["x"] * 4 + ["q"] + ["x"] * 4}  # quote lands on L5
        gp, wp = CR.profile(good, docs), CR.profile(weak, docs)
        dims = CR.compare(wp, gp)
        assert_true(all(d["pass"] for d in dims), "skill arm should beat weak base")
        assert_true(gp["veracity"] == 1.0, "verified quote must give veracity 1.0")
        off = {"findings": [{"locator": "p.txt:L2", "quote": "q"}]}  # quote not on L2
        assert_true(CR.profile(off, docs)["veracity"] == 0.0,
                    "off-by-N quote must fail veracity")
        assert_true(CR.profile(weak)["items_to_review_by_hand"] == 0,
                    "line locator must not count as manual hunting")
        print("compare gate: dimensions scored, veracity and efficiency correct")

        negative_case(work, out, "quote", lambda b: b["findings"][0].__setitem__(
            "quote", b["findings"][0]["quote"].replace("proved", "ZZZ")),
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
        tx = tx.split("# 4. Discussion")[0]
        tx = re.sub(r"# References[\s\S]*$", "", tx)
        tx = re.sub(r"The absolute difference was 8 percentage points\.\s*$", "", tx)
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
        print("selftest: PASS")
        print("fixture: tier1=%d claims=%d findings=3 status=%s"
              % (q["tier1"], len(claims), result.get("status")))
        print("negative: quote, locator, stance, revision, counter, changes all rejected")
        print("degraded: " + ", ".join(deg))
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
