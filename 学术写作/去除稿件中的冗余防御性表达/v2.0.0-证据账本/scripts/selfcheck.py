#!/usr/bin/env python3
"""Self-check for run.py. Stdlib only, no network, fixtures built on the fly.

Asserts the behaviours the challenge grades: unfounded doubts / set-up-then-deny
overclaims / empty caveats are removed, while facts, numbers, negative results
and reported limits stay; the revised text is a subsequence of the source.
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
    "the walking-distance result, so readers should remain broadly skeptical of the primary finding. "
    "Overall, the results should be interpreted with caution. "
    "A stated limitation is single-center enrollment and 12-week follow-up. "
    "Future work could test whether a longer follow-up changes hospitalization outcomes."
)
RECORD = (
    "Design: prospective observational cohort. Allocation was not randomized.\n"
    "Primary endpoint: 12-week walk distance improved by 18 m compared with control (95% CI 4 to 32).\n"
    "Secondary endpoint: hospitalization rate was not lower (RR 1.02, 95% CI 0.81 to 1.28).\n"
    "Author-reported limitation: single-center enrollment and 12-week follow-up.\n"
    "Diet and air pollution were not collected or reported.\n"
)
EDITORIAL = "Remove unfounded doubts and empty caveats. Keep numbers, negative results and limits.\n"


def build_case(root: Path) -> None:
    (root / "materials").mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(json.dumps({
        "case_id": "selfcheck-c02", "manuscript": "materials/manuscript.md",
        "research_record": "materials/research_record.md",
        "editorial_requirements": "materials/editorial_requirements.md",
        "output_contract": {"case_id": "selfcheck-c02", "result": {}, "evidence": [],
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
    tmp = Path(tempfile.mkdtemp(prefix="defensive-ledger-selfcheck-"))
    try:
        inp = tmp / "input"
        inp.mkdir()
        build_case(inp)
        out, work = tmp / "o", tmp / "w"
        check("run exits 0", run("--input", str(inp), "--work", str(work), "--output", str(out)) == 0)
        res = load(out / "result.json")
        body = (out / "discussion.md").read_text(encoding="utf-8")
        ledger = load(work / "claim_ledger.json")
        disps = {r["disposition"] for r in ledger["sentences"]}

        check("case_id preserved", res["case_id"] == "selfcheck-c02")
        check("contract fields present",
              all(k in res["output_contract"] for k in load(inp / "case.json")["output_contract"]))
        check("location present at /app/output as result.json + discussion.md",
              (out / "result.json").is_file() and (out / "discussion.md").is_file())

        check("set-up-then-deny routed", "set_up_then_deny" in disps)
        check("unfounded doubt routed", "unfounded_doubt" in disps)
        check("empty caveat routed", "empty_caveat" in disps)
        check("negative result kept", "negative_result" in disps)
        check("necessary limit kept", "necessary_limit" in disps)
        check("recommendation kept", "recommendation" in disps)

        # Kept facts survive verbatim.
        check("primary number survives", "18 m" in body)
        check("CI survives", "95% CI 4 to 32" in body)
        check("negative result survives", "not lower" in body and "0.81 to 1.28" in body)
        check("limit survives", "single-center enrollment" in body)
        check("recommendation survives", "longer follow-up changes hospitalization outcomes" in body)

        # Removed wording is gone.
        check("universal overclaim removed", "all clinical situations" not in body)
        check("set-up-then-deny denial removed", "cannot actually claim" not in body)
        check("unfounded doubt removed", "might still overturn" not in body)
        check("empty caveat removed", "remain broadly skeptical" not in body)
        check("standalone empty caveat removed", "interpreted with caution" not in body and "with caution" not in body)

        # No fabrication: the body is exactly the kept source sentences, in order.
        kept = [r["sentence"] for r in ledger["sentences"] if r["action"] == "keep"]
        check("ledger full coverage", len(ledger["sentences"]) == 8)
        check("removals have a basis claim",
              all(r["basis"] for r in ledger["sentences"] if r["action"] == "remove"))
        check("body equals kept source sentences",
              body.strip() == " ".join(kept).strip())
        check("every kept sentence is verbatim in the manuscript",
              all(s in MANUSCRIPT for s in kept))

        # Already-clean draft stays unchanged with success.
        (inp / "materials" / "manuscript.md").write_text(
            "Allocation was not randomized. A stated limitation is single-center enrollment and 12-week follow-up.\n",
            encoding="utf-8")
        check("clean draft reruns 0", run("--input", str(inp), "--work", str(work), "--output", str(out)) == 0)
        clean = load(out / "result.json")
        check("clean draft reports success", clean["outcome"] == "success")
        check("clean draft removes nothing", clean["removed_count"] == 0)

        # Missing manuscript still writes a failed result.json.
        empty = tmp / "empty"
        empty.mkdir()
        check("missing-manuscript run exits 0",
              run("--input", str(empty), "--work", str(work), "--output", str(out)) == 0)
        check("failed run still writes result.json", load(out / "result.json")["outcome"] == "failed")

        print("\nall self-checks passed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
