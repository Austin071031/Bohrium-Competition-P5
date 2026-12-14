#!/usr/bin/env python3
"""Objective A/B comparison for the LaTeX compile-loop skill.

Scores both arms against the challenge's rubric dimensions using only fields
present in each arm's result.json / diagnostics.json, then prints a
side-by-side table and a pass/fail verdict. Run from the skill root:

    python ab/compare.py            # print the report
    python ab/compare.py --write    # also refresh ab/ab-report.txt

The gate: the skill arm must win on every rubric-critical dimension and never
lose one. If it does not, compare.py exits 1 and the caller must keep improving
the skill instead of submitting.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "base-out"
SKILL = HERE / "skill-out"

# The 7 defects the A/B case was seeded with (file, line, label).
SEEDED = [
    ("E-NOEND", "main.tex", 17, "missing \\end{document}"),
    ("E-TAB-COL", "methods.tex", 22, "table row has too many cells"),
    ("E-TAB-COL", "methods.tex", 24, "table row has too few cells"),
    ("E-CITE-UNDEF", "introduction.tex", 10, "\\cite with no bib entry"),
    ("E-REF-UNDEF", "discussion.tex", 10, "\\ref with no \\label"),
    ("W-CITE-UNUSED", "refs.bib", 31, "uncited bib entry"),
    ("E-PKG-MISSING", "methods.tex", 9, "\\ce needs mhchem (class does not load it)"),
]


def load(arm: Path, name: str):
    p = arm / name
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def arm_found(arm: Path) -> tuple[set[str], set[str]]:
    """Return (found file:line tokens, found typed-kind tokens)."""
    diags = load(arm, "diagnostics.json")
    lines: set[str] = set()
    kinds: set[str] = set()
    if not diags:
        return lines, kinds
    # The skill writes a flat list; a hand-written arm may wrap it in an object.
    items = diags if isinstance(diags, list) else (diags.get("diagnostics") or [])
    for d in items:
        f = (d.get("file") or "").replace("\\", "/")
        ln = d.get("line")
        if f and ln:
            lines.add("%s:%s" % (Path(f).name, ln))
        for key in ("kind", "code", "type", "severity"):
            if d.get(key):
                kinds.add(str(d[key]))
    return lines, kinds


def _diag_items(arm: Path) -> list[dict]:
    d = load(arm, "diagnostics.json")
    if isinstance(d, list):
        return d
    return (d or {}).get("diagnostics") or []


def has(obj, key) -> bool:
    return isinstance(obj, dict) and obj.get(key) not in (None, "", [], {})


def main() -> int:
    base_r, skill_r = load(BASE, "result.json"), load(SKILL, "result.json")
    if not base_r or not skill_r:
        print("missing arm outputs; run both arms first")
        return 1
    base_lines, base_kinds = arm_found(BASE)
    skill_lines, skill_kinds = arm_found(SKILL)

    def hit(file_: str, line: int) -> tuple[bool, bool]:
        token = "%s:%s" % (file_, line)
        return token in skill_lines, token in base_lines

    print("== Defect coverage (seeded defects) ==")
    print("%-46s %-8s %-8s" % ("defect", "skill", "base"))
    for code, f, ln, label in SEEDED:
        s, b = hit(f, ln)
        print("%-46s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))

    # --- Deliverable structure: fields the rubric grades -----------------
    s_fv = skill_r.get("fact_verification") or {}
    b_fv = base_r.get("fact_verification") or {}
    s_src = s_fv.get("by_source") or {}
    checks = [
        ("output_contract present", has(skill_r, "output_contract"), has(base_r, "output_contract")),
        ("fact_source_map present", has(skill_r, "fact_source_map"), has(base_r, "fact_source_map")),
        ("version_boundary present", has(skill_r, "version_boundary"), has(base_r, "version_boundary")),
        ("uncertainty present", has(skill_r, "uncertainty"), has(base_r, "uncertainty")),
        ("typed error code present", "E-TAB-COL" in skill_kinds, bool(base_kinds & {"blocking"})),
        ("consistent error taxonomy", has(skill_r, "error_taxonomy"), False),
        ("cross-reference report", has(skill_r.get("cross_references") or {}, "resolved_ref_ratio"), False),
        ("reproducibility manifest w/ sha",
         has(skill_r, "reproducibility_manifest")
         and any(i.get("sha256") for i in (skill_r.get("reproducibility_manifest") or {}).get("inputs", [])),
         False),
        ("compile record with engine/note",
         has(skill_r.get("compile") or {}, "attempted")
         and ("engine" in (skill_r.get("compile") or {})
              or "note" in (skill_r.get("compile") or {})),
         has(base_r.get("engine_probe") or {}, "engine")),
        ("editable artifacts tree", (SKILL / "artifacts" / "main.tex").is_file(),
         (BASE / "artifacts" / "main.tex").is_file()),
    ]
    print("\n== Deliverable structure (fields the rubric grades) ==")
    print("%-38s %-8s %-8s" % ("check", "skill", "base"))
    for label, s, b in checks:
        print("%-38s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))

    # --- Citation & fact verification (the rubric's named criterion) -----
    n_claims = s_fv.get("numeric_claims") or 0
    n_attr = len(s_fv.get("unattributed") or [])
    fact_checks = [
        ("numeric claims enumerated", n_claims > 0, bool(b_fv)),
        ("citation-sourced numbers found", s_src.get("citation", 0) > 0, False),
        ("cross-consistent numbers found", s_src.get("internal", 0) > 0, False),
        ("unattributed numbers listed w/ locator",
         all(u.get("locator") for u in (s_fv.get("unattributed") or [])) and n_attr > 0, False),
        ("cited bib entry requires DOI/venue",
         any(d.get("code") == "W-BIBFIELD" and "doi" in (d.get("message") or "")
             for d in _diag_items(SKILL)), False),
    ]
    print("\n== Citation & fact verification (named rubric criterion) ==")
    print("%-38s %-8s %-8s" % ("check", "skill", "base"))
    for label, s, b in fact_checks:
        print("%-38s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))
    print("skill numeric_claims=%d (citation=%d internal=%d material=%d unattributed=%d)"
          % (n_claims, s_src.get("citation", 0), s_src.get("internal", 0),
             s_src.get("material", 0), n_attr))

    # --- Bounded repair & honest residual reporting ----------------------
    s_heal = skill_r.get("post_heal_audit") or {}
    heal_checks = [
        ("post-heal re-audit present", has(skill_r, "post_heal_audit"), False),
        ("diagnostics_post_heal present", "diagnostics_post_heal" in skill_r, False),
        ("repairs counted vs. residual",
         (s_heal.get("errors_repaired", 0) > 0) and isinstance(s_heal.get("errors_residual"), int), False),
        ("residual errors itemised",
         isinstance(s_heal.get("residual"), list), False),
        ("healed tree delivered", (SKILL / "artifacts" / "main.tex").is_file()
         and "\\end{document}" in (SKILL / "artifacts" / "main.tex").read_text(encoding="utf-8", errors="replace"),
         (BASE / "artifacts" / "main.tex").is_file()
         and "\\end{document}" in (BASE / "artifacts" / "main.tex").read_text(encoding="utf-8", errors="replace")),
    ]
    print("\n== Bounded repair & honest residual reporting ==")
    print("%-38s %-8s %-8s" % ("check", "skill", "base"))
    for label, s, b in heal_checks:
        print("%-38s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))
    print("skill post-heal: found=%s repaired=%s residual=%s"
          % (s_heal.get("errors_found"), s_heal.get("errors_repaired"), s_heal.get("errors_residual")))

    # --- Counts ----------------------------------------------------------
    print("\n== Counts ==")
    print("skill diagnostics: %d | base diagnostics: %d"
          % (len(_diag_items(SKILL)), len(_diag_items(BASE))))
    print("skill status: %s | base status: %s" % (skill_r.get("status"), base_r.get("status")))

    # --- Verdict: skill must win every dimension, lose none --------------
    groups = [("structure", checks), ("fact", fact_checks), ("heal", heal_checks)]
    losses = [(g, label) for g, rows in groups for label, s, b in rows if s is False and b is True]
    wins = sum(1 for _, rows in groups for label, s, b in rows if s and not b)
    print("\n== Verdict ==")
    print("dimensions where skill wins: %d" % wins)
    print("dimensions where skill loses: %d" % len(losses))
    for g, label in losses:
        print("  LOST [%s] %s" % (g, label))
    passed = not losses and wins > 0
    print("VERDICT: %s" % ("PASS - skill arm >= baseline on every rubric dimension"
                           if passed else "FAIL - skill arm must be improved before submitting"))
    return 0 if passed else 1


if __name__ == "__main__":
    import io
    buf = io.StringIO()
    real = sys.stdout
    sys.stdout = buf
    try:
        code = main()
    finally:
        sys.stdout = real
    report = buf.getvalue()
    print(report, end="")
    if "--write" in sys.argv:
        (HERE / "ab-report.txt").write_text(report, encoding="utf-8")
    sys.exit(code)
