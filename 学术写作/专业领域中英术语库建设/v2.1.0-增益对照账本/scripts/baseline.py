#!/usr/bin/env python3
"""Baseline Agent arm for the controlled comparison (no evidence gates).

Same inputs, same loader, same candidate patterns, same Python runtime and same
offline budget as scripts/run.py; the only difference is that every extracted
pair is emitted as collected with no quote, locator, source-status, support-type
or concept check. Used only to measure the gain of the gated pipeline.

    python3 scripts/baseline.py --input <case-dir> --output <out-dir>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402  (the gated pipeline; reused for identical input loading)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    input_dir, output_dir = Path(args.input), Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    case, case_path, _err = run.load_case(input_dir)
    case_dir = case_path.parent if case_path else input_dir
    records, _ = run.load_sources(input_dir, case_dir, case)
    terms: dict[tuple[str, str], dict] = {}
    for cand in run.extract_from_records(records):
        key = (cand["zh"].lower(), cand["en"].lower())
        terms.setdefault(key, {
            "term_id": f"NAIVE-{len(terms)+1:03d}",
            "zh": cand["zh"], "en": cand["en"],
            "definition": "", "usage_boundary": "",
            "aliases": [], "evidence_ids": [],
            "status": "collected",
            "status_reason": "extracted by pattern; no evidence check",
            "origin": f"baseline:{cand['locator']}",
        })
    payload = {
        "schema": "terms/baseline-v1",
        "count": len(terms),
        "terms": list(terms.values()),
        "note": "Baseline arm: same extractor, no quote/locator/status/support/concept gates.",
    }
    (output_dir / "terms.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "baseline-log.json").write_text(json.dumps({
        "arm": "baseline_naive_extractor",
        "duration_ms": int((time.time() - started) * 1000),
        "emitted_terms": len(terms),
        "network_used": False,
        "evidence_fields": [],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
