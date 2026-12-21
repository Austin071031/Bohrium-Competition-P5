#!/usr/bin/env python3
"""Controlled comparison: gated pipeline vs baseline Agent arm.

Runs both arms on every synthetic example with the same input directory, the
same Python runtime, the same tool call (python3 script) and the same offline
budget, then writes one aggregated record to examples/comparison/results.json.

    python3 scripts/compare.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples" / "synthetic"
CASES = {
    "synthetic-build": EXAMPLES / "build",
    "synthetic-audit": EXAMPLES / "audit",
    "synthetic-maintain": EXAMPLES / "maintain",
    "synthetic-hypothesis": EXAMPLES / "hypothesis",
    "domain-materials": ROOT / "examples" / "domain-materials",
}


def main() -> int:
    results = {
        "protocol": {
            "same_input": True,
            "same_model": "no LLM in either arm; deterministic local scripts",
            "same_tools": "python3 script, offline, one process per arm",
            "same_budget": "no network, no external calls, one pass over the case directory",
            "arms": {
                "baseline": "scripts/baseline.py — same extractor, no gates",
                "gated": "scripts/run.py — seven ordered gates + ledger",
            },
        },
        "cases": {},
    }
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for case, input_dir in CASES.items():
            gated_out, base_out = tmp_path / case / "gated", tmp_path / case / "baseline"
            t0 = time.time()
            gated_proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "run.py"),
                 "--input", str(input_dir), "--work", str(tmp_path / case / "work"),
                 "--output", str(gated_out)],
                capture_output=True, text=True,
            )
            gated_ms = int((time.time() - t0) * 1000)
            t1 = time.time()
            base_proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "baseline.py"),
                 "--input", str(input_dir), "--output", str(base_out)],
                capture_output=True, text=True,
            )
            base_ms = int((time.time() - t1) * 1000)
            gated_terms = json.loads((gated_out / "terms.json").read_text(encoding="utf-8"))
            gated_pending = json.loads((gated_out / "pending.json").read_text(encoding="utf-8"))
            gated_result = json.loads((gated_out / "result.json").read_text(encoding="utf-8"))
            base_terms = json.loads((base_out / "terms.json").read_text(encoding="utf-8"))

            gated_keys = {(t["zh"].lower(), t["en"].lower()) for t in gated_terms["terms"]}
            accepted_valid = sum(
                1 for t in base_terms["terms"]
                if (t["zh"].lower(), t["en"].lower()) in gated_keys)
            accepted_invalid = len(base_terms["terms"]) - accepted_valid
            traceable = sum(1 for t in gated_terms["terms"] if t.get("evidence_ids"))
            results["cases"][case] = {
                "gated": {
                    "exit": gated_proc.returncode,
                    "collected": gated_terms["count"],
                    "pending": gated_pending["count"],
                    "traceable_terms": traceable,
                    "traceable_share": round(traceable / gated_terms["count"], 4) if gated_terms["count"] else None,
                    "ledger_balanced": gated_result.get("ledger_balanced"),
                    "duration_ms": gated_ms,
                    "gates_blocked": gated_result.get("comparison", {}).get("gated", {}).get("result", {}).get("gates_blocked"),
                },
                "baseline": {
                    "exit": base_proc.returncode,
                    "collected": base_terms["count"],
                    "accepted_valid_pairs": accepted_valid,
                    "accepted_wrong_or_unsupported": accepted_invalid,
                    "traceable_terms": 0,
                    "traceable_share": 0.0 if base_terms["count"] else None,
                    "ledger_balanced": None,
                    "duration_ms": base_ms,
                },
                "delta": {
                    "wrong_or_unsupported_kept_out": accepted_invalid,
                    "verified_terms": gated_terms["count"],
                    "verified_term_share": round(accepted_valid / base_terms["count"], 4)
                    if base_terms["count"] else None,
                },
            }
            print(f"{case}: gated {gated_terms['count']} collected / {gated_pending['count']} pending; "
                  f"baseline {base_terms['count']} collected, {accepted_invalid} wrong/unsupported")
    totals = {"gated_verified_terms": 0, "baseline_pairs": 0, "baseline_valid": 0,
              "baseline_wrong_or_unsupported": 0, "baseline_traceable_terms": 0}
    for item in results["cases"].values():
        totals["gated_verified_terms"] += item["gated"]["collected"]
        totals["baseline_pairs"] += item["baseline"]["collected"]
        totals["baseline_valid"] += item["baseline"]["accepted_valid_pairs"]
        totals["baseline_wrong_or_unsupported"] += item["baseline"]["accepted_wrong_or_unsupported"]
        totals["baseline_traceable_terms"] += item["baseline"]["traceable_terms"]
    results["totals"] = totals
    target = ROOT / "examples" / "comparison" / "results.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
