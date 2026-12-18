#!/usr/bin/env python3
"""Self-check for the LaTeX compile-diagnostics skill.

Builds a throwaway fixture in a temp dir, runs scripts/run.py against it, and
asserts the deterministic behaviours the skill promises. No official case and no
TeX engine required. Exit 0 = all assertions pass.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "run.py"

MAIN = r"""\documentclass{article}
\usepackage{booktabs}
\usepackage{graphicx}
\usepackage{tikz}
\usepackage{xcolor}
\usepackage{cleveref}
\usepackage{hyperref}
\usepackage{amssymb}
\usepackage{amsmath}
\title{Selftest}
\begin{document}
\input{sec}
\bibliography{refs}
"""
SEC = r"""\section{Results}
\label{sec:res}
Cells gave 128.4, 131.0 and 126.9 mAh g$^{-1}$ (Table~\ref{tab:x}).
Chemistry used \ce{H2O}; citations use \citep{known}.
A stray reference \ref{eq:absent} and a ghost citation \cite{ghost} appear here,
alongside a healthy one \cite{known} that should still warn about a missing DOI.
\begin{tabular}{lcc}
a & 128.4 & 2 \\
b & 3 \\
\end{tabular}
\begin{itemize}
\item never closed
"""
BIB = r"""@article{known,
  author = {Doe, J.},
  title = {A Known Work},
  journal = {J. Test},
  year = {2020}
}
@misc{orphan,
  author = {Nobody, N.},
  title = {Never Cited},
  year = {2019}
}
"""


def build_fixture(root: Path) -> Path:
    inp = root / "input"
    inp.mkdir(parents=True, exist_ok=True)
    (inp / "main.tex").write_text(MAIN, encoding="utf-8")
    (inp / "sec.tex").write_text(SEC, encoding="utf-8")
    (inp / "refs.bib").write_text(BIB, encoding="utf-8")
    (inp / "case.json").write_text(json.dumps({
        "case_id": "selftest-001",
        "materials": {"main": "main.tex", "sections_dir": "sec.tex", "bibliography": "refs.bib"},
        "output_contract": {"required": ["target_artifact", "fact_source_map", "version_boundary"]},
    }), encoding="utf-8")
    (inp / "task.md").write_text("Compile and repair. Required sections: Methods, Results.",
                                 encoding="utf-8")
    return inp


def run_fixture(inp: Path, root: Path) -> dict:
    out = root / "out"
    work = root / "work"
    proc = subprocess.run([sys.executable, str(RUN), "--input", str(inp),
                           "--work", str(work), "--output", str(out)],
                          capture_output=True, text=False, timeout=120)
    assert proc.returncode == 0, "run.py exited %s: %s" % (
        proc.returncode, (proc.stderr or b"").decode("utf-8", "replace")[-800:])
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    return {"result": result, "out": out, "work": work}


def codes(result: dict) -> set[str]:
    return {d["code"] for d in result["diagnostics"]}


def check() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        inp = build_fixture(root)
        run = run_fixture(inp, root)
        result = run["result"]

        def expect(name: str, cond: bool) -> None:
            if not cond:
                failures.append(name)

        expect("status is a valid value", result["status"] in {"success", "partial", "undetermined", "refused"})
        expect("case_id preserved", result["case_id"] == "selftest-001")
        expect("main_tex points at artifacts", (result["target_artifact"]["main_tex"] or "").startswith("artifacts"))
        expect("relative layout preserved", (run["out"] / "artifacts" / "sec.tex").is_file())
        expect("bibliography copied", (run["out"] / "artifacts" / "refs.bib").is_file())
        got = codes(result)
        expect("E-TAB-COL detected", "E-TAB-COL" in got)
        expect("E-REF-UNDEF detected", "E-REF-UNDEF" in got)
        expect("E-CITE-UNDEF detected", "E-CITE-UNDEF" in got)
        expect("E-UNCLOSED-ENV detected", "E-UNCLOSED-ENV" in got)
        expect("W-CITE-UNUSED detected", "W-CITE-UNUSED" in got)
        expect("no false E-PKG-MISSING for loaded booktabs/graphicx",
               not any(d["code"] == "E-PKG-MISSING" and d.get("package") in {"booktabs", "graphicx"}
                       for d in result["diagnostics"]))
        expect("every diagnostic has file", all(d.get("file") for d in result["diagnostics"]))
        expect("every error has a suggested fix", all(d.get("suggested_fix") for d in result["diagnostics"]
                                                      if d["severity"] == "error"))
        expect("taxonomy counts sum to total",
               sum(b["count"] for b in result["error_taxonomy"]["by_code"]) == len(result["diagnostics"]))
        xrefs = result["cross_references"]
        expect("refs_unresolved lists eq:absent", "eq:absent" in xrefs["refs_unresolved"])
        expect("citations_unresolved lists ghost", "ghost" in xrefs["citations_unresolved"])
        expect("orphan bib entry flagged", "orphan" in xrefs["bib_entries_never_cited"])
        expect("manifest hashes every input", len(result["reproducibility_manifest"]["inputs"]) >= 3)
        expect("engine absence recorded honestly",
               result["compile"]["engine"] is not None or "no tex engine" in result["compile"]["note"].lower())
        expect("change_records present", len(result["change_records"]) >= 4)
        fv = result["fact_verification"]
        expect("fact_verification counts numeric claims", fv["numeric_claims"] >= 3)
        expect("fact_verification classifies sources",
               set(fv["by_source"]) <= {"citation", "material", "internal", "unattributed"})
        expect("repeated value classified as internal",
               fv["by_source"].get("internal", 0) >= 1)
        expect("unattributed numbers listed with locator",
               all(u.get("locator") for u in fv["unattributed"]))
        # cited but DOI-less entry must be flagged now
        expect("cited entry missing DOI flagged",
               any(d["code"] == "W-BIBFIELD" and "doi" in d["message"]
                   for d in result["diagnostics"]))
        expect("fact_verification.json on disk", (run["out"] / "fact_verification.json").is_file())

        # v2.2 package/template healing assertions
        expect("package order conflict detected", "E-PKG-ORDER" in got)
        expect("missing natbib/mhchem detected", "E-PKG-MISSING" in got)
        healed = (run["out"] / "artifacts" / "main.tex").read_text(encoding="utf-8")
        expect("xcolor moved before tikz",
               healed.index("\\usepackage{xcolor}") < healed.index("\\usepackage{tikz}"))
        expect("amsmath moved before amssymb",
               healed.index("\\usepackage{amsmath}") < healed.index("\\usepackage{amssymb}"))
        expect("hyperref moved before cleveref",
               healed.index("\\usepackage{hyperref}") < healed.index("\\usepackage{cleveref}"))
        expect("missing packages injected",
               any(ln.strip() == "\\usepackage{natbib}" for ln in healed.splitlines())
               and any("mhchem" in ln for ln in healed.splitlines() if "\\usepackage" in ln))
        skill_root = Path(__file__).resolve().parents[1]
        banned = {".cls", ".sty", ".bst", ".clo", ".def", ".pdf", ".png", ".docx", ".pptx"}
        shipped = [p.relative_to(skill_root).as_posix() for p in skill_root.rglob("*")
                   if p.is_file() and p.suffix.lower() in banned and "__pycache__" not in p.parts]
        expect("skill tree ships no class or binary resource", shipped == [])
        expect("bibliographystyle inserted", "\\bibliographystyle{" in healed)
        expect("package_graph present and conflict-free",
               result["package_graph"]["load_order_conflicts"] == [])
        expect("template_compliance present",
               result["template_compliance"]["applicable"] is True)
        expect("missing author flagged not invented",
               "author" in result["template_compliance"]["absent"]
               and "W-TEMPLATE-META" in got)
        expect("completeness accounting present",
               result["completeness"]["blocking_found"] >= result["completeness"]["blocking_repaired"])
        expect("determinism: package versions recorded",
               isinstance(result["reproducibility_manifest"].get("packages"), list))
        expect("unresolved cite has candidate list", "cite_candidates" in xrefs)

        # determinism: a second run writes byte-identical result.json
        first = (run["out"] / "result.json").read_text(encoding="utf-8")
        run2 = run_fixture(inp, root)
        second = (run2["out"] / "result.json").read_text(encoding="utf-8")
        expect("deterministic result.json", first == second)

    if failures:
        print("SELFTEST FAILED (%d):" % len(failures))
        for f in failures:
            print("  - " + f)
        return 1
    print("SELFTEST PASSED: all assertions hold")
    return 0


if __name__ == "__main__":
    sys.exit(check())
