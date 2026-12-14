#!/usr/bin/env python3
"""Self-test: one happy fixture plus the degradation + protocol fixtures.

Every fixture must leave a parseable result.json behind. The happy fixture must
cover all six required points with quote and locator veracity 1.0 and a complete
review protocol. Degradation fixtures must report honestly instead of crashing or
inventing evidence.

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
PY = sys.executable

CASE = {
    "case_id": "fixture-slr",
    "research_question": "Do transformer architectures outperform simple linear baselines for long-horizon time-series forecasting?",
    "output_contract": {
        "case_id": "case identifier",
        "review_protocol": "search expressions + eligibility criteria",
        "screening": "two-round screening records with clause and reason",
        "appraisal": "quality appraisal per included study",
        "evidence_matrix": "source, locator, quote, screening reason",
        "conflicts": "opposing evidence with strength and scope",
        "synthesis": "conclusions tied to evidence",
        "research_gaps": "gaps with a retrieval basis",
        "uncertainty": "conflicts, bias, gaps, undetermined",
        "run_status": "status and limits",
    },
    "constraints": {"time_range": "2019-2025", "language": "en",
                    "inclusion": "local full-text sources only",
                    "exclusion": "no live databases"},
    "comparison_fields": ["dataset", "horizon", "metric", "reported_value", "baseline", "direction"],
    "materials": ["materials/record.txt", "materials/records.json"],
}

TASK = """# Systematic literature review task

Answer the research question from the local material only.
Deliver a review protocol with search expressions, eligibility criteria,
two-round screening records, a quality appraisal, an evidence matrix with
verbatim quotes and locators, conflicts, a synthesis, research gaps and
uncertainty. Do not use the network. Do not invent literature.
"""

RECORD = """Title: Forecasting architecture comparison record
Year: 2022

The transformer architecture achieves state-of-the-art accuracy and outperforms the linear baseline by 12.5 percent on the benchmark.
However, a simple linear model outperforms the transformer, and the transformer fails on long horizons in the same benchmark.
The benchmark dataset contains 321 records collected between 2019 and 2023.
This limitation restricts generalization to unseen domains, so future work remains open.
The method uses an attention architecture with a linear layer for decomposition.
Evaluation uses MSE and MAE metrics on a held-out benchmark split.
On the ETT dataset, our model reduces MSE by 12.5% compared with DLinear at horizon 336.
"""

RECORDS = {"records": [
    {"source_id": "S01", "file": "materials/record.txt",
     "title": "Forecasting architecture comparison record", "year": 2022},
]}


def write_fixture(root, case=CASE, task=TASK, record=RECORD, records=RECORDS, extra=None):
    os.makedirs(os.path.join(root, "materials"), exist_ok=True)
    with open(os.path.join(root, "case.json"), "w", encoding="utf-8") as fh:
        json.dump(case, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(root, "task.md"), "w", encoding="utf-8") as fh:
        fh.write(task)
    if record is not None:
        with open(os.path.join(root, "materials", "record.txt"), "w", encoding="utf-8") as fh:
            fh.write(record)
    if records is not None:
        with open(os.path.join(root, "materials", "records.json"), "w", encoding="utf-8") as fh:
            json.dump(records, fh, ensure_ascii=False)
    for name, blob in (extra or {}).items():
        with open(os.path.join(root, "materials", name), "wb") as fh:
            fh.write(blob)
    return root


def call(input_dir, work, output, extra=None):
    cmd = [PY, RUN, "--input", input_dir, "--work", work, "--output", output] + (extra or [])
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    res = None
    rp = os.path.join(output, "result.json")
    if os.path.exists(rp):
        try:
            with open(rp, "r", encoding="utf-8") as fh:
                res = json.load(fh)
        except ValueError:
            res = None
    return proc, res


def main():
    tmp = tempfile.mkdtemp(prefix="slr-selftest-")
    checks = []

    def check(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    try:
        # ---- 1. happy path ------------------------------------------------
        root = write_fixture(os.path.join(tmp, "happy", "input"))
        proc, res = call(root, os.path.join(tmp, "happy", "w"), os.path.join(tmp, "happy", "o"))
        happy = res
        check("happy: exit 0", proc.returncode == 0, proc.stderr[-400:])
        check("happy: result.json", res is not None)
        if res:
            six = res.get("six_point_coverage", {})
            check("happy: six points covered", all(v.get("covered") for v in six.values()),
                  json.dumps({k: v.get("covered") for k, v in six.items()}, ensure_ascii=False))
            qm = res.get("quality_metrics", {})
            check("happy: quote veracity 1.0", qm.get("quote_veracity") == 1.0, str(qm.get("quote_veracity")))
            check("happy: locator veracity 1.0", qm.get("locator_veracity") == 1.0, str(qm.get("locator_veracity")))
            check("happy: contract keys present", all(k in res for k in CASE["output_contract"]))
            check("happy: case_id passthrough", res.get("case_id") == "fixture-slr")
            check("happy: back_link_rate 1.0", qm.get("back_link_rate") == 1.0, str(qm.get("back_link_rate")))
            for f in ("evidence_matrix.csv", "run_report.md"):
                check("happy: " + f, os.path.exists(os.path.join(tmp, "happy", "o", f)))
            # protocol
            proto = res.get("review_protocol") or {}
            exprs = (proto.get("search_strategy") or {}).get("expressions") or []
            check("protocol: >=2 search expressions with field+limits+intent",
                  len(exprs) >= 2 and all(e.get("field") and e.get("limits") and e.get("intent") for e in exprs))
            blocks = proto.get("concept_blocks") or []
            check("protocol: concept blocks instantiated (P/I/O/S/L)",
                  {b["block_id"] for b in blocks} >= {"P", "I", "O", "S", "L"})
            check("protocol: synonyms / controlled vocab recorded",
                  any(b.get("synonyms") for b in blocks))
            # eligibility
            ec = res.get("eligibility_criteria") or {}
            check("eligibility: inclusion + exclusion clauses with priority",
                  ec.get("inclusion") and ec.get("exclusion") and ec.get("priority_order"))
            check("eligibility: conflict handling stated", bool(ec.get("conflict_handling")))
            # screening
            scr = res.get("screening") or {}
            recs = scr.get("records") or []
            rounds = {r["round"] for r in recs}
            check("screening: two rounds present", rounds == {"title_abstract", "full_text"}, str(rounds))
            check("screening: every record has decision+clause+reason+screener",
                  bool(recs) and all(r.get("decision") and r.get("clause_id") and r.get("reason")
                                     and r.get("screener") for r in recs))
            p = scr.get("prisma_counts") or {}
            check("screening: PRISMA counts coherent",
                  p.get("identified", 0) >= 1
                  and p.get("screened_title_abstract", 0) >= 1
                  and p.get("included", 0) >= 1
                  and p.get("screened_full_text", 0) >= p.get("included", 0), str(p))
            check("screening: included set present", bool(scr.get("included_source_ids")))
            # appraisal
            appr = (res.get("appraisal") or {}).get("studies") or []
            check("appraisal: one row per included study", len(appr) >= 1)
            check("appraisal: per-domain judgement + basis + level",
                  bool(appr) and all(d.get("judgement") and "basis" in d for a in appr for d in a["domains"])
                  and all(a.get("overall_level") in ("high", "moderate", "low") for a in appr))
            check("appraisal: states effect on conclusions",
                  all(a.get("effect_on_conclusions") for a in appr))
            # dual screening
            dual = res.get("dual_screening") or {}
            check("dual screening: two screeners + agreement rate",
                  dual.get("screener_a_rule") and dual.get("screener_b_rule")
                  and isinstance(dual.get("agreement_rate"), float))
            # verdict answers, not only counts
            rv = res.get("research_verdict") or {}
            check("verdict: states a direction",
                  rv.get("direction") in ("supports_positive", "supports_negative", "mixed", "undetermined"),
                  str(rv.get("direction")))
            kinds = [c.get("kind") for c in (res.get("synthesis") or [])]
            check("verdict: tallies labelled separately",
                  kinds.count("overall_verdict") == 1 and "sub_question_summary" in kinds)
            # conflict pairing: both sides real quotes
            for c in res.get("conflicts") or []:
                check("conflict %s: both sides non-empty" % c.get("sub_question_id"),
                      bool(c.get("side_a")) and bool(c.get("side_b")))
            # run status three-way breakdown
            bd = (res.get("run_status") or {}).get("status_breakdown") or {}
            check("run_status: three-way breakdown",
                  set(("material_missing", "undetermined", "run_failure")).issubset(set(bd.keys())))
            # degradation log covers the named conditions
            deg = res.get("degradation_log") or []
            conds = " ".join(d.get("condition", "") for d in deg)
            for needle in ("全文不可得", "检索为空", "超时", "术语歧义", "条款冲突", "矛盾", "权限"):
                check("degradation_log names: %s" % needle, needle in conds)
            # comparison record
            cr = res.get("comparison_record") or {}
            check("comparison_record: same-input + recomputable quantities",
                  cr.get("same_input") and cr.get("recomputable_quantities"))
            # comparison fields pass through every row
            declared = CASE["comparison_fields"]
            rows = res.get("evidence_matrix") or []
            check("comparison-fields: every row carries all declared keys",
                  bool(rows) and all(set(declared).issubset(set((r.get("comparison_fields") or {}).keys()))
                                     for r in rows))
            literal_bad = []
            for r in rows:
                q = (r.get("quote") or "").lower().replace(" ", "")
                for k, v in (r.get("comparison_fields") or {}).items():
                    if v is None:
                        continue
                    phrase = str((r.get("comparison_fields_basis") or {}).get(k) or v).replace(" ", "").lower()
                    if phrase not in q:
                        literal_bad.append((r.get("evidence_id"), k, v))
            check("comparison-fields: every non-null value appears in its own quote",
                  not literal_bad, str(literal_bad[:3]))
            check("evidence: screening_reason on every row",
                  bool(rows) and all(r.get("screening_reason") for r in rows))

        # ---- 2. missing input ---------------------------------------------
        proc, res = call(os.path.join(tmp, "nope"), os.path.join(tmp, "m", "w"), os.path.join(tmp, "m", "o"))
        check("missing-input: exit 0", proc.returncode == 0, str(proc.returncode))
        check("missing-input: result.json written", res is not None)
        if res:
            check("missing-input: status failed", (res.get("run_status") or {}).get("status") == "failed")

        # ---- 3. empty input -----------------------------------------------
        empty = os.path.join(tmp, "empty", "input")
        os.makedirs(empty, exist_ok=True)
        proc, res = call(empty, os.path.join(tmp, "empty", "w"), os.path.join(tmp, "empty", "o"))
        check("empty-input: result.json written", res is not None)
        if res:
            check("empty-input: honest status",
                  (res.get("run_status") or {}).get("status") in ("failed", "partial"),
                  str((res.get("run_status") or {}).get("status")))
            check("empty-input: no fabricated evidence", len(res.get("evidence_matrix") or []) == 0)

        # ---- 4. corrupt PDF -----------------------------------------------
        croot = write_fixture(os.path.join(tmp, "corrupt", "input"),
                              extra={"broken.pdf": b"%PDF-1.4\nthis is not a real pdf\n%%EOF\n"})
        proc, res = call(croot, os.path.join(tmp, "corrupt", "w"), os.path.join(tmp, "corrupt", "o"))
        check("corrupt-pdf: result.json written", res is not None)
        if res:
            check("corrupt-pdf: unreadable source reported",
                  any(s["rel"].endswith("broken.pdf") for s in (res.get("sources") or [])
                      if not s.get("readable")))
            check("corrupt-pdf: partial status",
                  (res.get("run_status") or {}).get("status") == "partial",
                  str((res.get("run_status") or {}).get("status")))
            check("corrupt-pdf: still has evidence from the readable source",
                  len(res.get("evidence_matrix", [])) > 0)

        # ---- 5. off-topic / empty retrieval -------------------------------
        oroot = write_fixture(os.path.join(tmp, "off", "input"),
                              record="Completely unrelated prose about marine biology and coral reefs.\n"
                                     "Reef bleaching depends on sea surface temperature and symbiont clades.\n",
                              records={"records": [{"source_id": "S01", "file": "materials/record.txt",
                                                    "title": "Marine biology note", "year": 2021}]})
        proc, res = call(oroot, os.path.join(tmp, "off", "w"), os.path.join(tmp, "off", "o"))
        check("off-topic: exit 0", proc.returncode == 0, proc.stderr[-200:])
        if res:
            rows = res.get("evidence_matrix") or []
            check("off-topic: no fabricated quote", all(r.get("quote_veracity") for r in rows))
            check("off-topic: gaps reported", len(res.get("research_gaps", [])) >= 1)
            check("off-topic: screening recorded an exclusion OR empty include set",
                  (res.get("screening") or {}).get("records"))

        # ---- 6. all-PDF-unreadable: metadata JSON never becomes evidence --
        mroot = os.path.join(tmp, "meta-only", "input")
        write_fixture(mroot, record=None)
        with open(os.path.join(mroot, "materials", "corrupt.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.4\nnot a real pdf body\n")
        proc, res = call(mroot, os.path.join(tmp, "meta-only", "w"), os.path.join(tmp, "meta-only", "o"))
        check("metadata-only: exit 0", proc.returncode == 0, proc.stderr[-200:])
        if res:
            rows = res.get("evidence_matrix") or []
            meta_src = {s["source_id"] for s in (res.get("sources") or []) if s.get("kind") == "metadata"}
            leaked = [r for r in rows if r.get("source_id") in meta_src]
            check("metadata-only: no evidence row quotes the metadata JSON", not leaked)
            check("metadata-only: no fabricated quote", all(r.get("quote_veracity") for r in rows))

        # ---- 7. malformed judgement + fabricated quote --------------------
        jroot = write_fixture(os.path.join(tmp, "badjudge", "input"))
        jw = os.path.join(tmp, "badjudge", "w")
        call(jroot, jw, os.path.join(tmp, "badjudge", "o1"))
        os.makedirs(os.path.join(jw, "judgments"), exist_ok=True)
        with open(os.path.join(jw, "judgments", "SQ1.json"), "w", encoding="utf-8") as fh:
            fh.write("{ not json ")
        with open(os.path.join(jw, "judgments", "SQ2.json"), "w", encoding="utf-8") as fh:
            json.dump({"sub_question_id": "SQ2", "evidence": [
                {"source_id": "S01", "page": 1, "line": 3,
                 "quote": "a fabricated quote that is definitely not in the material at all",
                 "claim": "fabricated", "stance": "supports"}]}, fh)
        proc, res = call(jroot, jw, os.path.join(tmp, "badjudge", "o2"), extra=["--stage", "finalize"])
        check("bad-judge: exit 0", proc.returncode == 0)
        if res:
            check("bad-judge: fabricated quote rejected",
                  not any("fabricated" in (i.get("quote") or "") for i in res.get("evidence_matrix", [])))
            check("bad-judge: quote veracity still 1.0",
                  (res.get("quality_metrics") or {}).get("quote_veracity") == 1.0)

        # ---- 8. determinism ------------------------------------------------
        proc, res2 = call(root, os.path.join(tmp, "happy", "w2"), os.path.join(tmp, "happy", "o2"))
        if happy and res2:
            strip = lambda d: {k: v for k, v in d.items() if k not in ("generated_at", "reproducibility")}
            check("determinism: two runs agree outside timestamps",
                  json.dumps(strip(happy), sort_keys=True, ensure_ascii=False) ==
                  json.dumps(strip(res2), sort_keys=True, ensure_ascii=False))
            # re-run consistency metric
            check("determinism: screening_consistency reported",
                  isinstance((res2.get("quality_metrics") or {}).get("screening_consistency"), float))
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
