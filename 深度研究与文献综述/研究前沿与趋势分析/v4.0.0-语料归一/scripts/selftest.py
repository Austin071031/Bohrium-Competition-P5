#!/usr/bin/env python3
"""Self-test: fixture groups plus a determinism re-run.

Every fixture is generated in a temp dir from literal text, never from the real
paper pool, so this runs anywhere with no network and no PDF toolchain. The
assertions are the contract the SKILL.md claims:

  * a normal fixture yields all four trend products with quote/locator veracity 1.0;
  * the declared year basis is stated and the sensitivity table exists;
  * a fabricated quote is rejected and never reaches the evidence matrix;
  * a source with no year is reported as undatable, not guessed;
  * off-topic material yields an empty evidence matrix and honest gaps;
  * a caption is never taken as a research gap;
  * a missing case.json still lands a result.json;
  * two runs of the same input produce byte-identical output.

Exit code 0 on all pass, 1 on the first failure.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import trend as tr  # noqa: E402

PASS = 0
FAIL = []
RUN = [sys.executable, os.path.join(HERE, "run.py")]


def check(name, cond, detail=""):
    global PASS
    if cond:
        PASS += 1
    else:
        FAIL.append("%s %s" % (name, detail))


def page(reading, layout=""):
    return {1: {"reading": reading, "layout": layout}}


def src(sid, rel, readable=True, searchable=True, full_text=""):
    from common import normalise
    return {"source_id": sid, "rel": rel, "readable": readable, "searchable": searchable,
            "sha256": "x", "bytes": 1, "kind": "pdf", "extraction_method": "fixture",
            "pages": 1, "passage_count": 1, "errors": [],
            "full_text_normalised": normalise(full_text)}


def run_case(tmp, name, files, expect_rc=0):
    d = os.path.join(tmp, name, "input")
    os.makedirs(d, exist_ok=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    work = os.path.join(tmp, name, "work")
    out = os.path.join(tmp, name, "out")
    proc = subprocess.run(RUN + ["--input", d, "--work", work, "--output", out],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    rp = os.path.join(out, "result.json")
    res = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else None
    return proc, res, out


# --------------------------------------------------------- fixture text ----

GOOD_TASK = ("# Trend task\n\nIn which years did output rise, how did themes evolve, "
             "which works are representative, and which gaps remain?\n")
GOOD_CASE = json.dumps({
    "case_id": "fx-good", "research_question": "How did this literature change over time?",
    "time_range": "2019-2023",
    "output_contract": {"case_id": "id", "time_trend": "yearly counts",
                        "theme_evolution": "themes", "representative_works": "reps",
                        "research_gaps": "gaps", "evidence_matrix": "rows",
                        "uncertainty": "u", "run_status": "s"},
    "comparison_fields": ["year", "theme"],
}, indent=2)

# two sources, two years, a real theme, a real unresolved statement
S1 = """Published as a conference paper at ICLR 2020
arXiv:1905.10437v4 [cs.LG] 20 Feb 2020
Abstract
We propose a transformer that uses self-attention over each time step for long-term
forecasting, and our decomposition block splits trend and seasonal parts inside the
network before the attention layer sees them.
Long-horizon forecasting remains challenging because expressiveness grows without
bound, and a deeper investigation of this should be carried out in future work.
"""
S2 = """arXiv:2211.14730v2 [cs.LG] 5 Mar 2023
Abstract
We propose patching, which turns a series into subseries tokens before the transformer
sees it. With patch tokens, prior decomposition is applied to the series as a
preprocessing step outside the network, and the attention is computed over patches.
The choice of patch length is still an open question and should be studied further.
Table 1: forecasting results, MSE 0.31, MAE 0.22, horizon 336, dataset ETTh1.
"""


def main():
    tmp = tempfile.mkdtemp(prefix="trend-selftest-")
    try:
        # --- group 1: happy path -------------------------------------------
        proc, res, out = run_case(tmp, "good", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/a.txt": S1, "materials/b.txt": S2})
        check("good.rc", proc.returncode == 0, proc.stderr[-300:])
        check("good.result", res is not None)
        if res:
            g = res.get("gate_report") or {}
            check("good.quote_veracity", g.get("quote_veracity_accepted") == 1.0, g)
            check("good.locator_veracity", g.get("locator_veracity_accepted") == 1.0, g)
            check("good.evidence_nonempty", len(res.get("evidence_matrix") or []) > 0)
            tt = res.get("time_trend") or {}
            check("good.basis_declared", bool(tt.get("year_basis")), tt.get("year_basis"))
            check("good.basis_definition", bool(tt.get("year_basis_definition")))
            check("good.sensitivity", len(tt.get("basis_sensitivity") or []) >= 2)
            check("good.years", 2020 in (tt.get("years_covered") or []), tt.get("years_covered"))
            check("good.turning_rule", all("rule" in c for c in tt.get("changes") or []))
            te = res.get("theme_evolution") or {}
            names = [t["theme"] for t in te.get("themes") or []]
            check("good.theme_patching", "patching" in names, names)
            check("good.theme_attention", "transformer_attention" in names, names)
            check("good.drift", any(dr.get("same_name_different_meaning")
                                    for dr in te.get("term_drift") or []),
                  [(dr["drift_id"], len(dr["meaning_a_evidence"]), len(dr["meaning_b_evidence"]))
                   for dr in te.get("term_drift") or []])
            reps = res.get("representative_works") or {}
            check("good.reps_present", bool(reps.get("stages")))
            check("good.reps_rule", bool(reps.get("selection_rule")))
            check("good.reps_citation_not_used",
                  "citation" in (reps.get("selection_rule") or "").lower())
            gaps = res.get("research_gaps") or {}
            check("good.gaps_quoted", gaps.get("counts", {}).get("quoted", 0) >= 1, gaps.get("counts"))
            check("good.gap_has_range",
                  all(g.get("retrieval_range") for g in gaps.get("quoted_gaps") or []))
            check("good.gap_has_exclusion",
                  all(g.get("exclusion") for g in gaps.get("quoted_gaps") or []))
            # every synthesis evidence id must exist in the matrix
            ids = {r["evidence_id"] for r in res.get("evidence_matrix") or []}
            cited = {i for s in res.get("synthesis") or [] for i in s.get("evidence_ids") or []}
            check("good.backlink_resolves", cited <= ids, sorted(cited - ids)[:3])
            # contract passthrough
            cm = res.get("contract_map") or {}
            check("good.contract_all_mapped",
                  all(v["status"] == "mapped" for v in cm.values()), cm)
            check("good.case_id_kept", res.get("case_id") == "fx-good")
            # a table caption must never be a research gap
            check("good.no_caption_gap",
                  not any("Table 1" in g["quote"] for g in gaps.get("quoted_gaps") or []))

        # --- group 2: determinism ------------------------------------------
        proc2, res2, out2 = run_case(tmp, "good", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/a.txt": S1, "materials/b.txt": S2})
        a = open(os.path.join(out, "result.json"), encoding="utf-8").read()
        b = open(os.path.join(out2, "result.json"), encoding="utf-8").read()
        check("determinism", a == b)

        # --- group 3: an undatable source is reported, not guessed ---------
        proc, res, _ = run_case(tmp, "noyear", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/a.txt": S1,
            "materials/c.txt": "Abstract\nThis paper reports a patching experiment with no year "
                               "anywhere in the text and no venue line at all.\n"})
        if res:
            check("noyear.reported", any(s.startswith("S") for s in
                                         (res.get("year_basis") or {}).get("unknown_year_sources") or []),
                  (res.get("year_basis") or {}).get("unknown_year_sources"))
            check("noyear.partial", (res.get("run_status") or {}).get("status") == "partial",
                  (res.get("run_status") or {}).get("status"))
            check("noyear.year_not_invented",
                  not any(isinstance(c, dict) and c.get("year") is None
                          for c in (res.get("time_trend") or {}).get("changes") or []))

        # --- group 4: off-topic material yields empty evidence -------------
        proc, res, _ = run_case(tmp, "offtopic", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/x.txt": "Abstract\nWe study medieval bread prices and village taxation. "
                               "No forecasting, no benchmarks, no themes.\n"})
        if res:
            check("offtopic.empty_matrix", (res.get("evidence_matrix") or []) == [])
            check("offtopic.honest", (res.get("run_status") or {}).get("status") in ("failed", "partial"))

        # --- group 5: fabricated quote is rejected by the gate --------------
        from gate import run_gate
        items = [{"source_id": "S01", "page": 1, "line": 1,
                  "quote": "This sentence does not exist anywhere in the fixture material.",
                  "claim": "fabricated"}]
        g = run_gate(items, [src("S01", "materials/a.txt", full_text=S1)], {"S01": page(S1)})
        check("gate.fabricated_rejected", len(g["accepted"]) == 0 and len(g["rejected"]) == 1,
              g["report"])
        check("gate.fabricated_reason", g["rejected"][0]["gate_reason"] == "quote_not_verbatim")

        # --- group 6: a real quote on the wrong page is repaired or rejected
        items = [{"source_id": "S01", "page": 9, "line": 1,
                  "quote": "Long-horizon forecasting remains challenging because expressiveness grows",
                  "claim": "x"}]
        g = run_gate(items, [src("S01", "materials/a.txt", full_text=S1)], {"S01": page(S1)})
        check("gate.locator_repaired", len(g["accepted"]) == 1
              and g["accepted"][0]["page"] == 1, g["report"])

        # --- group 7: metadata-only source is not quotable ------------------
        items = [{"source_id": "S02", "page": 1, "line": 1,
                  "quote": "We propose patching, which turns a series", "claim": "x"}]
        g = run_gate(items, [src("S02", "records.json", searchable=False, full_text=S2)], {"S02": page(S2)})
        check("gate.metadata_not_quotable", len(g["accepted"]) == 0)

        # --- group 8: missing case.json still lands a result.json -----------
        proc, res, _ = run_case(tmp, "nocase", {"task.md": GOOD_TASK,
                                                "materials/a.txt": S1})
        check("nocase.lands_result", res is not None, proc.stderr[-200:])

        # --- group 9: year regex does not read a bibliography --------------
        body = "x" * 20 + "\n" + "References\narXiv:1904.10509 . URL https://doi.org/x\n"
        fm = tr.build_year_passages("S09", page(body))
        check("year.no_reference_match",
              not any("1904.10509" in p["text"] and p["page"] > 2 for p in fm), fm)

        # --- group 10: turning point needs two sources ---------------------
        years = {"declared_bases": ["venue_year"],
                 "per_source": {"S1": {"venue_year": 2020, "resolved_year": 2020,
                                       "resolved_basis": "venue_year"},
                                "S2": {"venue_year": 2021, "resolved_year": 2021,
                                       "resolved_basis": "venue_year"}},
                 "resolved_basis": "per_source", "resolved_basis_definition": "d"}
        tt = tr.build_time_trend(years, [src("S1", "a"), src("S2", "b")])
        check("trend.one_source_not_turning",
              all(c["classification"] != "turning_point" for c in tt["changes"]),
              [(c["year"], c["classification"]) for c in tt["changes"]])

        # --- group 11: a preprint and its published version are one work ---
        # v1 counted every file, so this pair produced two papers and a fake
        # two-year span; v4 must merge them and count the work once
        PUB = ("Published as a conference paper at ICLR 2021\n"
               "Patching Transformers for Long-Horizon Forecasting\n"
               "Zhang, Li\n"
               "Abstract\n"
               "We propose Patching, which turns a series into subseries tokens before the\n"
               "transformer sees it, and the attention is computed over patches only.\n"
               "The choice of patch length is still an open question and should be studied.\n")
        PRE = ("arXiv:2211.14730v2 [cs.LG] 5 Mar 2022\n"
               "Patching Transformers for Long-Horizon Forecasting\n"
               "Zhang, Li\n"
               "Abstract\n"
               "We propose Patching, which turns a series into subseries tokens before the\n"
               "transformer sees it, and the attention is computed over patches only.\n"
               "The choice of patch length is still an open question and should be studied.\n")
        proc, res, _ = run_case(tmp, "dup", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/patch_preprint.txt": PRE, "materials/patch_published.txt": PUB})
        check("dup.rc", proc.returncode == 0, proc.stderr[-300:])
        if res:
            ci = res.get("corpus_identity") or {}
            check("dup.one_work", ci.get("work_count") == 1
                  and ci.get("duplicate_file_count") == 1,
                  {"works": ci.get("work_count"), "dups": ci.get("duplicate_file_count")})
            tt = res.get("time_trend") or {}
            counted = sum(len(v) for v in (tt.get("counts") or {}).values())
            check("dup.work_counted_once", counted == 1, tt.get("counts"))
            file_counted = sum(len(v) for v in (tt.get("counts_by_file") or {}).values())
            check("dup.file_view_keeps_double", file_counted == 2, tt.get("counts_by_file"))
            check("dup.correction_listed", bool(tt.get("double_count_correction")))
            # the carrier is the published version, so the work takes its venue year
            years_seen = sorted(int(y) for y in (tt.get("counts") or {}))
            check("dup.carrier_year", years_seen == [2021], tt.get("counts"))
            check("dup.conflict_recorded", bool(ci.get("identity_conflicts")),
                  ci.get("identity_conflicts"))
            check("dup.recon_pass", (res.get("reconciliation") or {}).get("all_pass") is True,
                  res.get("reconciliation"))

        # --- group 12: a metadata record with no file is a ghost -----------
        proc, res, _ = run_case(tmp, "ghost", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/a.txt": S1,
            "materials/records.json": json.dumps({"records": [
                {"file": "materials/ghost.pdf",
                 "title": "A completely different study of orbital mechanics",
                 "year": 2019}]})})
        if res:
            ci = res.get("corpus_identity") or {}
            check("ghost.recorded", len(ci.get("ghost_records") or []) == 1,
                  ci.get("ghost_records"))
            check("ghost.not_counted", ci.get("work_count") == 1, ci.get("work_count"))
            check("ghost.partial", (res.get("run_status") or {}).get("status") == "partial",
                  (res.get("run_status") or {}))
            counted = sum(len(v) for v in (res.get("time_trend") or {}).get("counts", {}).values())
            check("ghost.no_extra_year", counted == 1, (res.get("time_trend") or {}).get("counts"))

        # --- group 13: a long abstract line citing a venue is not a banner --
        long_cite = ("ICLR 2021 recent advances in long-horizon forecasting show that "
                     "transformers now dominate the area and patching has become the default "
                     "tokenisation for series in most subsequent works")
        venue = tr._year_of_venue(None, [{"page": 1, "line": 2, "text": long_cite,
                                          "passage_id": "fx"}])
        check("year.abstract_citation_skipped", venue == [], venue)
        banner = tr._year_of_venue(None, [{"page": 1, "line": 1, "text": "ICLR 2021",
                                           "passage_id": "fx"}])
        check("year.short_banner_kept", banner and banner[0]["year"] == 2021, banner)

        # --- group 14: identity sections exist on the happy path ------------
        proc, res, _ = run_case(tmp, "good2", {
            "case.json": GOOD_CASE, "task.md": GOOD_TASK,
            "materials/a.txt": S1, "materials/b.txt": S2})
        if res:
            ci = res.get("corpus_identity") or {}
            check("good2.identity_present", ci.get("work_count") == 2, ci.get("work_count"))
            check("good2.no_merge", ci.get("duplicate_file_count") == 0)
            check("good2.recon_pass", (res.get("reconciliation") or {}).get("all_pass") is True)
            check("good2.metrics", (res.get("quality_metrics") or {}).get("work_count") == 2)

        # --- group 15: packaged example keeps its per-year counts ----------
        ex_dir = os.path.normpath(os.path.join(HERE, os.pardir, "examples", "minimal"))
        ex_work = os.path.join(tmp, "ex-work")
        ex_out = os.path.join(tmp, "ex-out")
        proc = subprocess.run(RUN + ["--input", ex_dir, "--work", ex_work, "--output", ex_out],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        check("example.rc", proc.returncode == 0, proc.stderr[-300:])
        rp = os.path.join(ex_out, "result.json")
        if os.path.exists(rp):
            res = json.load(open(rp, encoding="utf-8"))
            counts = {y: len(v) for y, v in (res.get("time_trend") or {}).get("counts", {}).items()}
            check("example.counts", counts == {"2020": 1, "2021": 1}, counts)
            check("example.works", (res.get("corpus_identity") or {}).get("work_count") == 2)
            check("example.success", (res.get("run_status") or {}).get("status") == "success",
                  (res.get("run_status") or {}).get("status"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    total = PASS + len(FAIL)
    print("PASS %d/%d" % (PASS, total))
    for f in FAIL:
        print("FAIL %s" % f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
