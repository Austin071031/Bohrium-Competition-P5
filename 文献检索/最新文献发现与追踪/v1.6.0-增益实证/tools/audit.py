#!/usr/bin/env python3
"""v1.5.0 self-audit: 15 witnesses, 15 mutations, four axes, two rounds.

Repo-only tool. It is never packed into the submitted skill. It runs the real
entry point (scripts/run.py) through subprocesses and reads only the artifacts
the run produces: result.json and the six evidence files.

Usage:
    python3 tools/audit.py [--write-fixtures fixtures/] [--report audit_report.json]
                           [--mutate A1] [--rounds 2]

Exit code 0 only when the summary is:
    rehearsal 1/1, witnesses 15/15, mutations 15/15, negatives 6/6,
    contracts 3/3, repeat 9/9, two rounds identical.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V150 = HERE.parent
RUN = V150 / "scripts" / "run.py"
DEFAULT_FIX = V150 / "fixtures"
WIN = {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"}

EVIDENCE_NAMES = ["run_manifest.json", "window_ledger.json", "identity_graph.json", "changes.json", "delivery_log.json", "replay.md", "boundary_ablation.json", "judge_summary.md"]


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------


def _case(case_id, sources, materials, contract=None, window=None, extra=None):
    case = {
        "case_id": case_id,
        "output_contract": contract or ["检索结果", "证据记录", "状态说明"],
        "subscription": {"query": f"fixture {case_id}", "sources": sources},
        "window": window or WIN,
        "materials": materials,
    }
    if extra:
        case.update(extra)
    return case


def _snapshot(items):
    return {"items": items}


def fixture_single():
    crossref = {"message": {"items": [
        {"DOI": "10.9001/seen", "title": "Seen Single", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2025, 1, 7]]}, "container-title": "J"},
        {"DOI": "10.9001/new", "title": "New Single", "author": [{"family": "Chen"}],
         "published-print": {"date-parts": [[2025, 1, 9]]}, "container-title": "J"},
    ]}}
    return {
        "case.json": _case("FIX-SINGLE", ["crossref"],
                           {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref-current.json"]}),
        "task.md": "# Single source\n\nWindow [2025-01-06, 2025-01-13).\n",
        "snapshot.json": _snapshot([
            {"DOI": "10.9001/seen", "title": "Seen Single", "author": [{"family": "Li"}],
             "issued": {"date-parts": [[2025, 1, 7]]}, "container-title": "J"}]),
        "crossref-current.json": crossref,
    }


def fixture_dual():
    crossref = {"message": {"items": [
        {"DOI": "10.9002/dual", "title": "Dual Source Paper", "author": [{"family": "Nakamura"}],
         "published-print": {"date-parts": [[2025, 1, 9]]}, "container-title": "J"},
    ]}}
    europepmc = {"resultList": {"result": [
        {"id": "MED9", "source": "MED", "doi": "10.9002/dual", "title": "Dual Source Paper",
         "authorString": "Nakamura A", "journalTitle": "J", "firstIndexDate": "2025-01-08",
         "pubTypeList": {"pubType": ["journal article"]}},
    ]}}
    return {
        "case.json": _case("FIX-DUAL", ["crossref", "europepmc"],
                           {"previous_snapshot": ["snapshot.json"],
                            "current_import": ["crossref-current.json", "europepmc-current.json"]}),
        "task.md": "# Dual source\n\nWindow [2025-01-06, 2025-01-13).\n",
        "snapshot.json": _snapshot([]),
        "crossref-current.json": crossref,
        "europepmc-current.json": europepmc,
    }


def fixture_four():
    crossref = {"message": {"items": [
        {"DOI": "10.9003/seen", "title": "Seen Four", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2025, 1, 7]]}, "container-title": "J"},
        {"DOI": "10.9003/cross", "title": "Crossref New Work", "author": [{"family": "Chen"}],
         "published-print": {"date-parts": [[2025, 1, 9]]}, "container-title": "J. Cross",
         "created": {"date-time": "2024-12-01T00:00:00Z"},
         "reference": [{"DOI": "10.9003/ref.1", "key": "r1"}]},
        {"DOI": "10.9003/edge", "title": "Edge Work", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2025, 1, 8]]}, "container-title": "JMLR",
         "relation": {"is-preprint-of": [{"id": "10.48550/arxiv.2401.00001", "id-type": "doi"}]},
         "reference": [{"DOI": "10.9003/ref.2", "key": "r2"}]},
        {"DOI": "10.9003/edge", "title": "Edge Work", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2025, 1, 8]]}, "container-title": "JMLR"},
        {"DOI": "10.9003/titleA", "title": "Title Only Work", "author": [{"family": "Wu"}],
         "issued": {"date-parts": [[2025, 1, 9]]}, "container-title": "J"},
        {"DOI": "10.9003/titleB", "title": "Title Only Work", "author": [{"family": "Wu"}],
         "issued": {"date-parts": [[2025, 1, 9]]}, "container-title": "J"},
    ]}}
    europepmc = {"resultList": {"result": [
        {"id": "MED1", "source": "MED", "doi": "10.9003/epmc", "title": "EuropePMC New Work",
         "authorString": "Nakamura A", "journalTitle": "J. EPMC", "firstPublicationDate": "2025-01-08",
         "firstIndexDate": "2025-01-09", "pubTypeList": {"pubType": ["journal article"]}},
        {"id": "PPR2", "source": "PPR", "arxiv": "2401.00001", "title": "Edge Work",
         "authorString": "Kaplan J", "firstPublicationDate": "2025-01-07",
         "pubTypeList": {"pubType": ["preprint"]}},
    ]}}
    html = """<!doctype html><html><head>
<meta name="citation_title" content="Publisher HTML Work">
<meta name="citation_author" content="Okafor, Ada">
<meta name="citation_journal_title" content="J. Pub">
<meta name="citation_publication_date" content="2025-01-10">
<meta name="citation_doi" content="10.9003/pubhtml">
<meta name="citation_volume" content="12">
<meta name="citation_firstpage" content="101">
</head><body>metadata only</body></html>"""
    xml = """<?xml version="1.0"?><article><front><article-meta>
<article-id pub-id-type="doi">10.9003/pubxml</article-id>
<title-group><article-title>Publisher XML Work</article-title></title-group>
<contrib-group><contrib><name><surname>Ito</surname><given-names>Ken</given-names></name></contrib></contrib-group>
<pub-date><year>2025</year><month>1</month><day>11</day></pub-date>
<volume>7</volume><fpage>55</fpage>
</article-meta></front><body/></article>"""
    import_state = {"items": [
        {"DOI": "10.9003/import", "title": "Imported But Older Work", "author": [{"family": "Park"}],
         "issued": {"date-parts": [[2024, 12, 20]]}, "import_state": "new_import", "indexed_at": "2025-01-10"}]}
    return {
        "case.json": _case("FIX-FOUR", ["crossref", "europepmc", "publisher"],
                           {"previous_snapshot": ["snapshot.json"],
                            "current_import": ["crossref-current.json", "europepmc-current.json",
                                               "publisher.html", "publisher.xml", "import-state.json"]}),
        "task.md": "# Four shapes\n\nWindow [2025-01-06, 2025-01-13).\n",
        "snapshot.json": _snapshot([
            {"DOI": "10.9003/seen", "title": "Seen Four", "author": [{"family": "Li"}],
             "issued": {"date-parts": [[2025, 1, 7]]}, "container-title": "J"},
            {"arxiv": "2401.00001", "title": "Edge Work", "author": [{"family": "Kaplan"}],
             "published": "2025-01-07", "reference": [{"DOI": "10.9003/ref.2"}]}]),
        "crossref-current.json": crossref,
        "europepmc-current.json": europepmc,
        "publisher.html": html,
        "publisher.xml": xml,
        "import-state.json": import_state,
    }


def _neg(name, case_id, current_items, snapshot_items=None, extra_files=None, sources=None, contract=None):
    files = {
        "case.json": _case(case_id, sources or ["crossref"],
                           {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
                           contract=contract),
        "task.md": "# Negative\n\nWindow [2025-01-06, 2025-01-13).\n",
        "snapshot.json": _snapshot(snapshot_items or []),
        "current.json": {"items": current_items},
    }
    if extra_files:
        files.update(extra_files)
    return files


def fixture_negatives():
    return {
        "empty-window": _neg("empty-window", "FIX-NEG-EMPTY", [
            {"DOI": "10.9100/e", "title": "Seen Empty", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 7]]}}],
            [{"DOI": "10.9100/e", "title": "Seen Empty", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 7]]}}]),
        "all-duplicate": _neg("all-duplicate", "FIX-NEG-DUP", [
            {"DOI": "10.9100/d", "title": "Dup Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}},
            {"DOI": "10.9100/d", "title": "Dup Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}},
            {"DOI": "10.9100/d", "title": "Dup Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}],
            [{"DOI": "10.9100/d", "title": "Dup Work", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}]),
        "all-late-index": _neg("all-late-index", "FIX-NEG-LATE", [
            {"DOI": "10.9100/l", "title": "Late One", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 12, 1]]}},
            {"DOI": "10.9100/l2", "title": "Late Two", "author": [{"family": "Wang"}], "issued": {"date-parts": [[2024, 12, 2]]}}]),
        "all-retracted": _neg("all-retracted", "FIX-NEG-RET", [
            {"DOI": "10.9100/r", "title": "Retracted One", "author": [{"family": "Li"}],
             "issued": {"date-parts": [[2025, 1, 8]]}, "retracted": True},
            {"DOI": "10.9100/r2", "title": "Retracted Two", "author": [{"family": "Wang"}],
             "issued": {"date-parts": [[2025, 1, 8]]}, "pubTypeList": {"pubType": ["retracted publication"]}}]),
        "all-missing-dates": _neg("all-missing-dates", "FIX-NEG-NODATE", [
            {"DOI": "10.9100/n", "title": "No Date One", "author": [{"family": "Li"}]},
            {"DOI": "10.9100/n2", "title": "No Date Two", "author": [{"family": "Wang"}]}]),
        "source-drift": _neg("source-drift", "FIX-NEG-DRIFT", [
            {"DOI": "10.9100/s", "title": "Healthy One", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}],
            extra_files={"current_drift.json": {"meta": {"note": "shape changed"}, "rows": {"a": "b"}}}),
    }


def fixture_contracts():
    return {
        "default": _neg("contract-default", "FIX-CON-DEFAULT", [
            {"DOI": "10.9200/c", "title": "Contract Default", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}],
            contract=["检索结果", "证据记录", "状态说明"]),
        "extended": _neg("contract-extended", "FIX-CON-EXT", [
            {"DOI": "10.9200/c", "title": "Contract Extended", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}],
            contract=["case_id", "检索结果", "证据记录", "状态说明", "追踪摘要", "custom_note"]),
        "aliased": _neg("contract-aliased", "FIX-CON-ALIAS", [
            {"DOI": "10.9200/c", "title": "Contract Aliased", "author": [{"family": "Li"}], "issued": {"date-parts": [[2025, 1, 8]]}}],
            contract=["search_results", "evidence", "status_notes"]),
    }


ALL_FIXTURES = {
    "single": fixture_single,
    "dual": fixture_dual,
    "four-shapes": fixture_four,
}
NEGATIVES = fixture_negatives()
CONTRACTS = fixture_contracts()


def write_files(root, files):
    root = Path(root)
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, (dict, list)):
            path.write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            path.write_text(content, encoding="utf-8")


def write_fixtures(dest):
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    for name, builder in ALL_FIXTURES.items():
        write_files(dest / name, builder())
    for name, files in NEGATIVES.items():
        write_files(dest / "negatives" / name, files)
    for name, files in CONTRACTS.items():
        write_files(dest / "contracts" / name, files)


# ---------------------------------------------------------------------------
# execution
# ---------------------------------------------------------------------------


def run_once(input_dir, work_dir, output_dir):
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    Path(work_dir).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(input_dir), "WORK_DIR": str(work_dir), "OUTPUT_DIR": str(output_dir)})
    proc = subprocess.run([sys.executable, str(RUN)], capture_output=True, text=True, env=env, cwd=str(output_dir))
    result = None
    evidence = {}
    if (Path(output_dir) / "result.json").exists():
        try:
            result = json.loads((Path(output_dir) / "result.json").read_text(encoding="utf-8"))
        except ValueError:
            result = None
    for name in EVIDENCE_NAMES:
        path = Path(output_dir) / "evidence" / name
        if path.exists():
            try:
                evidence[name] = json.loads(path.read_text(encoding="utf-8")) if name.endswith(".json") else path.read_text(encoding="utf-8")
            except ValueError:
                evidence[name] = None
    return {"rc": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "result": result, "evidence": evidence}


def run_series(files, runs=3, base=None):
    base = Path(base or tempfile.mkdtemp(prefix="v150-audit-"))
    inp = base / "input"
    write_files(inp, files)
    series = []
    for i in range(runs):
        out = base / f"out-{i}"
        series.append(run_once(inp, base / "work", out))
    return series


def verify_once(files, base=None):
    base = Path(base or tempfile.mkdtemp(prefix="v150-verify-"))
    inp = base / "input"
    write_files(inp, files)
    out = base / "out"
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(inp), "WORK_DIR": str(base / "work"), "OUTPUT_DIR": str(out)})
    proc = subprocess.run([sys.executable, str(RUN)], capture_output=True, text=True, env=env, cwd=str(out.parent))
    run_once(inp, base / "work", out)
    proc = subprocess.run([sys.executable, str(RUN), "--verify"], capture_output=True, text=True, env=env, cwd=str(out.parent))
    return proc.returncode == 0 and "PASS" in proc.stdout, proc.stdout.strip()


def bundle_from(series):
    last = series[-1]
    return {
        "result": last["result"],
        "evidence": last["evidence"],
        "series": series,
    }


def read_texts():
    def read(name):
        try:
            return (V150 / name).read_text(encoding="utf-8")
        except OSError:
            return ""
    return {
        "readme": read("README.md"),
        "skill": read("SKILL.md"),
        "rules": read("resources/rules.md"),
        "template": read("resources/template.json") if (V150 / "resources/template.json").exists() else read("resources/subscription.template.json"),
    }


# ---------------------------------------------------------------------------
# 15 witnesses
# ---------------------------------------------------------------------------


def _counts(result):
    return (result or {}).get("检索结果", {}).get("counts") or {}


def _increments(result):
    return (result or {}).get("检索结果", {}).get("increments") or {}


def w_A1(b):
    counts = _counts(b["result"])
    keys = {"new", "updates", "backfill", "already_seen", "excluded", "current_identities"}
    if not keys <= set(counts):
        return False, "counts lacks one of the five buckets", "result.json:检索结果.counts"
    total = sum(counts[k] for k in ("new", "updates", "backfill", "already_seen", "excluded"))
    ok = total == counts["current_identities"] and "=" in ((b["result"].get("证据记录") or {}).get("counts_identity") or "")
    return ok, f"bucket total {total} vs current_identities {counts['current_identities']}", "result.json:检索结果.counts"


def w_A2(b):
    new = _increments(b["result"]).get("new") or []
    if not new:
        return False, "no new entries to check", "result.json:检索结果.increments.new"
    seen = set()
    for item in new:
        prov = item.get("provenance") or {}
        if sorted(prov.keys()) != ["arxiv", "authors", "date", "doi", "title", "venue"]:
            return False, f"{item.get('key')} provenance keys {sorted(prov.keys())}", "result.json:increments.new[].provenance"
        for field in ("title", "authors", "date", "doi", "arxiv", "venue"):
            entry = prov.get(field) or {}
            if not all(k in entry for k in ("source_file", "source_field", "raw_value")):
                return False, f"{item.get('key')}.{field} lacks source_file/source_field/raw_value", "result.json:increments.new[].provenance"
        for field in ("title", "authors", "date"):
            if (prov.get(field) or {}).get("raw_value") is None:
                return False, f"{item.get('key')}.{field} has no raw value", "result.json:increments.new[].provenance"
        key = item.get("key")
        if key in seen:
            return False, f"duplicate identity {key} appears twice in new", "result.json:increments.new"
        seen.add(key)
    return True, f"{len(new)} new entries each carry six-field provenance", "result.json:increments.new[].provenance"


def w_A3(b):
    window = ((b["result"].get("检索结果") or {}).get("window") or {})
    coverage = window.get("coverage") or {}
    continuity = window.get("continuity") or {}
    if not isinstance(coverage.get("sources_seen"), list) or not isinstance(coverage.get("sources_missing"), list):
        return False, "window.coverage missing", "result.json:检索结果.window.coverage"
    if not isinstance(continuity.get("gap_seconds"), int):
        return False, "window.continuity.gap_seconds is not an int", "result.json:检索结果.window.continuity"
    declared = set((b["result"].get("scope") or {}).get("declared_sources") or [])
    if declared and set(coverage["sources_seen"]) | set(coverage["sources_missing"]) != declared:
        return False, "sources_seen U sources_missing != declared sources", "result.json:检索结果.window.coverage"
    return True, f"coverage seen={coverage['sources_seen']} missing={coverage['sources_missing']}", "result.json:检索结果.window.coverage"


def w_A4(b):
    manifest = b["evidence"].get("run_manifest.json") or {}
    if not isinstance(manifest.get("input_sha256"), list) or not manifest["input_sha256"]:
        return False, "run_manifest.input_sha256 missing", "evidence/run_manifest.json"
    if len(manifest.get("code_sha256") or "") != 64:
        return False, "run_manifest.code_sha256 missing", "evidence/run_manifest.json"
    if manifest.get("counts") != _counts(b["result"]):
        return False, "run_manifest.counts does not match result counts", "evidence/run_manifest.json"
    if "replay.md" not in b["evidence"] or "run.py" not in str(b["evidence"].get("replay.md")):
        return False, "evidence/replay.md missing the command", "evidence/replay.md"
    return True, "manifest carries input/code hashes and matching counts", "evidence/run_manifest.json"


def w_B1(b):
    gaps = ((b["result"].get("证据记录") or {}).get("method") or {}).get("baseline_gaps")
    if not isinstance(gaps, list) or len(gaps) != 6:
        return False, "baseline_gaps is not six entries", "result.json:证据记录.method.baseline_gaps"
    scanned = ((b["evidence"].get("run_manifest.json") or {}).get("records_scanned"))
    for gap in gaps:
        if not isinstance(gap.get("count"), int) or gap["count"] < 0:
            return False, f"gap count is not an int: {gap}", "result.json:证据记录.method.baseline_gaps"
        if isinstance(scanned, int) and gap["count"] > scanned:
            return False, f"gap count {gap['count']} exceeds records_scanned {scanned}", "result.json:证据记录.method.baseline_gaps"
    ablation = b["evidence"].get("boundary_ablation.json") or {}
    metrics = ablation.get("metrics") or {}
    for name in ("false_new", "missed_versions", "missed_notices", "duplicate_alerts", "manual_review"):
        row = metrics.get(name) or {}
        if not all(isinstance(row.get(k), int) for k in ("baseline", "full", "delta")):
            return False, f"ablation metric {name} lacks int baseline/full/delta", "evidence/boundary_ablation.json"
        if row["delta"] != row["full"] - row["baseline"]:
            return False, f"ablation metric {name}.delta != full - baseline", "evidence/boundary_ablation.json"
    if not isinstance(ablation.get("differing_items"), list):
        return False, "ablation differing_items is not a list", "evidence/boundary_ablation.json"
    if "not the platform whiteboard" not in str(ablation.get("note")):
        return False, "ablation note does not mark the internal comparison", "evidence/boundary_ablation.json"
    return True, "six baseline gaps and five self-consistent ablation metrics", "evidence/boundary_ablation.json"


def w_B2(b):
    manifest = b["evidence"].get("run_manifest.json") or {}
    if manifest.get("http_requests") != 0 or manifest.get("model_requests") != 0:
        return False, "http/model requests are not zero", "evidence/run_manifest.json"
    if not isinstance(manifest.get("runtime_ms"), int) or manifest["runtime_ms"] < 0:
        return False, "runtime_ms missing", "evidence/run_manifest.json"
    counts = manifest.get("counts") or {}
    review = len(((b["result"].get("状态说明") or {}).get("review_queue")) or [])
    expected = counts.get("new", 0) + counts.get("updates", 0) + review
    if manifest.get("items_needing_manual_review") != expected:
        return False, f"manual-review {manifest.get('items_needing_manual_review')} != {expected}", "evidence/run_manifest.json"
    return True, "zero requests and the manual-review count matches the buckets", "evidence/run_manifest.json"


def w_B3(b):
    manifest = b["evidence"].get("run_manifest.json") or {}
    runs = manifest.get("runs") or []
    if len(runs) < 3:
        return False, f"runs[] has {len(runs)} entries, needs 3", "evidence/run_manifest.json:runs"
    inc = {r.get("increments_sha256") for r in runs}
    alerts = {r.get("alerts_sha256") for r in runs}
    if len(inc) != 1 or len(alerts) != 1:
        return False, "run hashes differ across runs", "evidence/run_manifest.json:runs"
    return True, f"{len(runs)} runs share one increments/alerts hash", "evidence/run_manifest.json:runs"


def w_C1(b):
    graph = b["evidence"].get("identity_graph.json") or {}
    edge_types = {edge.get("type") for edge in graph.get("edges") or []}
    wanted = {"EDGE-DOI", "EDGE-ARXIV", "EDGE-RELATION", "EDGE-TITLE-AUTHOR-YEAR"}
    if not wanted <= edge_types:
        return False, f"identity graph misses edge types {sorted(wanted - edge_types)}", "evidence/identity_graph.json"
    alerts = ((b["result"].get("检索结果") or {}).get("alerts")) or []
    for alert in alerts:
        if "rule_id" not in alert or "suppressed_by" not in alert:
            return False, "an alert lacks rule_id or suppressed_by", "result.json:检索结果.alerts"
    return True, "four edge types present and every alert carries rule_id/suppressed_by", "evidence/identity_graph.json"


def w_C2(b):
    method = (b["result"].get("证据记录") or {}).get("method") or {}
    policy = {entry.get("source"): entry.get("priority") or [] for entry in method.get("date_policy") or []}
    if len(policy.get("crossref") or []) < 4 or len(policy.get("europepmc") or []) < 4:
        return False, "date_policy does not carry two 4-level priority chains", "result.json:证据记录.method.date_policy"
    differences = ((method.get("boundary") or {}).get("differences")) or []
    if len(differences) != 3 or not all(isinstance(d.get("count"), int) for d in differences):
        return False, "boundary.differences is not three integer facts", "result.json:证据记录.method.boundary.differences"
    return True, "two date priority chains and three integer differences", "result.json:证据记录.method"


def _judge_values(b):
    text = str(b["evidence"].get("judge_summary.md") or "")
    match = re.search(r"<!-- judge-values (.*?) -->", text, re.S)
    if not match:
        return None, text
    try:
        return json.loads(match.group(1)), text
    except ValueError:
        return None, text


def w_F1(b):
    queries = (b["result"].get("证据记录") or {}).get("queries")
    if not isinstance(queries, list) or not queries:
        return False, "queries is empty", "result.json:证据记录.queries"
    for entry in queries:
        if not entry.get("query_text") or not entry.get("source") or not isinstance(entry.get("hits"), int):
            return False, "query entry lacks query_text/source/hits", "result.json:证据记录.queries"
    values, _ = _judge_values(b)
    total = sum(entry["hits"] for entry in queries)
    if values is None or values.get("query_hits") != total:
        return False, f"query hits sum {total} != judge summary query_hits", "evidence/judge_summary.md"
    return True, f"{len(queries)} query entry/entries with hits summing to {total}", "result.json:证据记录.queries"


def w_F2(b):
    iterations = (b["result"].get("证据记录") or {}).get("iterations")
    if not isinstance(iterations, list) or len(iterations) > 2:
        return False, "iterations is not a list within the limit of 2", "result.json:证据记录.iterations"
    for entry in iterations:
        if not all(entry.get(k) for k in ("round", "trigger", "action", "effect")):
            return False, "iteration entry lacks round/trigger/action/effect", "result.json:证据记录.iterations"
    checks = (b["result"].get("检索结果") or {}).get("quality_checks")
    if not isinstance(checks, list):
        return False, "quality_checks is not a list", "result.json:检索结果.quality_checks"
    checked = {c.get("item_id") for c in checks if isinstance(c, dict)}
    increments = (b["result"].get("检索结果") or {}).get("increments") or {}
    for bucket in ("new", "updates"):
        for candidate in increments.get(bucket) or []:
            if candidate.get("key") not in checked:
                return False, f"quality_checks misses {bucket} item {candidate.get('key')}", "result.json:检索结果.quality_checks"
    return True, f"{len(iterations)} iteration(s) and {len(checks)} quality checks", "result.json:检索结果.quality_checks"


def w_F3(b):
    values, text = _judge_values(b)
    if values is None:
        return False, "judge_summary has no judge-values block", "evidence/judge_summary.md"
    rows = [line for line in text.splitlines() if re.match(r"^\| [A-F]\d ", line)]
    if len(rows) != 18:
        return False, f"judge_summary has {len(rows)} data rows, needs 18", "evidence/judge_summary.md"
    if "不含自评与预计得分" not in text:
        return False, "judge_summary lacks the no-self-score footer", "evidence/judge_summary.md"
    counts = (b["result"].get("检索结果") or {}).get("counts") or {}
    manifest = b["evidence"].get("run_manifest.json") or {}
    expected = {
        "new": counts.get("new"), "updates": counts.get("updates"), "backfill": counts.get("backfill"),
        "already_seen": counts.get("already_seen"), "excluded": counts.get("excluded"),
        "current_identities": counts.get("current_identities"),
        "merged_duplicates": counts.get("merged_duplicates"), "alerts": counts.get("alerts"),
        "records_scanned": manifest.get("records_scanned"),
        "manual_review": manifest.get("items_needing_manual_review"),
        "runtime_ms": manifest.get("runtime_ms"),
        "runs": len(manifest.get("runs") or []),
    }
    for key, value in expected.items():
        if values.get(key) != value:
            return False, f"judge value {key}={values.get(key)!r} != {value!r}", "evidence/judge_summary.md"
    return True, "18 rows and the values match result/manifest", "evidence/judge_summary.md"


def w_C3(b):
    readme = b["readme"]
    if "capability_matrix" not in readme:
        return False, "README has no capability_matrix section", "README.md"
    if "worked_example" not in readme:
        return False, "README has no worked_example section", "README.md"
    section = readme.split("capability_matrix", 1)[1].split("## 6", 1)[0]
    rows = [line for line in section.splitlines()
            if line.strip().startswith("|") and "---" not in line and "能力" not in line]
    if len(rows) != 7:
        return False, f"capability matrix has {len(rows)} rows, needs 7", "README.md"
    summary = b["result"].get("追踪摘要") or {}
    for key in ("merged_duplicates", "identities", "alerts"):
        if summary.get(key) is None:
            return False, f"追踪摘要.{key} missing", "result.json:追踪摘要"
        if f"{key}={summary[key]}" not in section:
            return False, f"matrix does not state {key}={summary[key]}", "README.md"
    worked = readme.split("worked_example", 1)[1]
    tokens = [f"new={summary.get('new')}", f"updates={summary.get('updates')}",
              f"merged_duplicates={summary.get('merged_duplicates')}", f"identities={summary.get('identities')}"]
    missing = [token for token in tokens if token not in worked]
    if missing:
        return False, f"worked_example does not state {missing}", "README.md"
    return True, "seven matrix rows, matching counts and a matching worked_example", "README.md"


def w_D1(b):
    skill = b["skill"]
    if "name: latest-literature-tracking" not in skill:
        return False, "SKILL.md frontmatter name missing", "SKILL.md"
    if "description:" not in skill or len(skill.split("description:", 1)[1].strip()) < 20:
        return False, "SKILL.md description missing", "SKILL.md"
    readme = b["readme"]
    if "## 2. 快速开始" not in readme and "快速开始" not in readme:
        return False, "README has no quick start", "README.md"
    return True, "frontmatter name/description and a quick start are present", "SKILL.md"


def w_D2(b):
    series = b["series"]
    if len(series) < 3 or any(item["rc"] != 0 for item in series):
        return False, "a run in the series did not exit 0", "series.exit_codes"
    second = (series[1]["result"] or {}).get("delivery_log") or []
    if not second or any(row.get("action") != "already_delivered" for row in second):
        return False, "second run does not mark every alert already_delivered", "series[1].delivery_log"
    return True, "three runs exit 0 and the second is idempotent", "series"


def w_D3(b):
    exceptions = ((b["result"].get("状态说明") or {}).get("exceptions")) or []
    classes = [e.get("class") for e in exceptions]
    wanted = ["empty_window", "missing_date", "timezone_shift", "source_drift", "duplicate_rows", "retraction_correction"]
    if classes != wanted:
        return False, f"exception classes are {classes}", "result.json:状态说明.exceptions"
    if b["result"].get("status") not in {"success", "partial"}:
        return False, "status is not success/partial", "result.json:status"
    return True, "six exception classes and a non-failed status", "result.json:状态说明.exceptions"


def w_E1(b):
    readme = b["readme"]
    headings = [line for line in readme.splitlines() if line.startswith("## ")]
    if len(headings) < 7:
        return False, f"README has {len(headings)} level-2 headings, needs 7", "README.md"
    if "仅标准库" not in readme or "Python ≥ 3.9" not in readme:
        return False, "README dependency line missing", "README.md"
    return True, "seven README sections and the dependency line", "README.md"


def w_E2(b):
    try:
        json.loads(b["template"])
    except (ValueError, TypeError):
        return False, "subscription template is not valid JSON", "resources/subscription.template.json"
    rules = b["rules"]
    for edge in ("EDGE-DOI", "EDGE-ARXIV", "EDGE-RELATION", "EDGE-TITLE-AUTHOR-YEAR"):
        if edge not in rules:
            return False, f"rules.md misses {edge}", "resources/rules.md"
    if "schema" not in b["readme"]:
        return False, "README has no schema section", "README.md"
    return True, "template parses, rules list four keys, README has a schema section", "resources/"


def w_E3(b):
    readme = b["readme"]
    if "worked_example" not in readme:
        return False, "README has no worked_example section", "README.md"
    summary = b["result"].get("追踪摘要") or {}
    section = readme.split("worked_example", 1)[1]
    tokens = [f"new={summary.get('new')}", f"updates={summary.get('updates')}",
              f"merged_duplicates={summary.get('merged_duplicates')}", f"identities={summary.get('identities')}"]
    missing = [token for token in tokens if token not in section]
    if missing:
        return False, f"worked_example does not state {missing}", "README.md"
    return True, "worked_example states the same four numbers as 追踪摘要", "README.md"


WITNESSES = [
    ("A1", w_A1), ("A2", w_A2), ("A3", w_A3), ("A4", w_A4),
    ("B1", w_B1), ("B2", w_B2), ("B3", w_B3),
    ("C1", w_C1), ("C2", w_C2), ("C3", w_C3),
    ("D1", w_D1), ("D2", w_D2), ("D3", w_D3),
    ("E1", w_E1), ("E2", w_E2),
    ("F1", w_F1), ("F2", w_F2), ("F3", w_F3),
]


# ---------------------------------------------------------------------------
# 15 mutations
# ---------------------------------------------------------------------------


def _new_item(bundle):
    new = _increments(bundle["result"]).get("new") or []
    return new[0] if new else None


def m_A1(b):
    b["result"]["证据记录"].pop("counts_identity", None)


def m_A2(b):
    item = _new_item(b)
    if item:
        item["provenance"]["title"]["raw_value"] = None


def m_A3(b):
    b["result"]["检索结果"]["window"].pop("coverage", None)


def m_A4(b):
    b["evidence"]["run_manifest.json"].pop("code_sha256", None)


def m_B1(b):
    b["result"]["证据记录"]["method"]["baseline_gaps"] = []


def m_B2(b):
    b["evidence"]["run_manifest.json"]["http_requests"] = 1


def m_B3(b):
    manifest = b["evidence"]["run_manifest.json"]
    if manifest.get("runs"):
        manifest["runs"][0]["increments_sha256"] = "0" * 64


def m_C1(b):
    graph = b["evidence"].get("identity_graph.json") or {}
    graph["edges"] = []
    for bucket in ("new", "updates"):
        for item in _increments(b["result"]).get(bucket) or []:
            (item.get("identity") or {}).pop("edges", None)


def m_C2(b):
    b["result"]["证据记录"]["method"].pop("date_policy", None)


def m_C3(b):
    b["readme"] = b["readme"].replace("merged_duplicates=6", "merged_duplicates=999")


def m_D1(b):
    b["skill"] = b["skill"].replace("name: latest-literature-tracking", "name:")


def m_D2(b):
    series = b["series"]
    if len(series) > 1 and series[1]["result"]:
        for row in series[1]["result"].get("delivery_log") or []:
            row["action"] = "deliver"


def m_D3(b):
    exceptions = b["result"]["状态说明"]["exceptions"]
    b["result"]["状态说明"]["exceptions"] = [e for e in exceptions if e.get("class") != "timezone_shift"]


def m_E1(b):
    b["readme"] = b["readme"].replace("## 3. 使用方法（订阅、窗口与四种输入形态）", "### 3. usage")


def m_E2(b):
    b["template"] = "{not valid json"


def m_E3(b):
    b["readme"] = b["readme"].replace("new=5", "new=999", 1)


def m_F1(b):
    queries = (b["result"].get("证据记录") or {}).get("queries") or []
    if queries:
        queries[0]["hits"] = 999


def m_F2(b):
    checks = (b["result"].get("检索结果") or {}).get("quality_checks") or []
    if checks:
        checks.pop(0)


def m_F3(b):
    text = b["evidence"].get("judge_summary.md") or ""
    b["evidence"]["judge_summary.md"] = re.sub(r'("new":\s*)-?\d+', r'\g<1>999', text, count=1)


MUTATIONS = [
    ("A1", m_A1), ("A2", m_A2), ("A3", m_A3), ("A4", m_A4),
    ("B1", m_B1), ("B2", m_B2), ("B3", m_B3),
    ("C1", m_C1), ("C2", m_C2), ("C3", m_C3),
    ("D1", m_D1), ("D2", m_D2), ("D3", m_D3),
    ("E1", m_E1), ("E2", m_E2),
    ("F1", m_F1), ("F2", m_F2), ("F3", m_F3),
]


def evaluate(bundle):
    out = {}
    for ident, fn in WITNESSES:
        try:
            ok, message, path = fn(bundle)
        except Exception as exc:  # noqa: BLE001
            ok, message, path = False, f"{type(exc).__name__}: {exc}", "exception"
        out[ident] = {"id": ident, "pass": bool(ok), "evidence_path": path, "message": message}
    return out


# ---------------------------------------------------------------------------
# axes
# ---------------------------------------------------------------------------


def axis_shapes(work_root):
    results = []
    hashes = {}
    for name, builder in ALL_FIXTURES.items():
        series = run_series(builder(), runs=3, base=work_root / name)
        exit_ok = all(item["rc"] == 0 for item in series)
        manifests = [item["evidence"].get("run_manifest.json") or {} for item in series]
        runs = manifests[-1].get("runs") or []
        same = len({r.get("increments_sha256") for r in runs}) <= 1 and len({r.get("alerts_sha256") for r in runs}) <= 1
        results.append({"shape": name, "exit_ok": exit_ok, "same_hashes": same, "runs": len(series)})
        hashes[name] = same
    passed = sum(1 for r in results if r["exit_ok"] and r["same_hashes"])
    return {"passed": passed, "total": len(results), "results": results}


def axis_negatives(work_root):
    results = []
    for name, files in NEGATIVES.items():
        series = run_series(files, runs=1, base=work_root / name)
        item = series[0]
        result = item["result"] or {}
        new = ((result.get("检索结果") or {}).get("increments") or {}).get("new") or []
        false_new = []
        for candidate in new:
            prov = candidate.get("provenance") or {}
            basis = candidate.get("novelty_basis") or {}
            complete = all(
                all(k in (prov.get(f) or {}) for k in ("source_file", "source_field", "raw_value"))
                for f in ("title", "authors", "date", "doi", "arxiv", "venue")
            )
            if not complete or not basis:
                false_new.append(candidate.get("key"))
        honest = result.get("status") in {"success", "partial"}
        # every negative that is not a date-unknown case must not invent new finds
        if name in {"empty-window", "all-duplicate", "all-late-index", "all-retracted"}:
            no_false_new = len(new) == 0
        else:
            no_false_new = not false_new
        ok = item["rc"] == 0 and honest and no_false_new
        results.append({"negative": name, "pass": ok, "new": len(new),
                        "status": result.get("status"), "rc": item["rc"],
                        "false_new": false_new})
    passed = sum(1 for r in results if r["pass"])
    return {"passed": passed, "total": len(results), "results": results}


def axis_contracts(work_root):
    results = []
    for name, files in CONTRACTS.items():
        series = run_series(files, runs=1, base=work_root / name)
        item = series[0]
        result = item["result"] or {}
        case = json.loads(json.dumps(files["case.json"]))
        wanted = list(case.get("output_contract") or []) + ["case_id"]
        missing = [key for key in wanted if key not in result]
        has_fill = "FILL" in json.dumps(result, ensure_ascii=False)
        ok = item["rc"] == 0 and not missing and not has_fill
        results.append({"contract": name, "pass": ok, "missing": missing, "fill": has_fill})
    passed = sum(1 for r in results if r["pass"])
    return {"passed": passed, "total": len(results), "results": results}


def axis_repeat(work_root):
    """3 shapes x 3 runs, each independently re-verified: 9/9."""
    results = []
    for name, builder in ALL_FIXTURES.items():
        for i in range(3):
            passed, message = verify_once(builder(), base=work_root / f"repeat-{name}-{i}")
            results.append({"shape": name, "run": i + 1, "pass": passed, "message": message})
    passed_count = sum(1 for r in results if r["pass"])
    return {"passed": passed_count, "total": len(results), "results": results}


def rehearsal(work_root):
    """Run the skill from the platform's directory convention, input read-only."""
    base = work_root / "rehearsal"
    if base.exists():
        shutil.rmtree(base)
    skill = base / "skills" / "weekly-skill"
    inp = base / "input"
    skill.mkdir(parents=True)
    inp.mkdir(parents=True)
    for name in ("SKILL.md", "README.md", "CHANGELOG.md", "SUBMISSION.md"):
        shutil.copy2(V150 / name, skill / name)
    shutil.copytree(V150 / "scripts", skill / "scripts")
    shutil.copytree(V150 / "resources", skill / "resources")
    write_files(inp, fixture_four())
    if os.name != "nt":
        for path in inp.rglob("*"):
            path.chmod(0o444)
    out = base / "output"
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(inp), "WORK_DIR": str(base / "work"), "OUTPUT_DIR": str(out)})
    proc = subprocess.run([sys.executable, str(skill / "scripts" / "run.py")], capture_output=True, text=True, env=env, cwd="/tmp")
    ok = proc.returncode == 0 and (out / "result.json").exists() and all((out / "evidence" / n).exists() for n in EVIDENCE_NAMES)
    files_after = sorted(p.name for p in inp.iterdir())
    ok = ok and "result.json" not in files_after
    second = subprocess.run([sys.executable, str(skill / "scripts" / "run.py")], capture_output=True, text=True, env=env, cwd="/tmp")
    delivery_ok = False
    if second.returncode == 0 and (out / "result.json").exists():
        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        delivery_ok = all(row.get("action") == "already_delivered" for row in result.get("delivery_log") or [])
    if os.name != "nt":
        for path in inp.rglob("*"):
            path.chmod(0o644)
    return {"passed": 1 if (ok and second.returncode == 0 and delivery_ok) else 0, "total": 1,
            "exit_codes": [proc.returncode, second.returncode], "delivery_idempotent": delivery_ok,
            "stdout": proc.stdout.strip().splitlines()[-1:]}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def base_bundle(work_root):
    series = run_series(fixture_four(), runs=3, base=work_root / "primary")
    bundle = bundle_from(series)
    bundle.update(read_texts())
    return bundle


def strip_report(report):
    clone = copy.deepcopy(report)
    for key in ("generated_at", "elapsed_ms"):
        clone.pop(key, None)
    for section in ("shapes", "negatives", "contracts", "repeat"):
        for row in (clone.get(section) or {}).get("results") or []:
            row.pop("elapsed_ms", None)
    return clone


def axis_ablation(work_root):
    """Axis 5: independent `--baseline` run; deltas must equal full - baseline."""
    base = Path(work_root)
    inp = base / "input"
    write_files(inp, fixture_four())
    full_dir = base / "full"
    full_run = run_once(inp, base / "fullwork", full_dir)
    baseline_dir = base / "baseline"
    baseline_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(inp), "WORK_DIR": str(base / "basework"), "OUTPUT_DIR": str(baseline_dir)})
    proc = subprocess.run([sys.executable, str(RUN), "--baseline"], capture_output=True, text=True, env=env, cwd=str(base))
    full = full_run["result"] or {}
    baseline = json.loads((baseline_dir / "result.json").read_text(encoding="utf-8")) if (baseline_dir / "result.json").exists() else {}
    ablation = full_run["evidence"].get("boundary_ablation.json") or {}

    def verdicts(result):
        increments = (result.get("检索结果") or {}).get("increments") or {}
        out = {}
        for bucket in ("new", "updates", "backfill", "already_seen", "excluded"):
            for candidate in increments.get(bucket) or []:
                out[candidate.get("key")] = bucket
        return out

    full_v = verdicts(full)
    base_v = verdicts(baseline)
    differing = [key for key in set(full_v) & set(base_v) if full_v[key] != base_v[key]]
    metrics = ablation.get("metrics") or {}
    checks = []
    checks.append(("baseline_exit", proc.returncode == 0 and baseline.get("mode") == "baseline"))
    checks.append(("five_metrics", all(name in metrics for name in
                                       ("false_new", "missed_versions", "missed_notices", "duplicate_alerts", "manual_review"))))
    checks.append(("delta_identity", all((metrics.get(name) or {}).get("delta") ==
                                         (metrics.get(name) or {}).get("full", 0) - (metrics.get(name) or {}).get("baseline", 0)
                                         for name in ("false_new", "missed_versions", "missed_notices", "duplicate_alerts", "manual_review"))))
    checks.append(("differing_count", ablation.get("differing_count") == len(differing)))
    checks.append(("baseline_more_new", ((baseline.get("检索结果") or {}).get("counts") or {}).get("new", 0) >=
                                         ((full.get("检索结果") or {}).get("counts") or {}).get("new", 0)))
    passed = sum(1 for _, ok in checks if ok)
    return {"passed": 1 if passed == len(checks) else 0, "total": 1,
            "checks": [{"name": name, "pass": ok} for name, ok in checks],
            "differing_count": len(differing)}


def run_round(work_root, want_mutate=None):
    witnesses_bundle = base_bundle(work_root)
    witnesses = evaluate(witnesses_bundle)
    mutation_rows = []
    for ident, mutate in MUTATIONS:
        mutated = copy.deepcopy(witnesses_bundle)
        mutate(mutated)
        verdicts = evaluate(mutated)
        target_red = verdicts[ident]["pass"] is False
        collateral = [k for k, v in verdicts.items() if k != ident and v["pass"] is False]
        mutation_rows.append({"id": ident, "target_red": target_red, "collateral_red": collateral,
                              "pass": target_red and not collateral})
    shapes = axis_shapes(work_root / "shapes")
    negatives = axis_negatives(work_root / "negatives")
    contracts = axis_contracts(work_root / "contracts")
    repeat = axis_repeat(work_root / "repeat")
    ablation_axis = axis_ablation(work_root / "ablation")
    rehearsal_result = rehearsal(work_root)
    report = {
        "rehearsal": rehearsal_result,
        "witnesses": {"passed": sum(1 for v in witnesses.values() if v["pass"]), "total": len(witnesses),
                      "results": list(witnesses.values())},
        "mutations": {"passed": sum(1 for r in mutation_rows if r["pass"]), "total": len(mutation_rows),
                      "results": mutation_rows},
        "shapes": shapes,
        "negatives": negatives,
        "contracts": contracts,
        "repeat": repeat,
        "ablation": ablation_axis,
        "report_sha256": None,
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-fixtures", default=None)
    parser.add_argument("--report", default=str(V150 / "audit_report.json"))
    parser.add_argument("--mutate", default=None)
    parser.add_argument("--rounds", type=int, default=2)
    args = parser.parse_args(argv)
    if args.write_fixtures:
        write_fixtures(args.write_fixtures)
        print(f"wrote fixtures to {args.write_fixtures}")
        return 0
    if args.mutate:
        root = Path(tempfile.mkdtemp(prefix="v150-mutate-"))
        bundle = base_bundle(root)
        baseline = evaluate(bundle)
        wanted = args.mutate.upper()
        mutate = dict(MUTATIONS).get(wanted)
        if mutate is None:
            print(json.dumps({"id": wanted, "error": "unknown mutation id"}, ensure_ascii=False))
            return 2
        mutate(bundle)
        verdicts = evaluate(bundle)
        target = verdicts[wanted]
        collateral = [k for k, v in verdicts.items() if k != wanted and v["pass"] is False]
        print(json.dumps({"id": wanted, "baseline_pass": baseline[wanted]["pass"],
                          "mutated_pass": target["pass"], "expected_red": True,
                          "actual_red": target["pass"] is False, "collateral_red": collateral},
                         ensure_ascii=False))
        return 0 if target["pass"] is False and not collateral else 1
    root = Path(tempfile.mkdtemp(prefix="v150-audit-root-"))
    rounds = []
    for i in range(max(1, args.rounds)):
        round_root = root / f"round-{i}"
        report = run_round(round_root)
        report["report_sha256"] = hashlib.sha256(
            json.dumps(strip_report(report), ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        rounds.append(report)
    report = rounds[-1]
    two_rounds = len({r["report_sha256"] for r in rounds}) == 1
    summary = {
        "rehearsal": f"{report['rehearsal']['passed']}/{report['rehearsal']['total']}",
        "witnesses": f"{report['witnesses']['passed']}/{report['witnesses']['total']}",
        "mutations": f"{report['mutations']['passed']}/{report['mutations']['total']}",
        "negatives": f"{report['negatives']['passed']}/{report['negatives']['total']}",
        "contracts": f"{report['contracts']['passed']}/{report['contracts']['total']}",
        "repeat": f"{report['repeat']['passed']}/{report['repeat']['total']}",
        "ablation": f"{report['ablation']['passed']}/{report['ablation']['total']}",
        "two_rounds_identical": two_rounds,
    }
    report["summary"] = summary
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    ok = (summary["rehearsal"].split("/")[0] == summary["rehearsal"].split("/")[1] == "1" and
          summary["witnesses"] == "18/18" and summary["mutations"] == "18/18" and
          summary["negatives"] == "6/6" and summary["contracts"] == "3/3" and
          summary["repeat"] == "9/9" and summary["ablation"] == "1/1" and two_rounds)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
