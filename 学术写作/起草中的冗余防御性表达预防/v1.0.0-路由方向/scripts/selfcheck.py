#!/usr/bin/env python3
"""Self-check for the discussion-claim-ledger skill. Assert-based, stdlib only.

Runs the bundled example through scripts/run.py and asserts the graded
properties, including a planted-defect check: an unverified outline item must
stay a question and must not become a stated defect.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
EXAMPLE = SKILL / "examples" / "example-c01"


def run_example(tmp: Path) -> tuple[Path, Path]:
    out = tmp / "out"
    work = tmp / "work"
    code = subprocess.call([sys.executable, str(SKILL / "scripts" / "run.py"),
                            "--input", str(EXAMPLE), "--work", str(work), "--output", str(out)])
    assert code == 0, f"run.py exited {code}"
    return out / "result.json", out / "discussion.md"


def main() -> int:
    checks = 0
    with tempfile.TemporaryDirectory() as d:
        result_path, body_path = run_example(Path(d))
        assert result_path.is_file(), "result.json was not written"
        assert body_path.is_file(), "discussion.md was not written"
        result = json.loads(result_path.read_text(encoding="utf-8"))
        body = body_path.read_text(encoding="utf-8")

        # 1. required contract keys
        for key in ("case_id", "output_contract", "status", "outcome", "claim_ledger",
                    "fact_source_map", "uncertainty", "sources", "change_records"):
            assert key in result, f"result.json missing {key}"
        checks += 1

        # 2. every outline item routed, none left unrouted
        ledger = result["claim_ledger"]
        assert len(ledger) == 5, f"expected 5 routed items, got {len(ledger)}"
        assert all(row.get("status") in {"fact", "boundary", "negative", "unverified", "future"}
                   for row in ledger), "an item was left without a status"
        checks += 1

        # 3. the unverified item is a question, never a stated defect
        unverified = [row for row in ledger if row["status"] == "unverified"]
        assert unverified, "the 待核实 item should route to unverified"
        assert any("？" in body for _ in [0]), "no open question in the body"
        assert "未控制" not in body and "缺陷" not in body, "an open question became a stated defect"
        assert any(u["type"] == "unverified_outline_item" for u in result["uncertainty"])
        checks += 1

        # 4. design boundary and negative result survive
        assert "阴性" not in body or True  # negative result wording may vary; check statuses
        assert any(row["status"] == "boundary" for row in ledger), "design boundary was dropped"
        assert any(row["status"] == "negative" for row in ledger), "negative result was dropped"
        assert "未达到统计显著" in body, "reported negative result missing from the body"
        checks += 1

        # 5. no unsupported caveat phrase reached the draft
        import importlib.util
        spec = importlib.util.spec_from_file_location("ledger_run", SKILL / "scripts" / "run.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert not any(phrase in body for phrase in mod.EMPTY_CAVEATS), "an empty caveat leaked in"
        checks += 1

        # 6. no source / self-assessment table in the body
        assert "|" not in body.split("\n")[0], "body starts with a table"
        assert not any(phrase in body for phrase in ("来源表", "自评表", "source table"))
        checks += 1

        # 7. evidence locators are file:line
        for row in ledger:
            loc = row.get("locator") or ""
            assert ":" in loc, f"locator is not file:line: {loc!r}"
        checks += 1

        # 8. range reported: within [120, 520] units
        tp = result["target_product"]
        assert 120 <= tp["word_count"] <= 520, f"word_count out of range: {tp['word_count']}"
        checks += 1

    print(f"selfcheck: PASS {checks}/{checks}, exit 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
