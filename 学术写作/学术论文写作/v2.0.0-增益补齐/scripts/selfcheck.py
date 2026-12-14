#!/usr/bin/env python3
"""Self-check for run.py. Stdlib only, no network, no fixtures on disk beyond examples/.

Asserts the behaviours the challenge grades: sections stay complete, citations bind,
numbers stay traceable, and the verifier rejects a planted error.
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
EXAMPLE = ROOT / "examples" / "input"


def run(*args: str) -> int:
    proc = subprocess.run([sys.executable, str(RUN), *args],
                          capture_output=True, text=True)
    return proc.returncode


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(label: str, ok: bool) -> None:
    print(("PASS  " if ok else "FAIL  ") + label)
    if not ok:
        raise SystemExit(1)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="academic-manuscript-selfcheck-"))
    try:
        out = tmp / "out"
        assert run("--input", str(EXAMPLE), "--work", str(tmp / "w"), "--output", str(out)) == 0

        result = load(out / "result.json")
        required = load(EXAMPLE / "case.json")["required_sections"]
        comp = result["completeness"]

        check("result.json has every contract field",
              all(k in result["output_contract"] for k in
                  load(EXAMPLE / "case.json")["output_contract"]))
        check("case_id is preserved", result["case_id"] == "example-manuscript-01")
        check("every required section is filled",
              sorted(comp["sections_present"]) == sorted(required))
        check("no section reported missing", not comp["sections_missing"])
        check("manuscript is non-trivial", (out / "manuscript.md").stat().st_size > 500)
        check("citations bind to a bibliography entry", len(result["citation_map"]) >= 1)
        check("every binding carries a journal and a DOI",
              all(b["bib_journal"] and b["bib_doi"] for b in result["citation_map"]))
        check("numeric facts are traceable",
              result["consistency_report"]["numeric_traceable_overall"]
              == result["consistency_report"]["numeric_claims"])

        # Regression: a citation year must not be counted as a result value, and a
        # Methods/Results number must not be reported as needing a citation.
        check("a citation year is not counted as a result value",
              not any(n["value"] in ("2009", "2015", "2021")
                      for n in result["consistency_report"]["numeric_untraced"]))
        check("own measurements are not flagged as uncited claims",
              not any(i["kind"] == "numeric_claim_without_citation"
                      for i in result["consistency_report"]["citation_issues"]))

        # The verifier must accept its own output...
        vout = tmp / "vout"
        check("verifier accepts a traceable draft",
              run("--input", str(EXAMPLE), "--work", str(tmp / "vw"),
                  "--output", str(vout), "--verify", str(out / "manuscript.md")) == 0)

        # ...and reject a planted wrong number. This is the property the A/B test relies on.
        bad = tmp / "bad.md"
        text = (out / "manuscript.md").read_text(encoding="utf-8")
        bad.write_text(text.replace("192", "999", 1), encoding="utf-8")
        check("verifier rejects an invented number",
              run("--input", str(EXAMPLE), "--work", str(tmp / "bw"),
                  "--output", str(tmp / "bout"), "--verify", str(bad)) == 1)
        check("the rejected number is named",
              "999" in load(tmp / "bout" / "verify_report.json")["numbers_untraced"])

        print("\nall self-checks passed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
