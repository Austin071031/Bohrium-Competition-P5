#!/usr/bin/env python3
"""End-to-end self-test of the three synthetic examples."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "minimal"


def main() -> int:
    failures = []
    for fmt in ("tiff", "pdf", "eps"):
        req = EX / f"requirements_{fmt}.json"
        plot = EX / "make_figure.py"
        with tempfile.TemporaryDirectory(prefix=f"render-gate-{fmt}-") as td:
            out = Path(td) / "out"
            env = os.environ.copy()
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            p = subprocess.run(
                [sys.executable, str(ROOT / "export_artwork.py"), str(req), str(plot), str(out)],
                capture_output=True, text=True, env=env, timeout=600)
            ok = True
            reason = []
            if p.returncode != 0:
                ok = False
                reason.append(f"exit {p.returncode}")
            try:
                result = json.loads((out / "result.json").read_text(encoding="utf-8"))
                preflight = json.loads((out / "preflight.json").read_text(encoding="utf-8"))
            except Exception as exc:
                failures.append((fmt, f"cannot read reports: {exc}"))
                print(f"FAIL {fmt}: cannot read reports: {exc}")
                if p.stderr:
                    print(p.stderr[-1200:])
                continue
            if result.get("status") != "success":
                ok = False
                reason.append(f"status={result.get('status')}")
            if not preflight.get("all_pass"):
                ok = False
                reason.append(f"all_pass={preflight.get('all_pass')} failed={preflight.get('failed_checks')}")
            if not result.get("case_id"):
                ok = False
                reason.append("case_id missing")
            if not (out / preflight.get("file", {}).get("name", "missing")).is_file():
                ok = False
                reason.append("figure missing")
            gate = (preflight.get("gate") or {})
            if gate.get("render_gate_applicable"):
                if not (gate.get("render_gate_pass") and (gate.get("render_gate") or {}).get("match")):
                    ok = False
                    reason.append("render gate did not pass")
            else:
                unv = " ".join(preflight.get("unverified") or [])
                if "render gate unavailable" not in unv:
                    ok = False
                    reason.append("render gate neither measured nor honestly marked unavailable")
            if (result.get("output_contract") or {}).get("figure") != preflight.get("file", {}).get("name"):
                ok = False
                reason.append("output_contract.figure does not match the figure")
            if ok:
                m = (gate.get("render_gate") or {})
                print(f"PASS {fmt}: all_pass=True status=success render_gate="
                      f"{'pass' if gate.get('render_gate_applicable') else 'unavailable'}"
                      + (f" mask_mismatch={m.get('mask_mismatch')}" if m else ""))
            else:
                failures.append((fmt, "; ".join(reason)))
                print(f"FAIL {fmt}: {'; '.join(reason)}")
                if p.stderr:
                    print(p.stderr[-1200:])
    if failures:
        print(f"FAILED {len(failures)}/3")
        return 1
    print("PASS 3/3 synthetic examples")
    return 0


if __name__ == "__main__":
    sys.exit(main())
