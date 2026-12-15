#!/usr/bin/env python3
"""export-spec-ledger entry point.

Contest contract:
    python3 export_artwork.py <requirements.json> <plot_script.py> <output_dir>

Directories may be passed instead of the two input files; the requirement JSON
(with physical size / format / colour / compression / fonts / transparency /
line width / size limit fields) and the Python script defining make_figure()
are then discovered inside the directory.  The output directory receives the
figure named by file_name, preflight.json and result.json.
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
