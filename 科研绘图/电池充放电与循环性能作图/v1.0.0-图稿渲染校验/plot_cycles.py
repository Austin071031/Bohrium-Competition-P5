#!/usr/bin/env python3
"""Root entry point.  The implementation lives in scripts/plot_cycles.py.

    python3 plot_cycles.py <data.csv> <requirements.json> <output_dir>
    python3 scripts/verify_figure.py <output_dir>
"""
from pathlib import Path
import runpy
import sys

SCRIPT_DIR = Path(__file__).resolve().parent / "scripts"
TARGET = SCRIPT_DIR / "plot_cycles.py"
if not TARGET.is_file():
    sys.stderr.write(f"missing implementation: {TARGET}\n")
    raise SystemExit(2)
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
sys.argv[0] = str(TARGET)
runpy.run_path(str(TARGET), run_name="__main__")
