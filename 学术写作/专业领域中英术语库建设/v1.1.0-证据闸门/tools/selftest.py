#!/usr/bin/env python3
"""Assert the five gates actually reject what they claim to reject.

Runs scripts/run.py against the synthetic fixture and against three mutated
copies of it, then checks the contract files. Exit 0 means every assertion
held. No network, no fixtures beyond what is in this bundle.

    python3 tools/selftest.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "scripts" / "run.py"
FIXTURE = ROOT / "fixtures" / "synthetic-c02"
CHECKS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    if condition:
        CHECKS.append(f"PASS {label}")
        return
    CHECKS.append(f"FAIL {label}{' — ' + detail if detail else ''}")


def run(input_dir: Path, out: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, str(RUN), "--input", str(input_dir),
         "--work", str(out.with_name(out.name + "-work")), "--output", str(out)],
        capture_output=True, text=True,
    )
    check(f"exit 0 for {input_dir.name}", proc.returncode == 0,
          proc.stderr.strip()[:200])
    result_path = out / "result.json"
    check(f"result.json exists for {input_dir.name}", result_path.is_file())
    return json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def copy_fixture(tmp: Path, name: str) -> Path:
    target = tmp / name
    shutil.copytree(FIXTURE, target)
    return target


def gate_of(pending: dict, zh: str) -> str:
    for row in pending["pending"]:
        if row["zh"] == zh:
            return row.get("gate", "")
    return ""


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)

        # 1. Baseline: the fixture must produce all eight files.
        out = tmp / "out"
        result = run(FIXTURE, out)
        for name in ("terms.json", "pending.json", "sources.json", "evidence.json",
                     "changes.json", "run-log.json", "summary.md", "result.json"):
            check(f"baseline wrote {name}", (out / name).is_file())
        terms = load(out / "terms.json")
        pending = load(out / "pending.json")
        evidence = load(out / "evidence.json")
        check("baseline collected 8 verified terms", terms["count"] == 8, str(terms["count"]))
        check("baseline kept 微孔 out of terms", all("微孔" not in t["zh"] for t in terms["terms"]))
        check("S04 lands in pending with scope_recorded", gate_of(pending, "微孔") == "scope_recorded",
              gate_of(pending, "微孔"))
        check("孔容/specific surface area rejected by concept_match",
              gate_of(pending, "孔容") == "concept_match")
        check("脱附/adsorption rejected by concept_match", gate_of(pending, "脱附") == "concept_match")
        check("孔容积 merged into 孔容 as an alias",
              any("孔容积" in t["aliases"] for t in terms["terms"]))
        check("merge recorded in changes.json",
              any(c["justification"] == "variant_form" for c in load(out / "changes.json")["changes"]))
        check("every evidence row is verified",
              all(row["verified"] for row in evidence["evidence"]))
        check("evidence IDs in terms all resolve",
              {e for t in terms["terms"] for e in t["evidence_ids"]}
              <= {row["id"] for row in evidence["evidence"]})
        check("result.json carries output_contract with case_id",
              result.get("output_contract", {}).get("case_id") == "SYNTH-C02")
        same_paper = [s for s in load(out / "sources.json")["sources"] if s["id"] == "S02b"]
        check("S02-supplement linked to the same literature, not a separate work",
              same_paper and same_paper[0]["same_paper_entries"] == ["S02"],
              str(same_paper))

        # 2. Case-supplied candidate with a paraphrased quote must fail quote_verified.
        #    Source-derived candidates always quote their own file, so quote drift can
        #    only be tested through the case-carried candidate path (C01/C03 style).
        drift = copy_fixture(tmp, "drift")
        case = load(drift / "case.json")
        case["candidates"] = [{
            "id": "TERM-paraphrase",
            "zh": "回滞环",
            "en": "hysteresis loop",
            "quote": "回滞环出现在孔道堵塞导致的压力滞后中",  # not verbatim anywhere
            "locator": "sources/S02.md:8",
            "source_id": "S02",
        }]
        (drift / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
        out_drift = tmp / "out-drift"
        run(drift, out_drift)
        drift_pending = load(out_drift / "pending.json")
        check("paraphrased quote rejected by quote_verified",
              any(r["id"] == "TERM-paraphrase" and r["gate"] == "quote_verified"
                  for r in drift_pending["pending"]),
              str([(r["id"], r.get("gate")) for r in drift_pending["pending"]]))

        # 3. Deleted source: a quote whose file is gone must not pass.
        gone = copy_fixture(tmp, "gone")
        (gone / "sources" / "S01.md").unlink()
        out_gone = tmp / "out-gone"
        run(gone, out_gone)
        gone_terms = load(out_gone / "terms.json")
        check("missing S01 yields no S01-backed terms",
              all("EV-S01" not in e for t in gone_terms["terms"] for e in t["evidence_ids"]))

        # 4. Case-supplied candidate whose locator points at the wrong line.
        shifted = copy_fixture(tmp, "shifted")
        case = load(shifted / "case.json")
        case["candidates"] = [{
            "id": "TERM-badline",
            "zh": "孔宽",
            "en": "pore width",
            "quote": "孔宽（pore width）按 IUPAC 分类用于区分微孔与中孔。",
            "locator": "sources/S02.md:2",  # real line is 9
            "source_id": "S02",
        }]
        (shifted / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        out_shift = tmp / "out-shift"
        run(shifted, out_shift)
        shifted_pending = load(out_shift / "pending.json")
        check("wrong line number rejected by locator_present",
              any(r["id"] == "TERM-badline" and r["gate"] == "locator_present"
                  for r in shifted_pending["pending"]),
              str([(r["id"], r.get("gate")) for r in shifted_pending["pending"]]))

    failures = [line for line in CHECKS if line.startswith("FAIL")]
    for line in CHECKS:
        print(line)
    print(f"\n{len(CHECKS) - len(failures)}/{len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
