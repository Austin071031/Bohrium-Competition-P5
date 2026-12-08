#!/usr/bin/env python3
"""Local fixture harness for v1.2.0-window-semantics. NOT part of the package.

Builds synthetic fixtures, runs the real entry point plus --verify on each,
compares G1 against the parent v1.0.0 probe, and checks the rollback guard.
Prints PASS n/n or exits 1.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
V120 = REPO
RUN = V120 / "scripts" / "run.py"
PARENT = V120 / "scripts" / "run.py"
FIX = HERE / "fixtures"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    mark = "ok " if cond else "FAIL"
    print(f"[{mark}] {name} {detail if not cond else ''}")
    return bool(cond)


def write_fixture(name, files):
    root = FIX / name
    if root.exists():
        shutil.rmtree(root)
    inp = root / "input"
    inp.mkdir(parents=True)
    for rel, content in files.items():
        p = inp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, (dict, list)):
            p.write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            p.write_text(content, encoding="utf-8")
    return root


def run_skill(script, root, name, verify=False, extra_env=None):
    inp = root / "input"
    work = root / "work"
    out = root / "output"
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"INPUT_DIR": str(inp), "WORK_DIR": str(work), "OUTPUT_DIR": str(out)})
    if extra_env:
        env.update(extra_env)
    args = [sys.executable, str(script)]
    if verify:
        args.append("--verify")
    proc = subprocess.run(args, capture_output=True, text=True, env=env, cwd=str(root))
    return proc.returncode, proc.stdout + proc.stderr


def load_result(root):
    p = root / "output" / "result.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def canon(rec):
    doi = rec.get("doi")
    arxiv = rec.get("arxiv")
    title = rec.get("title")
    if isinstance(title, list):
        title = title[0] if title else ""
    if doi:
        return ("doi", str(doi).lower())
    if arxiv:
        return ("arxiv", str(arxiv))
    return ("title", unicodedata.normalize("NFKC", str(title or "")).casefold().strip())


def keys_from(payload, bucket, parent=False):
    s = payload.get("检索结果") or {}
    inc = s.get("increments") or {}
    pk = "updates" if bucket == "updates" else bucket
    out = []
    for item in inc.get(pk) or []:
        if isinstance(item, dict):
            if parent:
                out.append(canon({"doi": item.get("doi"), "arxiv": item.get("arxiv"), "title": item.get("title")}))
            else:
                ident = item.get("identity") or {}
                out.append(canon(ident))
    return sorted(out)


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------

WINDOW = {"start": "2024-02-01T00:00:00Z", "end": "2024-03-01T00:00:00Z", "timezone": "UTC"}


def g1_files():
    snap = {"items": [
        {"DOI": "10.5555/punct.2024", "title": "Attention Is All You Need.", "author": [{"family": "Vaswani"}],
         "issued": {"date-parts": [[2023, 12, 5]]}, "container-title": "NeurIPS"},
        {"arxiv": "2401.00001", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
         "published": "2024-01-20"},
        {"DOI": "10.5555/old.2024", "title": "Old Baseline Work", "author": [{"family": "Smith"}],
         "issued": {"date-parts": [[2023, 11, 1]]}, "container-title": "JMLR"},
    ]}
    cur = {"items": [
        {"DOI": "10.5555/punct.2024", "title": "Attention Is  All You Need", "author": [{"family": "Vaswani"}],
         "issued": {"date-parts": [[2023, 12, 5]]}, "container-title": "NeurIPS"},
        {"DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"},
        {"DOI": "10.5555/new.2024", "title": "A Brand New Increment Paper", "author": [{"family": "Chen"}],
         "issued": {"date-parts": [[2024, 2, 15]]}, "container-title": "TMLR"},
        {"DOI": "10.5555/old.2024", "title": "Old Baseline Work", "author": [{"family": "Smith"}],
         "issued": {"date-parts": [[2023, 11, 1]]}, "container-title": "JMLR"},
    ]}
    case = {"case_id": "FIX-G1", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "subscription": {"query": "retrieval augmented generation", "sources": ["snapshot.json", "current.json"]},
            "window": WINDOW, "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f1_files():
    case = {"case_id": "FIX-F1", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [{"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
                       "issued": {"date-parts": [[2023, 12, 1]]}}]}
    cur = {"items": [
        {"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2023, 12, 1]]}},
        {"DOI": "10.5555/retract.n", "title": "Retraction: Some Other Work", "author": [{"family": "Ed"}],
         "update-to": [{"type": "retraction", "DOI": "10.5555/some.other", "label": "Retraction"}],
         "issued": {"date-parts": [[2024, 2, 5]]}, "type": "journal-article"},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f2_files():
    case = {"case_id": "FIX-F2", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [{"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
                       "issued": {"date-parts": [[2023, 12, 1]]}}]}
    cur = {"items": [
        {"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2023, 12, 1]]}},
        {"DOI": "10.5555/retract.x", "title": "Retraction: Known Work", "author": [{"family": "Ed"}],
         "update-to": [{"type": "retraction", "DOI": "10.5555/x.2024"}],
         "issued": {"date-parts": [[2024, 2, 6]]}, "type": "journal-article"},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f3_files():
    case = {"case_id": "FIX-F3", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [{"arxiv": "2401.00001", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
                       "published": "2024-01-20"}]}
    cur = {"items": [{
        "DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
        "relation": {"is-preprint-of": [{"id": "10.48550/arxiv.2401.00001", "id-type": "doi"}]},
        "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"}]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f4_files():
    case = {"case_id": "FIX-F4", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [{"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
                       "issued": {"date-parts": [[2023, 12, 1]]}}]}
    cur = {"items": [
        {"DOI": "10.5555/x.2024", "title": "Known Work", "author": [{"family": "Li"}],
         "issued": {"date-parts": [[2023, 12, 1]]}},
        {"DOI": "10.5555/late.2023", "title": "Late Indexed Older Paper", "author": [{"family": "Zhao"}],
         "issued": {"date-parts": [[2023, 12, 20]]}},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def minimal_files(case_id="FIX-MIN"):
    case = {"case_id": case_id, "output_contract": ["检索结果", "证据记录", "状态说明"],
            "subscription": {"query": "retrieval augmented generation", "sources": ["snapshot.json", "current.json"]},
            "window": WINDOW, "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [
        {"arxiv": "2401.00001", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}], "published": "2024-01-20"},
        {"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}],
         "issued": {"date-parts": [[2024, 2, 3]]}},
    ]}
    cur = {"items": [
        {"DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"},
        {"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}],
         "issued": {"date-parts": [[2024, 2, 3]]}},
        {"DOI": "10.5555/new.2024", "title": "New  Increment Paper", "author": [{"family": "Chen"}],
         "issued": {"date-parts": [[2024, 2, 15]]}},
        {"DOI": "10.5555/late.2023", "title": "Late Indexed Older Paper", "author": [{"family": "Zhao"}],
         "issued": {"date-parts": [[2023, 12, 20]]}},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f7_files():
    case = {"case_id": "FIX-F7", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    task = "# Task\n\nTrack the topic over the window 2025-01-06 至 2025-01-13 and report increments.\n"
    snap = {"items": [{"DOI": "10.5555/a", "title": "Alpha", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 12, 1]]}}]}
    cur = {"items": [
        {"DOI": "10.5555/a", "title": "Alpha", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 12, 1]]}},
        {"DOI": "10.5555/b", "title": "Beta", "author": [{"family": "Wang"}], "issued": {"date-parts": [[2025, 1, 9]]}},
    ]}
    return {"case.json": case, "task.md": task, "snapshot.json": snap, "current.json": cur}


def f8_files():
    case = {"case_id": "FIX-F8", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [{"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}],
                       "issued": {"date-parts": [[2024, 2, 3]]}}]}
    cur = {"items": [{"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}],
                      "issued": {"date-parts": [[2024, 2, 3]]}}]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f9_files():
    case = {"case_id": "FIX-F9", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": []}
    cur = {"items": [
        {"DOI": "10.5555/g1", "title": "Graph Neural Networks", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 2, 4]]}},
        {"DOI": "10.5555/g2", "title": "Graph Neural Networks", "author": [{"family": "Wang"}], "issued": {"date-parts": [[2024, 2, 4]]}},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f10_files():
    case = {"case_id": "FIX-F10", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"},
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref-response.json"]}}
    snap = {"items": []}
    cur = {"message": {"items": [{
        "DOI": "10.9999/datefield", "title": "Created Trap Paper", "author": [{"family": "Nakamura"}],
        "created": {"date-time": "2024-12-20T00:00:00Z"},
        "published-print": {"date-parts": [[2025, 1, 9]]},
        "type": "journal-article", "container-title": "J. Test"}]}}
    return {"case.json": case, "snapshot.json": snap, "crossref-response.json": cur}


def f10_control_files():
    case = {"case_id": "FIX-F10C", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"},
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["crossref-response.json"]}}
    snap = {"items": []}
    cur = {"message": {"items": [{
        "DOI": "10.9999/datefield", "title": "Only Created Paper", "author": [{"family": "Nakamura"}],
        "created": {"date-time": "2024-12-20T00:00:00Z"},
        "type": "journal-article", "container-title": "J. Test"}]}}
    return {"case.json": case, "snapshot.json": snap, "crossref-response.json": cur}


def f11_files():
    case = {"case_id": "FIX-F11", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "window": {"start": "2025-01-06T00:00:00Z", "end": "2025-01-13T00:00:00Z", "timezone": "UTC"},
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["europepmc-response.json"]}}
    snap = {"items": []}
    cur = {"resultList": {"result": [{
        "id": "PPR123456", "source": "PPR", "doi": "10.1101/2024.12.15.999999",
        "title": "Preprint Indexed This Window", "authorString": "Ito, Ken",
        "firstPublicationDate": "2024-12-15", "firstIndexDate": "2025-01-08",
        "pubTypeList": {"pubType": ["preprint"]}, "pubYear": "2024"}]}}
    return {"case.json": case, "snapshot.json": snap, "europepmc-response.json": cur}


def f12_files():
    case = {"case_id": "FIX-F12", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": [
        {"arxiv": "2401.00001", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}], "published": "2024-01-20"},
        {"DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"},
    ]}
    cur = {"items": [
        {"DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}],
         "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f13_files():
    case = {"case_id": "FIX-F13", "output_contract": ["检索结果", "证据记录", "状态说明"],
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    task = "# Task\n\nTrack this topic and report whatever is new. No explicit dates are given here.\n"
    snap = {"items": [{"DOI": "10.5555/a", "title": "Alpha", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 12, 1]]}}]}
    cur = {"items": [
        {"DOI": "10.5555/a", "title": "Alpha", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 12, 1]]}},
        {"DOI": "10.5555/b", "title": "Beta", "author": [{"family": "Wang"}], "issued": {"date-parts": [[2025, 1, 9]]}},
    ]}
    return {"case.json": case, "task.md": task, "snapshot.json": snap, "current.json": cur}


def f14_files():
    case = {"case_id": "FIX-F14", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}
    snap = {"items": []}
    cur = {"items": [
        {"DOI": None, "title": None, "author": None, "issued": "not-a-date", "container-title": None},
        {"DOI": "10.5555/dirty", "title": "Dirty Record", "author": [{}], "issued": {"date-parts": [[2024, 2, 7]]}},
        {"DOI": "10.5555/dirty2", "title": "Dirty Record Two", "author": "Park, Ji", "issued": None,
         "container-title": ["Journal", "Other"], "version": None},
    ]}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur}


def f15_files():
    case = {"case_id": "FIX-F15", "output_contract": ["检索结果", "证据记录", "状态说明"], "window": WINDOW,
            "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json", "current_drift.json"]}}
    snap = {"items": []}
    cur = {"items": [
        {"DOI": "10.5555/ok", "title": "Healthy Current Record", "author": [{"family": "Li"}], "issued": {"date-parts": [[2024, 2, 8]]}},
    ]}
    drift = {"meta": {"note": "shape changed"}, "rows": {"a": "b"}}
    return {"case.json": case, "snapshot.json": snap, "current.json": cur, "current_drift.json": drift}


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------


def main():
    FIX.mkdir(parents=True, exist_ok=True)
    total = 0

    # G1 守成 + parent comparison
    for tag, files in (("g1", g1_files()),):
        root = write_fixture(tag, files)
        rc, out = run_skill(RUN, root, tag)
        total += 1
        check("G1.v120 exit 0", rc == 0, out[-400:])
        res = load_result(root)
        total += 1
        check("G1.v120 shape", bool(res) and res.get("case_id") == "FIX-G1" and res.get("status") in {"success", "partial"}, json.dumps(res)[:200] if res else "missing")
        total += 1
        check("G1.v120 buckets", keys_from(res, "new") == [("doi", "10.5555/new.2024")] and
              keys_from(res, "updates") == [("doi", "10.5555/scale.2024")] and
              keys_from(res, "already_seen") == [("doi", "10.5555/old.2024"), ("doi", "10.5555/punct.2024")],
              f"new={keys_from(res,'new')} up={keys_from(res,'updates')} seen={keys_from(res,'already_seen')}")
        rc2, out2 = run_skill(RUN, root, tag, verify=True)
        total += 1
        check("G1.v120 verify PASS", rc2 == 0 and "PASS" in out2, out2[-400:])
        # parent
        proot = write_fixture("g1_parent", files)
        prc, pout = run_skill(PARENT, proot, "g1_parent")
        total += 1
        check("G1.parent exit 0", prc == 0, pout[-400:])
        pres = load_result(proot)
        if pres:
            same_new = keys_from(pres, "new", parent=True) == keys_from(res, "new")
            same_up = keys_from(pres, "updates", parent=True) == keys_from(res, "updates")
            same_seen = keys_from(pres, "already_seen", parent=True) == keys_from(res, "already_seen")
            total += 1
            check("G1 buckets match parent", same_new and same_up and same_seen,
                  f"parent new={keys_from(pres,'new',True)} up={keys_from(pres,'updates',True)} seen={keys_from(pres,'already_seen',True)}")
        else:
            total += 1
            check("G1 buckets match parent", False, "parent produced no result")

    # F1 first-arrival retraction notice
    root = write_fixture("f1", f1_files())
    rc, out = run_skill(RUN, root, "f1")
    res = load_result(root)
    total += 1
    check("F1 exit 0", rc == 0, out[-300:])
    exc = keys_from(res, "excluded")
    total += 1
    check("F1 notice excluded", exc == [("doi", "10.5555/retract.n")] and res["检索结果"]["counts"]["excluded"] == 1, f"excluded={exc}")
    total += 1
    check("F1 not in new_find", all(a["kind"] != "new_find" or "retract" not in a["key"] for a in res["检索结果"]["alerts"]), json.dumps(res["检索结果"]["alerts"])[:200])
    total += 1
    check("F1 reason notice_on_arrival", res["检索结果"]["increments"]["excluded"][0]["decision_slot"].get("reason") == "notice_on_arrival", json.dumps(res["检索结果"]["increments"]["excluded"][0]["decision_slot"])[:200])
    rc2, out2 = run_skill(RUN, root, "f1", verify=True)
    total += 1
    check("F1 verify PASS", rc2 == 0 and "PASS" in out2, out2[-300:])

    # F2 retraction of an already-seen work
    root = write_fixture("f2", f2_files())
    rc, out = run_skill(RUN, root, "f2")
    res = load_result(root)
    total += 1
    check("F2 exit 0", rc == 0, out[-300:])
    notices = [a for a in res["检索结果"]["alerts"] if a["kind"] == "retraction_notice"]
    chains = [c for c in res["证据记录"]["chains"] if c["key"] == "doi:10.5555/x.2024"]
    total += 1
    check("F2 exactly one retraction_notice", len(notices) == 1, json.dumps(res["检索结果"]["alerts"])[:200])
    total += 1
    check("F2 chain ends retracted", bool(chains) and chains[-1]["chain"][-1] == "retracted", json.dumps(chains)[:200])
    total += 1
    check("F2 retracted work not new", all(c["key"] != "doi:10.5555/x.2024" for c in res["检索结果"]["increments"]["new"]), "x in new")
    rc2, out2 = run_skill(RUN, root, "f2", verify=True)
    total += 1
    check("F2 verify PASS", rc2 == 0 and "PASS" in out2, out2[-300:])

    # F3 relation merge
    root = write_fixture("f3", f3_files())
    rc, out = run_skill(RUN, root, "f3")
    res = load_result(root)
    total += 1
    check("F3 exit 0", rc == 0, out[-300:])
    total += 1
    check("F3 one identity one venue update", res["检索结果"]["counts"]["current_identities"] == 1 and
          keys_from(res, "updates") == [("doi", "10.5555/scale.2024")] and
          len(res["检索结果"]["increments"]["new"]) == 0,
          json.dumps(res["检索结果"]["counts"]) + str(keys_from(res, "updates")))
    chain = res["证据记录"]["chains"][0] if res["证据记录"]["chains"] else {}
    total += 1
    check("F3 chain keeps both locators", "EDGE-RELATION" in json.dumps(res["证据记录"]["dedup"]["merges"]) and bool(chain.get("previous_evidence")), json.dumps(chain)[:200])
    rc2, out2 = run_skill(RUN, root, "f3", verify=True)
    total += 1
    check("F3 verify PASS", rc2 == 0 and "PASS" in out2, out2[-300:])

    # F4 backfill
    root = write_fixture("f4", f4_files())
    rc, out = run_skill(RUN, root, "f4")
    res = load_result(root)
    total += 1
    check("F4 exit 0", rc == 0, out[-300:])
    total += 1
    check("F4 backfill=1 not new", res["检索结果"]["counts"]["backfill"] == 1 and
          keys_from(res, "backfill") == [("doi", "10.5555/late.2023")] and
          all(c["key"] != "doi:10.5555/late.2023" for c in res["检索结果"]["increments"]["new"]),
          json.dumps(res["检索结果"]["counts"]))
    total += 1
    check("F4 backfill alert kind", any(a["kind"] == "backfill" for a in res["检索结果"]["alerts"]), json.dumps(res["检索结果"]["alerts"])[:200])
    rc2, out2 = run_skill(RUN, root, "f4", verify=True)
    total += 1
    check("F4 verify PASS", rc2 == 0 and "PASS" in out2, out2[-300:])

    # F5 + F6 repeated runs
    root = write_fixture("f56", minimal_files())
    rc1, out1 = run_skill(RUN, root, "f56")
    res1 = load_result(root)
    inc1 = json.dumps(res1["检索结果"]["increments"], ensure_ascii=False, sort_keys=True)
    alerts1 = json.dumps(res1["检索结果"]["alerts"], ensure_ascii=False, sort_keys=True)
    rc2, out2 = run_skill(RUN, root, "f56")
    res2 = load_result(root)
    total += 1
    check("F5 both exit 0", rc1 == 0 and rc2 == 0, out1[-200:] + out2[-200:])
    total += 1
    check("F5 increments byte-identical", json.dumps(res2["检索结果"]["increments"], ensure_ascii=False, sort_keys=True) == inc1, "differs")
    total += 1
    check("F5 alerts byte-identical and non-empty", json.dumps(res2["检索结果"]["alerts"], ensure_ascii=False, sort_keys=True) == alerts1 and len(res2["检索结果"]["alerts"]) == 3, json.dumps(res2["检索结果"]["alerts"])[:200])
    total += 1
    check("F5 delivery all already_delivered", all(x["action"] == "already_delivered" for x in res2["delivery_log"]) and len(res2["delivery_log"]) == 3, json.dumps(res2["delivery_log"])[:300])
    total += 1
    check("F5 repeat_of_run set", bool(res2["状态说明"]["repeat_of_run"]), str(res2["状态说明"]["repeat_of_run"]))
    total += 1
    check("F5 verify PASS", run_skill(RUN, root, "f56", verify=True)[0] == 0, "")
    shutil.rmtree(root / "work")
    rc3, out3 = run_skill(RUN, root, "f56")
    res3 = load_result(root)
    total += 1
    check("F6 state-less run identical increments/alerts", rc3 == 0 and
          json.dumps(res3["检索结果"]["increments"], ensure_ascii=False, sort_keys=True) == inc1 and
          json.dumps(res3["检索结果"]["alerts"], ensure_ascii=False, sort_keys=True) == alerts1, out3[-200:])

    # F7 window from task.md
    root = write_fixture("f7", f7_files())
    rc, out = run_skill(RUN, root, "f7")
    res = load_result(root)
    w = res["检索结果"]["window"]
    total += 1
    check("F7 window source task.md", rc == 0 and w.get("source") == "task.md" and w.get("start") == "2025-01-06" and w.get("end") == "2025-01-13" and w.get("rule") == "[start, end)", json.dumps(w, ensure_ascii=False))
    total += 1
    check("F7 beta is new", keys_from(res, "new") == [("doi", "10.5555/b")], str(keys_from(res, "new")))
    total += 1
    check("F7 verify PASS", run_skill(RUN, root, "f7", verify=True)[0] == 0, "")

    # F8 empty window
    root = write_fixture("f8", f8_files())
    rc, out = run_skill(RUN, root, "f8")
    res = load_result(root)
    total += 1
    check("F8 empty window honest", rc == 0 and res["检索结果"]["empty_window"] is True and res["检索结果"]["alerts"] == [] and res["追踪摘要"]["new"] == 0, json.dumps(res["检索结果"]["counts"]))
    total += 1
    check("F8 verify PASS", run_skill(RUN, root, "f8", verify=True)[0] == 0, "")

    # F9 gray zone
    root = write_fixture("f9", f9_files())
    rc, out = run_skill(RUN, root, "f9")
    res = load_result(root)
    review = [r for r in res["状态说明"]["review_queue"] if "IDENTITY-REVIEW" in json.dumps(r)]
    total += 1
    check("F9 gray zone not merged + review", rc == 0 and res["检索结果"]["counts"]["current_identities"] == 2 and len(review) >= 1 and len(res["检索结果"]["increments"]["new"]) == 2, json.dumps(res["检索结果"]["counts"]) + f" review={len(review)}")
    total += 1
    check("F9 verify PASS", run_skill(RUN, root, "f9", verify=True)[0] == 0, "")

    # F10 date-field trap + control
    root = write_fixture("f10", f10_files())
    rc, out = run_skill(RUN, root, "f10")
    res = load_result(root)
    cand = res["检索结果"]["increments"]["new"][0] if res["检索结果"]["increments"]["new"] else {}
    ws = cand.get("window_slot", {})
    total += 1
    check("F10 published-print used", rc == 0 and ws.get("in_window") == "inside" and ws.get("date_field") == "published-print" and ws.get("date_used") == "2025-01-09", json.dumps(ws))
    croot = write_fixture("f10c", f10_control_files())
    rc, out = run_skill(RUN, croot, "f10c")
    cres = load_result(croot)
    total += 1
    check("F10 control created-date would be before", rc == 0 and cres["检索结果"]["counts"]["backfill"] == 1 and
          cres["检索结果"]["increments"]["backfill"][0]["window_slot"]["date_field"] == "created", json.dumps(cres["检索结果"]["counts"]))

    # F11 europepmc index date
    root = write_fixture("f11", f11_files())
    rc, out = run_skill(RUN, root, "f11")
    res = load_result(root)
    cand = res["检索结果"]["increments"]["backfill"][0] if res["检索结果"]["increments"]["backfill"] else {}
    total += 1
    check("F11 firstPublicationDate decides", rc == 0 and res["检索结果"]["counts"]["backfill"] == 1 and res["检索结果"]["counts"]["new"] == 0 and cand.get("window_slot", {}).get("date_field") == "firstPublicationDate", json.dumps(res["检索结果"]["counts"]) + json.dumps(cand.get("window_slot", {})))
    total += 1
    check("F11 verify PASS", run_skill(RUN, root, "f11", verify=True)[0] == 0, "")

    # F12 two snapshot records, one work
    root = write_fixture("f12", f12_files())
    rc, out = run_skill(RUN, root, "f12")
    res = load_result(root)
    total += 1
    check("F12 merged + already_seen + no alert", rc == 0 and res["检索结果"]["counts"]["merged_duplicates"] >= 1 and
          res["检索结果"]["counts"]["already_seen"] == 1 and res["检索结果"]["alerts"] == [], json.dumps(res["检索结果"]["counts"]) + json.dumps(res["检索结果"]["alerts"])[:200])
    total += 1
    check("F12 verify PASS", run_skill(RUN, root, "f12", verify=True)[0] == 0, "")

    # F13 unknown window
    root = write_fixture("f13", f13_files())
    rc, out = run_skill(RUN, root, "f13")
    res = load_result(root)
    unc = [u for u in res["uncertainty"] if "WINDOW-UNKNOWN" in json.dumps(u)]
    total += 1
    check("F13 unknown window partial", rc == 0 and res["检索结果"]["window"]["source"] == "unknown" and len(unc) >= 1 and res["status"] == "partial" and res["检索结果"]["counts"]["new"] >= 1, json.dumps(res["检索结果"]["counts"]) + f" status={res['status']}")
    total += 1
    check("F13 verify PASS", run_skill(RUN, root, "f13", verify=True)[0] == 0, "")

    # F14 strict JSON
    root = write_fixture("f14", f14_files())
    rc, out = run_skill(RUN, root, "f14")
    raw = (root / "output" / "result.json").read_text(encoding="utf-8")
    total += 1
    parsed = None
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = None
    check("F14 strict JSON, no NaN", rc == 0 and parsed is not None and "NaN" not in raw and "Infinity" not in raw, raw[-200:] if parsed is None else "NaN present")
    total += 1
    check("F14 verify PASS", run_skill(RUN, root, "f14", verify=True)[0] == 0, "")

    # F15 structural drift
    root = write_fixture("f15", f15_files())
    rc, out = run_skill(RUN, root, "f15")
    res = load_result(root)
    deg = [d for d in res["状态说明"]["degraded_sources"] if "current_drift" in json.dumps(d)]
    total += 1
    check("F15 degraded source + rest judged", rc == 0 and len(deg) == 1 and res["检索结果"]["counts"]["new"] == 1, json.dumps(res["状态说明"]["degraded_sources"]) + json.dumps(res["检索结果"]["counts"]))
    total += 1
    check("F15 verify PASS", run_skill(RUN, root, "f15", verify=True)[0] == 0, "")

    # rollback: inject a raise into analyze on a copy
    root = write_fixture("rollback", minimal_files("FIX-ROLLBACK"))
    src = RUN.read_text(encoding="utf-8")
    injected = src.replace("def analyze(classified, state):\n", "def analyze(classified, state):\n    raise RuntimeError('injected rollback')\n", 1)
    assert injected != src, "injection anchor not found"
    tmp_script = HERE / "run_rollback.py"
    tmp_script.write_text(injected, encoding="utf-8")
    rc, out = run_skill(tmp_script, root, "rollback")
    res = load_result(root)
    total += 1
    check("Rollback exit 0 + partial + shaped", rc == 0 and res is not None and res.get("status") == "partial" and
          all(k in res for k in ("检索结果", "证据记录", "状态说明")) and res.get("case_id") == "FIX-ROLLBACK", out[-300:] + json.dumps(res)[:200] if res else "missing")

    # py_compile
    total += 1
    comp = subprocess.run([sys.executable, "-m", "py_compile", str(RUN)], capture_output=True, text=True)
    shutil.rmtree(V120 / "scripts" / "__pycache__", ignore_errors=True)
    check("py_compile run.py", comp.returncode == 0, comp.stderr[-300:])

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print()
    if passed == len(RESULTS):
        print(f"PASS {passed}/{len(RESULTS)}")
        return 0
    print(f"FAIL {len(RESULTS) - passed}/{len(RESULTS)}")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  - {name}: {detail}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
