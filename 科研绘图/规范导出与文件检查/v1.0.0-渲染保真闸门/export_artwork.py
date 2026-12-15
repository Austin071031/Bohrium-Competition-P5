#!/usr/bin/env python3
"""render-fidelity-gate entry point.

Contest contract:
    python3 export_artwork.py <requirements.json> <plot_script.py> <output_dir>

The figure is exported, then the finished file is independently rendered and
compared with a reference render of the prepared figure.  The report records
that gate and the chosen layout candidate.  Directories are accepted as a
fallback and searched for the requirement JSON and the script containing
make_figure().
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
os.environ.setdefault("MPLBACKEND", "Agg")
sys.path.insert(0, str(HERE / "scripts"))

from pipeline import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
