#!/usr/bin/env python3
"""Independent recheck for v1.2.0-结论核验.

Usage:
    python3 scripts/recheck.py --result /app/output/result.json --input /input

Re-reads the input corpus, recomputes the pipeline, and compares against the
delivered result.json:
  R1 number types/basis per core      R5 quotes vs locators (claims/events/family)
  R2 document merging                 R6 coverage/accounted/efficiency/grades
  R3 families & priority edges        R7 candidates <-> hits alignment
  R4 term arithmetic (independent)    R8 contract completeness & guards
Writes recheck.json next to the result, prints "recheck: N/M pass", exit 0
even on FAIL (the fixture gate, not this script, decides submission).
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import entity
import gains
import run as runmod


def _ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _read(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _split_locator(locator: str) -> tuple[Path, int]:
    m = re.match(r"^(.*):(\d+)$", str(locator or ""))
    if m:
        return Path(m.group(1)), int(m.group(2))
    return Path(str(locator or "")), 1


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def _independent_term(doc: dict[str, Any]) -> tuple[str | None, str | None]:
    def pd(v: Any) -> date | None:
        try:
            y, m, d = str(v).split("-")
            return date(int(y), int(m), int(d))
        except (ValueError, AttributeError):
            return None
    filing, grant = pd(doc.get("filing_date")), pd(doc.get("grant_date"))
    if not filing or not grant:
        return None, None
    try:
        pta = int(doc.get("pta_days") or 0)
    except (TypeError, ValueError):
        pta = 0
    if filing < date(1995, 6, 8):
        return max(_add_years(grant, 17), _add_years(filing, 20)).isoformat(), gains.TERM_PRE1995
    return (_add_years(filing, 20) + timedelta(days=pta)).isoformat(), gains.TERM_POST1995


def run_recheck(result_path: Path, input_dir: Path, output_dir: Path) -> dict[str, Any]:
    result = json.loads(result_path.read_text(encoding="utf-8"))
    checks: list[dict[str, Any]] = []

    def add(cid: str, name: str, ok: bool, detail: str = "") -> None:
        checks.append({"id": cid, "name": name,
                       "status": "PASS" if ok else "FAIL", "detail": detail[:400]})

    # ---- recompute from input ----
    loaded = runmod.load_inputs(Path(input_dir))
    records = loaded["records"]
    queries = loaded["queries"]
    fresh = gains.apply_gains({
        "records": records, "queries": queries, "hits": [], "families": [],
        "legal_status": [], "authorization": [], "evidence": [],
        "sources": loaded["sources"], "run_at": result.get("sources", [{}])[0].get("queried_at", ""),
    })

    # R1: number types
    saved_docs = {d["doc_id"]: d for d in result.get("documents") or []}
    fresh_docs = {d["doc_id"]: d for d in fresh["documents"]}
    bad = []
    for did, fd in fresh_docs.items():
        sd = saved_docs.get(did)
        if not sd:
            bad.append(f"{did} missing")
            continue
        snums = {n["normalized"]: n for n in sd.get("numbers") or []}
        for n in fd.get("numbers") or []:
            s = snums.get(n["normalized"])
            if not s or s.get("number_type") != n["number_type"] or s.get("type_basis") != n["type_basis"]:
                bad.append(f"{did}:{n['normalized']}")
    add("R1", "number_type/type_basis per core", not bad, "; ".join(bad[:8]))

    # R1b: one type per core across the whole result
    core_types: dict[str, set[str]] = {}
    for d in result.get("documents") or []:
        for n in d.get("numbers") or []:
            core_types.setdefault(n.get("core"), set()).add(n.get("number_type"))
    for q in (result.get("retrieval_results") or {}).get("queries") or []:
        for n in q.get("numbers") or []:
            core_types.setdefault(n.get("core"), set()).add(n.get("number_type"))
    mixed = [c for c, t in core_types.items() if len(t) > 1]
    add("R1b", "single number_type per core", not mixed, "; ".join(mixed[:8]))

    # R2: documents
    ok = len(saved_docs) == len(fresh_docs)
    detail = ""
    if ok:
        for did, fd in fresh_docs.items():
            if set(saved_docs[did]["record_ids"]) != set(fd["record_ids"]):
                ok = False
                detail = f"{did} record_ids differ"
                break
    else:
        detail = f"saved {len(saved_docs)} vs recomputed {len(fresh_docs)}"
    add("R2", "document merging (count + members)", ok, detail)

    # R3: families
    sf = {(f["family_id"]): f for f in result.get("families") or []}
    ff = {f["family_id"]: f for f in fresh["families"]}
    ok = set(sf) == set(ff)
    detail = "" if ok else f"saved {sorted(sf)} vs recomputed {sorted(ff)}"
    if ok:
        for fid, f in ff.items():
            if {m["doc_id"] for m in f["members"]} != {m["doc_id"] for m in sf[fid]["members"]} \
                    or f["relation"] != sf[fid]["relation"]:
                ok = False
                detail = f"{fid} members/relation differ"
                break
    add("R3", "families relations + members", ok, detail)
    fam_ids = {f["family_id"] for f in result.get("families") or []}
    edges = {e.get("family_id") for e in result.get("priority_links") or []}
    add("R3b", "priority edge per simple family", fam_ids <= edges,
        f"missing edges: {sorted(fam_ids - edges)}")

    # R4: term arithmetic (independent recomputation)
    bad = []
    for ls in result.get("legal_status") or []:
        doc = fresh_docs.get(ls["doc_id"])
        if not doc:
            bad.append(ls["doc_id"] + ":no-doc")
            continue
        computed, rule = _independent_term(doc)
        te = ls.get("term_estimate") or {}
        if te.get("computed") != computed or te.get("rule_id") != rule:
            bad.append(f"{ls['doc_id']}: {te.get('computed')}/{te.get('rule_id')} != {computed}/{rule}")
    add("R4", "term_estimate recomputed", not bad, "; ".join(bad[:6]))

    # R5: quotes vs locators
    bad = []
    file_cache: dict[str, str] = {}
    json_cache: dict[str, list[str]] = {}

    def file_text(p: Path) -> str:
        key = str(p)
        if key not in file_cache:
            file_cache[key] = _read(p)
        return file_cache[key]

    def json_strings(p: Path) -> list[str]:
        key = str(p)
        if key not in json_cache:
            out: list[str] = []
            try:
                data = json.loads(file_text(p))
            except (json.JSONDecodeError, ValueError):
                data = None

            def walk(v: Any) -> None:
                if isinstance(v, str):
                    out.append(v)
                elif isinstance(v, dict):
                    for x in v.values():
                        walk(x)
                elif isinstance(v, list):
                    for x in v:
                        walk(x)
            walk(data)
            json_cache[key] = out
        return json_cache[key]

    def quote_in_file(quote: str, p: Path, ln: int) -> bool:
        text = file_text(p)
        if not text:
            return False
        if str(p).lower().endswith(".json"):
            return any(_ws(quote) in _ws(s) for s in json_strings(p))
        lines = text.splitlines()
        return _ws(quote) in _ws(text) and 0 < ln <= len(lines)

    for c in result.get("claims") or []:
        p, ln = _split_locator(c.get("locator"))
        if not quote_in_file(c.get("quote") or "", p, ln):
            bad.append(f"claim {c.get('doc_id')}:{c.get('claim_no')} quote not verbatim at locator")
    for ls in result.get("legal_status") or []:
        for ev in ls.get("events") or []:
            p, ln = _split_locator(ev.get("locator"))
            lines = file_text(p).splitlines()
            line = lines[ln - 1] if 0 < ln <= len(lines) else ""
            ok = _ws(ev.get("quote")) in _ws(line)
            if not ok and str(p).lower().endswith(".json"):
                ok = any(_ws(ev.get("quote")) in _ws(s) for s in json_strings(p))
            if not ok:
                bad.append(f"event {ls['doc_id']} {ev.get('date')}")
    for f in result.get("families") or []:
        for ev in f.get("evidence") or []:
            p, ln = _split_locator(ev.get("locator"))
            lines = file_text(p).splitlines()
            core = str(ev.get("number_core") or "")
            digits = re.sub(r"\D", "", core)
            line = lines[ln - 1] if 0 < ln <= len(lines) else ""
            ok = bool(digits) and digits in re.sub(r"\D", "", line)
            if not ok and str(p).lower().endswith(".json"):
                ok = any(digits in re.sub(r"\D", "", s) for s in json_strings(p))
            if not ok:
                bad.append(f"family {f['family_id']} evidence {core}@{ev.get('locator')}")
    add("R5", "quotes verbatim at locators", not bad, "; ".join(bad[:6]))

    # R6: coverage / accounted / efficiency / grades
    fresh_ans = {a["query_id"]: a for a in fresh["answers"]}
    bad = []
    for a in result.get("answers") or []:
        fa = fresh_ans.get(a["query_id"])
        if not fa:
            bad.append(a["query_id"] + ":missing")
            continue
        if a.get("facts") != fa["facts"] or a.get("conclusion_grade") != fa["conclusion_grade"]:
            bad.append(a["query_id"] + ":facts/grade differ")
    add("R6a", "facts + conclusion_grade recomputed", not bad, "; ".join(bad[:6]))
    rec_ids = {r.get("record_id") for r in records}
    acc_ids = {a.get("record_id") for a in result.get("accounted") or []}
    add("R6b", "accounted covers every record", rec_ids == acc_ids,
        f"missing {sorted(rec_ids - acc_ids)} extra {sorted(acc_ids - rec_ids)}")
    eff = result.get("efficiency") or {}
    checks_n = 0
    doc_type_by_rec = {}
    for d in fresh["documents"]:
        for rid in d["record_ids"]:
            doc_type_by_rec[rid] = d["document_type"]
    for r in records:
        dt = doc_type_by_rec.get(r.get("record_id"))
        checks_n += 6 if dt == "patent" else 2 if dt == "technical" else 0
    queue = result.get("review_queue") or []
    covered = sum(len(q.get("covers") or []) for q in queue)
    ok = (eff.get("record_field_checks") == checks_n and eff.get("actions") == len(queue)
          and eff.get("covered_checks") == covered
          and result.get("human_review_item_count") == len(queue))
    if ok and checks_n:
        ok = eff.get("consolidation") == round(len(queue) / checks_n, 3)
    add("R6c", "efficiency counts + consolidation", ok,
        f"recomputed checks={checks_n} actions={len(queue)} covered={covered}")
    cov_saved = {c["query_id"]: c for c in result.get("coverage_matrix") or []}
    cov_fresh = {c["query_id"]: c for c in fresh["coverage_matrix"]}
    ok = set(cov_saved) == set(cov_fresh) and all(
        all(cov_saved[q][f]["status"] == cov_fresh[q][f]["status"] for f in
            ("target_patent", "family", "technical_literature", "legal_status_and_scope", "access_limits"))
        for q in cov_fresh)
    add("R6d", "coverage_matrix recomputed", ok)

    # R7: candidates <-> hits alignment, no duplicates
    rr = result.get("retrieval_results") or {}
    cand_pairs = [(c.get("query_id"), c.get("doc_id")) for c in rr.get("candidates") or []]
    hit_pairs = [(q["id"], h["doc_id"]) for q in rr.get("queries") or [] for h in q.get("hits") or []]
    ok = sorted(cand_pairs) == sorted(hit_pairs) and len(cand_pairs) == len(set(cand_pairs))
    add("R7", "candidates aligned with hits, no dup doc per query", ok,
        f"candidates={len(cand_pairs)} hits={len(hit_pairs)}")
    null_titles = []
    for c in rr.get("candidates") or []:
        if not c.get("title"):
            doc = saved_docs.get(c.get("doc_id")) or {}
            recs = [x for x in records if x.get("record_id") in (doc.get("record_ids") or [])]
            if any(x.get("title") for x in recs):
                null_titles.append(c.get("doc_id"))
    add("R7b", "no candidate loses an available title", not null_titles,
        "; ".join(str(x) for x in null_titles[:6]))

    # R8: contract completeness + guards + legal_status patents only
    contract = (result.get("output_contract") or {})
    text = result_path.read_text(encoding="utf-8")
    ok = bool(result.get("case_id") is not None) and runmod.placeholder_free(text)
    add("R8a", "case_id + no placeholder values", ok)
    patent_docs = {d["doc_id"] for d in fresh["documents"] if d["document_type"] == "patent"}
    ls_docs = {ls["doc_id"] for ls in result.get("legal_status") or []}
    add("R8b", "legal_status contains patents only", ls_docs <= patent_docs,
        f"non-patent entries: {sorted(ls_docs - patent_docs)}")
    bad = [ls["doc_id"] for ls in result.get("legal_status") or []
           if ls.get("register_class") != "official_extract" and ls.get("current_official_status") is not None]
    add("R8c", "status null without official extract", not bad, "; ".join(bad[:6]))
    guards = result.get("guards")
    add("R8d", "guards counters present", isinstance(guards, dict)
        and "status_claims_blocked" in guards and "legal_conclusions_blocked" in guards)
    recs = result.get("records")
    add("R8e", "records is a list matching input count",
        isinstance(recs, list) and len(recs) == len(records)
        and all(isinstance(x, dict) and x.get("record_id") for x in recs))

    passed = sum(1 for c in checks if c["status"] == "PASS")
    total = len(checks)
    summary = {"total": total, "passed": passed, "failed": total - passed,
               "all_pass": passed == total, "status": "pass" if passed == total else "fail"}
    report = {"summary": summary, "checks": checks}
    out = Path(output_dir) / "recheck.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"recheck: {passed}/{total} pass")
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Recheck a delivered result.json against its input")
    p.add_argument("--result", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--output", default=None)
    args = p.parse_args(argv)
    result_path = Path(args.result)
    output_dir = Path(args.output) if args.output else result_path.parent
    run_recheck(result_path, Path(args.input), output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
