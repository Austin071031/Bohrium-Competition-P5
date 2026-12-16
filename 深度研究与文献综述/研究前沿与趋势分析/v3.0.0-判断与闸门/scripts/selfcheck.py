"""Assert-based self-checks (no test framework needed).

    python3 scripts/selfcheck.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SKILL = os.path.dirname(HERE)
import tcommon as C    # noqa: E402
import tdossier as D   # noqa: E402
import run as R        # noqa: E402

PASS = []


def ok(name, cond):
    assert cond, "FAILED: " + name
    PASS.append(name)


def fixture(tmp, ann=None, materials=None, case=None, case_raw=None):
    d = os.path.join(tmp, "in")
    os.makedirs(os.path.join(d, "materials"), exist_ok=True)
    mats = materials or {
        "a.txt": "[[page 1]]\nPatchNet: patching replaces attention\nJane Doe\nPublished in Proceedings of ICLR 2023\nAbstract. We propose patching. Future work remains open on irregular sampling.\n",
        "b.txt": "[[page 1]]\nSpectralNet: frequency blocks\nMaria Lopez\narXiv:2106.12345v2\nAbstract. We propose a frequency block. Attention remains unresolved.\n",
    }
    for k, v in mats.items():
        with open(os.path.join(d, "materials", k), "w", encoding="utf-8") as fh:
            fh.write(v)
    base = {
        "case_id": "fx-case",
        "research_question": "how did patching move?",
        "materials": ["materials/" + k for k in mats],
        "records": [
            {"source_id": "S01", "file": "materials/a.txt", "title": "PatchNet: patching replaces attention", "year": 2023, "venue": "ICLR"},
            {"source_id": "S02", "file": "materials/b.txt", "title": "SpectralNet: frequency blocks", "year": 2021, "venue": "arXiv"},
        ],
        "output_contract": {"case_id": "", "time_trend": "", "theme_evolution": "",
                            "representative_works": "", "research_gaps": "", "evidence_matrix": "",
                            "uncertainty": "", "run_status": ""},
    }
    if case:
        base.update(case)
    if case_raw is not None:
        with open(os.path.join(d, "case.json"), "w", encoding="utf-8") as fh:
            fh.write(case_raw)
    else:
        with open(os.path.join(d, "case.json"), "w", encoding="utf-8") as fh:
            json.dump(base, fh)
    if ann is not None:
        with open(os.path.join(d, "annotations.json"), "w", encoding="utf-8") as fh:
            json.dump(ann, fh)
    return d


def run_cli(inp, work, out):
    res = subprocess.run([sys.executable, os.path.join(HERE, "run.py"),
                          "--input", inp, "--work", work, "--output", out],
                         capture_output=True, text=True, timeout=120)
    return res


def test_real_and_gate():
    # verbatim gate: quote accepted on the exact page, paraphrase rejected, locator repaired
    tmp = tempfile.mkdtemp(prefix="tfd-sc-")
    try:
        ann = {
            "themes": [
                {"name": "patching", "evidence": [
                    {"source": "S01", "page": 1, "quote": "We propose patching."}]},
                {"name": "fake", "evidence": [
                    {"source": "S01", "page": 1, "quote": "patching is the only way forward"}]},
            ],
            "term_drift": [
                {"term": "attention",
                 "sense_a": {"meaning": "removed", "source": "S01", "page": 1, "quote": "patching replaces attention"},
                 "sense_b": {"meaning": "revisited", "source": "S02", "page": 1, "quote": "Attention remains unresolved."}}
            ],
            "representative_works": [
                {"source": "S01", "page": 9, "quote": "We propose patching.", "stage": "patching", "rule": "first"},
            ],
            "research_gaps": [
                {"statement": "irregular sampling open", "source": "S01", "page": 1,
                 "quote": "Future work remains open on irregular sampling.", "retrieval_range": "corpus", "exclusion": "stated gap"},
                {"statement": "no range", "source": "S01", "page": 1,
                 "quote": "We propose patching.", "retrieval_range": "", "exclusion": "x"},
            ],
            "conflicts": [],
            "synthesis": [{"conclusion": "shift", "evidence": [
                {"source": "S01", "page": 1, "quote": "We propose patching."}]}],
            "time_trend": {"year_basis": "resolved"},
        }
        d = fixture(tmp, ann=ann)
        res = run_cli(d, os.path.join(tmp, "w"), os.path.join(tmp, "o"))
        ok("cli_exit_0", res.returncode == 0)
        r = json.load(open(os.path.join(tmp, "o", "result.json"), encoding="utf-8"))
        themes = [t["name"] for t in r["theme_evolution"]["themes"]]
        ok("verbatim_theme_kept", "patching" in themes)
        ok("paraphrase_theme_rejected", "fake" not in themes)
        ok("rejected_recorded", any(x["reason"] == "quote_not_verbatim" for x in r["uncertainty"]["rejected_claims"]))
        ok("locator_repaired", r["evidence_matrix"][0]["repaired"] or any(e["repaired"] for e in r["evidence_matrix"])
           and any(x["reason"] == "missing_retrieval_range_or_exclusion" for x in r["uncertainty"]["rejected_claims"]))
        ok("gap_requires_range", len(r["research_gaps"]["quoted_gaps"]) == 1)
        ok("drift_two_senses", len(r["theme_evolution"]["term_drift"]) == 1)
        ok("contract_keys_present", all(k in r for k in ("case_id", "time_trend", "theme_evolution",
                                                         "representative_works", "research_gaps",
                                                         "evidence_matrix", "uncertainty", "run_status")))
        # years: S01 venue 2023, S02 arxiv 2021 -> no metadata; basis change false
        ok("years_resolved", {int(k): v for k, v in r["time_trend"]["counts"].items()} == {2023: 1, 2021: 1})
        ok("source_year_keys", len(r["sources"][0]["year_keys"]) >= 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_year_traps():
    # arXiv stamp 'arXiv:2012.07436v3 ... 28 Mar 2021' must not parse as venue year 2012,
    # nor as arxiv first posting 2020/12 -> 2020; citation line in abstract must not become venue year
    pages = {1: "\nInformer: Beyond Efficient Transformer\nHaoyi Zhou\narXiv:2012.07436v3 [cs.LG] 28 Mar 2021\n"
                "Abstract. Related work (NeurIPS 2019), Informer (AAAI 2020) improves accuracy.\n"}
    vy, _, _ = C.venue_year(pages)
    ok("arxiv_stamp_not_venue_year", vy is None)
    ay, _, _ = C.arxiv_first_posting(pages)
    ok("arxiv_yy_mm_is_2012_12", ay == 2020)
    lines = {1: "Published as a conference paper at ICLR 2023\n"}
    ok("venue_year_short_header", C.venue_year(lines)[0] == 2023)
    pages2 = {1: "Our approach extends the (NeurIPS 2019) line and Informer (AAAI 2020) to long series with many more citations and details here.\n"}
    ok("long_sentence_not_venue", C.venue_year(pages2)[0] is None)


def test_empty_and_broken():
    tmp = tempfile.mkdtemp(prefix="tfd-sc2-")
    try:
        # empty case: no materials -> complete result with explicit nulls and limits
        d = os.path.join(tmp, "empty")
        os.makedirs(d)
        with open(os.path.join(d, "case.json"), "w") as fh:
            json.dump({"case_id": "empty", "output_contract": {"time_trend": "", "research_gaps": ""}}, fh)
        res = run_cli(d, os.path.join(tmp, "w1"), os.path.join(tmp, "o1"))
        ok("empty_exit_0", res.returncode == 0)
        r = json.load(open(os.path.join(tmp, "o1", "result.json")))
        ok("empty_contract_present", "time_trend" in r and "research_gaps" in r and r["case_id"] == "empty")
        ok("empty_status_partial", r["run_status"]["status"] == "partial")
        ok("empty_limits_honest", any("no readable" in x for x in r["run_status"]["limits"]))
        # broken JSON: does not crash, records run_failure
        d2 = os.path.join(tmp, "broken")
        os.makedirs(d2)
        with open(os.path.join(d2, "case.json"), "w") as fh:
            fh.write("{not json")
        res = run_cli(d2, os.path.join(tmp, "w2"), os.path.join(tmp, "o2"))
        ok("broken_exit_0", res.returncode == 0)
        r2 = json.load(open(os.path.join(tmp, "o2", "result.json")))
        ok("broken_note", any("case_json_unreadable" in x for x in r2["run_status"]["status_breakdown"]["run_failure"]))
        # unreadable PDF-like material is listed, not guessed
        d3 = fixture(tmp + "/u", materials={"x.pdf": ""})
        res = run_cli(d3, os.path.join(tmp, "w3"), os.path.join(tmp, "o3"))
        r3 = json.load(open(os.path.join(tmp, "o3", "result.json")))
        ok("unreadable_pdf_listed", any("x.pdf" in x for x in r3["run_status"]["status_breakdown"]["material_missing"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_auto_fallback_and_determinism():
    tmp = tempfile.mkdtemp(prefix="tfd-sc3-")
    try:
        d = fixture(tmp)
        w, o = os.path.join(tmp, "w"), os.path.join(tmp, "o")
        r1 = run_cli(d, w, o)
        ok("auto_exit_0", r1.returncode == 0)
        a = open(os.path.join(o, "result.json"), "rb").read()
        r2 = run_cli(d, w, o)
        b = open(os.path.join(o, "result.json"), "rb").read()
        ok("deterministic_result", a == b)
        res = json.loads(a)
        ok("auto_mode_named", res["run_status"]["annotation_mode"] == "auto_fallback")
        ok("auto_marks_limits", any("auto fallback" in x for x in res["run_status"]["limits"]))
        ok("auto_has_reps", len(res["representative_works"]["stages"]) == 2)
        ok("auto_has_gaps_or_explicit", "quoted_gaps" in res["research_gaps"])
        # annotation file wins over fallback
        ann = {"themes": [{"name": "patching", "evidence": [
            {"source": "S01", "page": 1, "quote": "We propose patching."}]}]}
        with open(os.path.join(d, "annotations.json"), "w") as fh:
            json.dump(ann, fh)
        run_cli(d, w, o)
        res2 = json.load(open(os.path.join(o, "result.json")))
        ok("annotation_mode_used", res2["run_status"]["annotation_mode"] == "agent_annotations")
        ok("annotation_theme_present", [t["name"] for t in res2["theme_evolution"]["themes"]] == ["patching"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_synthetic_example_e2e():
    tmp = tempfile.mkdtemp(prefix="tfd-sc4-")
    try:
        inp = os.path.join(SKILL, "examples", "synthetic")
        res = run_cli(inp, os.path.join(tmp, "w"), os.path.join(tmp, "o"))
        ok("synthetic_exit_0", res.returncode == 0)
        r = json.load(open(os.path.join(tmp, "o", "result.json")))
        ok("synthetic_sources_3", len(r["sources"]) == 3)
        ok("synthetic_no_rejected", r["uncertainty"]["rejected_claims"] == [])
        ok("synthetic_evidence_ge_12", len(r["evidence_matrix"]) >= 12)
        ok("synthetic_drift", len(r["theme_evolution"]["term_drift"]) == 1)
        ok("synthetic_gaps_2", len(r["research_gaps"]["quoted_gaps"]) == 2)
        ok("synthetic_conflict", len(r["conflicts"]) == 1)
        ok("synthetic_reps_3", len(r["representative_works"]["stages"]) == 3)
        ok("synthetic_basis_change_flagged", r["time_trend"]["basis_changes_conclusion"] is True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_real_and_gate()
    test_year_traps()
    test_empty_and_broken()
    test_auto_fallback_and_determinism()
    test_synthetic_example_e2e()
    print("SELFCHECK PASS %d/%d" % (len(PASS), len(PASS)))
