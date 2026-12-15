#!/usr/bin/env python3
"""One-command synthetic run for the v2 layout/preservation example.

Produces its PNG and JSON only in a scratch directory so the skill bundle stays
text-only.  Prints the deliverable paths.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[1]
SCRIPT = SKILL / "scripts" / "layout.py"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default=None)
    args = parser.parse_args()
    work = Path(args.outdir) if args.outdir else Path(tempfile.mkdtemp(prefix="g04-v2-example-"))
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for name in ("plan.json", "case.json", "task.md", "font_rules.json"):
        shutil.copy2(HERE / name, work / name)
    run([sys.executable, HERE / "make_case.py", "--out", work / "original.png"])
    run([sys.executable, SCRIPT, "render", "--plan", work / "plan.json"])
    run([sys.executable, SCRIPT, "audit", "--plan", work / "plan.json"])
    run([sys.executable, SCRIPT, "finish", "--case", work / "case.json",
         "--plan", work / "plan.json", "--output", work / "output"])
    print("\nSynthetic example outputs:")
    for p in sorted((work / "output").iterdir()):
        print(" ", p, p.stat().st_size, "bytes")
    print("Scratch directory:", work)


if __name__ == "__main__":
    main()
