#!/usr/bin/env python3
"""End-to-end self test.

Builds a fixture, runs the whole chain, and asserts the behaviour the gate and
the criterion depend on. Exits 0 only when every assertion holds.

Run: python3 scripts/selftest.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FAILS = []


def ok(cond, label):
    if cond:
        print("  PASS  " + label)
    else:
        FAILS.append(label)
        print("  FAIL  " + label)


def run(script, *args):
    r = subprocess.run([sys.executable, str(HERE / script)] + [str(a) for a in args],
                       capture_output=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or ""), (r.stderr or "")


def jload(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


PAPER = """# Adherence and relapse in early psychosis

## Abstract

Relapse fell by 3.2 percentage points and the result was significant.

## Methods

Adults were followed for 12 months. All participants received support; no
comparison group was enrolled. Adherence was split at the median of 72%.
Relapse was any admission. Groups were compared with two independent t tests.
The primary difference was estimated with a linear model.

## Results

Relapse was 21% in the high group and 38% in the low group. Relapse fell by
3.2 percentage points (95% CI 0.4 to 5.2; t(48) = 2.60, p = 0.048).
The proportion readmitted was 58% (34/62). Severity was compared with
chi-square (chi2(1) = 12.4, p = 0.000).

Table 1. Outcomes.

| Outcome | High | Low | Total |
| --- | --- | --- | --- |
| Relapse, n | 6 | 10 | 16 |
| Readmitted, n | 9 | 12 | 23 |

## Discussion

The difference proves that support reduces relapse, and it should generalise to
all adults with psychosis.
"""

CASE = {"case_id": "SELFTEST-001", "materials": ["paper.md"],
        "output_contract": {"review_report": "x", "basis": "y", "status": "z"}}

TASK = """# Task

- Review the study design and control group
- Check variable definitions and cut-points
- Check the statistical test against the data structure
- Check sample size and the analysed denominator
- Check effect size, confidence interval and exact p
"""


def fixture(tmp):
    inp = Path(tmp) / "input"
    inp.mkdir(parents=True)
    (inp / "paper.md").write_text(PAPER, encoding="utf-8")
    (inp / "case.json").write_text(json.dumps(CASE, ensure_ascii=False), encoding="utf-8")
    (inp / "task.md").write_text(TASK, encoding="utf-8")
    return inp


def main():
    tmp = tempfile.mkdtemp(prefix="msa_selftest_")
    print("selftest root: " + tmp)
    try:
        inp = fixture(tmp)
        work, out = Path(tmp) / "work", Path(tmp) / "out"

        print("[1] prepare")
        rc, so, se = run("prepare_case.py", "--input", inp, "--work", work)
        ok(rc == 0, "prepare exits 0")
        ok("NEXT ACTION" in so, "prepare prints NEXT ACTION")
        inv = jload(work / "input_inventory.json")
        ok(inv["case_id"] == "SELFTEST-001", "case_id carried")
        ok(inv["design_type"] in ("cohort", "unknown"), "design type inferred")
        q = jload(work / "queue.json")
        t1 = [x for x in q["queue"] if x["tier"] == 1]
        ok(len(t1) <= 40, "tier-1 capped at 40 (got %d)" % len(t1))
        facets = {x["facet"] for x in t1}
        ok(len(facets & {"design", "variables", "statistics", "sample_size",
                         "reporting"}) >= 4, "tier-1 covers at least 4 facets")

        print("[2] arithmetic")
        checks = jload(work / "stat_checks.json")["checks"]
        by_rule = {}
        for c in checks:
            by_rule.setdefault(c["rule"], []).append(c)
        ok(any(c["status"] == "inconsistent" for c in by_rule.get("S4", [])),
           "S4 flags the unreproducible t/p pair")
        s4 = [c for c in by_rule.get("S4", []) if c["status"] == "inconsistent"][0]
        ok(abs(s4["recomputed"] - 0.0124) < 0.004, "S4 recomputes p to ~0.012")
        ok(any(c["status"] == "inconsistent" for c in by_rule.get("S1", [])),
           "S1 flags 58% against 34/62")
        ok(any(c["status"] == "inconsistent" for c in by_rule.get("S10", [])),
           "S10 flags p = 0.000")
        ok(any(c["status"] == "inconsistent" for c in by_rule.get("S8", [])),
           "S8 flags the table row that does not sum")
        ok(not any(c["status"] == "inconsistent" and "Relapse, n" in (c.get("quote") or "")
                   for c in by_rule.get("S8", [])), "S8 leaves the correct row alone")

        print("[3] absence")
        ab = jload(work / "absence_scan.json")
        state = {e["element_id"]: e["state"] for e in ab["elements"]}
        ok(state.get("A1") == "absent", "A1 sample size absent")
        ok(state.get("A2") == "not_applicable", "A2 randomisation not applicable to a cohort")
        ok(state.get("A4") == "not_applicable", "A4 blinding not applicable")
        ok(state.get("A9") == "reported", "A9 exact p reported")
        ok(ab["design"] in ("cohort", "unknown"), "design recorded with the scan")

        print("[3b] cross-section reconciliation")
        conf = jload(work / "numeric_conflicts.json")["conflicts"]
        ok(any(c["quantity"] == "proportion" for c in conf),
           "same-quantity proportion conflict paired")
        inf_doc = jload(work / "inference_checks.json")
        rules = {c["rule"] for c in inf_doc["checks"]}
        ok("C5" in rules, "C5 median split detected")
        ok(inf_doc["n_reconciliation"]["n"] >= 1, "n reconciliation recorded")
        # direct unit checks for the checks the fixture text does not carry
        sys.path.insert(0, str(HERE))
        import prepare_case as pc
        c4 = pc.inference_consistency(
            [{"quote": "We compared the groups with independent t tests for "
                       "systolic pressure, diastolic pressure and heart rate.",
              "locator": "x.md:L3", "line": 3, "section": "methods"}], [], "cohort", "x")
        ok(any(c["rule"] == "C4" for c in c4), "C4 uncorrected pairwise tests detected")
        c1 = pc.inference_consistency(
            [{"quote": "The difference was significant (p = 0.62).",
              "locator": "x.md:L1", "line": 1, "section": "results"}], [], "cohort", "x")
        ok(any(c["rule"] == "C1" for c in c1), "C1 significance word vs p detected")
        c3 = pc.inference_consistency(
            [{"quote": "The exposure reduces the risk of relapse.",
              "locator": "x.md:L2", "line": 2, "section": "discussion"}],
            [], "cross_sectional", "x")
        ok(any(c["rule"] == "C3" for c in c3), "C3 causal verb vs design detected")
        # v4: citation integrity and argument strength reach the two review
        # categories the arithmetic/absence engines never touch.
        ca_md = pc.citation_argument_checks(
            [{"quote": "Prior work shows a clear effect [7].",
              "locator": "x.md:L5", "line": 5, "section": "introduction"},
             {"quote": "Shift work causes hypertension and generalises to all adults.",
              "locator": "x.md:L9", "line": 9, "section": "discussion"}],
            [{"line": 5, "page": 1, "text": "Prior work shows a clear effect [7]."},
             {"line": 9, "page": 1, "text": "Shift work causes hypertension and "
                                            "generalises to all adults."},
             {"line": 20, "page": 1, "text": "1. A. Example. J Fict. 2020."},
             {"line": 21, "page": 1, "text": "2. B. Example. J Fict. 2021."}],
            {"references": {"start_line": 20, "end_line": 21}},
            "cross_sectional", "x")
        ca = {c["rule"] for c in ca_md}
        ok("CIT-04" in ca, "CIT-04 dangling in-text citation detected")
        ok("CIT-05" in ca, "CIT-05 uncited reference list detected")
        ok("ARG-03" in ca, "ARG-03 overgeneralisation detected")
        ok("ARG-01" not in {c["rule"] for c in pc.citation_argument_checks(
            [{"quote": "We found no difference between groups.",
              "locator": "x.md:L2", "line": 2, "section": "results"}], [],
            {"references": {"start_line": 9, "end_line": 9}}, "cohort", "x")},
           "clean sentence yields no argument finding")

        print("[4] gate rejects bad findings")
        fdir = work / "findings"
        fdir.mkdir(parents=True, exist_ok=True)
        qids = [x["queue_id"] for x in t1[:2]]
        lines = (work / "text" / "paper.md.lines.json").read_text(encoding="utf-8")
        plines = json.loads(lines)["lines"]
        target = [r for r in plines if "p = 0.048" in r["text"]][0]
        p_loc = "paper.md:L%d" % target["line"]
        base = {
            "finding_id": "F-001", "queue_id": qids[0], "facet": "statistics",
            "category": "statistics", "rule_id": "REP-03", "defect_class": "error",
            "state": "issue", "severity": "minor", "locator": p_loc,
            "quote": target["text"].strip(),
            "impact": "主结论受影响=否；可修正=改一句；影响复现=是",
            "basis": "S4 inconsistent: t(48)=2.60 gives p=0.012, not 0.048",
            "revision": "将 p = 0.048 改为 p = 0.012，与 t(48) = 2.60 一致",
            "recheck": "打开 %s，用 t(48)=2.60 复算双侧 p" % p_loc,
            "confidence": "high", "counter_evidence_checked": True,
        }
        good = dict(base, recompute={"check": "S4", "status": "inconsistent",
                                     "reported": 0.048, "recomputed": 0.0124,
                                     "delta": 0.0356, "tolerance": 0.0005,
                                     "missing": None})
        clean = {"queue_id": qids[1], "locator": "paper.md:L22", "facet": "design",
                 "category": "method", "item": "design walked",
                 "basis": "single-arm cohort stated in methods"}
        batch = {"batch_id": "B01", "case_id": "SELFTEST-001", "queue_ids": qids,
                 "findings": [good], "checked_clean": [clean]}
        (fdir / "batch_01.json").write_text(json.dumps(batch, ensure_ascii=False),
                                            encoding="utf-8")
        rc, so, se = run("check_evidence.py", "--work", work, "--input", inp,
                         "--output", out, "--strict")
        ok(rc == 0, "gate accepts a correct batch (rc=%d) %s" % (rc, se.strip()[:200]))

        print("[5] finalize")
        rc, so, se = run("finalize_result.py", "--input", inp, "--work", work,
                         "--output", out)
        ok(rc == 0, "finalize exits 0")
        res = jload(out / "result.json")
        for k in ("case_id", "status", "requirements", "findings", "evidence",
                  "coverage", "changes", "limits", "output_contract",
                  "review_report", "basis"):
            ok(k in res, "result has " + k)
        ok(len(res["findings"]) == 1, "one finding merged")
        ok(res["evidence"]["recompute"], "recompute evidence carried")
        ok(res["evidence"]["absence"], "absence evidence carried")
        ok(set(res["coverage"]["facets"]) == {"design", "variables", "statistics",
                                              "sample_size", "reporting"},
           "five facets present")
        ok(all(c in res["coverage"]["categories"] for c in
               ("fact", "citation_support", "method", "statistics", "argument",
                "norms")), "six categories present")
        ok(res["status"] in ("partial", "success"), "status is honest")
        rep = (out / "audit_report.md").read_text(encoding="utf-8")
        rows = [ln for ln in rep.splitlines() if ln.startswith("| F-")]
        ok(len(rows) == len(res["findings"]), "report rows equal findings")

        first = (out / "result.json").read_bytes()
        run("finalize_result.py", "--input", inp, "--work", work, "--output", out)
        ok((out / "result.json").read_bytes() == first, "finalize is deterministic")

        print("[6] gate rejects each defect")
        mutations = [
            ("quote_unverified", dict(good, quote="Relapse fell by 9.9 points.")),
            ("locator_invalid", dict(good, locator="paper.md:L9999")),
            ("rule_unknown", dict(good, rule_id="XXX-99")),
            ("revision_unexecutable", dict(good, revision="加强论证")),
            ("severity_combo", dict(good, defect_class="suggestion", severity="major")),
            ("recompute_class", dict(good, recompute={"check": "S4",
                                                      "status": "indeterminate",
                                                      "missing": "df"})),
            ("missing_field", {k: v for k, v in good.items() if k != "impact"}),
        ]
        for code, mut in mutations:
            b = dict(batch, findings=[mut])
            (fdir / "batch_01.json").write_text(json.dumps(b, ensure_ascii=False),
                                                encoding="utf-8")
            rc, so, se = run("check_evidence.py", "--work", work, "--input", inp,
                             "--output", out, "--strict")
            ok(rc == 1 and code in so, "gate rejects %s" % code)

        print("[7] absence claims are defended")
        norms_bad = dict(base, finding_id="F-009", defect_class="norms",
                         severity="minor", rule_id="PWR-01",
                         locator="paper.md:L22",
                         quote="All participants received support; no",
                         basis="样本量估算未报告",
                         revision="补充样本量估算依据与效应量来源",
                         recompute=None)
        b = dict(batch, findings=[norms_bad])
        (fdir / "batch_01.json").write_text(json.dumps(b, ensure_ascii=False),
                                            encoding="utf-8")
        rc, so, se = run("check_evidence.py", "--work", work, "--input", inp,
                         "--output", out, "--strict")
        ok(rc == 1 and ("absence_unproven" in so or "norms_needs_absence" in so),
           "gate rejects a norms finding with no absence block")

        print("[8] degenerate inputs still deliver")
        for name, paper, expect in (
                ("empty", "", "failed"),
                ("notrunc", None, None)):
            d = Path(tmp) / ("inp_" + name)
            shutil.copytree(inp, d)
            if paper is None:
                (d / "paper.md").write_text(PAPER * 40, encoding="utf-8")
            else:
                (d / "paper.md").write_text(paper, encoding="utf-8")
            w2, o2 = Path(tmp) / ("w_" + name), Path(tmp) / ("o_" + name)
            run("prepare_case.py", "--input", d, "--work", w2)
            rc, so, se = run("finalize_result.py", "--input", d, "--work", w2,
                             "--output", o2)
            ok(rc == 0 and (o2 / "result.json").exists(), name + ": result.json written")
            r2 = jload(o2 / "result.json")
            if expect:
                ok(r2["status"] == expect, name + ": status " + expect)
            ok(isinstance(r2["limits"], list), name + ": limits is a list")

        print("[9] no batch at all still writes a deliverable")
        w3, o3 = Path(tmp) / "w_nobatch", Path(tmp) / "o_nobatch"
        run("prepare_case.py", "--input", inp, "--work", w3)
        (w3 / "findings" / "batch_01.json").unlink(missing_ok=True)
        rc, so, se = run("finalize_result.py", "--input", inp, "--work", w3,
                         "--output", o3)
        r3 = jload(o3 / "result.json")
        ok(rc == 0 and r3["status"] == "partial", "zero-batch run is partial, not missing")
        ok(len(r3["coverage"]["not_checked"]) > 0, "unwalked items named in not_checked")
        ok(r3["evidence"]["recompute"], "arithmetic still present with zero batches")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("")
    if FAILS:
        print("SELFTEST FAILED: %d assertion(s)" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        return 1
    print("SELFTEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
