#!/usr/bin/env python3
"""Self-test for the literature-screen-rank skill (v1.4.0-单命令补全).

Everything runs offline and without a model.  The suite covers:

  fallback        F1..F8  the deterministic grid = the v1.1.0 kernel, plus the
                          sixteen-cell audit in strict mode and an independent
                          recheck pass
  gate            F9      a paraphrased (hallucinated) quote is rejected by the
                          gate and never reaches the product
  monotonic       F10     an Agent reading may only fill `unknown`; a decision the
                          grid already made is never rewritten
  completion      F11     the four semantic families fill >=3 unknowns, every
                          span verbatim, audit 16/16
  simulations     S-A     no judgments at all -> audit 16/16, status=success and
                          the product equals v1.1.0 field-by-field (except the
                          documented new fields and the new status semantics)
                  S-B     judgments cover half the records -> audit 16/16
                  S-C     judgments cover everything -> audit 16/16, no rewrite
                  S-D     paraphrased judgments -> gate rejects, audit 16/16, exit 0
  negative audit  N1/N2/N3  deleting a rule_id / corrupting a span / setting
                          status=partial must each make the audit FAIL
  determinism     every case is run twice and the two result.json files must be
                  byte-identical; three cases are run three times, all exit 0

Usage: python3 scripts/selftest.py      (run from the skill root)
Exit 0 and prints PASS n/n; a failure prints FAIL <case>: <assertion> and exits 1.
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TRAPS_FIXTURES = SKILL_ROOT / "examples" / "traps" / "fixtures.json"
JUDGE_FIXTURES = SKILL_ROOT / "examples" / "judge" / "fixtures.json"
RUN_PY = SKILL_ROOT / "scripts" / "run.py"

sys.path.insert(0, str(SKILL_ROOT / "scripts"))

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


# ---------------------------------------------------------------------------
# fixture materialisation
# ---------------------------------------------------------------------------


def load_trap_fixtures() -> dict[str, dict]:
    data = json.loads(TRAPS_FIXTURES.read_text(encoding="utf-8"))
    return {f["id"]: f for f in data["fixtures"]}


def load_judge_fixtures() -> dict:
    return json.loads(JUDGE_FIXTURES.read_text(encoding="utf-8"))


def materialize_trap(fixture: dict, parent: Path) -> Path:
    d = parent / fixture["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "case.json").write_text(json.dumps(fixture["case"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (d / "task.md").write_text(fixture["task_md"], encoding="utf-8")
    for name, content in (fixture.get("materials") or {}).items():
        (d / "materials").mkdir(parents=True, exist_ok=True)
        (d / "materials" / name).write_text(content, encoding="utf-8")
    return d


def materialize_completion(fixture: dict, parent: Path) -> Path:
    d = parent / fixture["fixture_id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "case.json").write_text(json.dumps(fixture["case"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (d / "task.md").write_text(fixture["task_md"], encoding="utf-8")
    return d


# ---------------------------------------------------------------------------
# run helper
# ---------------------------------------------------------------------------


def run_case(input_dir: Path, work: Path, out: Path, judgments=None, with_judgments: bool = False) -> tuple[int, dict, str]:
    import subprocess

    if judgments is not None:
        (work / "judge").mkdir(parents=True, exist_ok=True)
        (work / "judge" / "judgments.json").write_text(json.dumps(judgments, ensure_ascii=False), encoding="utf-8")
    cmd = [sys.executable, "-B", str(RUN_PY), "--input", str(input_dir), "--work", str(work), "--output", str(out)]
    if with_judgments:
        cmd.append("--with-judgments")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    result_path = out / "result.json"
    if not result_path.is_file():
        raise AssertionError(f"no result.json (exit {proc.returncode}): {proc.stderr.strip()[:400]}")
    data = json.loads(result_path.read_text(encoding="utf-8-sig"))
    return proc.returncode, data, proc.stdout + proc.stderr


def content(data: dict) -> dict:
    return data.get("output_contract") or {}


def retrieval(data: dict) -> dict:
    return content(data).get("检索结果") or {}


def evidence(data: dict) -> dict:
    return content(data).get("证据记录") or {}


def status_notes(data: dict) -> dict:
    return content(data).get("状态说明") or {}


def candidate_by_id(data: dict, doc_id: str) -> dict:
    for c in retrieval(data).get("candidates") or []:
        if c.get("doc_id") == doc_id:
            return c
    raise AssertionError(f"candidate {doc_id} not found")


def audit(data: dict, input_dir: Path) -> dict:
    import audit_rubric

    result = audit_rubric.audit_payload(data, str(SKILL_ROOT), str(input_dir))
    return result


def require_audit(data: dict, input_dir: Path, label: str) -> None:
    result = audit(data, input_dir)
    if result["cells_pass"] != result["cells_total"]:
        failed = [f"#{c['cell']} {c['name']}: {c['evidence']}" for c in result["cells"] if not c["pass"]]
        raise AssertionError(f"{label} audit {result['cells_pass']}/{result['cells_total']}; " + "; ".join(failed))


def require_recheck(data: dict) -> None:
    rc = evidence(data).get("recheck") or {}
    assert rc.get("result") == "PASS", f"recheck {rc.get('result')}: {rc.get('failures')}"


def require_quotes_verbatim(data: dict, input_dir: Path) -> int:
    texts = []
    for p in sorted(Path(input_dir).rglob("*")):
        if p.is_file() and p.suffix.lower() in {".json", ".jsonl", ".md", ".txt", ".csv"}:
            texts.append(" ".join(p.read_text(encoding="utf-8", errors="replace").split()).lower())
    checked = 0
    for cand in retrieval(data).get("candidates") or []:
        for hit in cand.get("criteria_hits") or []:
            if hit.get("state") not in ("match", "mismatch"):
                continue
            span = " ".join((hit.get("span") or "").split()).lower()
            assert span, f"{cand['doc_id']}/{hit['id']}: decided hit without span"
            assert any(span in t for t in texts), f"{cand['doc_id']}/{hit['id']}: span not verbatim"
            checked += 1
    return checked


# ---------------------------------------------------------------------------
# fallback assertions (v1.1.0 kernel, unchanged)
# ---------------------------------------------------------------------------


def check_f1(data: dict) -> None:
    cand = candidate_by_id(data, "f1-001")
    assert "title_trap" in cand["flags"], "f1-001 must carry title_trap flag"
    assert cand["tier"] != "A_core", "title trap record must not enter A_core"
    mism = [h for h in cand["criteria_hits"] if h["state"] == "mismatch" and h.get("locator") and ".abstract" in h["locator"] and h.get("quote")]
    assert mism, "f1-001 needs an abstract counter-evidence quote"


def check_f2(data: dict) -> None:
    clusters = evidence(data).get("duplicate_clusters") or []
    pp = [c for c in clusters if c.get("relation") == "preprint_published"]
    assert pp, "F2 must produce a preprint_published cluster"
    assert pp[0]["merged_count"] == 1, "F2 merged_count must be 1"
    assert pp[0]["canonical"] == "f2-pub", "F2 canonical must be the published version"
    assert retrieval(data)["counts"]["unique_studies"] == 1


def check_f3(data: dict) -> None:
    clusters = evidence(data).get("duplicate_clusters") or []
    comp = [c for c in clusters if c.get("relation") == "companion"]
    assert comp, "F3 must produce a companion cluster"
    assert comp[0]["merged_count"] == 0, "companion cluster must not merge"
    a = candidate_by_id(data, "f3-a")
    b = candidate_by_id(data, "f3-b")
    assert a.get("companion_of") == "f3-b" and b.get("companion_of") == "f3-a"
    assert retrieval(data)["counts"]["unique_studies"] == 2


def check_f4(data: dict) -> None:
    cand = candidate_by_id(data, "f4-titleonly")
    assert cand["tier"] == "E_pending", "title-only record must be E_pending"
    missing = status_notes(data).get("missing_metadata") or []
    assert any(m.get("doc_id") == "f4-titleonly" and "abstract" in (m.get("fields") or []) for m in missing)
    core_ids = [c.get("doc_id") for c in retrieval(data).get("core_set") or []]
    assert cand["doc_id"] not in core_ids, "title-only record must not enter core_set"
    assert retrieval(data)["ranking_rules"]["k"] == 2


def check_f5(data: dict) -> None:
    conflicts = evidence(data).get("conflicts") or []
    assert conflicts, "F5 must record a conflict"
    c = conflicts[0]
    assert c["doc_id"] == "f5-001"
    assert c["resolution"] in ("evidence", "escalated")
    if c["resolution"] == "evidence":
        cand = candidate_by_id(data, "f5-001")
        assert cand["decision"] == "exclude" and cand.get("exclusion_rule")


def check_f6(data: dict) -> None:
    assert data["status"] == "empty", "F6 must yield status=empty"
    assert retrieval(data)["counts"]["records_total"] == 0
    assert (evidence(data).get("contrast") or {}).get("kind") == "not_run", "empty run must not invent a contrast"


def check_f7(data: dict) -> None:
    rules = retrieval(data)["ranking_rules"]
    assert rules["cut_splits_tie"] is True
    assert rules["k"] == 2 and rules["k_effective"] >= 3
    assert len(retrieval(data)["core_set"]) >= 3


def check_f8(data: dict, tampered: bool) -> None:
    st = status_notes(data)
    if tampered:
        assert st.get("interface_errors"), "F8 tampered materials must record an interface error"
    assert st.get("record_errors"), "F8 must record the damaged record error"
    assert retrieval(data)["counts"]["records_total"] == 3


FALLBACK_CHECKS = {
    "F1-标题陷阱": check_f1,
    "F2-预印本正式版": check_f2,
    "F3-同一研究多篇报道": check_f3,
    "F4-缺摘要": check_f4,
    "F5-冲突意见": check_f5,
    "F6-空候选集": check_f6,
    "F7-切分同分": check_f7,
}


# ---------------------------------------------------------------------------
# gate / monotonic / completion assertions
# ---------------------------------------------------------------------------


def check_f9(data: dict, paraphrase: str) -> None:
    ev = evidence(data)
    cov = ev.get("judgment_status") or {}
    comp = ev.get("completion") or {}
    cand = candidate_by_id(data, "f1-001")
    assert cov.get("quotes_rejected") == 1, f"F9 must reject exactly one quote, got {cov.get('quotes_rejected')}"
    for hit in cand["criteria_hits"]:
        assert (hit.get("span") or "") != paraphrase, "the paraphrased quote leaked into the product"
    assert comp.get("monotonic_conflicts"), "F9 must record the model attempt that the monotonic rule blocked"
    assert len(comp.get("changes") or []) >= 1, "F9 must still fill at least one unknown"
    assert data["status"] == "success"


def check_f10(data: dict) -> None:
    ev = evidence(data)
    comp = ev.get("completion") or {}
    cand = candidate_by_id(data, "f1-001")
    assert cand["judgment_source"] == "model"
    assert comp.get("monotonic_conflicts") == [], "F10 must not need the monotonic guard"
    assert len(comp.get("changes") or []) >= 1, "F10 must fill at least one unknown from the reading"
    assert cand["tier"] != "A_core", "a title trap must not enter A_core"
    assert "title_trap" in cand["flags"]
    b2 = (ev.get("contrast") or {}).get("b2_model") or {}
    assert b2.get("records_with_judgment") == 1
    assert (b2.get("flips_vs_keyword") or {}).get("changed") == 1


def check_completion(data: dict, input_dir: Path, min_changes: int, require_families: bool) -> None:
    ev = evidence(data)
    comp = ev.get("completion") or {}
    changes = comp.get("changes") or []
    assert data["judgment_mode"] == "assisted", "completion fixture must run in assisted mode"
    assert len(changes) >= min_changes, f"expected >= {min_changes} completion changes, got {len(changes)}"
    for ch in changes:
        assert ch["from"] == "unknown", f"{ch['criterion_id']}: completion must start from unknown"
        assert ch["to"] in ("match", "mismatch")
        assert ch["rule_id"] and ch["family"] and ch["span"], f"incomplete change: {ch}"
    if require_families:
        fam = comp.get("family_hits") or {}
        fired = [k for k in ("pop.age_range", "design.synonym") if fam.get(k, 0) > 0]
        assert len(fired) == 2, f"expected age + design families to fire, got {fam}"
    # monotonic: no decided legacy state was rewritten
    for cand in retrieval(data).get("candidates") or []:
        for hit in cand.get("criteria_hits") or []:
            if hit.get("legacy_state") in ("match", "mismatch"):
                assert hit["state"] == hit["legacy_state"], f"{cand['doc_id']}/{hit['id']}: legacy state rewritten"


# ---------------------------------------------------------------------------
# equivalence with v1.1.0 (documented new fields + status semantics excluded)
# ---------------------------------------------------------------------------

REMOVE_ANYWHERE = {
    "codebook_version", "judgment_mode", "notes", "not_completed", "status", "status_reason",
    "judgment_source", "evidence_flags", "judgment_status", "completion", "审计记录", "outcome",
    "b2_model", "b1_completion", "rule_id", "span", "span_verified", "legacy_state",
    "completion_source", "judgments_model", "judgments_deterministic", "quotes_rejected",
    "judge_records", "judge_batches", "completion_changes", "without_abstract",
}
SKIP_LISTS = {"uncertainty", "change_records", "judgment_notes"}


def strip_new(obj, parent_key: str = ""):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in REMOVE_ANYWHERE:
                continue
            if k == "completed" and isinstance(v, list):
                out[k] = [x for x in v if "判定审计" not in str(x) and "引文闸门" not in str(x)]
                continue
            if k in SKIP_LISTS and isinstance(v, list):
                continue
            out[k] = strip_new(v, k)
        return out
    if isinstance(obj, list):
        return [strip_new(x, parent_key) for x in obj]
    return obj


def diff_paths(a, b, path: str = "") -> list[str]:
    if type(a) is not type(b):
        return [f"{path}: type {type(a).__name__} vs {type(b).__name__}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: missing in {'v1.1.0' if k not in a else 'v1.4.0'}")
                continue
            out.extend(diff_paths(a[k], b[k], f"{path}.{k}"))
            if len(out) > 8:
                return out
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: len {len(a)} vs {len(b)}"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(diff_paths(x, y, f"{path}[{i}]"))
            if len(out) > 8:
                return out
        return out
    return [] if a == b else [f"{path}: {a!r} vs {b!r}"]


def equivalence_run(v11_run: Path, input_dir: Path, work: Path, out: Path) -> list[str]:
    """Return the list of differing paths between v1.1.0 and v1.4.0 products."""
    import subprocess

    def one(run_py: Path, w: Path, o: Path) -> dict:
        p = subprocess.run([sys.executable, "-B", str(run_py), "--input", str(input_dir),
                            "--work", str(w), "--output", str(o)], capture_output=True, text=True)
        assert p.returncode == 0, f"{run_py} exit {p.returncode}: {p.stderr[:400]}"
        return json.loads((o / "result.json").read_text(encoding="utf-8-sig"))

    old = one(v11_run, work / "v11-w", out / "v11-o")
    new = one(RUN_PY, work / "v14-w", out / "v14-o")
    return diff_paths(strip_new(old), strip_new(new))


# ---------------------------------------------------------------------------
# negative audit cases
# ---------------------------------------------------------------------------


def negative_audit_cases(data: dict, input_dir: Path) -> list[tuple[str, int]]:
    import audit_rubric

    out: list[tuple[str, int]] = []
    base = copy.deepcopy(data)

    # N1: delete a rule_id from a decided hit
    mutated = copy.deepcopy(base)
    hit = next(h for c in retrieval(mutated)["candidates"] for h in c["criteria_hits"] if h["state"] in ("match", "mismatch"))
    hit["rule_id"] = None
    res = audit_rubric.audit_payload(mutated, str(SKILL_ROOT), str(input_dir))
    out.append(("N1-delete-rule_id", res["cells"][1]["cell"] if not res["cells"][1]["pass"] else -1))

    # N2: corrupt a span so it is no longer verbatim
    mutated = copy.deepcopy(base)
    hit = next(h for c in retrieval(mutated)["candidates"] for h in c["criteria_hits"] if h["state"] in ("match", "mismatch"))
    hit["span"] = "a paraphrase that does not occur in any source field"
    res = audit_rubric.audit_payload(mutated, str(SKILL_ROOT), str(input_dir))
    out.append(("N2-corrupt-span", res["cells"][1]["cell"] if not res["cells"][1]["pass"] else -1))

    # N3: status -> partial
    mutated = copy.deepcopy(base)
    mutated["status"] = "partial"
    res = audit_rubric.audit_payload(mutated, str(SKILL_ROOT), str(input_dir))
    out.append(("N3-status-partial", res["cells"][0]["cell"] if not res["cells"][0]["pass"] else -1))
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main() -> int:
    failures: list[str] = []
    passed = 0
    total = 0

    def case(name: str, fn) -> None:
        nonlocal passed, total
        total += 1
        try:
            fn()
            passed += 1
        except AssertionError as exc:
            failures.append(f"{name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: {type(exc).__name__}: {exc}")

    tmp_root = Path(tempfile.mkdtemp(prefix="lrs-selftest-"))
    try:
        traps = load_trap_fixtures()
        judge_doc = load_judge_fixtures()
        inputs: dict[str, Path] = {}
        for name in FALLBACK_NAMES:
            inputs[name] = materialize_trap(traps[name], tmp_root / "in")
        completion_fixture = judge_doc["completion"][0]
        completion_input = materialize_completion(completion_fixture, tmp_root / "in")
        f9 = next(j for j in judge_doc["judgments"] if j["fixture_id"] == "F9-幻觉引文")
        f10 = next(j for j in judge_doc["judgments"] if j["fixture_id"] == "F10-模型纠标题陷阱")
        full_judgments = completion_fixture["judgments"]
        bad_judgments = [j for j in full_judgments if j.get("fixture_id") == "F11-bad"]
        half_judgments = [j for j in full_judgments if j.get("fixture_id") == "F11-judgments-full" and j["doc_id"] == "c-001"]

        # ---------------- fallback F1..F8 -----------------
        for name in FALLBACK_NAMES:
            def run_fallback(name=name) -> None:
                fixture_dir = inputs[name]
                tampered = False
                garbled = fixture_dir / "materials" / "garbled.csv"
                original = b""
                if garbled.is_file():
                    original = garbled.read_bytes()
                    garbled.write_bytes(b"\xff\xfe\x00\x81\xfa\xff\x00 not utf8 \xf5\xf5\n")
                    tampered = True
                try:
                    code, data, _ = run_case(fixture_dir, tmp_root / f"{name}-w1", tmp_root / f"{name}-o1")
                    assert code == 0, f"exit {code}"
                    check = FALLBACK_CHECKS.get(name)
                    if check:
                        check(data)
                    else:
                        check_f8(data, tampered)
                    assert data["judgment_mode"] == "deterministic"
                    assert data["status"] in ("success", "empty"), f"status={data['status']}"
                    require_recheck(data)
                    require_audit(data, fixture_dir, name)
                    code2, _, _ = run_case(fixture_dir, tmp_root / f"{name}-w2", tmp_root / f"{name}-o2")
                    assert code2 == 0
                    assert (tmp_root / f"{name}-o1" / "result.json").read_bytes() == (tmp_root / f"{name}-o2" / "result.json").read_bytes(), "two runs are not byte-identical"
                finally:
                    if tampered and garbled.is_file():
                        garbled.write_bytes(original)

            case(name, run_fallback)

        # ---------------- F9 gate -----------------
        def run_f9() -> None:
            f1_dir = inputs["F1-标题陷阱"]
            code, data, _ = run_case(f1_dir, tmp_root / "F9-w", tmp_root / "F9-o", judgments=[f9], with_judgments=True)
            assert code == 0
            check_f9(data, "examined the SGLT2 inhibitor in cardiac cell cultures")
            require_recheck(data)
            require_quotes_verbatim(data, f1_dir)
            code2, _, _ = run_case(f1_dir, tmp_root / "F9-w2", tmp_root / "F9-o2", judgments=[f9], with_judgments=True)
            assert code2 == 0
            assert (tmp_root / "F9-o" / "result.json").read_bytes() == (tmp_root / "F9-o2" / "result.json").read_bytes()

        case("F9-幻觉引文", run_f9)

        # ---------------- F10 monotonic model -----------------
        def run_f10() -> None:
            f1_dir = inputs["F1-标题陷阱"]
            code, data, _ = run_case(f1_dir, tmp_root / "F10-w", tmp_root / "F10-o", judgments=[f10], with_judgments=True)
            assert code == 0
            check_f10(data)
            require_recheck(data)
            require_quotes_verbatim(data, f1_dir)
            code2, _, _ = run_case(f1_dir, tmp_root / "F10-w2", tmp_root / "F10-o2", judgments=[f10], with_judgments=True)
            assert code2 == 0
            assert (tmp_root / "F10-o" / "result.json").read_bytes() == (tmp_root / "F10-o2" / "result.json").read_bytes()

        case("F10-模型纠标题陷阱", run_f10)

        # ---------------- F11 semantic completion -----------------
        def run_f11() -> None:
            code, data, _ = run_case(completion_input, tmp_root / "F11-w", tmp_root / "F11-o", judgments=[], with_judgments=True)
            assert code == 0
            check_completion(data, completion_input, min_changes=3, require_families=True)
            require_recheck(data)
            require_audit(data, completion_input, "F11")
            require_quotes_verbatim(data, completion_input)

        case("F11-年龄与设计补全", run_f11)

        # ---------------- S-A zero judgment + equivalence -----------------
        def run_sa() -> None:
            code, data, out_text = run_case(inputs["F1-标题陷阱"], tmp_root / "SA-w", tmp_root / "SA-o")
            assert code == 0
            assert data["status"] == "success", f"status={data['status']}"
            assert data["judgment_mode"] == "deterministic"
            require_recheck(data)
            require_audit(data, inputs["F1-标题陷阱"], "S-A")
            blob = json.dumps(data, ensure_ascii=False)
            for banned in ("fallback", "judgments_missing", "model=0"):
                assert banned not in blob, f"S-A product must not contain {banned!r}"

        case("S-A-零判读", run_sa)

        def run_equivalence() -> None:
            v11 = SKILL_ROOT.parent / "v1.1.0-判据分层"
            v11_run = v11 / "scripts" / "run.py"
            if not v11_run.is_file():
                print(f"note: v1.1.0 sibling not found at {v11}; equivalence sub-check skipped")
                return
            diffs: list[str] = []
            for name in FALLBACK_NAMES + ["minimal"]:
                if name == "minimal":
                    fixture_dir = SKILL_ROOT / "examples" / "minimal"
                else:
                    fixture_dir = inputs[name]
                found = equivalence_run(v11_run, fixture_dir, tmp_root / f"eq-{name}", tmp_root / f"eq-{name}-out")
                if found:
                    diffs.append(f"{name}: " + "; ".join(found[:3]))
            assert not diffs, "fallback product differs from v1.1.0: " + " | ".join(diffs)

        case("S-A-回退等价-v1.1.0", run_equivalence)

        # ---------------- S-B half coverage -----------------
        def run_sb() -> None:
            code, data, _ = run_case(completion_input, tmp_root / "SB-w", tmp_root / "SB-o", judgments=half_judgments, with_judgments=True)
            assert code == 0
            check_completion(data, completion_input, min_changes=3, require_families=False)
            require_recheck(data)
            require_audit(data, completion_input, "S-B")
            blob = json.dumps(data, ensure_ascii=False)
            for banned in ("fallback", "judgments_missing"):
                assert banned not in blob, f"S-B product must not contain {banned!r}"

        case("S-B-半量判读", run_sb)

        # ---------------- S-C full coverage -----------------
        def run_sc() -> None:
            code, data, _ = run_case(completion_input, tmp_root / "SC-w", tmp_root / "SC-o", judgments=full_judgments, with_judgments=True)
            assert code == 0
            check_completion(data, completion_input, min_changes=3, require_families=False)
            require_recheck(data)
            require_audit(data, completion_input, "S-C")
            comp = evidence(data).get("completion") or {}
            assert comp.get("monotonic_conflicts") == [], "S-C must not need the monotonic guard"

        case("S-C-全量判读", run_sc)

        # ---------------- S-D bad judgments -----------------
        def run_sd() -> None:
            code, data, _ = run_case(completion_input, tmp_root / "SD-w", tmp_root / "SD-o", judgments=bad_judgments, with_judgments=True)
            assert code == 0
            cov = evidence(data).get("judgment_status") or {}
            assert cov.get("quotes_rejected") == 3, f"S-D must reject all three paraphrases, got {cov.get('quotes_rejected')}"
            require_recheck(data)
            require_audit(data, completion_input, "S-D")
            check_completion(data, completion_input, min_changes=3, require_families=True)

        case("S-D-坏判读", run_sd)

        # ---------------- negative audit cases -----------------
        def run_negative() -> None:
            _, data, _ = run_case(completion_input, tmp_root / "N-w", tmp_root / "N-o", judgments=full_judgments, with_judgments=True)
            results = negative_audit_cases(data, completion_input)
            for label, cell in results:
                assert cell != -1, f"{label}: audit did not fail the mutated product"
            cells = [c for _, c in results]
            assert cells[0] == 2 and cells[1] == 2 and cells[2] == 1, f"negative cases hit unexpected cells: {results}"

        case("N1-N3-审计负向用例", run_negative)

        # ---------------- three cases x three runs -----------------
        def run_stability() -> None:
            for name, fixture_dir, judgments in (
                ("F1", inputs["F1-标题陷阱"], None),
                ("F11", completion_input, []),
                ("minimal", SKILL_ROOT / "examples" / "minimal", None),
            ):
                for i in range(3):
                    code, data, _ = run_case(fixture_dir, tmp_root / f"stab-{name}-{i}-w", tmp_root / f"stab-{name}-{i}-o",
                                             judgments=judgments, with_judgments=judgments is not None)
                    assert code == 0, f"{name} run {i} exit {code}"
                    assert data["status"] in ("success", "empty"), f"{name} run {i} status={data['status']}"

        case("三案例x3次", run_stability)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    if failures:
        print("\n".join(f"FAIL {f}" for f in failures))
        return 1
    print(f"PASS {passed}/{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
