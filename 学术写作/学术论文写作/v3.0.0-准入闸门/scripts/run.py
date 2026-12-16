#!/usr/bin/env python3
"""Backward-compatible entrypoint: forwards to admit.py."""
import subprocess
import sys
from pathlib import Path

raise SystemExit(subprocess.call([sys.executable, str(Path(__file__).resolve().parent / "admit.py"), *sys.argv[1:]]))
