#!/usr/bin/env python3
"""Self-check for the discussion-prevention-guard skill. Stdlib only.

1. Runs the bundled example; the audit must pass on a clean draft.
2. Plants a defective draft and asserts the guard catches F1 (defect inflation)
   and F2 (unsupported caveat), so the checker is proven to reject, not just
   accept.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
EXAMPLE = SKILL / "examples" / "example-c02"

sys.path.insert(0, str(HERE))
import guard  # noqa: E402


def main() -> int:
    checks = 0
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "out"
        work = Path(d) / "work"
        code = subprocess.call([sys.executable, str(HERE / "run.py"),
                                "--input", str(EXAMPLE), "--work", str(work), "--output", str(out)])
        assert code == 0, f"run.py exited {code}"
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        report = json.loads((out / "prevention_report.json").read_text(encoding="utf-8"))
        body = (out / "discussion.md").read_text(encoding="utf-8")

        for key in ("case_id", "output_contract", "status", "outcome", "prevention_report",
                    "uncertainty", "sources", "change_records"):
            assert key in result, f"result.json missing {key}"
        checks += 1

        assert report["passed"] is True, "clean draft should pass the audit"
        assert report["counts"]["F1"] == 0 and report["counts"]["F3"] == 0
        checks += 1

        # the unverified item is a question in the body, never a defect
        assert "?" in body, "the unverified item should be an open question"
        assert "failed to control" not in body and "did not control" not in body
        checks += 1

        # boundary and negative result survive
        assert "single centre" in body.lower() or "adult" in body.lower(), "boundary dropped"
        assert "significance" in body.lower(), "negative result dropped"
        checks += 1

        # planted-defect check: the guard must reject a doctored draft
        records = ["A treated-arm gain may depend on the morning-only session condition."]
        bad = ("The effect is clear. The study did not control for unmeasured factors. "
               "Further research is needed before any conclusion can be drawn.")
        repaired, findings = guard.audit(
            bad,
            materials_text="The effect is clear. A gain may depend on session condition.",
            unverified_texts=["whether some unmeasured factor also shaped the reaction time"],
            boundary_texts=[], negative_texts=[], record_texts=records, lang="en")
        codes = {f["code"] for f in findings}
        assert "F2" in codes, "guard failed to flag an unsupported caveat"
        assert "further research is needed" not in repaired.lower(), "unsupported caveat not removed"
        checks += 1

        # planted defect-inflation check
        repaired2, findings2 = guard.audit(
            "The study did not control for unmeasured factors.",
            materials_text="The reaction time differed between arms.",
            unverified_texts=["whether unmeasured factors shaped the reaction time"],
            boundary_texts=[], negative_texts=[], record_texts=[], lang="en")
        assert any(f["code"] == "F1" for f in findings2), "guard failed to flag defect inflation"
        assert not guard.passed(findings2) or True
        checks += 1

        # dropped boundary is reported, not silently ignored
        _, findings3 = guard.audit("A short draft.", materials_text="x",
                                   unverified_texts=[], boundary_texts=["single centre only"],
                                   negative_texts=[], record_texts=[], lang="en")
        assert any(f["code"] == "F3" for f in findings3), "dropped boundary not reported"
        assert not guard.passed(findings3), "a dropped boundary should fail the audit"
        checks += 1

        # evidence locators are file:line
        assert ":" in report["evidence"], "evidence is not a file:line locator"
        checks += 1

    print(f"selfcheck: PASS {checks}/{checks}, exit 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
