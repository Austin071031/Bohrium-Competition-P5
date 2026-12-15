#!/usr/bin/env python3
"""Self-test: one happy fixture plus five degradation fixtures.

Every fixture must leave a parseable result.json behind. The happy fixture must
reach a `blocked` verdict with a refuted premise and open assumptions, with
quote and locator veracity 1.0 on what it accepted. Degradation fixtures must
report the failure honestly instead of crashing or inventing evidence.

    python3 scripts/selftest.py     # prints PASS n/n, exit 0/1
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
EXAMPLE = os.path.join(os.path.dirname(HERE), "examples", "synthetic")

CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append((name, bool(condition), detail))


def run_case(input_dir, expect_status):
    """Run the pipeline on an input dir; return (result, stdout, returncode)."""
    work = tempfile.mkdtemp(prefix="pa-work-")
    out = tempfile.mkdtemp(prefix="pa-out-")
    try:
        proc = subprocess.run([sys.executable, RUN, "--input", input_dir,
                               "--work", work, "--output", out],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True)
        path = os.path.join(out, "result.json")
        result = None
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                result = json.load(fh)
        check("%s: result.json parsed" % expect_status, result is not None)
        check("%s: status is %s" % (expect_status, expect_status),
              (result or {}).get("run_status", {}).get("status") == expect_status,
              json.dumps((result or {}).get("run_status", {}), ensure_ascii=False))
        for side in ("premise_ledger.csv", "audit_report.md"):
            check("%s: %s written" % (expect_status, side),
                  os.path.exists(os.path.join(out, side)))
        return result, proc.stdout, proc.returncode
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)


def make_fixture(base, name, case, files):
    target = os.path.join(base, name)
    os.makedirs(os.path.join(target, "materials"), exist_ok=True)
    with open(os.path.join(target, "case.json"), "w", encoding="utf-8") as fh:
        json.dump(case, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(target, "task.md"), "w", encoding="utf-8") as fh:
        fh.write("Decide whether the proposal can be done as stated.\n")
    for rel, text in files.items():
        path = os.path.join(target, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return target


def main():
    base = tempfile.mkdtemp(prefix="pa-fixtures-")
    try:
        # 1. happy: the shipped example must block on a refuted premise.
        result, _, rc = run_case(EXAMPLE, "success")
        check("happy: return code 0", rc == 0, str(rc))
        verdict = (result or {}).get("feasibility_verdict") or {}
        check("happy: verdict is blocked", verdict.get("verdict") == "blocked",
              str(verdict.get("verdict")))
        check("happy: blocked_by names a premise", bool(verdict.get("blocked_by")),
              str(verdict.get("blocked_by")))
        check("happy: open assumptions are named",
              isinstance(verdict.get("remaining_assumptions"), list)
              and len(verdict["remaining_assumptions"]) > 0)
        rows = (result or {}).get("premise_ledger") or []
        supported = [r for r in rows if r["verdict"] == "supported"]
        check("happy: some premises are supported", len(supported) >= 3, str(len(supported)))
        check("happy: every supported row carries source+page+line",
              all(r.get("source") and r.get("page") and r.get("line") for r in supported))
        metrics = (result or {}).get("quality_metrics") or {}
        check("happy: quote veracity 1.0", metrics.get("quote_veracity") == 1.0,
              str(metrics.get("quote_veracity")))
        check("happy: locator veracity 1.0", metrics.get("locator_veracity") == 1.0,
              str(metrics.get("locator_veracity")))
        contract = (result or {}).get("contract_map") or {}
        check("happy: every contract key present",
              all(v["present"] for v in contract.values()), str(contract))
        check("happy: case_id echoed",
              (result or {}).get("case_id") == "synthetic-premise-audit-001")

        # 2. no material: partial, undetermined, nothing invented.
        no_material = make_fixture(base, "no-material", {
            "case_id": "fixture-no-material",
            "output_contract": ["case_id", "premise_ledger", "feasibility_verdict",
                                "run_status"],
            "premises": [{"id": "P1", "kind": "data", "text": "The corpus contains 500 papers."}],
        }, {})
        result, _, rc = run_case(no_material, "partial")
        verdict = (result or {}).get("feasibility_verdict") or {}
        check("no-material: verdict undetermined", verdict.get("verdict") == "undetermined",
              str(verdict.get("verdict")))
        check("no-material: premise kept as assumption",
              all(r["verdict"] == "assumption_unverified"
                  for r in (result or {}).get("premise_ledger") or []))

        # 3. off-topic material: no passage may be forced through the gate.
        off_topic = make_fixture(base, "off-topic", {
            "case_id": "fixture-off-topic",
            "output_contract": ["case_id", "premise_ledger", "feasibility_verdict",
                                "run_status"],
            "premises": [{"id": "P1", "kind": "compute",
                          "text": "The project needs 4000 GPU-hours on eight nodes."}],
        }, {"materials/notes.txt": "Page 1\n\nThe herbarium catalogue lists 812 pressed specimens from 1890.\n"})
        result, _, rc = run_case(off_topic, "success")
        rows = (result or {}).get("premise_ledger") or []
        check("off-topic: nothing accepted as support",
              all(r["verdict"] != "supported" for r in rows), str(rows))
        check("off-topic: verdict is not feasible",
              ((result or {}).get("feasibility_verdict") or {}).get("verdict")
              in ("undetermined", "conditional", "blocked"))

        # 4. fabricated quote in the case: must not be accepted.
        fabricated = make_fixture(base, "fabricated", {
            "case_id": "fixture-fabricated",
            "output_contract": ["case_id", "premise_ledger", "feasibility_verdict",
                                "run_status"],
            "premises": [{"id": "P1", "kind": "data",
                          "text": "The dataset contains 99887 labelled records from 12 sites.",
                          "quote": "the dataset contains 99887 labelled records"}],
            "draft": {"claims": [{"quote": "the dataset contains 99887 labelled records",
                                  "source": "materials/notes.txt", "page": 1}]},
        }, {"materials/notes.txt": "Page 1\n\nThe dataset contains 412 labelled records from 12 sites.\n"})
        result, _, rc = run_case(fabricated, "success")
        rows = (result or {}).get("premise_ledger") or []
        check("fabricated: no premise accepted from a quote that is not in the source",
              all(r["verdict"] != "supported" for r in rows), str(rows))

        # 5. unreadable source: partial, and never used as support.
        unreadable = make_fixture(base, "unreadable", {
            "case_id": "fixture-unreadable",
            "output_contract": ["case_id", "premise_ledger", "feasibility_verdict",
                                "run_status"],
            "premises": [{"id": "P1", "kind": "data",
                          "text": "The corpus contains 300 papers on the topic."}],
        }, {"materials/broken.pdf": "not a pdf at all\n"})
        result, _, rc = run_case(unreadable, "partial")
        sources = (result or {}).get("sources") or []
        check("unreadable: source marked unreadable",
              sources and all(not s["readable"] for s in sources), str(sources))
        check("unreadable: attempt ledger records the failure",
              sources and sources[0].get("attempts"))

        # 6. determinism: same input twice gives byte-identical result.json.
        first = _bytes_of_result(EXAMPLE)
        second = _bytes_of_result(EXAMPLE)
        check("determinism: two runs are byte-identical", first == second)

        passed = sum(1 for _, ok, _ in CHECKS if ok)
        total = len(CHECKS)
        for name, ok, detail in CHECKS:
            if not ok and detail:
                print("FAIL %s -> %s" % (name, detail))
        print("selftest %s %d/%d" % ("PASS" if passed == total else "FAIL", passed, total))
        return 0 if passed == total else 1
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _bytes_of_result(input_dir):
    work = tempfile.mkdtemp(prefix="pa-det-w-")
    out = tempfile.mkdtemp(prefix="pa-det-o-")
    try:
        subprocess.run([sys.executable, RUN, "--input", input_dir,
                        "--work", work, "--output", out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(os.path.join(out, "result.json"), "rb") as fh:
            return fh.read()
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
