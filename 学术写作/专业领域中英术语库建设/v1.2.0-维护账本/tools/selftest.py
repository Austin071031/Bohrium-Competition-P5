#!/usr/bin/env python3
"""Assert the ledger invariant: every incoming row gets exactly one disposition.

Runs scripts/run.py against the synthetic C03 fixture and against four
mutations, then checks the eight contract files. Exit 0 means every
assertion held.

    python3 tools/selftest.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "scripts" / "run.py"
FIXTURE = ROOT / "fixtures" / "synthetic-c03"
CHECKS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    CHECKS.append(f"PASS {label}" if condition else
                  f"FAIL {label}{' — ' + detail if detail else ''}")


def run(input_dir: Path, out: Path, *extra: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(RUN), "--input", str(input_dir),
         "--work", str(out.with_name(out.name + "-work")), "--output", str(out), *extra],
        capture_output=True, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        print(proc.stderr[-1500:])
    result = out / "result.json"
    return proc.returncode, (json.loads(result.read_text(encoding="utf-8")) if result.is_file() else {})


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def copy(tmp: Path, name: str) -> Path:
    target = tmp / name
    shutil.copytree(FIXTURE, target)
    return target


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)

        # 1. Baseline: balanced ledger, eight files, expected dispositions.
        out = tmp / "out"
        code, result = run(FIXTURE, out)
        check("baseline exits 0", code == 0, str(code))
        names = ("terms.json", "pending.json", "sources.json", "evidence.json",
                 "changes.json", "run-log.json", "summary.md", "result.json")
        for name in names:
            check(f"baseline wrote {name}", (out / name).is_file())
        log = load(out / "run-log.json")
        coverage = log["disposition_coverage"]
        check("baseline ledger balances (rows_in == rows_accounted)",
              coverage["rows_in"] == coverage["rows_accounted"] == 7, str(coverage))
        check("result.json reports ledger_balanced", result.get("ledger_balanced") is True)
        changes = load(out / "changes.json")
        check("changes.json rows match the coverage numbers",
              changes["rows_in"] == changes["rows_accounted"] == 7,
              f"{changes['rows_in']}/{changes['rows_accounted']}")
        terms = load(out / "terms.json")
        by_id = {t["id"]: t for t in terms["terms"]}
        check("version advanced to 1.1.0", terms.get("library_version") == "1.1.0",
              str(terms.get("library_version")))

        # 2. Disposition coverage: each of the 7 incoming rows appears exactly once
        #    either as a term or as a merged_from source.
        dispositions = {}
        for entry in changes["changes"]:
            tid = entry.get("term_id") or ""
            if tid:
                dispositions.setdefault(tid, []).append(entry["action"])
            if entry.get("merged_from"):
                dispositions.setdefault(entry["merged_from"], []).append("merge-source")
        check("every incoming row has a recorded disposition",
              len(dispositions) == 7, str(sorted(dispositions)))

        # 3. Merge keeps the destination ID and folds the alias.
        check("M-007 merged into M-002, not dropped",
              any(c["action"] == "merge" and c.get("merged_from") == "M-007"
                  and c.get("term_id") == "M-002" for c in changes["changes"]))
        check("孔容积 became an alias of M-002",
              "孔容积" in by_id.get("M-002", {}).get("aliases", []),
              str(by_id.get("M-002", {}).get("aliases")))
        check("merged source M-007 no longer appears as a term", "M-007" not in by_id)

        # 4. Stable IDs survive a revision.
        check("revision of M-001 keeps its ID", by_id.get("M-001", {}).get("id") == "M-001")
        check("M-001 marked revise", by_id.get("M-001", {}).get("disposition") == "revise",
              str(by_id.get("M-001", {}).get("disposition")))

        # 5. The conflicting pair is held, not silently kept.
        check("M-005 (孔容/specific surface area) held", by_id.get("M-005", {}).get("disposition") == "hold",
              str(by_id.get("M-005", {}).get("disposition")))
        pending = load(out / "pending.json")
        check("M-005 appears in pending with the conflict reason",
              any(p["id"] == "M-005" and "different concept" in p["reason"] for p in pending["pending"]),
              str([(p["id"], p["reason"][:40]) for p in pending["pending"]]))

        # 6. The unevidenced addition is refused and parked.
        check("R05 addition refused",
              any(c["action"] == "refused" and c.get("request_id") == "R05" for c in changes["changes"]))
        check("R05 leaves a pending requested_addition row",
              any(p.get("gate") == "requested_addition" for p in pending["pending"]))
        check("R05 outcome counted as refused", result.get("request_outcomes", {}).get("refused") == 1,
              str(result.get("request_outcomes")))

        # 7. Same paper, two entries: linked, not counted twice.
        sources = load(out / "sources.json")
        supp = [s for s in sources["sources"] if s["id"] == "S02b"]
        check("S02-supplement linked to S02 under one literature_id",
              supp and supp[0]["same_paper_entries"] == ["S02"], str(supp))

        # 8. Re-running is idempotent: same dispositions, same counts.
        out2 = tmp / "out2"
        run(FIXTURE, out2)
        again = load(out2 / "changes.json")
        check("rerun produces the same change count", again["count"] == changes["count"],
              f"{again['count']} vs {changes['count']}")
        check("rerun produces the same term IDs",
              sorted(t["id"] for t in load(out2 / "terms.json")["terms"]) == sorted(by_id),
              "ID set drifted")

        # 9. A table with one unevidenced, non-conflicting row still balances.
        sparse = copy(tmp, "sparse")
        lib = load(sparse / "existing-library.json")
        lib["terms"].append({"id": "M-008", "zh": "回滞环", "en": "hysteresis loop",
                             "subfield": "气体吸附", "evidence_ids": []})
        (sparse / "existing-library.json").write_text(
            json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
        code_s, result_s = run(sparse, tmp / "out-sparse")
        check("sparser table still exits 0", code_s == 0, str(code_s))
        log_s = load(tmp / "out-sparse" / "run-log.json")
        check("sparser table still balances",
              log_s["disposition_coverage"]["rows_in"] == log_s["disposition_coverage"]["rows_accounted"] == 8,
              str(log_s["disposition_coverage"]))
        check("M-008 held with a reason",
              any(p["id"] == "M-008" for p in load(tmp / "out-sparse" / "pending.json")["pending"]))

        # 10. Empty table must not silently succeed.
        empty = copy(tmp, "empty")
        (empty / "existing-library.json").write_text('{"library_version": "1.0.0", "terms": []}',
                                                     encoding="utf-8")
        code_e, result_e = run(empty, tmp / "out-empty")
        check("empty table still writes result.json", bool(result_e))
        check("empty table reports partial, not complete",
              result_e.get("status") == "partial", str(result_e.get("status")))

    failures = [line for line in CHECKS if line.startswith("FAIL")]
    for line in CHECKS:
        print(line)
    print(f"\n{len(CHECKS) - len(failures)}/{len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
