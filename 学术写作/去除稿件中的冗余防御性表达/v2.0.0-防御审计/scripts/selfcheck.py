#!/usr/bin/env python3
"""Self-check for run.py. Stdlib only, no network, fixtures built on the fly.

Asserts the audit invariants the challenge grades: D1/D2/D3 findings are repaired,
reported facts / numbers / negative results / limits survive, the repaired body is
a subsequence of the source, and --audit exit codes match the draft's cleanliness.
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

MANUSCRIPT = (
    "In this cohort, 12-week walk distance improved by 18 m compared with control (95% CI 4 to 32). "
    "These findings may reasonably be taken to apply in all clinical situations and all populations; "
    "however, we cannot actually claim such universal applicability. "
    "Allocation was not randomized. "
    "Hospitalization rate was not lower (RR 1.02, 95% CI 0.81 to 1.28). "
    "Unmeasured dietary patterns and air pollution, which the study did not report, might still overturn "
    "the walking-distance result. "
    "Overall the results should be interpreted with caution. "
    "A stated limitation is single-center enrollment and 12-week follow-up. "
    "Future work could test whether a longer follow-up changes hospitalization outcomes."
)
RECORD = (
    "Design: prospective observational cohort. Allocation was not randomized.\n"
    "Primary endpoint: 12-week walk distance improved by 18 m compared with control (95% CI 4 to 32).\n"
    "Secondary endpoint: hospitalization rate was not lower (RR 1.02, 95% CI 0.81 to 1.28).\n"
    "Author-reported limitation: single-center enrollment and 12-week follow-up.\n"
)
EDITORIAL = "Remove unfounded doubts, set-up-then-deny overclaims and empty caveats.\n"


def build_case(root: Path) -> None:
    (root / "materials").mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(json.dumps({
        "case_id": "selfcheck-c03", "manuscript": "materials/manuscript.md",
        "research_record": "materials/research_record.md",
        "editorial_requirements": "materials/editorial_requirements.md",
        "output_contract": {"case_id": "selfcheck-c03", "result": {}, "evidence": [],
                            "status": "", "uncertainties": []},
    }, ensure_ascii=False), encoding="utf-8")
    (root / "materials" / "manuscript.md").write_text(MANUSCRIPT, encoding="utf-8")
    (root / "materials" / "research_record.md").write_text(RECORD, encoding="utf-8")
    (root / "materials" / "editorial_requirements.md").write_text(EDITORIAL, encoding="utf-8")


def run(*args: str) -> int:
    return subprocess.run([sys.executable, str(RUN), *args], capture_output=True, text=True).returncode


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def check(label: str, ok: bool) -> None:
    print(("PASS  " if ok else "FAIL  ") + label)
    if not ok:
        raise SystemExit(1)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="defensive-audit-selfcheck-"))
    try:
        inp = tmp / "input"
        inp.mkdir()
        build_case(inp)
        out, work = tmp / "o", tmp / "w"
        check("run exits 0", run("--input", str(inp), "--work", str(work), "--output", str(out)) == 0)
        res = load(out / "result.json")
        body = (out / "discussion.md").read_text(encoding="utf-8")
        report = load(out / "audit_report.json")
        invs = {f["invariant"] for f in report["findings"]}

        check("case_id preserved", res["case_id"] == "selfcheck-c03")
        check("contract fields present",
              all(k in res["output_contract"] for k in load(inp / "case.json")["output_contract"]))
        check("deliverables at /app/output", (out / "result.json").is_file()
              and (out / "discussion.md").is_file() and (out / "audit_report.json").is_file())

        check("D1 unfounded doubt found", "D1" in invs)
        check("D2 set-up-then-deny found", "D2" in invs)
        check("D3 empty caveat found", "D3" in invs)
        check("every finding has invariant+locator+basis",
              all(f.get("invariant") and f.get("locator") and f.get("basis") for f in report["findings"]))

        # Kept facts survive.
        check("primary number survives", "18 m" in body)
        check("CI survives", "95% CI 4 to 32" in body)
        check("negative result survives", "not lower" in body and "0.81 to 1.28" in body)
        check("limit survives", "single-center enrollment" in body)
        check("recommendation survives", "longer follow-up changes hospitalization outcomes" in body)

        # Removed wording is gone.
        check("overclaim removed", "all clinical situations" not in body and "cannot actually claim" not in body)
        check("empty caveat removed", "interpreted with caution" not in body)

        check("report passed after D1-D3 repaired and no D4", report["passed"] is True)

        # Subsequence property: no invented sentences.
        kept = [s for s in body.strip().split(". ") if s.strip()]
        check("no invented sentence", all(any(k.strip(". ") in MANUSCRIPT for k in [sent]) for sent in kept))

        # --audit on a clean draft: exit 0.
        clean = tmp / "clean.md"
        clean.write_text("Allocation was not randomized. A stated limitation is single-center enrollment "
                         "and 12-week follow-up.\n", encoding="utf-8")
        check("clean draft audit exits 0",
              run("--audit", str(clean), "--input", str(inp), "--work", str(work), "--output", str(out)) == 0)

        # --audit on a dirty draft: exit 1.
        dirty = tmp / "dirty.md"
        dirty.write_text('Overall the results should be interpreted with caution.\n', encoding="utf-8")
        check("dirty draft audit exits 1",
              run("--audit", str(dirty), "--input", str(inp), "--work", str(work), "--output", str(out)) == 1)

        # Missing draft still writes a failed result.json.
        empty = tmp / "empty"
        empty.mkdir()
        check("missing-draft run exits 0",
              run("--input", str(empty), "--work", str(work), "--output", str(out)) == 0)
        check("failed run still writes result.json", load(out / "result.json")["outcome"] == "failed")

        print("\nall self-checks passed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
