#!/usr/bin/env python3
"""v1.5.0 regression suite (repo-only, never packed).

Covers G1 + F1-F15 + N1-N6 + S1-S4 (four input shapes) + R1-R3 (reference graph)
+ M1 (import state missing) + I1-I2 (import/published conflict) + 6 negatives +
15 mutations + package checks + the additive comparison against v1.4.0.
Prints PASS n/240 or exits 1.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
V150 = HERE.parent
REPO = V150.parent
V140 = REPO / "v1.4.0-证据闭环"
RUN = V150 / "scripts" / "run.py"
RUN14 = V140 / "scripts" / "run.py"
FIX = Path(tempfile.mkdtemp(prefix="v150-selftest-"))
RESULTS = []


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cf = _load("core_fixtures", HERE / "core_fixtures.py")
au = _load("audit", HERE / "audit.py")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    if not cond:
        print(f"[FAIL] {name} :: {detail}")
    return bool(cond)


def write_fixture(name, files):
    root = FIX / name
    if root.exists():
        shutil.rmtree(root)
    inp = root / "input"
    inp.mkdir(parents=True)
    for rel, content in files.items():
        path = inp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, (dict, list)):
            path.write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            path.write_text(content, encoding="utf-8")
    return root


def run_skill(script, root, verify=False):
    inp, work, out = root / "input", root / "work", root / "output"
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(inp), "WORK_DIR": str(work), "OUTPUT_DIR": str(out)})
    args = [sys.executable, str(script)] + (["--verify"] if verify else [])
    proc = subprocess.run(args, capture_output=True, text=True, env=env, cwd=str(root))
    return proc.returncode, proc.stdout + proc.stderr


def load(root):
    path = root / "output" / "result.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def equation(res):
    counts = (res.get("检索结果") or {}).get("counts") or {}
    total = sum(counts.get(k, 0) for k in ("new", "updates", "backfill", "already_seen", "excluded"))
    return total == counts.get("current_identities") and "=" in ((res.get("证据记录") or {}).get("counts_identity") or "")


def keys_from(res, bucket):
    out = []
    for item in ((res.get("检索结果") or {}).get("increments") or {}).get(bucket) or []:
        ident = item.get("identity") or {}
        out.append(ident.get("doi") or ident.get("arxiv") or (ident.get("title") or "").casefold())
    return sorted(x for x in out if x)


def canon(res):
    ident = res.get("identity") or {}
    if ident.get("doi"):
        return ("doi", str(ident["doi"]).lower())
    if ident.get("arxiv"):
        return ("arxiv", str(ident["arxiv"]))
    return ("title", unicodedata.normalize("NFKC", str(ident.get("title") or "")).casefold().strip())


# ---------------------------------------------------------------------------
# N1-N6 + e_all fixtures (same shapes as the v1.4 suite)
# ---------------------------------------------------------------------------
NWIN = {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"}


def n1_files():
    return {
        "case.json": {"case_id": "FIX-N1", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}},
        "snapshot.json": {"items": [{"DOI": "10.9999/n1.a", "title": "Seen Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 12]]}}]},
        "current.json": {"items": [
            {"DOI": "10.9999/n1.a", "title": "Seen Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 12]]}},
            {"DOI": "10.9999/n1.b", "title": "On The End Boundary", "author": [{"family": "Wang"}], "issued": {"date-parts": [[2025, 1, 13]]}},
            {"DOI": "10.9999/n1.c", "title": "On The Start Boundary", "author": [{"family": "Zhao"}], "issued": {"date-parts": [[2025, 1, 6]]}}]},
    }


def n2_files():
    return {
        "case.json": {"case_id": "FIX-N2", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref-current.json", "europepmc-current.json"]}},
        "snapshot.json": {"items": []},
        "crossref-current.json": {"message": {"items": [{"DOI": "10.9999/n2", "title": "Cross Source Paper", "author": [{"family": "Nakamura"}],
                                                         "published-print": {"date-parts": [[2025, 1, 9]]}, "container-title": "J. Test", "type": "journal-article"}]}},
        "europepmc-current.json": {"resultList": {"result": [{"id": "MED999", "source": "MED", "doi": "10.9999/n2", "title": "Cross Source Paper",
                                                              "authorString": "Nakamura, A", "firstIndexDate": "2025-01-08",
                                                              "pubTypeList": {"pubType": ["journal article"]}}]}},
    }


def n3_files():
    return {
        "case.json": {"case_id": "FIX-N3", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref-current.json"]}},
        "snapshot.json": {"items": []},
        "crossref-current.json": {"message": {"items": [{"DOI": "10.9999/n3", "title": "Only Created Paper", "author": [{"family": "Ito"}],
                                                         "created": {"date-time": "2024-12-20T00:00:00Z"}, "type": "journal-article", "container-title": "J"}]}},
    }


def n4_files():
    return {
        "case.json": {"case_id": "FIX-N4", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}},
        "snapshot.json": {"items": []},
        "current.json": {"items": [
            {"arxiv": "2401.09999", "title": "Three Node Work", "author": [{"family": "Kaplan"}], "published": "2025-01-08"},
            {"DOI": "10.9999/n4.a", "title": "Three Node Work", "author": [{"family": "Kaplan"}], "issued": {"date-parts": [[2025, 1, 9]]}, "container-title": "JMLR"},
            {"DOI": "10.9999/n4.b", "title": "Three Node Work", "author": [{"family": "Kaplan"}], "issued": {"date-parts": [[2025, 1, 9]]}, "container-title": "JMLR", "updated-by": [{"type": "erratum"}]}]},
    }


def n5_run1():
    return {
        "case.json": {"case_id": "FIX-N5", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}},
        "snapshot.json": {"items": []},
        "current.json": {"items": [{"DOI": "10.9999/n5.x", "title": "Will Be Retracted", "author": [{"family": "Park"}], "issued": {"date-parts": [[2025, 1, 9]]}}]},
    }


def n5_run2():
    files = n5_run1()
    files["snapshot.json"] = {"items": [{"DOI": "10.9999/n5.x", "title": "Will Be Retracted", "author": [{"family": "Park"}], "issued": {"date-parts": [[2025, 1, 9]]}}]}
    files["current.json"] = {"items": [
        {"DOI": "10.9999/n5.x", "title": "Will Be Retracted", "author": [{"family": "Park"}], "issued": {"date-parts": [[2025, 1, 9]]}},
        {"DOI": "10.9999/n5.r", "title": "Retraction: Will Be Retracted", "author": [{"family": "Ed"}],
         "update-to": [{"type": "retraction", "DOI": "10.9999/n5.x"}], "issued": {"date-parts": [[2025, 1, 10]]}}]}
    return files


def n6_files():
    return {
        "case.json": {"case_id": "FIX-N6", "output_contract": ["case_id", "检索结果", "证据记录", "状态说明", "追踪摘要", "custom_note"],
                      "window": NWIN, "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}},
        "snapshot.json": {"items": []},
        "current.json": {"items": [{"DOI": "10.9999/n6", "title": "Contract Key Work", "author": [{"family": "Liu"}], "issued": {"date-parts": [[2025, 1, 9]]}}]},
    }


def e_all_files():
    return {
        "case.json": {"case_id": "FIX-EALL", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": NWIN,
                      "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}},
        "snapshot.json": {"items": [{"arxiv": "2401.07777", "title": "Edge Type Paper", "author": [{"family": "Wu"}], "published": "2025-01-07"}]},
        "current.json": {"items": [
            {"arxiv": "2401.07777", "title": "Edge Type Paper", "author": [{"family": "Wu"}], "published": "2025-01-07"},
            {"DOI": "10.9999/eall.a", "title": "Edge Type Paper", "author": [{"family": "Wu"}], "issued": {"date-parts": [[2025, 1, 9]]}},
            {"DOI": "10.9999/eall.a", "title": "Edge Type Paper", "author": [{"family": "Wu"}], "issued": {"date-parts": [[2025, 1, 9]]},
             "relation": {"is-preprint-of": [{"id": "10.48550/arxiv.2401.07777", "id-type": "doi"}]}}]},
    }


def seed_state(root, case_id, watermark):
    work = root / "work"
    work.mkdir(parents=True, exist_ok=True)
    (work / f"tracker_state_{case_id}.json").write_text(json.dumps({
        "state_version": 2, "rules_version": "v3",
        "watermark": {"last_window_end": watermark, "window_length": None, "source": "seed"},
        "delivery_registry": {}, "identities": {}, "run_history": []}), encoding="utf-8")


CORE = [
    ("G1", cf.g1_files, None), ("F1", cf.f1_files, None), ("F2", cf.f2_files, None), ("F3", cf.f3_files, None),
    ("F4", cf.f4_files, None), ("F7", cf.f7_files, None), ("F8", cf.f8_files, None), ("F9", cf.f9_files, None),
    ("F10", cf.f10_files, None), ("F11", cf.f11_files, None), ("F12", cf.f12_files, None), ("F13", cf.f13_files, None),
    ("F14", cf.f14_files, None), ("F15", cf.f15_files, None),
    ("N1", n1_files, "2025-01-05"), ("N2", n2_files, None), ("N3", n3_files, None), ("N4", n4_files, None),
    ("N6", n6_files, None), ("EALL", e_all_files, None),
]


def core_pass():
    results = {}
    for name, builder, seed in CORE:
        root = write_fixture(name.lower(), builder())
        if seed:
            seed_state(root, builder()["case.json"]["case_id"], seed)
        rc, out = run_skill(RUN, root)
        res = load(root)
        check(f"{name} exit 0", rc == 0, out[-200:])
        check(f"{name} parses", res is not None, "missing result.json")
        check(f"{name} equation", bool(res) and equation(res), "equation")
        check(f"{name} status honest", bool(res) and res.get("status") in {"success", "partial", "failed"}, "status")
        check(f"{name} scope offline", bool(res) and (res.get("scope") or {}).get("offline_snapshot") is True, "scope")
        check(f"{name} scope no-global-claim", bool(res) and (res.get("scope") or {}).get("no_global_novelty_claim") is True, "scope")
        counts = ((res or {}).get("检索结果") or {}).get("counts") or {}
        check(f"{name} counts ints", all(isinstance(counts.get(k), int) for k in ("new", "updates", "backfill", "already_seen", "excluded")), str(counts))
        ev = root / "output" / "evidence"
        check(f"{name} eight evidence files", all((ev / n).exists() for n in au.EVIDENCE_NAMES), str([n for n in au.EVIDENCE_NAMES if not (ev / n).exists()]))
        check(f"{name} source digests", bool((res or {}).get("sources")) and all(len(s.get("sha256_12") or "") == 12 for s in res["sources"]), "digest")
        vrc, vout = run_skill(RUN, root, verify=True)
        check(f"{name} --verify PASS", vrc == 0 and "PASS" in vout, vout[-200:])
        results[name] = res
    return results


def main():
    results = core_pass()

    # fixture-specific core assertions
    res = results["G1"]
    check("G1 new bucket", keys_from(res, "new") == ["10.5555/new.2024"], str(keys_from(res, "new")))
    check("G1 already_seen", len(keys_from(res, "already_seen")) == 2, str(keys_from(res, "already_seen")))
    check("F1 notice excluded", "10.5555/retract.n" in keys_from(res := results["F1"], "excluded"), str(keys_from(res, "excluded")))
    check("F1 reason notice_on_arrival", res["检索结果"]["increments"]["excluded"][0]["decision_slot"].get("reason") == "notice_on_arrival", "reason")
    check("F2 one retraction_notice", len([a for a in results["F2"]["检索结果"]["alerts"] if a["kind"] == "retraction_notice"]) == 1, "count")
    check("F3 one identity", results["F3"]["检索结果"]["counts"]["current_identities"] == 1, str(results["F3"]["检索结果"]["counts"]))
    check("F4 backfill", results["F4"]["检索结果"]["counts"]["backfill"] == 1, str(results["F4"]["检索结果"]["counts"]))
    check("F7 task window", results["F7"]["检索结果"]["window"].get("source") == "task.md", str(results["F7"]["检索结果"]["window"].get("source")))
    check("F8 empty window", results["F8"]["检索结果"]["empty_window"] is True, "not empty")
    check("F9 gray zone", results["F9"]["检索结果"]["counts"]["current_identities"] == 2, str(results["F9"]["检索结果"]["counts"]))
    check("F10 published-print", results["F10"]["检索结果"]["increments"]["new"][0]["window_slot"]["date_field"] == "published-print", "field")
    check("F11 firstPublicationDate", results["F11"]["检索结果"]["increments"]["backfill"][0]["window_slot"]["date_field"] == "firstPublicationDate", "field")
    check("F12 merged seen", results["F12"]["检索结果"]["counts"]["already_seen"] == 1 and results["F12"]["检索结果"]["alerts"] == [], "counts")
    check("F13 unknown window", results["F13"]["status"] == "partial" and results["F13"]["检索结果"]["window"]["source"] == "unknown", "window")
    check("F14 strict JSON", "NaN" not in (FIX / "f14" / "output" / "result.json").read_text(encoding="utf-8"), "NaN")
    check("F15 degraded", any("current_drift" in json.dumps(d) for d in results["F15"]["状态说明"]["degraded_sources"]), "degraded")
    check("N1 end boundary excluded", "10.9999/n1.b" in keys_from(results["N1"], "excluded"), str(keys_from(results["N1"], "excluded")))
    check("N1 gap_seconds 0", results["N1"]["检索结果"]["window"]["continuity"]["gap_seconds"] == 0, "gap")
    check("N2 published-print wins", results["N2"]["检索结果"]["increments"]["new"][0]["window_slot"]["date_field"] == "published-print", "field")
    check("N3 DATE-DEGRADED", any(u.get("rule_id") == "DATE-DEGRADED" for u in results["N3"]["uncertainty"]), "uncertainty")
    check("N4 three chain states", results["N4"]["检索结果"]["increments"]["new"][0]["version_chain"]["states"] == ["preprint", "published", "correction"], "chain")
    check("N6 no FILL + null unmapped", "FILL" not in json.dumps(results["N6"]) and results["N6"].get("custom_note") is None, "contract")

    # N5 two-run retraction
    root = write_fixture("n5", n5_run1())
    rc1, _ = run_skill(RUN, root)
    r1 = load(root)
    check("N5 first run new_find", rc1 == 0 and any(a["kind"] == "new_find" for a in r1["检索结果"]["alerts"]), "alerts")
    for rel, content in n5_run2().items():
        (root / "input" / rel).write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
    rc2, _ = run_skill(RUN, root)
    r2 = load(root)
    check("N5 retraction_notice", len([a for a in r2["检索结果"]["alerts"] if a["kind"] == "retraction_notice"]) == 1, "count")
    check("N5 increments retain work", any(c["key"] == "doi:10.9999/n5.x" for c in r2["检索结果"]["increments"]["updates"] + r2["检索结果"]["increments"]["already_seen"]), "lost")
    check("N5 verify", run_skill(RUN, root, verify=True)[1].find("PASS") >= 0, "verify")

    # S1-S4: four input shapes
    four_root = write_fixture("four", au.fixture_four())
    rc, _ = run_skill(RUN, four_root)
    four = load(four_root)
    shapes = set((four or {}).get("scope", {}).get("input_shapes") or [])
    check("S1 crossref parsed", "crossref" in shapes, str(shapes))
    check("S2 europepmc parsed", "europepmc" in shapes, str(shapes))
    check("S3 publisher html parsed", "publisher-html" in shapes, str(shapes))
    check("S4 publisher xml parsed", "publisher-xml" in shapes, str(shapes))
    by_key = {c["key"]: c for c in four["检索结果"]["increments"]["new"]}
    check("S1 crossref date", by_key["doi:10.9003/cross"]["window_slot"]["date_field"] == "published-print", "field")
    check("S2 europepmc date", by_key["doi:10.9003/epmc"]["window_slot"]["date_field"] == "firstPublicationDate", "field")
    check("S3 html bibliographic", by_key["doi:10.9003/pubhtml"]["identity"]["bibliographic"].get("volume") == "12", "biblio")
    check("S4 xml bibliographic", by_key["doi:10.9003/pubxml"]["identity"]["bibliographic"].get("pages") == "55", "biblio")
    check("S4 scope offline", four.get("scope", {}).get("offline_snapshot") is True and four["scope"].get("no_global_novelty_claim") is True, "scope")
    check("S4 reference graph", four["证据记录"]["reference_graph"]["edges"] >= 1, "refgraph")

    # Q1-Q3: the three task workflows
    queries = four["证据记录"].get("queries") or []
    check("Q1 queries non-empty", len(queries) >= 1, "no queries")
    check("Q1 query fields", all(q.get("query_text") and q.get("source") and isinstance(q.get("hits"), int) for q in queries), "fields")
    check("Q1 hits in local scope", all(q.get("hits_scope") == "local materials scanned, not a live index" for q in queries), "scope")
    check("Q1 used_in_window bool", all(isinstance(q.get("used_in_window"), bool) for q in queries), "bool")
    iterations = four["证据记录"].get("iterations") or []
    check("Q2 iterations within limit", isinstance(iterations, list) and len(iterations) <= 2, str(len(iterations)))
    check("Q2 iteration fields", all(all(i.get(k) for k in ("round", "trigger", "action", "effect")) for i in iterations), "fields")
    checks = four["检索结果"].get("quality_checks") or []
    check("Q3 quality checks cover new+updates", len(checks) == four["检索结果"]["counts"]["new"] + four["检索结果"]["counts"]["updates"], f"{len(checks)}")
    check("Q3 quality four checks", all(set((c.get("checks") or {}).keys()) == {"metadata_complete", "date_consistent", "type_ok", "notice_linked"} for c in checks), "keys")
    check("Q3 flags enum", all(set(c.get("flags") or []) <= set(au.QUALITY_FLAGS) for c in checks) if hasattr(au, "QUALITY_FLAGS") else all(set(c.get("flags") or []) <= {"MISSING_DOI", "DATE_MISMATCH", "TYPE_UNKNOWN", "NOTICE_UNLINKED"} for c in checks), "flags")

    # A1-A2: ablation self-consistency
    ablation = json.loads((four_root / "output" / "evidence" / "boundary_ablation.json").read_text(encoding="utf-8"))
    metrics = ablation.get("metrics") or {}
    check("A1 five ablation metrics", set(metrics) == {"false_new", "missed_versions", "missed_notices", "duplicate_alerts", "manual_review"}, str(sorted(metrics)))
    check("A1 delta == full - baseline", all(m.get("delta") == m.get("full", 0) - m.get("baseline", 0) for m in metrics.values()), "delta")
    check("A1 int metrics", all(isinstance(m.get(k), int) for m in metrics.values() for k in ("baseline", "full", "delta")), "int")
    check("A1 internal note", "not the platform whiteboard" in str(ablation.get("note")), "note")
    base_root = write_fixture("baseline", au.fixture_four())
    (base_root / "out").mkdir(exist_ok=True)
    benv = dict(os.environ); benv.update(INPUT_DIR=str(base_root / "input"), WORK_DIR=str(base_root / "work"), OUTPUT_DIR=str(base_root / "out"))
    bproc = subprocess.run([sys.executable, str(RUN), "--baseline"], capture_output=True, text=True, env=benv, cwd=str(base_root))
    bres = json.loads((base_root / "out" / "result.json").read_text(encoding="utf-8")) if (base_root / "out" / "result.json").exists() else {}
    check("A2 baseline mode exit 0", bproc.returncode == 0 and bres.get("mode") == "baseline", bproc.stdout[-120:])
    check("A2 baseline more new", (bres.get("检索结果", {}).get("counts", {}) or {}).get("new", 0) >= four["检索结果"]["counts"]["new"], "baseline new")

    def verdicts(result):
        out = {}
        for bucket in ("new", "updates", "backfill", "already_seen", "excluded"):
            for cand in (result.get("检索结果", {}).get("increments", {}) or {}).get(bucket) or []:
                out[cand.get("key")] = bucket
        return out
    fv, bv = verdicts(four), verdicts(bres)
    differing = [k for k in set(fv) & set(bv) if fv[k] != bv[k]]
    check("A2 differing count", ablation.get("differing_count") == len(differing), f"{ablation.get('differing_count')} vs {len(differing)}")
    check("A2 differing items capped", len(ablation.get("differing_items") or []) <= 20, "cap")

    # J1-J2: judge index
    judge_text = (four_root / "output" / "evidence" / "judge_summary.md").read_text(encoding="utf-8")
    judge_rows = [line for line in judge_text.splitlines() if re.match(r"^\| [A-F]\d ", line)]
    check("J1 18 judge rows", len(judge_rows) == 18, str(len(judge_rows)))
    jm = re.search(r"<!-- judge-values (.*?) -->", judge_text, re.S)
    jvals = json.loads(jm.group(1)) if jm else {}
    check("J1 judge values present", bool(jvals), "no block")
    check("J1 judge new matches", jvals.get("new") == four["检索结果"]["counts"]["new"], "new")
    check("J1 judge alerts matches", jvals.get("alerts") == four["检索结果"]["counts"]["alerts"], "alerts")
    check("J1 judge runtime present", isinstance(jvals.get("runtime_ms"), int), "runtime")
    check("J2 footer no self-score", "不含自评与预计得分" in judge_text and "预计得分" in judge_text, "footer")

    # R1-R3: reference graph usage
    chains = four["证据记录"]["chains"]
    check("R1 reference support on chain", any("reference_support" in c for c in chains), "no chain support")
    novelty = by_key["doi:10.9003/cross"]["novelty_basis"]
    check("R2 reference corroboration line", "reference" in novelty and "corroboration" in novelty["reference"], str(novelty.keys()))
    # R3: a record with reference overlap but outside the window stays backfill, never new
    r3 = au._neg("R3", "FIX-R3", [
        {"DOI": "10.9300/r3", "title": "Ref Only Work", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2024, 12, 20]]}, "reference": [{"DOI": "10.9300/ref"}]}],
        [{"DOI": "10.9300/seed", "title": "Seed", "author": [{"family": "Wu"}], "issued": {"date-parts": [[2025, 1, 7]]}, "reference": [{"DOI": "10.9300/ref"}]}])
    r3_root = write_fixture("r3", r3)
    run_skill(RUN, r3_root)
    r3_res = load(r3_root)
    check("R3 reference overlap does not make new", r3_res["检索结果"]["counts"]["new"] == 0 and r3_res["检索结果"]["counts"]["backfill"] == 1, json.dumps(r3_res["检索结果"]["counts"]))

    # M1: import state missing
    m1 = au._neg("M1", "FIX-M1", [
        {"DOI": "10.9400/m1", "title": "No Import State", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}])
    m1_root = write_fixture("m1", m1)
    run_skill(RUN, m1_root)
    m1_res = load(m1_root)
    check("M1 IMPORT-STATE-UNKNOWN", any(u.get("rule_id") == "IMPORT-STATE-UNKNOWN" for u in m1_res["uncertainty"]), "missing flag")
    check("M1 scope import unknown", m1_res["scope"]["import_state"] == "unknown", m1_res["scope"]["import_state"])

    # I1-I2: import/published conflict
    i1 = au._neg("I1", "FIX-I1", [
        {"DOI": "10.9500/i1", "title": "Imported Older", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2024, 12, 20]]}, "import_state": "new_import", "indexed_at": "2025-01-10"}])
    i1_root = write_fixture("i1", i1)
    run_skill(RUN, i1_root)
    i1_res = load(i1_root)
    i1_cand = i1_res["检索结果"]["increments"]["backfill"][0]
    check("I1 import-new but old stays backfill", i1_res["检索结果"]["counts"]["new"] == 0 and i1_res["检索结果"]["counts"]["backfill"] == 1, json.dumps(i1_res["检索结果"]["counts"]))
    check("I1 date_basis published", i1_cand["window_slot"]["date_basis"] == "published" and i1_cand["window_slot"]["indexed"] == "2025-01-10", json.dumps(i1_cand["window_slot"]))
    check("I1 imported_in_snapshot true", i1_cand["decision_slot"]["imported_in_snapshot"] is True, "flag")
    i2 = au._neg("I2", "FIX-I2", [
        {"DOI": "10.9500/i2", "title": "Index Inside Publish Before", "author": [{"family": "Li"}],
         "firstPublicationDate": "2024-12-20", "firstIndexDate": "2025-01-09"}])
    i2_root = write_fixture("i2", i2)
    run_skill(RUN, i2_root)
    i2_res = load(i2_root)
    i2_cand = i2_res["检索结果"]["increments"]["backfill"][0]
    check("I2 indexed inside does not become new", i2_res["检索结果"]["counts"]["new"] == 0 and i2_res["检索结果"]["counts"]["backfill"] == 1, json.dumps(i2_res["检索结果"]["counts"]))
    check("I2 published basis", i2_cand["window_slot"]["date_field"] == "firstPublicationDate", i2_cand["window_slot"]["date_field"])

    # negatives 6
    for name, files in au.NEGATIVES.items():
        root = write_fixture(f"neg-{name}", files)
        rc, _ = run_skill(RUN, root)
        res = load(root)
        new = ((res or {}).get("检索结果") or {}).get("increments", {}).get("new") or []
        if name in {"empty-window", "all-duplicate", "all-late-index", "all-retracted"}:
            good = len(new) == 0
        else:
            good = all((c.get("provenance") and c.get("novelty_basis")) for c in new)
        check(f"NEG {name}", rc == 0 and good, f"new={len(new)}")

    # 15 mutations via the audit evaluator
    bundle = au.bundle_from(au.run_series(au.fixture_four(), runs=3, base=FIX / "mut-base"))
    bundle.update(au.read_texts())
    baseline = au.evaluate(bundle)
    check("MUT baseline 15/15", all(v["pass"] for v in baseline.values()), str([k for k, v in baseline.items() if not v["pass"]]))
    for ident, mutate in au.MUTATIONS:
        mutated = copy.deepcopy(bundle)
        mutate(mutated)
        verdicts = au.evaluate(mutated)
        collateral = [k for k, v in verdicts.items() if k != ident and v["pass"] is False]
        check(f"MUT {ident}", verdicts[ident]["pass"] is False and not collateral, f"target={verdicts[ident]['pass']} collateral={collateral}")

    # contracts 3
    for name, files in au.CONTRACTS.items():
        root = write_fixture(f"con-{name}", files)
        rc, _ = run_skill(RUN, root)
        res = load(root) or {}
        wanted = list(files["case.json"].get("output_contract") or []) + ["case_id"]
        check(f"CON {name}", rc == 0 and all(k in res for k in wanted) and "FILL" not in json.dumps(res), str([k for k in wanted if k not in res]))

    # additive comparison with v1.4.0
    strip = {"continuity_status", "coverage", "queries", "baseline_gaps", "date_policy", "exceptions",
             "provenance", "version_chain", "novelty_basis", "run_id", "delivered_this_run", "key_rule", "edges",
             "scope", "reference_graph", "date_basis", "degraded", "indexed", "imported_in_snapshot",
             "import_state", "input_shapes", "declared_sources", "not_completed", "retry", "bibliographic",
             "reference_count", "source_shapes", "limits", "reference",
             "queries_declared", "iterations", "quality_checks", "iteration_policy", "ablation_available"}

    def clean(obj):
        if isinstance(obj, dict):
            return {k: clean(v) for k, v in obj.items() if k not in strip}
        if isinstance(obj, list):
            return [clean(x) for x in obj]
        return obj

    for name, builder in (("G1", cf.g1_files), ("F3", cf.f3_files), ("F4", cf.f4_files),
                          ("F10", cf.f10_files), ("F12", cf.f12_files), ("F15", cf.f15_files)):
        a_root = write_fixture(f"add15-{name}", builder())
        b_root = write_fixture(f"add14-{name}", builder())
        run_skill(RUN, a_root)
        run_skill(RUN14, b_root)
        a, b = load(a_root), load(b_root)
        # IMPORT-STATE-UNKNOWN is this version's new import-state witness; drop it
        # so the comparison is about the decision core, not the added witness.
        a_cmp = dict(a or {})
        a_cmp["uncertainty"] = [u for u in (a or {}).get("uncertainty") or [] if u.get("rule_id") != "IMPORT-STATE-UNKNOWN"]
        same = json.dumps(clean(a_cmp), ensure_ascii=False, sort_keys=True) == json.dumps(clean(b), ensure_ascii=False, sort_keys=True)
        check(f"ADD {name}", bool(a) and bool(b) and same, "differs after stripping new keys")

    # package: 7 payload files only at the root contract
    for cache in list(V150.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)
    payload = [V150 / "SKILL.md", V150 / "README.md", V150 / "CHANGELOG.md", V150 / "SUBMISSION.md",
               V150 / "scripts" / "run.py", V150 / "resources" / "rules.md",
               V150 / "resources" / "subscription.template.json"]
    check("PKG seven files exist", all(p.exists() for p in payload), str([str(p) for p in payload if not p.exists()]))
    check("PKG total under 220KB", sum(p.stat().st_size for p in payload) <= 220 * 1024, str(sum(p.stat().st_size for p in payload)))
    check("PKG run.py under 175KB", (V150 / "scripts" / "run.py").stat().st_size <= 175 * 1024, str((V150 / "scripts" / "run.py").stat().st_size))
    check("PKG docs caps", (V150 / "SKILL.md").stat().st_size <= 7 * 1024 and (V150 / "README.md").stat().st_size <= 16 * 1024 and (V150 / "SUBMISSION.md").stat().st_size <= 10 * 1024, "doc cap")
    check("PKG no pyc", not list((V150 / "scripts").rglob("*.pyc")) and not list((V150 / "resources").rglob("*.pyc")), "pyc present")
    check("PKG utf8", all(p.read_text(encoding="utf-8") is not None for p in payload), "utf8")
    check("PKG one SKILL", (V150 / "SKILL.md").exists() and len(list(V150.glob("SKILL.md"))) == 1, "SKILL")
    skill = (V150 / "SKILL.md").read_text(encoding="utf-8")
    check("PKG frontmatter", "name: latest-literature-tracking" in skill, "frontmatter")
    body = skill.split("---", 2)[2].splitlines() if skill.count("---") >= 2 else []
    while body and not body[0].strip():
        body.pop(0)
    check("PKG SKILL body <= 60", len(body) <= 60, str(len(body)))
    readme = (V150 / "README.md").read_text(encoding="utf-8")
    check("PKG README 7 sections", len([l for l in readme.splitlines() if l.startswith("## ")]) == 7, "sections")
    check("PKG no symlink", not any(p.is_symlink() for p in V150.rglob("*")), "symlink")

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print()
    if passed == len(RESULTS):
        print(f"PASS {passed}/{max(240, len(RESULTS))}")
        return 0
    print(f"FAIL {len(RESULTS) - passed}/{len(RESULTS)}")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  - {name}: {detail}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
