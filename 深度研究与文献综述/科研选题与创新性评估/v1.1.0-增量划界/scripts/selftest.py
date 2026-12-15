#!/usr/bin/env python3
"""Self-test: one shipped example plus five decision fixtures.

Each fixture drives the decision rule to a specific verdict so the rule can be
checked rather than trusted:

- shipped example -> revise (a real component is already in a supplied work)
- duplicate work   -> no_go  (every claim already held)
- distant works    -> go     (no claim held, nearest differs on >=2 axes)
- no prior works   -> partial / undetermined
- string-only works -> partial, and never a silent success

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


def run_case(input_dir):
    work = tempfile.mkdtemp(prefix="nb-work-")
    out = tempfile.mkdtemp(prefix="nb-out-")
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
        for side in ("comparison_matrix.csv", "dossier.md"):
            check("%s: %s written" % (os.path.basename(input_dir), side),
                  os.path.exists(os.path.join(out, side)))
        return result, proc.stdout, proc.returncode
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)


def fixture(base, name, case):
    target = os.path.join(base, name)
    os.makedirs(target, exist_ok=True)
    with open(os.path.join(target, "case.json"), "w", encoding="utf-8") as fh:
        json.dump(case, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(target, "task.md"), "w", encoding="utf-8") as fh:
        fh.write("Locate the boundary of the increment.\n")
    return target


def decision_of(result):
    return ((result or {}).get("decision") or {}).get("decision")


def main():
    base = tempfile.mkdtemp(prefix="nb-fixtures-")
    try:
        # 1. shipped example: a reused component must force revise, not go.
        result, _, rc = run_case(EXAMPLE)
        check("example: return code 0", rc == 0, str(rc))
        check("example: decision is revise", decision_of(result) == "revise",
              str(decision_of(result)))
        check("example: something must be revised",
              bool(((result or {}).get("decision") or {}).get("must_revise")))
        check("example: all five idea axes stated",
              ((result or {}).get("metrics") or {}).get("idea_axes_stated") == 5,
              str(((result or {}).get("metrics") or {}).get("idea_axes_stated")))
        check("example: comparison matrix has one row per work",
              len((result or {}).get("comparison_matrix") or []) == 4)
        check("example: every matrix row states why it is not direct",
              all(row.get("why_not_direct")
                  for row in (result or {}).get("comparison_matrix") or []))

        # 2. duplicate: the only supplied work is the idea, so nothing can be new.
        ideas = {
            "task": "forecasting hourly electricity load",
            "method": "temporal convolutional encoder",
            "data": "open load corpus of 400 substations",
            "evaluation": "mean absolute error against persistence",
            "conclusion": "temporal convolution lowers hourly load error",
        }
        dup = {
            "case_id": "fixture-duplicate",
            "output_contract": ["case_id", "comparison_matrix", "decision", "run_status"],
            "idea": dict(ideas, title="A duplicate idea"),
            "contributions": [
                {"id": "C1", "text": "We propose a temporal convolutional encoder.",
                 "type": "method"},
                {"id": "C2", "text": "We use an open load corpus of 400 substations.",
                 "type": "data"},
            ],
            "prior_works": [{"id": "W1", "title": "The same study", "year": 2024,
                             **ideas}],
        }
        result, _, _ = run_case(fixture(base, "duplicate", dup))
        check("duplicate: decision is no_go", decision_of(result) == "no_go",
              str(decision_of(result)))
        check("duplicate: work flagged as duplicate",
              any(r.get("relation") == "duplicate"
                  for r in (result or {}).get("comparison_matrix") or []))
        check("duplicate: a blocker finding names the duplicate",
              any(f.get("severity") == "blocker"
                  for f in (result or {}).get("findings") or []))

        # 3. distant works: unrelated prior works, so a genuine claim can pass.
        distant = {
            "case_id": "fixture-distant",
            "output_contract": ["case_id", "comparison_matrix", "decision", "run_status"],
            "idea": {
                "title": "Sparse attention for proteome folding",
                "task": "predicting folded protein structure from sequence",
                "method": "sparse axial attention over residue blocks",
                "data": "a curated proteome corpus of 9000 chains",
                "evaluation": "TM-score against experimental structures",
                "conclusion": "sparse axial attention preserves fold accuracy at lower cost",
            },
            "contributions": [
                {"id": "C1", "text": "We propose sparse axial attention over residue blocks.",
                 "type": "method"},
                {"id": "C2", "text": "We curate a proteome corpus of 9000 chains.",
                 "type": "data"},
            ],
            "prior_works": [
                {"id": "W1", "title": "Retail demand forecasting",
                 "year": 2019,
                 "task": "forecasting daily retail demand",
                 "method": "gradient boosted trees",
                 "data": "store transaction logs",
                 "evaluation": "weighted absolute percentage error",
                 "conclusion": "boosted trees beat seasonal baselines"},
                {"id": "W2", "title": "Crop yield regression",
                 "year": 2020,
                 "task": "regressing crop yield from weather",
                 "method": "random forest regression",
                 "data": "county weather and yield tables",
                 "evaluation": "root mean squared error",
                 "conclusion": "weather features explain most yield variance"},
            ],
        }
        result, _, _ = run_case(fixture(base, "distant", distant))
        check("distant: decision is go", decision_of(result) == "go",
              str(decision_of(result)))
        check("distant: no contribution is covered",
              all(v.get("status") == "not_covered"
                  for v in (result or {}).get("coverage_verdicts") or []),
              str((result or {}).get("coverage_verdicts")))
        check("distant: nearest work is named",
              bool(((result or {}).get("decision") or {}).get("nearest_work")))

        # 4. no prior works: novelty is unmeasurable, and it says so.
        lonely = {
            "case_id": "fixture-no-works",
            "output_contract": ["case_id", "decision", "run_status"],
            "idea": {"title": "An idea alone", "method": "a novel encoder"},
            "contributions": [{"id": "C1", "text": "We propose a novel encoder.",
                               "type": "method"}],
            "prior_works": [],
        }
        result, _, _ = run_case(fixture(base, "no-works", lonely))
        check("no-works: status partial",
              ((result or {}).get("run_status") or {}).get("status") == "partial",
              str((result or {}).get("run_status")))
        check("no-works: decision undetermined", decision_of(result) == "undetermined",
              str(decision_of(result)))

        # 5. string-only works: profiled from their own words, missing axes marked.
        strings = {
            "case_id": "fixture-strings",
            "output_contract": ["case_id", "comparison_matrix", "decision", "run_status"],
            "idea": {"title": "An idea with context",
                     "method": "a contrastive retrieval encoder",
                     "task": "retrieving supporting passages"},
            "contributions": [{"id": "C1", "text": "We propose a contrastive retrieval encoder.",
                               "type": "method"}],
            "prior_works": ["Dense passage retrieval with dual encoders"],
        }
        result, _, _ = run_case(fixture(base, "strings", strings))
        works = (result or {}).get("comparison_matrix") or []
        check("strings: work is still profiled", len(works) == 1)
        check("strings: unstated axes are reported as unknown",
              bool(((result or {}).get("uncertainty") or {}).get("works_with_unstated_axes")))
        check("strings: no silent go on thin evidence",
              decision_of(result) in ("revise", "undetermined"), str(decision_of(result)))

        # 6. contract completeness and determinism.
        contract = ((result or {}).get("contract_map") or {})
        check("contract: every declared key present",
              all(v["present"] for v in contract.values()), str(contract))
        check("determinism: two runs byte-identical",
              _bytes_of(EXAMPLE) == _bytes_of(EXAMPLE))

        passed = sum(1 for _, ok, _ in CHECKS if ok)
        total = len(CHECKS)
        for name, ok, detail in CHECKS:
            if not ok and detail:
                print("FAIL %s -> %s" % (name, detail))
        print("selftest %s %d/%d" % ("PASS" if passed == total else "FAIL", passed, total))
        return 0 if passed == total else 1
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _bytes_of(input_dir):
    work = tempfile.mkdtemp(prefix="nb-det-w-")
    out = tempfile.mkdtemp(prefix="nb-det-o-")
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
