#!/usr/bin/env python3
"""Root entry point.  The implementation lives in scripts/plot_cycles.py.

    python3 plot_cycles.py <data.csv> <requirements.json> <output_dir>
"""
from pathlib import Path
import runpy
import sys

TARGET = Path(__file__).resolve().parent / "scripts" / "plot_cycles.py"
if not TARGET.is_file():
    sys.stderr.write(f"missing implementation: {TARGET}\n")
    raise SystemExit(2)
sys.argv[0] = str(TARGET)
runpy.run_path(str(TARGET), run_name="__main__")
