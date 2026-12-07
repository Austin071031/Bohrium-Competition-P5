#!/usr/bin/env python3
"""Self-test for the literature-screen-rank skill (v1.3.0-判读合规).

Runs the 8 trap fixtures through the **fallback** path (no judgments) and the 2
judgment fixtures through the **model** path (pre-written judgments, no model
call), and asserts the tables in docs/CODEBOOK.md and docs/METHOD.md §11:

  fallback path   F1..F8 -- the v1.1.0 keyword kernel, unchanged
                  + every candidate is judgment_source=script_fallback and
                    contrast.b2_model.records_with_judgment == 0 (i.e. with no
                    judgments.jsonl the product is the v1.1.0 product)
  model path      F9  -- a hallucinated (paraphrased) quote is rejected by the
                         gate: that criterion drops to unknown, quote_rejected
                         is recorded, quotes_rejected == 1, the other judgments
                         survive, exit 0
                  F10 -- the Agent's semantic reading outranks the title: the
                         record leaves the pending tier, stays out of A_core,
                         and contrast.b2_model counts the flip

Fixture files were merged for the <=50-file package budget: the eight trap
fixtures live in examples/traps/fixtures.json and the two judgment fixtures in
examples/judge/fixtures.jsonl.  Each fixture is materialized into a fresh
``tempfile.mkdtemp`` directory and then run through ``run.py`` exactly as before;
every assertion is unchanged from v1.2.0.

All fixtures additionally get: two-run byte determinism, an independent
recheck.py pass, and the counts identities.

Usage: python3 scripts/selftest.py   (run from the skill root)
Exit 0 and prints PASS n/10 when everything passes; prints FAIL <fixture>
<assertion> and exits 1 otherwise.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TRAPS_FIXTURES = SKILL_ROOT / "examples" / "traps" / "fixtures.json"
JUDGE_FIXTURES = SKILL_ROOT / "examples" / "judge" / "fixtures.jsonl"

FALLBACK_NAMES = [
    "F1-标题陷阱",
    "F2-预印本正式版",
    "F3-同一研究多篇报道",
    "F4-缺摘要",
    "F5-冲突意见",
    "F6-空候选集",
    "F7-切分同分",
    "F8-损坏记录",
]

JUDGE_SPECS = [
    {"fixture_id": "F9-幻觉引文", "input": "F1-标题陷阱"},
    {"fixture_id": "F10-模型纠标题陷阱", "input": "F1-标题陷阱"},
]

RUN_PY = SKILL_ROOT / "scripts" / "run.py"


def load_trap_fixtures() -> dict[str, dict]:
    data = json.loads(TRAPS_FIXTURES.read_text(encoding="utf-8"))
    return {f["id"]: f for f in data["fixtures"]}


def load_judge_fixtures() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for line in JUDGE_FIXTURES.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        out[obj["fixture_id"]] = obj
    return out


def materialize_fixture(fixture: dict, parent: Path) -> Path:
    """Write a merged fixture object back to disk as case.json / task.md / materials/*."""
    d = parent / fixture["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "case.json").write_text(
        json.dumps(fixture["case"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (d / "task.md").write_text(fixture["task_md"], encoding="utf-8")
    for name, content in (fixture.get("materials") or {}).items():
        mp = d / "materials"
        mp.mkdir(parents=True, exist_ok=True)
        (mp / name).write_text(content, encoding="utf-8")
    return d


def run_fixture(fixture_dir: Path, work: Path, out: Path, stage: str | None = None, judgment: dict | None = None) -> tuple[int, dict]:
    import subprocess

    if judgment is not None:
        target = work / "judge"
        target.mkdir(parents=True, exist_ok=True)
        (target / "judgments.jsonl").write_text(
            json.dumps(judgment, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )
    cmd = [sys.executable, "-B", str(RUN_PY)]
    if stage:
        cmd.append(stage)
    cmd += ["--input", str(fixture_dir), "--work", str(work), "--output", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    result_path = out / "result.json"
    if not result_path.is_file():
        raise AssertionError(f"no result.json (exit {proc.returncode}): {proc.stderr.strip()[:400]}")
    data = json.loads(result_path.read_text(encoding="utf-8-sig"))
    return proc.returncode, data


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


# --------------------------------------------------------------------------
# fallback path: F1..F8 (v1.1.0 kernel)
# --------------------------------------------------------------------------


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
    core = retrieval(data)["core_set"]
    assert len(core) >= 3, "F7 core must include the tied third entry"


def check_f8(data: dict, tampered: bool) -> None:
    status = status_notes(data)
    if tampered:
        assert status.get("interface_errors"), "F8 tampered materials must record an interface error"
    assert status.get("record_errors"), "F8 must record the damaged record error"
    assert retrieval(data)["counts"]["records_total"] == 3, "F8 must still screen all three records"


# --------------------------------------------------------------------------
# model path: F9 / F10
# --------------------------------------------------------------------------


def check_fallback_marker(data: dict) -> None:
    """No judgments.jsonl -> the product is the v1.1.0 fallback product."""
    cov = evidence(data).get("judgment_coverage") or {}
    assert cov.get("records") == retrieval(data)["counts"]["records_total"], "judgment_coverage.records must equal records_total"
    assert cov.get("model") == 0, "fallback run must use no model judgments"
    assert cov.get("script_fallback") == cov.get("records"), "every record must be script_fallback"
    for cand in retrieval(data).get("candidates", []):
        assert cand.get("judgment_source") == "script_fallback", f"{cand['doc_id']}: judgment_source must be script_fallback"
    if cov.get("records") == 0:
        # empty candidate set: contrast is {"kind": "not_run"} by design
        assert evidence(data).get("contrast", {}).get("kind") == "not_run", "empty run must not invent a contrast"
        return
    b2 = (evidence(data).get("contrast") or {}).get("b2_model") or {}
    assert b2.get("records_with_judgment") == 0, "fallback run must report zero judged records"
    assert (b2.get("flips_vs_keyword") or {}).get("changed") == 0, "fallback run must report zero B2/B1 flips"


def check_f9(data: dict) -> None:
    cand = candidate_by_id(data, "f1-001")
    cov = evidence(data).get("judgment_coverage") or {}
    assert cand["judgment_source"] == "model", "F9 record must be judged by the model path"
    assert cov.get("model") == 1 and cov.get("script_fallback") == 0, "F9 coverage must be one model record"
    assert cov.get("quotes_rejected") == 1, "F9 must reject exactly the one paraphrased quote"
    assert any(f.startswith("quote_rejected") for f in cand["evidence_flags"]), "F9 must flag quote_rejected"
    by_id = {h["id"]: h for h in cand["criteria_hits"]}
    assert by_id["I3"]["state"] == "unknown", "the rejected criterion must drop to unknown"
    assert by_id["I3"]["quote"] is None, "a rejected quote must not be carried into the product"
    assert by_id["I1"]["state"] == "mismatch" and by_id["I1"]["quote"], "the surviving judgments must be kept"
    assert by_id["I5"]["state"] == "match" and by_id["I5"]["quote"], "the surviving judgments must be kept"


def check_f10(data: dict, fallback: dict) -> None:
    cand = candidate_by_id(data, "f1-001")
    assert cand["judgment_source"] == "model", "F10 record must be judged by the model path"
    assert cand["tier"] != "A_core", "a title-trap record must not enter A_core even when judged"
    assert "title_trap" in cand["flags"], "F10 must keep the title_trap flag"
    b2 = (evidence(data).get("contrast") or {}).get("b2_model") or {}
    assert b2.get("records_with_judgment") == 1, "F10 must report one judged record in the contrast"
    changed = (b2.get("flips_vs_keyword") or {}).get("changed")
    assert changed == 1, f"F10 must count one B2-vs-B1 flip, saw {changed}"
    pair = (b2.get("flips_vs_keyword") or {}).get("pairs") or []
    assert pair and pair[0]["keyword"] != pair[0]["model"], "the flip must name both decisions"
    fb_cand = candidate_by_id(fallback, "f1-001")
    assert fb_cand["decision"] != cand["decision"], "the semantic reading must change the decision vs the fallback"
    assert retrieval(data)["counts"]["keep"] == 1, "F10 semantic reading must move the record into keep"


# --------------------------------------------------------------------------
# shared checks
# --------------------------------------------------------------------------


def verify_quotes_and_counts(data: dict, fixture_dir: Path) -> None:
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    import recheck

    import tempfile as _tf

    with _tf.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as fh:
        json.dump(data, fh, ensure_ascii=False)
        tmp = fh.name
    try:
        out = recheck.recheck_files(Path(tmp), fixture_dir)
    finally:
        Path(tmp).unlink(missing_ok=True)
    assert out["result"] == "PASS", f"recheck FAIL: {out['failures']}"
    counts = retrieval(data)["counts"]
    keep = sum(1 for c in retrieval(data)["candidates"] if c["decision"] == "keep")
    pending = sum(1 for c in retrieval(data)["candidates"] if c["decision"] == "pending")
    exclude = sum(1 for c in retrieval(data)["candidates"] if c["decision"] == "exclude")
    assert keep + pending + exclude == counts["records_total"], "keep+pending+exclude != records_total"
    if counts["records_total"]:
        qv = evidence(data).get("quote_verification") or {}
        assert qv.get("failed") == 0, "delivered quote_verification.failed must be 0"


def main() -> int:
    failures: list[str] = []
    passed = 0
    tmp_root = SKILL_ROOT / ".selftest"
    tmp_root.mkdir(exist_ok=True)
    try:
        traps = load_trap_fixtures()

        # ---- fallback path: F1..F8 ----
        for name in FALLBACK_NAMES:
            fixture = traps[name]
            mat_root = Path(tempfile.mkdtemp(prefix="lrs-", dir=str(tmp_root)))
            fixture_dir = materialize_fixture(fixture, mat_root)
            work1, out1 = tmp_root / f"{name}-w1", tmp_root / f"{name}-o1"
            work2, out2 = tmp_root / f"{name}-w2", tmp_root / f"{name}-o2"

            tampered = False
            garbled = fixture_dir / "materials" / "garbled.csv"
            original = b""
            if garbled.is_file():
                original = garbled.read_bytes()
                garbled.write_bytes(b"\xff\xfe\x00\x81\xfa\xff\x00 not utf8 \xf5\xf5\n")
                tampered = True

            try:
                code1, data1 = run_fixture(fixture_dir, work1, out1)
                assert code1 == 0, f"exit code {code1}"
                check = {
                    "F1-标题陷阱": check_f1,
                    "F2-预印本正式版": check_f2,
                    "F3-同一研究多篇报道": check_f3,
                    "F4-缺摘要": check_f4,
                    "F5-冲突意见": check_f5,
                    "F6-空候选集": check_f6,
                    "F7-切分同分": check_f7,
                    "F8-损坏记录": lambda d: check_f8(d, tampered),
                }[name]
                check(data1)
                check_fallback_marker(data1)

                code2, data2 = run_fixture(fixture_dir, work2, out2)
                assert code2 == 0
                assert (out1 / "result.json").read_bytes() == (out2 / "result.json").read_bytes(), "two identical runs are not byte-identical"

                verify_quotes_and_counts(data1, fixture_dir)
                passed += 1
            except AssertionError as exc:
                failures.append(f"{name}: {exc}")
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
            finally:
                if tampered and garbled.is_file():
                    garbled.write_bytes(original)
                shutil.rmtree(mat_root, ignore_errors=True)

        # ---- model path: F9 / F10 (both use F1 as input) ----
        judges = load_judge_fixtures()
        f1_fixture = traps["F1-标题陷阱"]
        f1_mat = Path(tempfile.mkdtemp(prefix="lrs-f1-", dir=str(tmp_root)))
        f1_dir = materialize_fixture(f1_fixture, f1_mat)
        fallback_for_f10 = None
        try:
            for spec in JUDGE_SPECS:
                fid = spec["fixture_id"]
                name = fid
                fixture_dir = f1_dir
                judgment = judges[fid]
                work1, out1 = tmp_root / f"{name}-w1", tmp_root / f"{name}-o1"
                work2, out2 = tmp_root / f"{name}-w2", tmp_root / f"{name}-o2"
                try:
                    code1, data1 = run_fixture(fixture_dir, work1, out1, stage="finalize", judgment=judgment)
                    assert code1 == 0, f"exit code {code1}"
                    if fid.startswith("F9"):
                        check_f9(data1)
                    else:
                        fallback = fallback_for_f10
                        if fallback is None:
                            _, fallback = run_fixture(f1_dir, tmp_root / "F1-ref-w", tmp_root / "F1-ref-o")
                            fallback_for_f10 = fallback
                        check_f10(data1, fallback)

                    code2, data2 = run_fixture(fixture_dir, work2, out2, stage="finalize", judgment=judgment)
                    assert code2 == 0
                    assert (out1 / "result.json").read_bytes() == (out2 / "result.json").read_bytes(), "two identical runs are not byte-identical"

                    verify_quotes_and_counts(data1, fixture_dir)
                    passed += 1
                except AssertionError as exc:
                    failures.append(f"{name}: {exc}")
                except Exception as exc:  # noqa: BLE001
                    failures.append(f"{name}: {type(exc).__name__}: {exc}")
        finally:
            shutil.rmtree(f1_mat, ignore_errors=True)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    total = len(FALLBACK_NAMES) + len(JUDGE_SPECS)
    if failures:
        print("\n".join(f"FAIL {f}" for f in failures))
        return 1
    print(f"PASS {passed}/{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
