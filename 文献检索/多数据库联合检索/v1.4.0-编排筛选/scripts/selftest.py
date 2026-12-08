#!/usr/bin/env python3
"""One-command self-check for multi-db-joint-search.

Builds a throwaway local fixture in a temporary directory (no official case, no
network, no model), runs scripts/run.py twice, and asserts the delivered
product: the frozen v1.3.0 keys plus the v1.4.0 modules, determinism, the
merge-failure fallback, and the per-module degradation contract.

    python3 scripts/selftest.py
    python3 scripts/selftest.py --keep     # keep the temp directory for inspection

Exit code 0 means every check passed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "run.py"
CHECKS: list[tuple[str, bool, str]] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    CHECKS.append((label, bool(ok), detail))


def write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_fixture(root: Path) -> Path:
    inp = root / "input"
    write(inp / "case.json", {
        "case_id": "selftest-joint-search",
        "research_question": "CRISPR off-target effects in human cells",
        "databases": ["crossref", "europepmc"],
        "materials": {"sources_dir": "sources"},
        "output_contract": {"fields": ["检索结果", "证据记录", "状态说明"]},
        "fixture_note": "SELFTEST fixture generated in a temporary directory",
    })
    write(inp / "task.md",
          "# SELFTEST\n\n筛选标准：纳入范围 2018-2024 年发表的期刊论文。\n"
          "必须提供 DOI 的条目才进入最终清单。\n\n检索式：CRISPR off-target effects human cells\n")
    crossref = {
        "status": "ok", "message-type": "work-list",
        "message": {"items": [
            {"DOI": "10.9000/self.001",
             "title": ["CRISPR off-target effects in human cells"],
             "author": [{"family": "Alpha", "given": "Ada"}],
             "published-print": {"date-parts": [[2020, 1, 1]]},
             "container-title": ["Journal of Self Test"], "type": "journal-article",
             "volume": "1", "issue": "1", "page": "1-9"},
            {"DOI": "10.9000/self.002",
             "title": ["CRISPR off-target effects in human cells, an old report"],
             "author": [{"family": "Bravo", "given": "Bo"}],
             "published-print": {"date-parts": [[2001, 1, 1]]},
             "container-title": ["Journal of Self Test"], "type": "journal-article",
             "volume": "1", "issue": "1", "page": "10-19"},
        ]},
    }
    write(inp / "sources" / "crossref.json", crossref)
    write(inp / "sources" / "europepmc.json", {
        "version": "6.9", "hitCount": 2,
        "resultList": {"result": [
            {"source": "MED", "pmid": "91000001", "doi": "10.9000/self.001",
             "title": "CRISPR off-target effects in human cells.",
             "authorString": "Alpha A", "journalTitle": "Journal of Self Test",
             "pubYear": "2020", "pubType": "journal-article",
             "journalVolume": "1", "issue": "1", "pageInfo": "1-9"},
            {"source": "MED", "pmid": "91000003", "doi": "10.9000/self.003",
             "title": "Retracted CRISPR off-target study",
             "authorString": "Charlie C", "journalTitle": "Journal of Self Test",
             "pubYear": "2021", "pubType": ["Retracted publication"],
             "journalVolume": "1", "issue": "2", "pageInfo": "20-29"},
        ]},
    })
    return inp


def run_once(inp: Path, root: Path, tag: str) -> tuple[int, dict | None, Path]:
    outdir = root / tag
    (outdir / "work").mkdir(parents=True, exist_ok=True)
    (outdir / "output").mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, str(RUN), "--input", str(inp), "--work", str(outdir / "work"),
         "--output", str(outdir / "output")],
        capture_output=True, text=True)
    path = outdir / "output" / "result.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    if proc.returncode != 0:
        check(f"{tag}: stderr empty", False, proc.stderr[:400])
    return proc.returncode, data, path


def evaluate(data: dict | None, rc: int, tag: str = "run") -> None:
    check(f"{tag}: exit 0", rc == 0, str(rc))
    if data is None:
        check(f"{tag}: result.json written", False)
        return
    check(f"{tag}: result.json written", True)
    check(f"{tag}: status partial", data.get("status") == "partial", str(data.get("status")))
    check(f"{tag}: case_id preserved", data.get("case_id") == "selftest-joint-search")
    for frozen in ("search_results", "coverage", "dedup_decisions", "conflicts",
                   "review_queue", "evidence_records", "method"):
        check(f"{tag}: frozen key {frozen}", frozen in data)

    query_plan = data.get("query_plan") or {}
    queries = query_plan.get("queries") or []
    check(f"{tag}: A query_plan has both databases",
          {q.get("database") for q in queries} == {"crossref", "europepmc"},
          str([q.get("database") for q in queries]))
    check(f"{tag}: A executed_live false",
          bool(queries) and all(q["execution"]["executed_live"] is False for q in queries))

    screening = data.get("screening") or {}
    ranking = data.get("ranking") or {}
    counts = screening.get("counts") or {}
    check(f"{tag}: B counts add up",
          counts.get("include", 0) + counts.get("exclude", 0) + counts.get("uncertain", 0)
          == len(screening.get("decisions") or []), str(counts))
    check(f"{tag}: B ranked length equals include", len(ranking.get("ranked") or []) == counts.get("include"),
          f"{len(ranking.get('ranked') or [])} vs {counts.get('include')}")
    check(f"{tag}: B one record excluded", counts.get("exclude") == 1, str(counts))

    estimate = (data.get("coverage") or {}).get("estimate") or {}
    check(f"{tag}: C estimate scope", estimate.get("scope") == "local_response_coverage")
    check(f"{tag}: C one pair", len(estimate.get("pairs") or []) == 1, str(len(estimate.get("pairs") or [])))

    members = [m for r in data["search_results"]["records"]
               for m in (r.get("provenance") or {}).get("members") or []]
    check(f"{tag}: D every member has raw_excerpt",
          bool(members) and all("raw_excerpt" in m for m in members))
    check(f"{tag}: D excerpts within 300 chars",
          all(len((m.get("raw_excerpt") or {}).get("text", "")) <= 300 for m in members))

    repro = data.get("reproducibility") or {}
    check(f"{tag}: E inputs hashed", bool(repro.get("inputs")))
    check(f"{tag}: E scripts hashed", "run.py" in (repro.get("scripts_sha256") or {}))

    flags = data.get("record_flags") or []
    check(f"{tag}: F retraction flagged", any(f.get("flag") == "retracted" for f in flags), str(flags))
    check(f"{tag}: F flagged not removed",
          all(f.get("handling") == "flagged_not_removed" for f in flags))

    counters = data.get("counters") or {}
    check(f"{tag}: counters present", counters.get("merged_records") == data["search_results"]["record_count"],
          json.dumps(counters, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Self-check for multi-db-joint-search")
    parser.add_argument("--keep", action="store_true", help="keep the temporary fixture directory")
    args = parser.parse_args(argv)
    global RUN

    started = time.time()
    root = Path(tempfile.mkdtemp(prefix="multidb-selftest-"))
    try:
        inp = build_fixture(root)
        rc1, data1, path1 = run_once(inp, root, "first")
        evaluate(data1, rc1, "first")

        rc2, data2, path2 = run_once(inp, root, "second")
        evaluate(data2, rc2, "second")
        check("determinism: result.json byte-identical on rerun",
              path1.is_file() and path2.is_file() and path1.read_bytes() == path2.read_bytes())

        # merge failure fallback: the floor is the earlier result shape, exit 0
        broken = root / "broken"
        shutil.copytree(HERE.parent, broken)
        (broken / "scripts" / "merge.py").write_text(
            "def run_merge(**kwargs):\n    raise RuntimeError('selftest injected merge failure')\n",
            encoding="utf-8")
        original_run = RUN
        RUN = broken / "scripts" / "run.py"
        rc3, data3, _ = run_once(inp, root, "fallback")
        RUN = original_run
        check("fallback: exit 0", rc3 == 0, str(rc3))
        if data3 is not None:
            check("fallback: status partial", data3.get("status") == "partial")
            check("fallback: merge_failed noted",
                  any("merge_failed" in str(n) for n in data3.get("notes") or []),
                  str(data3.get("notes")))
            check("fallback: previous shape kept",
                  "coverage" not in data3 and "dedup_decisions" not in data3)
    finally:
        if not args.keep:
            shutil.rmtree(root, ignore_errors=True)
        else:
            print("kept:", root)

    failed = [c for c in CHECKS if not c[1]]
    for label, ok, detail in CHECKS:
        print(("PASS " if ok else "FAIL ") + label + ("" if ok else f" :: {detail}"))
    elapsed = time.time() - started
    print(f"\n{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed in {elapsed:.2f}s")
    if failed:
        print("SELFTEST FAILED")
        return 1
    print("SELFTEST PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
