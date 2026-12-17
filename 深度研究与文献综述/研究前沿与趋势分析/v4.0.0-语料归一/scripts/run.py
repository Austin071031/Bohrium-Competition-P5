#!/usr/bin/env python3
"""Research frontier and trend analysis - single entry point.

    python3 "$SKILL/scripts/run.py"

Flow (prepare -> analyse -> gate -> finalize):

  prepare   discover material, extract text with page/line locators, build the
            passage index, decompose the question into trend aspects
  analyse   detect the year basis per source (with the page that states it),
            count output per year, track theme terms by year, pick per-stage
            representatives by a stated rule, and collect gaps that quote an
            unresolved statement
  gate      fail closed: every trend, theme, representative and gap claim must
            carry a verbatim quote that really sits at its locator
  finalize  write /app/output/result.json filling every output_contract key,
            plus evidence_matrix.csv and run_report.md

The pipeline makes zero model requests and never calls the network, so the main
artifact is on disk before any budget is spent.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

# the package must stay text-only: never write __pycache__ into the skill dir
sys.dont_write_bytecode = True

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import extract as ext  # noqa: E402
import finalize as fin  # noqa: E402
import gate as gatemod  # noqa: E402
import identity as ident  # noqa: E402
import trend as tr  # noqa: E402
from common import (DEFAULT_INPUT, DEFAULT_OUTPUT, DEFAULT_WORK, Ledger, atomic_write_json,
                    atomic_write_text, ensure_dir, normalise, now_iso, read_json, read_text,
                    sha256_file, skill_root)
from plan import decompose, load_case  # noqa: E402

STATE = "state.json"


def _paths(args):
    return (os.path.abspath(args.input), os.path.abspath(args.work), os.path.abspath(args.output))


def _lexicon_path():
    for base in (skill_root(), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
        p = os.path.join(base, "references", "theme_lexicon.json")
        if os.path.isfile(p):
            return p
    return None


def stage_prepare(input_dir, work_dir):
    ledger = Ledger()
    ensure_dir(work_dir)
    if not os.path.isdir(input_dir):
        ledger.call("input.scan", {"input": input_dir}, None, "failed", "missing_input")
        state = {"ok": False, "reason": "input directory missing: %s" % input_dir,
                 "ledger": ledger.entries, "sources": []}
        atomic_write_json(os.path.join(work_dir, STATE), state)
        return state
    case, _raw = load_case(input_dir)
    if not case.get("research_question"):
        for name in ("task.md", "task.txt"):
            p = os.path.join(input_dir, name)
            if os.path.isfile(p):
                text = read_text(p) or ""
                for line in text.splitlines():
                    s = line.strip().lstrip("#").strip()
                    if len(s) >= 12 and not s.lower().startswith(("task", "you ", "note")):
                        case["research_question"] = normalise(s)
                        break
                break
    if not case.get("case_id"):
        case["case_id"] = os.path.basename(input_dir.rstrip(os.sep)) or "case"
    task_text = ""
    for name in ("task.md", "task.txt"):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            task_text = read_text(p) or ""
            break
    sources, passages, files, pages_by_source = ext.build_corpus(input_dir, ledger)
    # keep only quotable, searchable sources for the trend layer
    quotable = {s["source_id"] for s in sources if s.get("searchable")}
    passages_by_source = {}
    for p in passages:
        if p["source_id"] in quotable:
            passages_by_source.setdefault(p["source_id"], []).append(p)
    # the year basis lives in front-matter the prose splitter drops as page
    # furniture, so those lines are added back as quotable passages
    fm_total = 0
    for sid in sorted(quotable):
        fm = tr.build_year_passages(sid, pages_by_source.get(sid) or {})
        passages_by_source.setdefault(sid, []).extend(fm)
        fm_total += len(fm)
    ledger.call("trend.year_passages", {"sources": len(quotable)},
                {"front_matter_year_lines": fm_total})
    decomposition = decompose(case.get("research_question") or "", task_text,
                              trend_aspects=True)
    # v4: resolve corpus identity before any counting - files are not works
    identity = ident.resolve_identity(sources, pages_by_source, input_dir, ledger)
    state = {"ok": True, "input_dir": input_dir, "work_dir": work_dir, "case": case,
             "case_keys": case.get("keys_seen", []), "sources": sources,
             "tool_calls": ledger.entries, "decomposition": decomposition,
             "identity": identity,
             "passages_by_source": passages_by_source,
             "passage_count": len(passages),
             "input_files": [{"rel": f["rel"], "sha256": sha256_file(f["path"]),
                              "bytes": os.path.getsize(f["path"])} for f in files]}
    atomic_write_json(os.path.join(work_dir, "case_normalised.json"), case)
    atomic_write_json(os.path.join(work_dir, "sources.json"), sources)
    atomic_write_json(os.path.join(work_dir, "identity.json"), identity)
    atomic_write_json(os.path.join(work_dir, "decomposition.json"), decomposition)
    atomic_write_json(os.path.join(work_dir, "passages_by_source.json"), passages_by_source)
    atomic_write_json(os.path.join(work_dir, "tool_calls.json"), ledger.entries)
    # the locator gate re-checks every quote against the page it claims, so the
    # page views must survive the prepare stage
    for sid, pages in pages_by_source.items():
        atomic_write_json(os.path.join(work_dir, "pages_%s.json" % sid), pages)
    atomic_write_json(os.path.join(work_dir, STATE), state)
    return state


def stage_finalize(state, output_dir, timestamp=None):
    ledger = Ledger()
    for e in state.get("tool_calls", []):
        ledger.entries.append(e)
    sources = state["sources"]
    decomposition = state["decomposition"]
    input_dir = state["input_dir"]
    pb = state.get("passages_by_source")
    if pb is None:
        pb = read_json(os.path.join(state["work_dir"], "passages_by_source.json")) or {}
    identity = state.get("identity")
    if identity is None:
        identity = read_json(os.path.join(state["work_dir"], "identity.json"))
    identity_view = None
    if identity:
        years0 = tr.detect_years(sources, pb, input_dir)
        identity_view = ident.build_work_view(identity, years0, pb)
    trend = tr.build_trend_sections(state.get("case") or {}, sources, pb, input_dir,
                                    {"steps": []}, lexicon_path=_lexicon_path(),
                                    identity_view=identity_view)
    if identity and identity_view:
        trend["corpus_identity"] = {
            "counting_unit": "work",
            "file_count": identity["file_count"],
            "fulltext_file_count": identity["fulltext_file_count"],
            "work_count": identity["work_count"],
            "duplicate_file_count": identity["duplicate_file_count"],
            "works": [{"carrier": w["carrier"], "members": sorted(w["members"]),
                       "title": w["title"], "kind_seal": w["carrier_kind"],
                       "version_chain": w["version_chain"]} for w in identity["works"]],
            "merged_works": identity["merged_log"],
            "ghost_records": identity["ghost_records"],
            "identity_conflicts": identity_view["work_year_conflicts"],
            "unreadable": identity["unreadable"],
            "record_count": identity["record_count"],
            "matched_record_count": identity["matched_record_count"],
            "rule": "files are not works: same DOI, same arXiv id, or title-token "
                    "Jaccard >= 0.75 merges into one work; only the carrier is counted",
        }
        trend["reconciliation"] = ident.reconciliation(
            identity, identity_view, trend["time_trend"].get("counts"))
    else:
        trend["corpus_identity"] = None
        trend["reconciliation"] = None
    ledger.call("trend.year_basis", {"sources": len(sources)},
                {"primary": trend["time_trend"]["year_basis"],
                 "years": trend["time_trend"]["years_covered"]})
    ledger.call("trend.theme_evolution", {"themes": len(trend["theme_evolution"]["themes"])},
                {"evidenced": sum(1 for t in trend["theme_evolution"]["themes"] if t.get("years"))})
    ledger.call("trend.representative_works", {},
                {"stages": len(trend["representative_works"]["stages"])})
    ledger.call("trend.gaps", {}, trend["trend_gaps"]["counts"])
    evidence = fin.collect_evidence(trend, sources)
    pages_by_id = {}
    for s in sources:
        raw = read_json(os.path.join(state["work_dir"], "pages_%s.json" % s["source_id"])) or {}
        pages_by_id[s["source_id"]] = {int(k): v for k, v in raw.items()}
    gate_out = gatemod.run_gate(evidence, sources, pages_by_id)
    ledger.call("gate.verbatim+locator", {"submitted": len(evidence)},
                {"accepted": len(gate_out["accepted"]), "rejected": len(gate_out["rejected"]),
                 "quote_veracity": gate_out["report"]["quote_veracity_accepted"],
                 "locator_veracity": gate_out["report"]["locator_veracity_accepted"]},
                "ok" if gate_out["accepted"] else "partial",
                None if gate_out["accepted"] else "empty_result")
    synthesis = fin.build_synthesis(trend, gate_out["accepted"], decomposition)
    conflicts = fin.build_conflicts(trend, gate_out["accepted"])
    uncertainty = fin.build_uncertainty(trend, gate_out["accepted"], gate_out["rejected"],
                                        sources, decomposition)
    metrics = fin.build_quality_metrics(trend, gate_out["accepted"], gate_out["rejected"],
                                        sources, decomposition)
    reproducibility = {
        "skill": "trend-frontier-corpus-normalised",
        "schema_version": "4.0.0",
        "skill_root": skill_root(),
        "input_dir": input_dir,
        "input_files": state.get("input_files", []),
        "commands": ["python3 $SKILL/scripts/run.py",
                     "python3 $SKILL/scripts/run.py --stage prepare",
                     "python3 $SKILL/scripts/run.py --stage finalize"],
        "offline": True,
        "model_calls_by_pipeline": 0,
        "deterministic": True,
        "change_log": [
            {"step": "prepare", "detail": "extracted %d sources, %d passages" % (
                len(sources), state.get("passage_count", 0))},
            {"step": "analyse", "detail": "year basis %s, %d years, %d themes evidenced" % (
                trend["time_trend"]["year_basis"], len(trend["time_trend"]["years_covered"]),
                sum(1 for t in trend["theme_evolution"]["themes"] if t.get("years")))},
            {"step": "gate", "detail": "accepted %d, rejected %d" % (
                len(gate_out["accepted"]), len(gate_out["rejected"]))},
            {"step": "finalize", "detail": "result.json + evidence_matrix.csv + run_report.md"},
        ],
    }
    result = fin.build_result(state["case"], trend, ledger, gate_out, sources, synthesis,
                              conflicts, uncertainty, metrics, decomposition, reproducibility,
                              timestamp=timestamp)
    ensure_dir(output_dir)
    fin.write_result(output_dir, result, fin.render_report(result))
    result["_output_dir"] = output_dir
    return result


def _failure_result(state, reason):
    return {
        "case_id": (state.get("case") or {}).get("case_id") if isinstance(state, dict) else None,
        "research_question": (state.get("case") or {}).get("research_question")
        if isinstance(state, dict) else None,
        "time_trend": {"year_basis": None, "years_covered": [], "changes": [],
                       "note": "no usable result in this run"},
        "theme_evolution": {"themes": []},
        "representative_works": {"stages": []},
        "research_gaps": {"quoted_gaps": [], "counts": {"quoted": 0},
                          "reason": reason},
        "evidence_matrix": [],
        "conflicts": [],
        "synthesis": [],
        "uncertainty": {"scope_statement": reason,
                        "material_limits": {"sources_total": len(state.get("sources", []))
                                            if isinstance(state, dict) else 0}},
        "run_status": {"status": "failed", "limits": [reason],
                       "outcome_note": "honest failure: nothing was fabricated"},
        "tool_calls": state.get("tool_calls", []) if isinstance(state, dict) else [],
        "quality_metrics": {"evidence_accepted": 0},
        "reproducibility": {"offline": True, "model_calls_by_pipeline": 0},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="research trend and frontier analysis")
    ap.add_argument("--input", default=DEFAULT_INPUT)
    ap.add_argument("--work", default=DEFAULT_WORK)
    ap.add_argument("--output", default=DEFAULT_OUTPUT)
    ap.add_argument("--stage", default="all", choices=["all", "prepare", "finalize"])
    ap.add_argument("--timestamp", action="store_true")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    input_dir, work_dir, output_dir = _paths(args)
    ensure_dir(work_dir)
    ensure_dir(output_dir)
    ts = now_iso() if args.timestamp else None
    started = time.time()

    if args.stage in ("all", "prepare"):
        state = stage_prepare(input_dir, work_dir)
    else:
        state = read_json(os.path.join(work_dir, STATE))
        if not (state and state.get("ok")):
            state = stage_prepare(input_dir, work_dir)
    if not state.get("ok"):
        result = _failure_result(state, state.get("reason", "input missing"))
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# Research trend run report\n\nstatus: failed\n\n%s\n"
                          % state.get("reason"))
        print("FAILED: %s" % state.get("reason"))
        return 2 if args.strict else 0
    try:
        result = stage_finalize(state, output_dir, timestamp=ts)
    except Exception as exc:  # noqa: BLE001 - a crash must still land a main artifact
        import traceback
        tb = traceback.format_exc()
        result = _failure_result(state, "unhandled %s: %s" % (exc.__class__.__name__, exc))
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# Research trend run report\n\nstatus: failed\n\n```\n%s\n```\n" % tb)
        print("FAILED: %s" % exc.__class__.__name__)
        return 2 if args.strict else 0
    print("DONE: %s/result.json  status=%s  accepted_evidence=%d"
          % (output_dir, (result.get("run_status") or {}).get("status"),
             len(result.get("evidence_matrix") or [])))
    print("ELAPSED: %.1fs" % (time.time() - started))
    if args.strict and (result.get("run_status") or {}).get("status") == "failed":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
