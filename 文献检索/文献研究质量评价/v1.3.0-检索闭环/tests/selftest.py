#!/usr/bin/env python3
"""In-package self test for v1.3.0-检索闭环 (run via `python3 scripts/run.py --self-check`,
or directly `python3 tests/selftest.py`).

Replays the CORE acceptance assertions from the submission brief on the three
packaged illustrative examples (examples/case_a, case_b, case_c): retrieval
contract blocks, candidate screening/relevance, metadata_only exclusion,
decisive_ratio, bounds self-consistency, adjudication, recheck PASS, two-run
determinism and the illustrative marker. Exits 0 only when every assertion
holds. Runs in a temp copy so it never writes caches into the package.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  <- {detail}"))
    if not ok:
        FAILURES.append(name)


def run_case(copy: Path, case_dir: Path, work: Path, out: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, "-B", str(copy / "scripts" / "run.py"),
         "--case", str(case_dir / "case.json"), "--input-root", str(case_dir),
         "--work", str(work), "--output", str(out)],
        capture_output=True, text=True, env=ENV, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    return json.loads((out).read_text(encoding="utf-8"))


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="selftest-") as td:
        tmp = Path(td)
        copy = tmp / "skill"
        shutil.copytree(PKG, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"))
        results: dict[str, dict] = {}
        for name in ("case_a", "case_b", "case_c"):
            work = tmp / f"work_{name}"
            out = tmp / f"out_{name}"
            r = run_case(copy, copy / "examples" / name, work, out / "result.json")
            results[name] = r

        # ---- result.json contract shape ----
        for name, r in results.items():
            check(f"{name}: exit 0 + result.json written", True)
            check(f"{name}: top-level summary present", "summary" in r, str(list(r.keys())))
            for key in ("检索结果", "证据记录", "状态说明"):
                check(f"{name}: contract key {key} present", key in r.get("output_contract", {}), json.dumps(r.get("output_contract", {}), ensure_ascii=False)[:200])

        # ---- retrieval blocks ----
        for name, r in results.items():
            ret = r.get("检索结果") or {}
            for block in ("research_question", "scope", "queries", "candidates", "ranking_or_filter", "iterations", "gap_notes", "counts"):
                check(f"{name}: retrieval.{block} present", block in ret, str(list(ret.keys())))
            for cand in ret.get("candidates", []):
                check(f"{name}: cand has criteria/reason/relevance.quote/source.locator",
                      bool(cand.get("screening", {}).get("criteria")) and bool(cand.get("screening", {}).get("reason"))
                      and bool(cand.get("relevance", {}).get("quote")) and bool(cand.get("source", {}).get("locator")),
                      json.dumps(cand, ensure_ascii=False)[:200])

        # ---- metadata_only never appraised ----
        for name, r in results.items():
            for cand in r.get("检索结果", {}).get("candidates", []):
                if cand.get("record_type") == "metadata_only":
                    check(f"{name}: metadata_only appraisal_ref null",
                          cand.get("appraisal_ref") is None, json.dumps(cand, ensure_ascii=False)[:160])
            notapp = r.get("状态说明", {}).get("not_appraised", [])
            for entry in notapp:
                check(f"{name}: not_appraised has record_type", entry.get("record_type") == "metadata_only", json.dumps(entry, ensure_ascii=False)[:160])

        # ---- decisive_ratio / queue / bounds ----
        for name, r in results.items():
            s = r.get("summary") or {}
            check(f"{name}: decisive_ratio >= 0.80", s.get("decisive_ratio") is not None and s["decisive_ratio"] >= 0.80, str(s.get("decisive_ratio")))
            for a in r.get("证据记录", {}).get("appraisal", []):
                ov = a.get("overall") or {}
                bounds = ov.get("bounds") or {}
                check(f"{name}: overall has bounds", bool(bounds), json.dumps(ov, ensure_ascii=False)[:160])
                check(f"{name}: bounds endpoints set", bool(bounds.get("optimistic")) and bool(bounds.get("pessimistic")),
                      json.dumps(bounds, ensure_ascii=False)[:160])
                check(f"{name}: queue <= 3 per doc", a.get("human_review_item_count", 99) <= 3,
                      f"{a.get('doc_id')} queue={a.get('human_review_item_count')}")
                check(f"{name}: study_type_check present", "study_type_check" in a, str(list(a.keys())))

        # ---- metadata check + adjudication ----
        a_res = results.get("case_a", {})
        ev = a_res.get("证据记录", {})
        mc = ev.get("metadata_check", [])
        check("case_a: metadata_check has match AND mismatch",
              any(x.get("verdict") == "match" for x in mc) and any(x.get("verdict") == "mismatch" for x in mc),
              json.dumps(mc, ensure_ascii=False)[:240])
        adj = ev.get("adjudication", [])
        check("case_a: adjudication >= 2 with scale_amendment",
              len(adj) >= 2 and any(a.get("scale_amendment") for a in adj),
              json.dumps(adj, ensure_ascii=False)[:300])

        # ---- recheck ----
        for name in ("case_a", "case_b", "case_c"):
            recheck_path = tmp / f"out_{name}" / "recheck.json"
            if recheck_path.is_file():
                rc = json.loads(recheck_path.read_text(encoding="utf-8"))
                check(f"{name}: recheck FAIL = 0", rc.get("summary", {}).get("failed") == 0, str(rc.get("summary")))
            else:
                check(f"{name}: recheck.json written", False, "missing file")

        # ---- two-run determinism ----
        r1 = results["case_a"]
        work2 = tmp / "work_a2"
        out2 = tmp / "out_a2"
        r2 = run_case(copy, copy / "examples" / "case_a", work2, out2 / "result.json")
        t1 = [(a["doc_id"], a.get("study_type"), a.get("overall", {}).get("level")) for a in r1["证据记录"]["appraisal"]]
        t2 = [(a["doc_id"], a.get("study_type"), a.get("overall", {}).get("level")) for a in r2["证据记录"]["appraisal"]]
        check("case_a: two runs identical (doc/type/level)", t1 == t2, f"{t1} vs {t2}")

        # ---- illustrative markers ----
        for name in ("case_a", "case_b", "case_c"):
            en = (copy / "examples" / name / "expected_notes.md").read_text(encoding="utf-8")
            check(f"{name}: expected_notes marked illustrative", "illustrative" in en.lower() or "非官方" in en, "no marker")

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURES: {FAILURES}")
        return 1
    print("SELFTEST PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())