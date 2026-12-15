#!/usr/bin/env python3
"""Self-check: run the audit on the synthetic example and assert every verdict.

Asserts the six claim verdicts, the recomputed inclusion set, the PRISMA and
criteria checks, the band, and that a re-run is byte-identical.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
EXAMPLE = os.path.join(SKILL, "examples", "synthetic")

PASS = []
FAIL = []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name if ok else "%s (%s)" % (name, detail))


def run_audit(out_dir, work_dir, input_dir=EXAMPLE):
    proc = subprocess.run([sys.executable, os.path.join(HERE, "run.py"),
                           "--input", input_dir, "--work", work_dir,
                           "--output", out_dir],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return proc.returncode, proc.stdout


def main():
    tmp = tempfile.mkdtemp(prefix="slr-audit-selftest-")
    try:
        out = os.path.join(tmp, "out")
        rc, log = run_audit(out, os.path.join(tmp, "work"))
        check("run exits 0", rc == 0, log[-400:])
        result_path = os.path.join(out, "result.json")
        check("result.json written", os.path.exists(result_path))
        check("audit_ledger.csv written", os.path.exists(os.path.join(out, "audit_ledger.csv")))
        check("audit_report.md written", os.path.exists(os.path.join(out, "audit_report.md")))
        if not os.path.exists(result_path):
            return report()
        with open(result_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        verdicts = {r["claim_id"]: r for r in data["claim_audit"]}
        expected = {"C1": "supported", "C2": "supported", "C3": "quantitative_mismatch",
                    "C4": "locator_mismatch", "C5": "source_missing",
                    "C6": "unsupported_no_quote", "C7": "quote_not_verbatim"}
        for cid, want in expected.items():
            got = (verdicts.get(cid) or {}).get("verdict")
            check("verdict %s = %s" % (cid, want), got == want, "got %s" % got)

        check("recovered page for C4 = 2",
              (verdicts.get("C4") or {}).get("locator_recovered") == 2)
        check("contract keys prefilled",
              set(data.get("contract_map", {})) >= set(
                  json.load(open(os.path.join(EXAMPLE, "case.json")))["output_contract"]))
        check("case_id carried", data.get("case_id") == "synthetic-demo-001")
        check("inclusion recomputed", data["screening_audit"]["recomputed_included"] == ["S1", "S2", "S5"])
        check("extra/missing detected",
              any("declared_extra_included" in i["issue"] for i in data["screening_audit"]["issues"]))
        check("prisma arithmetic fails as planted",
              data["prisma_audit"]["arithmetic_ok"] is False)
        check("unknown clause found",
              any("unknown_clause" in i["issue"] for i in data["criteria_audit"]["issues"]))
        check("criteria not decidable", data["criteria_audit"]["criteria_decidable"] is False)
        check("band needs_repair", data["integrity_scorecard"]["overall"] == "needs_repair")
        check("run status partial (missing source present)",
              data["run_status"]["status"] == "partial")
        check("findings sorted blocking first",
              data["findings"][0]["severity"] == "blocking")
        check("quote never repaired into support",
              (verdicts.get("C7") or {}).get("quote") == "training cost is strictly lower than any recurrent architecture")

        # Determinism: same input, second run, identical result.json bytes.
        out2 = os.path.join(tmp, "out2")
        run_audit(out2, os.path.join(tmp, "work2"))
        with open(os.path.join(out2, "result.json"), "rb") as fh:
            same = fh.read() == open(result_path, "rb").read()
        check("deterministic re-run", same)

        # No draft at all: must report material_only, not invent a review.
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        with open(os.path.join(empty, "case.json"), "w", encoding="utf-8") as fh:
            json.dump({"case_id": "x", "output_contract": []}, fh)
        rc2, _ = run_audit(os.path.join(tmp, "out3"), os.path.join(tmp, "w3"), empty)
        d3 = json.load(open(os.path.join(tmp, "out3", "result.json")))
        check("no-draft exit 0", rc2 == 0)
        check("no-draft scope material_only", d3["audit_scope"] == "material_only")
        check("no-draft partial", d3["run_status"]["status"] == "partial")

        # Missing case.json: honest non-zero exit, no crash trace file.
        rc3, log3 = run_audit(os.path.join(tmp, "out4"), os.path.join(tmp, "w4"), tmp)
        check("missing case.json exits non-zero", rc3 != 0, log3[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return report()


def report():
    for name in PASS:
        print("ok   %s" % name)
    for name in FAIL:
        print("FAIL %s" % name)
    print("\nselftest %s %d/%d" % ("PASS" if not FAIL else "FAIL",
                                   len(PASS), len(PASS) + len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
