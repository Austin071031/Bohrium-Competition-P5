#!/usr/bin/env python3
"""Run the synthetic minimal example end-to-end and assert the observed contract.

Outputs are written to a temporary directory and removed.  No file in the
skill bundle is modified.  This is a self-check of the shipped code, not an
official contest case.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
EXAMPLE = SKILL / "examples" / "minimal"
EXPECT = {"tiff": "TIFF", "pdf": "PDF", "eps": "EPS"}


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="export_spec_ledger_selftest_"))
    try:
        ok = True
        for key, fmt in EXPECT.items():
            req = EXAMPLE / f"requirements_{key}.json"
            out = tmp / key
            out.mkdir()
            cmd = [sys.executable, str(SKILL / "export_artwork.py"),
                   str(req), str(EXAMPLE / "make_figure.py"), str(out)]
            env = dict(__import__("os").environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=240)
            pf = out / "preflight.json"
            rs = out / "result.json"
            if p.returncode != 0 or not pf.is_file() or not rs.is_file():
                print(f"FAIL {key}: exit={p.returncode} stderr={p.stderr[-400:]}")
                ok = False
                continue
            pre = json.loads(pf.read_text())
            res = json.loads(rs.read_text())
            file_ok = pre.get("file", {}).get("format") == fmt
            good = bool(pre.get("all_pass")) and res.get("status") == "success" and file_ok
            print(f"{'PASS' if good else 'FAIL'} {key}: all_pass={pre.get('all_pass')} "
                  f"status={res.get('status')} format={pre.get('file', {}).get('format')} "
                  f"checks={pre.get('passed_count')}/{pre.get('check_count')}")
            if not good:
                print("  failed:", pre.get("failed_checks"), "uncertainty:", pre.get("uncertainty"))
                ok = False
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
