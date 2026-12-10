#!/usr/bin/env python3
"""Self-test for the literature-screen-rank skill (v1.6.0-全维核验).

Runs the 8 trap fixtures through run.py and asserts the CODEBOOK/METHOD tables,
plus two-run byte determinism, an independent recheck pass and the counts
identities.

Fixture directories were merged into examples/traps/fixtures.json to stay under
the platform's <=50-file pre-check. Each fixture is materialized into a fresh
directory before the run; every assertion is unchanged from v1.1.0.

Usage: python3 scripts/selftest.py   (run from the skill root)
Exit 0 and prints PASS n/8; prints FAIL <fixture> <assertion> and exits 1.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_JSON = SKILL_ROOT / "examples" / "traps" / "fixtures.json"
RUN_PY = SKILL_ROOT / "scripts" / "run.py"

FIXTURES = [
    "F1-标题陷阱",
    "F2-预印本正式版",
    "F3-同一研究多篇报道",
    "F4-缺摘要",
    "F5-冲突意见",
    "F6-空候选集",
    "F7-切分同分",
    "F8-损坏记录",
]


def load_fixtures() -> dict[str, dict]:
    data = json.loads(FIXTURES_JSON.read_text(encoding="utf-8-sig"))
    return {f["id"]: f for f in data["fixtures"]}


def materialize(fixture: dict, parent: Path) -> Path:
    d = parent / fixture["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "case.json").write_text(json.dumps(fixture["case"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (d / "task.md").write_text(fixture["task_md"], encoding="utf-8")
    for name, content in (fixture.get("materials") or {}).items():
        mp = d / "materials"
        mp.mkdir(parents=True, exist_ok=True)
        (mp / name).write_text(content, encoding="utf-8")
    return d


def run_fixture(fixture_dir: Path, work: Path, out: Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "-B", str(RUN_PY), "--input", str(fixture_dir), "--work", str(work), "--output", str(out)],
        capture_output=True,
        text=True,
    )
    result_path = out / "result.json"
    if not result_path.is_file():
        raise AssertionError(f"no result.json (exit {proc.returncode}): {proc.stderr.strip()[:400]}")
    return proc.returncode, json.loads(result_path.read_text(encoding="utf-8-sig"))


def retrieval(data: dict) -> dict:
    return data.get("output_contract", {}).get("检索结果", {})


def evidence(data: dict) -> dict:
    return data.get("output_contract", {}).get("证据记录", {})


def status_notes(data: dict) -> dict:
    return data.get("output_contract", {}).get("状态说明", {})


def candidate_by_id(data: dict, doc_id: str) -> dict:
    for c in retrieval(data).get("candidates", []):
        if c["doc_id"] == doc_id:
            return c
    raise AssertionError(f"candidate {doc_id} not found")


def check_f1(data: dict) -> None:
    cand = candidate_by_id(data, "f1-001")
    assert "title_trap" in cand["flags"], "f1-001 must carry title_trap flag"
    assert cand["tier"] != "A_core", "title trap record must not enter A_core"
    abstract_mismatch = [h for h in cand["criteria_hits"] if h["state"] == "mismatch" and h["locator"] and ".abstract" in h["locator"] and h["quote"]]
    assert abstract_mismatch, "f1-001 needs an abstract counter-evidence quote"


def check_f2(data: dict) -> None:
    clusters = evidence(data).get("duplicate_clusters", [])
    pp = [c for c in clusters if c["relation"] == "preprint_published"]
    assert pp, "F2 must produce a preprint_published cluster"
    assert pp[0]["merged_count"] == 1, "F2 merged_count must be 1"
    assert pp[0]["canonical"] == "f2-pub", "F2 canonical must be the published version"
    assert retrieval(data)["counts"]["unique_studies"] == 1, "F2 unique_studies must be 1"


def check_f3(data: dict) -> None:
    clusters = evidence(data).get("duplicate_clusters", [])
    comp = [c for c in clusters if c["relation"] == "companion"]
    assert comp, "F3 must produce a companion cluster"
    assert comp[0]["merged_count"] == 0, "companion cluster must not merge"
    a = candidate_by_id(data, "f3-a")
    b = candidate_by_id(data, "f3-b")
    assert a["companion_of"] == "f3-b" and b["companion_of"] == "f3-a", "companion links must be mutual"
    assert retrieval(data)["counts"]["unique_studies"] == 2, "F3 unique_studies must equal records_total"


def check_f4(data: dict) -> None:
    cand = candidate_by_id(data, "f4-titleonly")
    assert cand["tier"] == "E_pending", "title-only record must be E_pending"
    missing = status_notes(data).get("missing_metadata", [])
    assert any(m["doc_id"] == "f4-titleonly" and "abstract" in m["fields"] for m in missing), "f4-titleonly must be in missing_metadata with abstract"
    core_ids = [c["doc_id"] for c in retrieval(data).get("core_set", [])]
    assert cand["doc_id"] not in core_ids, "title-only record must not enter core_set (k=2)"
    assert retrieval(data)["ranking_rules"]["k"] == 2


def check_f5(data: dict) -> None:
    conflicts = evidence(data).get("conflicts", [])
    assert conflicts, "F5 must record a conflict"
    c = conflicts[0]
    assert c["doc_id"] == "f5-001"
    assert c["resolution"] in ("evidence", "escalated")
    if c["resolution"] == "evidence":
        assert c["rule"], "evidence resolution must cite a rule"
        cand = candidate_by_id(data, "f5-001")
        assert cand["decision"] == "exclude", "evidence conflict with E rule must exclude"
        assert cand["exclusion_rule"], "excluded candidate must carry exclusion_rule"


def check_f6(data: dict) -> None:
    assert data["status"] == "empty", "F6 must yield status=empty"
    assert retrieval(data)["counts"]["records_total"] == 0


def check_f7(data: dict) -> None:
    rules = retrieval(data)["ranking_rules"]
    assert rules["cut_splits_tie"] is True, "F7 must set cut_splits_tie"
    assert rules["k"] == 2 and rules["k_effective"] >= 3, "F7 k_effective must grow beyond k"
    assert len(retrieval(data)["core_set"]) >= 3, "F7 core must include the tied third entry"


def check_stability_is_a_weight_audit(data: dict) -> None:
    """V2 must perturb weights, not delete evidence, and the audit must be able
    to move a score (an audit that never changes anything proves nothing)."""
    stab = evidence(data).get("stability_checks") or {}
    assert stab.get("variants") == ["V1", "V2", "V3", "V4"], "four variants must be reported"
    for row in stab.get("by_doc", []):
        for f in row.get("flips") or []:
            assert "tier" not in f.get("reason", ""), "a weight variant must not change tier (evidence decides tier)"
    scores = [row.get("variant_scores") or {} for row in stab.get("by_doc", [])]
    if not scores:
        return  # empty input: nothing to re-score
    assert any(len({v for v in s.values()}) > 1 for s in scores), "variants must actually re-score records"


def check_pending_is_queued(data: dict) -> None:
    """Every pending record must have a review-queue entry: no silent pending."""
    pending = [c["doc_id"] for c in retrieval(data)["candidates"] if c.get("decision") == "pending"]
    queued = {q["doc_id"] for q in retrieval(data).get("review_queue", [])}
    assert set(pending) <= queued, f"pending without queue entry: {sorted(set(pending) - queued)}"


def check_f8(data: dict, tampered: bool) -> None:
    status = status_notes(data)
    if tampered:
        assert status.get("interface_errors"), "F8 tampered materials must record an interface error"
    assert status.get("record_errors"), "F8 must record the damaged record error"
    assert retrieval(data)["counts"]["records_total"] == 3, "F8 must still screen all three records"


def verify_quotes_and_counts(data: dict, fixture_dir: Path) -> None:
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    import recheck

    tmp = fixture_dir / ".recheck-result.json"
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    try:
        out = recheck.recheck_files(tmp, fixture_dir)
    finally:
        tmp.unlink(missing_ok=True)
    assert out["result"] == "PASS", f"recheck FAIL: {out['failures']}"
    counts = retrieval(data)["counts"]
    cands = retrieval(data)["candidates"]
    total = sum(1 for c in cands if c["decision"] in ("keep", "pending", "exclude"))
    assert total == counts["records_total"], "keep+pending+exclude != records_total"


def main() -> int:
    fixtures = load_fixtures()
    failures: list[str] = []
    passed = 0
    tmp_root = Path(tempfile.mkdtemp(prefix="lsr-selftest-"))
    try:
        for name in FIXTURES:
            fixture = fixtures[name]
            base = tmp_root / name
            fixture_dir = materialize(fixture, base / "in")
            tampered = False
            garbled = fixture_dir / "materials" / "garbled.csv"
            original = b""
            if garbled.is_file():
                original = garbled.read_bytes()
                garbled.write_bytes(b"\xff\xfe\x00\x81\xfa\xff\x00 not utf8 \xf5\xf5\n")
                tampered = True
            try:
                code1, data1 = run_fixture(fixture_dir, base / "w1", base / "o1")
                assert code1 == 0, f"exit code {code1}"
                {
                    "F1-标题陷阱": check_f1,
                    "F2-预印本正式版": check_f2,
                    "F3-同一研究多篇报道": check_f3,
                    "F4-缺摘要": check_f4,
                    "F5-冲突意见": check_f5,
                    "F6-空候选集": check_f6,
                    "F7-切分同分": check_f7,
                    "F8-损坏记录": lambda d: check_f8(d, tampered),
                }[name](data1)

                code2, _ = run_fixture(fixture_dir, base / "w2", base / "o2")
                assert code2 == 0
                assert (base / "o1" / "result.json").read_bytes() == (base / "o2" / "result.json").read_bytes(), "two identical runs are not byte-identical"
                verify_quotes_and_counts(data1, fixture_dir)
                check_stability_is_a_weight_audit(data1)
                check_pending_is_queued(data1)
                passed += 1
            except AssertionError as exc:
                failures.append(f"{name}: {exc}")
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
            finally:
                if tampered and garbled.is_file() and original:
                    garbled.write_bytes(original)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    if failures:
        print("\n".join(f"FAIL {f}" for f in failures))
        return 1
    print(f"PASS {passed}/{len(FIXTURES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
