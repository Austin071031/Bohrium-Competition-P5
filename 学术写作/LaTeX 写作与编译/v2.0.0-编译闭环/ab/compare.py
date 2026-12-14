#!/usr/bin/env python3
"""Objective A/B comparison for the LaTeX compile-loop skill.

Scores both arms against the challenge's five rubric dimensions using only
fields present in each arm's result.json / diagnostics.json, then prints a
side-by-side table. Run from the skill root:

    python ab/compare.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "base-out"
SKILL = HERE / "skill-out"

# The 7 defects the A/B case was seeded with (file, line-or-None, label).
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
    """Return (found file:line tokens, found free-text kind tokens)."""
    diags = load(arm, "diagnostics.json")
    lines: set[str] = set()
    kinds: set[str] = set()
    if not diags:
        return lines, kinds
    # The skill writes a flat list; a hand-written arm may wrap it in an object.
    items = diags if isinstance(diags, list) else (diags.get("diagnostics") or [])
    for d in items:
        out = d
        f = (out.get("file") or "").replace("\\", "/")
        ln = out.get("line")
        if f and ln:
            lines.add("%s:%s" % (Path(f).name, ln))
        for key in ("kind", "code", "type"):
            if out.get(key):
                kinds.add(str(out[key]))
    return lines, kinds


def main() -> int:
    base_r, skill_r = load(BASE, "result.json"), load(SKILL, "result.json")
    if not base_r or not skill_r:
        print("missing arm outputs; run both arms first")
        return 1
    base_lines, base_kinds = arm_found(BASE)
    skill_lines, skill_kinds = arm_found(SKILL)

    def hit(file_: str, line: int) -> bool:
        return "%s:%s" % (file_, line) in skill_lines, "%s:%s" % (file_, line) in base_lines

    print("== Defect coverage (seeded defects) ==")
    print("%-46s %-8s %-8s" % ("defect", "skill", "base"))
    for code, f, ln, label in SEEDED:
        s, b = hit(f, ln)
        print("%-46s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))

    def has(obj, key) -> bool:
        return isinstance(obj, dict) and obj.get(key) not in (None, "", [], {})

    print("\n== Deliverable structure (fields the rubric grades) ==")
    checks = [
        ("output_contract present", has(skill_r, "output_contract"), has(base_r, "output_contract")),
        ("fact_source_map present", has(skill_r, "fact_source_map"), has(base_r, "fact_source_map")),
        ("version_boundary present", has(skill_r, "version_boundary"), has(base_r, "version_boundary")),
        ("uncertainty present", has(skill_r, "uncertainty"), has(base_r, "uncertainty")),
        ("structure error code present", "E-TAB-COL" in skill_kinds or "E-TAB-COL" in skill_lines,
         "table_row_column_mismatch" in base_kinds),
        ("consistent error taxonomy", has(skill_r, "error_taxonomy"), False),
        ("cross-reference report", has(skill_r, "cross_references")
         and has(skill_r["cross_references"], "resolved_ref_ratio"),
         False),
        ("reproducibility manifest w/ sha", has(skill_r, "reproducibility_manifest")
         and any(i.get("sha256") for i in skill_r["reproducibility_manifest"].get("inputs", [])), False),
        ("compile evidence block", has(skill_r, "compile") and "engine" in skill_r["compile"], False),
        ("editable artifacts tree", (SKILL / "artifacts" / "main.tex").is_file(),
         (BASE / "artifacts" / "main.tex").is_file()),
    ]
    print("%-38s %-8s %-8s" % ("check", "skill", "base"))
    for label, s, b in checks:
        print("%-38s %-8s %-8s" % (label, "yes" if s else "no", "yes" if b else "no"))

    # deterministic diagnostic count per arm
    def count(arm, key="diagnostics"):
        d = load(arm, "diagnostics.json")
        if isinstance(d, list):
            return len(d)
        return len((d or {}).get(key) or [])

    print("\n== Counts ==")
    print("skill diagnostics: %d | base diagnostics: %d" % (count(SKILL), count(BASE)))
    print("skill status: %s | base status: %s" % (skill_r.get("status"), base_r.get("status")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
