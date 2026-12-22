#!/usr/bin/env python3
"""Run the synthetic claim-gate example and assert gated claims."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        inp, work, out = tmp_path / "input", tmp_path / "work", tmp_path / "output"
        (inp / "artifacts").mkdir(parents=True)
        for name in ("case.json", "task.md", "material.json", "organizer-supplied-scope.json"):
            (inp / name).write_text((ROOT / "examples/synthetic" / name).read_text(encoding="utf-8"), encoding="utf-8")
        fig = inp / "artifacts" / "synth-fig1.png"
        subprocess.check_call([sys.executable, str(ROOT / "examples/synthetic/make_figure.py"), "--out", str(fig)])
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "scripts/run.py"),
                "--case", str(inp / "case.json"),
                "--input-root", str(inp),
                "--work", str(work),
                "--output", str(out),
            ]
        )
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
        assert result["case_id"] == "synthetic-claim-gate-001"
        texts = " ".join(c["text"] for c in result["claims"])
        assert "9.4" in texts, texts
        assert "999" not in texts, texts
        reasons = json.dumps(result["uncertainties"], ensure_ascii=False)
        assert "999" in reasons, reasons
        for claim in result["claims"]:
            assert claim["evidence"], claim
            assert claim["kind"] in {"direct", "inferred", "undetermined"}
        assert audit["accepted"], audit
        assert fig.stat().st_size > 0
        print("PASS figure-claim-gate synthetic", result["status"], "claims", len(result["claims"]))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
