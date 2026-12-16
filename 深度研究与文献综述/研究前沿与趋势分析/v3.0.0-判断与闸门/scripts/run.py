"""One-command entry point for trend-frontier-dossier.

    python3 scripts/run.py [--input DIR] [--work DIR] [--output DIR] [--prep]

Pipeline: resolve -> digest (+anchors) -> [agent annotations if present, else
auto fallback] -> validate_quotes -> recompute -> finalize.

Stages:
  * default: run the whole pipeline and write /app/output/result.json,
    dossier.json, dossier.md, evidence_matrix.csv, digest.json (in work dir).
  * --prep : stop after writing the digest to work/digest.json and
    work/anchors.json, so the agent can read the digest and write
    work/annotations.json, then re-run without --prep.

The agent-supplied work/annotations.json is optional; without it the pipeline
still writes a complete, honest result from verbatim-provable claims only.
Zero model calls and no network in this script: the semantic judgment, when it
happens, is the calling agent's and is validated here.
"""

import argparse
import csv
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tcommon as C       # noqa: E402
import tdossier as D      # noqa: E402
import tenumerate as E    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)


def _first_dir(*paths):
    for p in paths:
        if p and os.path.isdir(p):
            return p
    return None


def default_dirs():
    inp = _first_dir("/input", os.path.join(SKILL_ROOT, "examples", "synthetic"))
    work = _first_dir("/app/work", os.path.join("/tmp", "trend-dossier-work"))
    out = "/app/output" if os.path.isdir("/app/output") else None
    return inp, work, out


def fill_contract(case, produced):
    """result.json always carries case_id + every key named by output_contract."""
    result = {"case_id": case["case_id"], "research_question": case["research_question"]}
    contract = case.get("output_contract") or {}
    for key in contract:
        if key in produced:
            result[key] = produced[key]
        elif key not in result:
            result[key] = None  # declared but nothing to say: explicit null, not omission
    for key, val in produced.items():
        result.setdefault(key, val)
    return result


def _load_annotations(work_dir, input_dir):
    for base in (work_dir, input_dir):
        for name in ("annotations.json", "trend_annotations.json"):
            p = os.path.join(base, name)
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8") as fh:
                        return json.load(fh), p
                except Exception:
                    return None, p + " (unreadable)"
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=None)
    ap.add_argument("--work", default=None)
    ap.add_argument("--output", default=None)
    ap.add_argument("--prep", action="store_true")
    args = ap.parse_args(argv)

    di, dw, do = default_dirs()
    input_dir = os.path.abspath(args.input or di or ".")
    work_dir = os.path.abspath(args.work or dw or os.path.join(input_dir, "_work"))
    out_dir = os.path.abspath(args.output or do or os.path.join(input_dir, "_out"))
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    case = C.load_case(input_dir)
    case["_materials"] = C.discover_materials(input_dir)

    limits, breakdown = [], {"material_missing": [], "undetermined": [], "run_failure": []}
    if case.get("envelope_note"):
        limits.append("case envelope note: %s" % case["envelope_note"])
        breakdown["run_failure"].append(case["envelope_note"])

    try:
        lookup = D.resolve_sources(case, input_dir)
    except Exception as exc:
        lookup = {"sources": [], "unreadable": [], "records": [], "by_sid": {}, "by_file": {}}
        breakdown["run_failure"].append("resolve:%s: %s" % (type(exc).__name__, exc))
    for u in lookup.get("unreadable", []):
        breakdown["material_missing"].append("%s (%s)" % (u["material"], u["reason"]))
    if lookup.get("unreadable"):
        limits.append("unreadable material: %d file(s)" % len(lookup["unreadable"]))

    digest = E.build_digest(lookup)
    anchors = E.build_anchors(lookup)
    with open(os.path.join(work_dir, "digest.json"), "w", encoding="utf-8") as fh:
        json.dump(digest, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(work_dir, "anchors.json"), "w", encoding="utf-8") as fh:
        json.dump(anchors, fh, ensure_ascii=False, indent=2)
    if args.prep:
        print("PREP sources=%d digest=%s" % (len(lookup["sources"]), os.path.join(work_dir, "digest.json")))
        return 0

    ann, ann_path = _load_annotations(work_dir, input_dir)
    used = "agent_annotations" if ann is not None else "auto_fallback"
    if ann is None:
        ann = E.auto_dossier(lookup, digest, anchors)
        limits.append("no agent annotations found (work/annotations.json); semantic sections come from the verbatim-only auto fallback")
        limits.append("auto fallback does not produce term_drift or a curated synthesis; themes/representatives/gaps are candidate-level")
        breakdown["undetermined"].append("semantic annotation (themes/term_drift/representatives/gaps) not agent-curated")
    elif not isinstance(ann, dict):
        limits.append("agent annotations unreadable; auto fallback used")
        ann = E.auto_dossier(lookup, digest, anchors)
        used = "auto_fallback"

    validated = D.validate_annotations(ann, lookup)
    if validated["rejected"]:
        limits.append("%d claim(s) rejected by the verbatim/locator gate" % len(validated["rejected"]))
    if validated["rejected"]:
        breakdown["undetermined"].extend(
            "%s: %s" % (r.get("reason"), r.get("source") or r.get("theme") or r.get("topic") or "")
            for r in validated["rejected"][:20])

    recomputed = D.recompute(lookup, validated, ann)
    srcs = lookup["sources"]
    undated = [s["sid"] for s in srcs if not s["resolved_year"]]
    if undated:
        breakdown["undetermined"].extend(undated)
        limits.append("sources without a datable year: %d (%s)" % (len(undated), ", ".join(undated)))
    if not srcs:
        limits.append("no readable full-text source found")

    ev = validated["evidence"]
    used_bases = sorted({s["resolved_basis"] for s in srcs})
    conflict_notes = []
    if recomputed["time_trend"]["basis_changes_conclusion"]:
        conflict_notes.append(
            "Peak year changes with the year basis: %s. Both series are reported in counts_by_basis; the claim relies on year_basis=%s."
            % (json.dumps(recomputed["time_trend"]["peaks_by_basis"], ensure_ascii=False),
               recomputed["time_trend"]["year_basis"]))
    src_year_conflict = [s for s in srcs if len({k["year"] for k in s["year_keys"]}) > 1]
    for s in src_year_conflict:
        conflict_notes.append("Source %s states different years across bases: %s (resolved %s by %s)."
                              % (s["sid"], s["year_keys"], s["resolved_year"], s["resolved_basis"]))
    limits.extend(conflict_notes)

    produced = {
        "time_trend": recomputed["time_trend"],
        "theme_evolution": recomputed["theme_evolution"],
        "representative_works": recomputed["representative_works"],
        "research_gaps": recomputed["research_gaps"],
        "conflicts": recomputed["conflicts"],
        "synthesis": recomputed["synthesis"],
        "evidence_matrix": ev,
        "sources": [{"source_id": s["sid"], "file": s["file"], "title": s["title"],
                     "authors": s["authors"], "venue": s["venue"], "arxiv_id": s["arxiv_id"],
                     "doi": s["doi"], "resolved_year": s["resolved_year"],
                     "year_basis": s["resolved_basis"], "year_keys": s["year_keys"]} for s in srcs],
        "quantitative_anchors": anchors,
        "uncertainty": {
            "conflicts": conflict_notes,
            "rejected_claims": validated["rejected"],
            "undetermined": list(breakdown["undetermined"]),
            "annotation_mode": used,
            "scope_statement": ("Statements carrying accepted evidence ids hold for the named local sources only; "
                                "no claim is made about literature outside this corpus. Per-year counts are recomputed "
                                "from the source year keys, not from agent statements."),
            "bias_notes": ["The corpus is a local convenience sample; per-year counts reflect material coverage, not field output.",
                           "Citation counts are unavailable in the material; no citation-order ranking is used."],
        },
        "run_status": {
            "status": "success" if not limits else "partial",
            "limits": limits,
            "status_breakdown": breakdown,
            "annotation_mode": used,
            "partial_supports": ("trend/theme/representative/gap statements whose evidence ids were accepted remain valid "
                                 "for the sources named in them; rejected claims are listed in uncertainty.rejected_claims"),
        },
        "change_records": [{"step": "resolve", "sources": len(srcs), "unreadable": len(lookup["unreadable"])},
                           {"step": "digest", "candidate_quotes": sum(len(d["candidate_quotes"]) for d in digest["sources"])},
                           {"step": "annotate", "mode": used},
                           {"step": "gate", "accepted": len(ev), "rejected": len(validated["rejected"])}],
    }

    result = fill_contract(case, produced)
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    _write_evidence_csv(os.path.join(out_dir, "evidence_matrix.csv"), ev)
    _write_dossier_md(os.path.join(out_dir, "dossier.md"), case, result, produced)
    print("DONE case=%s sources=%d evidence=%d status=%s mode=%s"
          % (case["case_id"], len(srcs), len(ev), produced["run_status"]["status"], used))
    return 0


def _write_evidence_csv(path, rows):
    cols = ["evidence_id", "supports", "sid", "file", "page", "year", "quote", "repaired",
            "comparison_fields", "inclusion_reason"]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            row = dict(r)
            row["comparison_fields"] = json.dumps(row.get("comparison_fields"), ensure_ascii=False, sort_keys=True)
            w.writerow(row)


def _write_dossier_md(path, case, result, produced):
    tt = result.get("time_trend") or {}
    L = ["# Frontier dossier — %s" % case["case_id"], "",
         case["research_question"], "",
         "## Time trend", "",
         "- year basis: `%s` — %s" % (tt.get("year_basis"), tt.get("year_basis_definition")),
         "- counts: %s" % json.dumps(tt.get("counts"), ensure_ascii=False),
         "- peaks by basis: %s%s" % (json.dumps(tt.get("peaks_by_basis")), " (basis moves the peak)" if tt.get("basis_changes_conclusion") else ""),
         ""]
    for c in tt.get("changes") or []:
        L.append("- %s→%s delta %+d: %s" % (c["from"], c["to"], c["delta"], c["classification"]))
    L += ["", "## Themes", ""]
    for t in (result.get("theme_evolution") or {}).get("themes") or []:
        L.append("- **%s** (%s; %s): %s" % (t["name"], t["status"], ", ".join(str(y) for y in t["years"]), t["definition"]))
    for d in (result.get("theme_evolution") or {}).get("term_drift") or []:
        L.append("- drift **%s**: %s vs %s" % (d["term"], d["sense_a"]["meaning"], d["sense_b"]["meaning"]))
    L += ["", "## Representative works", ""]
    for r in (result.get("representative_works") or {}).get("stages") or []:
        L.append("- [%s] %s (%s p%s): %s" % (r["stage"], r["source"], r["file"], r["page"], r["rule"]))
    L += ["", "## Research gaps", ""]
    for g in (result.get("research_gaps") or {}).get("quoted_gaps") or []:
        L.append("- %s — range: %s; exclusion: %s" % (g["statement"], g["retrieval_range"], g["exclusion"]))
    L += ["", "## Conflicts", ""]
    for c in result.get("conflicts") or []:
        L.append("- %s (%s): %s vs %s" % (c["topic"], c["status"], c["side_a"]["claim"], c["side_b"]["claim"]))
    L += ["", "## Synthesis", ""]
    for s in result.get("synthesis") or []:
        L.append("- %s [evidence: %s]" % (s["conclusion"], ", ".join(s["evidence_ids"])))
    L += ["", "## Run status", "", "- status: %s" % produced["run_status"]["status"]]
    for lim in produced["run_status"]["limits"]:
        L.append("- limit: %s" % lim)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
