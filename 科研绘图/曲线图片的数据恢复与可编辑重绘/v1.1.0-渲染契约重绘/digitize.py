#!/usr/bin/env python3
"""Contest-fixed CLI entry for the B direction.

The task requires `digitize.py IMAGE META OUTDIR`.  The implementation lives
in recover.py; this alias makes both the fixed three-argument call and the
zero-argument auto-discovery form work.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from recover import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv))
