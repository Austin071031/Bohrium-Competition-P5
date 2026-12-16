#!/usr/bin/env python3
"""One-command local run of the synthetic v1.1 bilingual example (text files only).

It creates a scratch directory, generates original.png there, runs the real
inventory -> build -> finish pipeline, and prints the deliverable paths.  No
binary is written next to this script.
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
SCRIPT = SKILL / "scripts" / "ledger.py"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default=None,
                        help="scratch/output directory (default: a fresh temporary directory)")
    args = parser.parse_args()
    out = Path(args.outdir) if args.outdir else Path(tempfile.mkdtemp(prefix="g04-v1-example-"))
    if out.exists():
        shutil.rmtree(out)
    (out / "input").mkdir(parents=True)
    (out / "work").mkdir(parents=True)
    (out / "output").mkdir(parents=True)
    for name in ("case.json", "task.md", "capability_scope.json", "font_rules.json", "terms.json"):
        shutil.copy2(HERE / name, out / "input" / name)
    run([sys.executable, HERE / "make_case.py", "--out", out / "input" / "original.png"])
    python = sys.executable
    run([python, SCRIPT, "inventory", "--input", out / "input", "--work", out / "work"])
    run([python, SCRIPT, "build", "--input", out / "input", "--work", out / "work",
         "--terms", out / "input" / "terms.json", "--language", "bilingual", "--style", "sans"])
    run([python, SCRIPT, "finish", "--case", out / "input" / "case.json",
         "--work", out / "work", "--output", out / "output"])
    print("\nSynthetic example outputs:")
    for p in sorted((out / "output").iterdir()):
        print(" ", p, p.stat().st_size, "bytes")
    print("Scratch directory:", out)


if __name__ == "__main__":
    main()
