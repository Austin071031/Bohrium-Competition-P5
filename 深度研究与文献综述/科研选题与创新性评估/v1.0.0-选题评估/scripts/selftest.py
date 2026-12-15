#!/usr/bin/env python3
"""Self-test: one happy fixture plus five degradation fixtures.

Every fixture must leave a parseable result.json behind. The happy fixture must
cover all six required points with quote and locator veracity 1.0. Degradation
fixtures must report the failure honestly instead of crashing or inventing
evidence.

    python3 scripts/selftest.py            # prints PASS n/n, exit 0/1
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "run.py")

CASE = {
    "case_id": "fixture-minimal",
    "research_question": "Do transformer architectures outperform simple linear baselines for long-horizon time-series forecasting?",
    "output_contract": {
        "case_id": "case identifier",
        "decomposition": "structured sub-question tree",
        "retrieval_plan": "sources, expressions, order, stop conditions",
        "evidence_matrix": "source, locator, comparison fields",
        "conflicts": "opposing evidence with strength and scope",
        "synthesis": "conclusions tied to evidence",
        "research_gaps": "gaps with a retrieval basis",
        "uncertainty": "conflicts, bias, gaps, undetermined",
        "run_status": "status and limits",
    },
    "constraints": {"time_range": "2019-2023", "inclusion": "local material only"},
    "materials": ["materials/record.txt"],
}

TASK = """# Deep research task

Answer the research question from the local material only.
Deliver a decomposition, a retrieval plan, an evidence matrix with verbatim
quotes and locators, conflicts, a synthesis, research gaps and uncertainty.
Do not use the network. Do not invent literature.
"""

MATERIAL = """Title: Forecasting architecture comparison record
Year: 2022

The transformer architecture achieves state-of-the-art accuracy and outperforms the linear baseline by 12.5 percent on the benchmark.
However, a simple linear model outperforms the transformer, and the transformer fails on long horizons in the same benchmark.
The benchmark dataset contains 321 records collected between 2019 and 2023.
This limitation restricts generalization to unseen domains, so future work remains open.
The method uses an attention architecture with a linear layer for decomposition.
Evaluation uses MSE and MAE metrics on a held-out benchmark split.
The reported gain is not significant after correcting for multiple comparisons.
On the ETT dataset, our model reduces MSE by 12.5% compared with DLinear at horizon 336.
"""


def write_fixture(root, case=CASE, task=TASK, material=MATERIAL, name="case.json"):
    os.makedirs(os.path.join(root, "materials"), exist_ok=True)
    with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
        json.dump(case, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(root, "task.md"), "w", encoding="utf-8") as fh:
        fh.write(task)
    if material is not None:
        with open(os.path.join(root, "materials", "record.txt"), "w", encoding="utf-8") as fh:
            fh.write(material)
    return root


def call(input_dir, work, output, extra=None):
    cmd = [sys.executable, RUN, "--input", input_dir, "--work", work, "--output", output]
    cmd += extra or []
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    result = None
    rp = os.path.join(output, "result.json")
    if os.path.exists(rp):
        try:
            with open(rp, "r", encoding="utf-8") as fh:
                result = json.load(fh)
        except ValueError:
            result = None
    return proc, result


def main():
    tmp = tempfile.mkdtemp(prefix="deepresearch-selftest-")
    checks = []

    def check(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    try:
        # ---- 1. happy path -------------------------------------------------
        root = write_fixture(os.path.join(tmp, "happy", "input"))
        proc, res = call(root, os.path.join(tmp, "happy", "work"), os.path.join(tmp, "happy", "out"))
        happy_res = res
        check("happy: exit 0", proc.returncode == 0, proc.stderr[-300:])
        check("happy: result.json", res is not None)
        if res:
            six = res.get("six_point_coverage", {})
            check("happy: six points covered", all(v.get("covered") for v in six.values()),
                  json.dumps({k: v.get("covered") for k, v in six.items()}, ensure_ascii=False))
            qm = res.get("quality_metrics", {})
            check("happy: quote veracity 1.0", qm.get("quote_veracity") == 1.0, str(qm.get("quote_veracity")))
            check("happy: locator veracity 1.0", qm.get("locator_veracity") == 1.0, str(qm.get("locator_veracity")))
            check("happy: contract keys present",
                  all(k in res for k in CASE["output_contract"]), "")
            check("happy: case_id passthrough", res.get("case_id") == "fixture-minimal")
            check("happy: conflicts with two sides", qm.get("conflicts_with_two_sides", 0) >= 1)
            check("happy: back_link_rate 1.0", qm.get("back_link_rate") == 1.0, str(qm.get("back_link_rate")))
            for f in ("evidence_matrix.csv", "run_report.md"):
                check("happy: " + f, os.path.exists(os.path.join(tmp, "happy", "out", f)))

        # ---- 2. missing input dir -----------------------------------------
        proc, res = call(os.path.join(tmp, "nope"), os.path.join(tmp, "m", "w"), os.path.join(tmp, "m", "o"))
        check("missing-input: exit 0 (honest failure still lands)", proc.returncode == 0, str(proc.returncode))
        check("missing-input: result.json written", res is not None)
        if res:
            check("missing-input: status failed", (res.get("run_status") or {}).get("status") == "failed")

        # ---- 3. empty input dir -------------------------------------------
        empty = os.path.join(tmp, "empty", "input")
        os.makedirs(empty, exist_ok=True)
        proc, res = call(empty, os.path.join(tmp, "empty", "w"), os.path.join(tmp, "empty", "o"))
        check("empty-input: result.json written", res is not None)
        if res:
            check("empty-input: honest status",
                  (res.get("run_status") or {}).get("status") in ("failed", "partial"),
                  str((res.get("run_status") or {}).get("status")))

        # ---- 4. corrupt PDF -----------------------------------------------
        croot = write_fixture(os.path.join(tmp, "corrupt", "input"))
        with open(os.path.join(croot, "materials", "broken.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.4\nthis is not a real pdf\n%%EOF\n")
        proc, res = call(croot, os.path.join(tmp, "corrupt", "w"), os.path.join(tmp, "corrupt", "o"))
        check("corrupt-pdf: result.json written", res is not None)
        if res:
            unreadable = [s for s in res.get("sources", []) if not s.get("readable")]
            check("corrupt-pdf: unreadable source reported", any(
                s["rel"].endswith("broken.pdf") for s in unreadable))
            check("corrupt-pdf: partial status",
                  (res.get("run_status") or {}).get("status") == "partial",
                  str((res.get("run_status") or {}).get("status")))
            check("corrupt-pdf: still has evidence from the readable source",
                  len(res.get("evidence_matrix", [])) > 0)

        # ---- 5. no-overlap material ---------------------------------------
        nroot = write_fixture(os.path.join(tmp, "nooverlap", "input"),
                              material="Completely unrelated prose about marine biology and coral reefs.\n"
                                       "No architecture or benchmark discussion appears anywhere here.\n")
        proc, res = call(nroot, os.path.join(tmp, "nooverlap", "w"), os.path.join(tmp, "nooverlap", "o"))
        check("no-overlap: result.json written", res is not None)
        if res:
            check("no-overlap: no fabricated evidence",
                  len(res.get("evidence_matrix", [])) == 0 or all(
                      i.get("quote_veracity") for i in res.get("evidence_matrix", [])))
            check("no-overlap: gaps reported", len(res.get("research_gaps", [])) >= 1)

        # ---- 6. malformed judgements --------------------------------------
        jroot = write_fixture(os.path.join(tmp, "badjudge", "input"))
        jw = os.path.join(tmp, "badjudge", "w")
        call(jroot, jw, os.path.join(tmp, "badjudge", "o1"))
        os.makedirs(os.path.join(jw, "judgments"), exist_ok=True)
        with open(os.path.join(jw, "judgments", "SQ1.json"), "w", encoding="utf-8") as fh:
            fh.write("{ this is not json ")
        with open(os.path.join(jw, "judgments", "SQ2.json"), "w", encoding="utf-8") as fh:
            json.dump({"sub_question_id": "SQ2", "evidence": [
                {"source_id": "S01", "page": 1, "line": 3,
                 "quote": "a fabricated quote that is definitely not in the material at all",
                 "claim": "fabricated", "stance": "supports"}]}, fh)
        proc, res = call(jroot, jw, os.path.join(tmp, "badjudge", "o2"), extra=["--stage", "finalize"])
        check("bad-judge: exit 0", proc.returncode == 0)
        check("bad-judge: result.json written", res is not None)
        if res:
            check("bad-judge: fabricated quote rejected",
                  not any("fabricated" in (i.get("quote") or "") for i in res.get("evidence_matrix", [])))
            check("bad-judge: quote veracity still 1.0",
                  (res.get("quality_metrics") or {}).get("quote_veracity") == 1.0)
        check("bad-judge: degraded gracefully instead of crashing",
              res is not None and (res.get("run_status") or {}).get("status") in ("success", "partial"),
              str((res or {}).get("run_status")))

        # ---- 7. comparison fields declared by the case ---------------------
        cf_case = json.loads(json.dumps(CASE))
        cf_case["case_id"] = "fixture-comparison-fields"
        cf_case["comparison_fields"] = ["dataset", "horizon", "metric",
                                        "reported_value", "baseline", "direction"]
        cf_root = write_fixture(os.path.join(tmp, "cf", "input"), case=cf_case)
        cfw = os.path.join(tmp, "cf", "w")
        proc, res = call(cf_root, cfw, os.path.join(tmp, "cf", "o"))
        check("comparison-fields: exit 0", proc.returncode == 0, proc.stderr[-200:])
        if res:
            declared = cf_case["comparison_fields"]
            rows = res.get("evidence_matrix") or []
            check("comparison-fields: rows present", len(rows) > 0)
            check("comparison-fields: every row carries all declared keys",
                  all(set(declared).issubset(set((r.get("comparison_fields") or {}).keys()))
                      for r in rows))
            check("comparison-fields: at least one value derived",
                  any(any(v is not None for v in (r.get("comparison_fields") or {}).values())
                      for r in rows))
            literal_bad = []
            for r in rows:
                q = (r.get("quote") or "").lower().replace(" ", "")
                basis = r.get("comparison_fields_basis") or {}
                for k, v in (r.get("comparison_fields") or {}).items():
                    if v is None:
                        continue
                    phrase = str(basis.get(k) or v).replace(" ", "").lower()
                    if phrase not in q:
                        literal_bad.append((r.get("evidence_id"), k, v, phrase))
            check("comparison-fields: every non-null value (or its basis) appears in its own quote",
                  not literal_bad, str(literal_bad[:3]))
            check("comparison-fields: declared list echoed",
                  res.get("comparison_fields_declared") == declared)
            check("comparison-fields: inclusion + exclusion reason on every row",
                  all(r.get("inclusion_reason") and "exclusion_reason" in r for r in rows))
            scr = res.get("screening_decisions") or []
            check("comparison-fields: screening decisions with rule and reason",
                  bool(scr) and all(x.get("decision") and x.get("rule") and x.get("reason") for x in scr))
            rv = res.get("research_verdict") or {}
            check("comparison-fields: consolidated verdict present",
                  rv.get("kind") == "overall_verdict" and bool(rv.get("statement")))
            kinds = [c.get("kind") for c in (res.get("synthesis") or [])]
            check("comparison-fields: tallies labelled separately",
                  kinds.count("overall_verdict") == 1 and "sub_question_summary" in kinds)
            check("comparison-fields: undetermined list present",
                  isinstance((res.get("uncertainty") or {}).get("undetermined_items"), list))
            check("comparison-fields: run_status has a three-way breakdown",
                  set(("material_missing", "undetermined", "run_failure")).issubset(
                      set(((res.get("run_status") or {}).get("status_breakdown") or {}).keys())))

        # agent-supplied comparison fields must survive finalize
        os.makedirs(os.path.join(cfw, "judgments"), exist_ok=True)
        with open(os.path.join(cfw, "judgments", "SQ1.json"), "w", encoding="utf-8") as fh:
            json.dump({"sub_question_id": "SQ1", "evidence": [{
                "source_id": "S01", "page": 1, "line": 4,
                "quote": "On the ETT dataset, our model reduces MSE by 12.5% compared with DLinear at horizon 336.",
                "claim": "transformer beats the linear baseline on this benchmark",
                "stance": "supports", "confidence": "high", "scope": "this benchmark",
                "comparison_fields": {"dataset": "ETT", "metric": "MSE",
                                      "baseline": "Prophet"}}]}, fh)
        proc, res2 = call(cf_root, cfw, os.path.join(tmp, "cf", "o2"), extra=["--stage", "finalize"])
        check("comparison-fields: agent re-finalize exit 0", proc.returncode == 0)
        if res2:
            row = next((r for r in (res2.get("evidence_matrix") or [])
                        if (r.get("comparison_fields") or {}).get("dataset") == "ETT"), None)
            check("comparison-fields: agent-supplied value survives finalize", row is not None)
            if row:
                check("comparison-fields: agent value not overwritten by derivation",
                      (row.get("comparison_fields") or {}).get("metric") == "MSE")
                check("comparison-fields: unsupported agent value is nulled, not trusted",
                      (row.get("comparison_fields") or {}).get("baseline") is None
                      and (row.get("comparison_fields_rejected") or {}).get("baseline") == "Prophet",
                      str(row.get("comparison_fields_rejected")))

        # ---- 8. off-topic / empty retrieval --------------------------------
        for label, material in (
                ("off-topic-no-overlap",
                 "Completely unrelated prose about marine biology and coral reefs.\n"
                 "Reef bleaching depends on sea surface temperature and symbiont clades.\n"),
                ("off-topic-lexical-overlap",
                 "No architecture, benchmark or forecasting discussion appears here.\n")):
            oroot = write_fixture(os.path.join(tmp, "ot", label, "input"),
                                  case=cf_case, material=material)
            proc, res = call(oroot, os.path.join(tmp, "ot", label, "w"),
                             os.path.join(tmp, "ot", label, "o"))
            check(label + ": exit 0 (honest, no crash)", proc.returncode == 0, proc.stderr[-200:])
            check(label + ": result.json written", res is not None)
            if res:
                check(label + ": empty evidence matrix",
                      len(res.get("evidence_matrix") or []) == 0,
                      str(len(res.get("evidence_matrix") or [])))
                check(label + ": status partial not failed",
                      (res.get("run_status") or {}).get("status") == "partial",
                      str((res.get("run_status") or {}).get("status")))
                gaps = res.get("research_gaps") or []
                check(label + ": every sub-question reported as an evidence gap",
                      sum(1 for g in gaps if g.get("kind") == "evidence_gap") >=
                      len((res.get("decomposition") or {}).get("sub_questions") or []))
                items = (res.get("uncertainty") or {}).get("undetermined_items") or []
                check(label + ": undetermined items listed", len(items) > 0)
                bd = (res.get("run_status") or {}).get("status_breakdown") or {}
                check(label + ": undetermined stated separately in run_status",
                      len(bd.get("undetermined") or []) > 0)
                check(label + ": no fabricated quote",
                      all(r.get("quote_veracity") for r in (res.get("evidence_matrix") or [])))

        # ---- 9. determinism -------------------------------------------------
        r1 = os.path.join(tmp, "happy", "out")
        proc, res2 = call(root, os.path.join(tmp, "happy", "work2"), os.path.join(tmp, "happy", "out2"))
        if happy_res and res2:
            strip = lambda d: {k: v for k, v in d.items() if k not in ("generated_at", "reproducibility")}
            check("determinism: two runs agree outside timestamps",
                  json.dumps(strip(happy_res), sort_keys=True, ensure_ascii=False) ==
                  json.dumps(strip(res2), sort_keys=True, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        if not ok:
            print("FAIL %s %s" % (name, ("- " + detail) if detail else ""))
    print("selftest PASS %d/%d" % (passed, len(checks)))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
