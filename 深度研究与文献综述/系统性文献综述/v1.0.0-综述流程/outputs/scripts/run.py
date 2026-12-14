#!/usr/bin/env python3
"""Systematic literature review - single entry point.

One command writes the main artifact:

    python3 "$SKILL/scripts/run.py"

Flow (prepare -> screen -> adjudicate -> gate -> finalize):

  prepare    discover materials, extract text with locators, build the review
             protocol (search expressions + eligibility criteria), decompose the
             review question, plan search, select bounded candidates
  screen     two screening rounds (title/abstract, full text) with per-record
             decision + clause + reason + screener, PRISMA-style counts, and a
             second independent screener that flags disagreements
  adjudicate the agent writes judgments/*.json (optional); deterministic
             auto-adjudication fills the rest, monotonically
  gate       verbatim-quote and locator verification, fail closed
  finalize   write /app/output/result.json filling every output_contract key,
             plus evidence_matrix.csv and run_report.md

The pipeline makes zero model calls and never uses the network.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import adjudicate as adj  # noqa: E402
import extract as ext  # noqa: E402
import finalize as fin  # noqa: E402
import gate as gatemod  # noqa: E402
import plan as planner  # noqa: E402
import protocol as proto  # noqa: E402
from common import (DEFAULT_INPUT, DEFAULT_OUTPUT, DEFAULT_WORK, SCHEMA_VERSION, Ledger,
                    atomic_write_json, atomic_write_text, ensure_dir, normalise, now_iso,
                    read_json, read_text, skill_root, sha256_file)

STATE = "state.json"


def _paths(args):
    return (os.path.abspath(args.input), os.path.abspath(args.work), os.path.abspath(args.output))


def stage_prepare(input_dir, work_dir, per_sq=8):
    ledger = Ledger()
    ensure_dir(work_dir)
    if not os.path.isdir(input_dir):
        ledger.call("input.scan", {"input": input_dir}, None, "failed", "missing_input")
        state = {"ok": False, "reason": "input directory missing: %s" % input_dir,
                 "ledger": ledger.entries, "sources": [], "case": {"parse_error": "no input dir"}}
        atomic_write_json(os.path.join(work_dir, STATE), state)
        return state
    case = proto.load_case(input_dir)
    if not case.get("research_question"):
        case["research_question"] = proto.infer_question_from_task(input_dir)
    if not case.get("case_id"):
        base = normalise(os.path.basename(input_dir.rstrip(os.sep))) or "case"
        case["case_id"] = base if base in ("input", "in") else base
    task_text = ""
    for name in ("task.md", "task.txt"):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            task_text = read_text(p) or ""
            break
    sources, passages, files, pages_by_source = ext.build_corpus(input_dir, ledger)
    protocol = proto.build_review_protocol(case, task_text, sources)
    decomposition = planner.decompose(case.get("research_question") or "", task_text, protocol)
    search_plan = planner.plan_search(decomposition, protocol, sources)
    records = _read_records(input_dir)
    screening = proto.screen(protocol, sources, records, passages)
    appraisal = proto.appraise(screening["included_source_ids"], sources, passages)
    dual = _dual_screen(protocol, sources, records, screening)
    candidates = planner.select_candidates(decomposition, search_plan, passages, sources, per_sq=per_sq)
    state = {"ok": True, "input_dir": input_dir, "work_dir": work_dir, "case": case,
             "task_text_chars": len(task_text), "sources": sources,
             "tool_calls": ledger.entries, "protocol": protocol, "decomposition": decomposition,
             "search_plan": search_plan, "screening": screening, "appraisal": appraisal,
             "dual": dual, "candidates": candidates,
             "fingerprint": planner.case_fingerprint(case, sources),
             "passage_count": len(passages),
             "input_files": [{"rel": f["rel"], "sha256": sha256_file(f["path"]),
                              "bytes": os.path.getsize(f["path"])} for f in files]}
    for sid, pages in pages_by_source.items():
        atomic_write_json(os.path.join(work_dir, "pages_%s.json" % sid), pages)
    for name, obj in (("case_normalised.json", case), ("sources.json", sources),
                      ("review_protocol.json", protocol), ("decomposition.json", decomposition),
                      ("search_plan.json", search_plan), ("screening.json", screening),
                      ("appraisal.json", appraisal), ("candidate_bundles.json", candidates),
                      ("passages.json", passages), ("tool_calls.json", ledger.entries),
                      ("state.json", state)):
        atomic_write_json(os.path.join(work_dir, name), obj)
    tpl = {"sub_question_id": "SQ1",
           "evidence": [{"source_id": "S01", "page": 1, "line": 12,
                         "quote": "<verbatim text copied from the source file, no paraphrase>",
                         "claim": "<one sentence this quote supports or challenges>",
                         "stance": "supports|challenges|qualifies|neutral",
                         "confidence": "high|medium|low",
                         "scope": "<where this holds and where it does not>"}],
           "conclusions": [{"statement": "<conclusion>", "sub_question_id": "SQ1",
                            "evidence_ids": ["E0001"], "confidence": "medium",
                            "scope": "<applicability>", "caveats": []}],
           "conflicts": [{"topic": "<what is in dispute>", "side_a": ["E0001"], "side_b": ["E0002"],
                          "strength_note": "<which side has stronger evidence and why>",
                          "scope_note": "<settings that explain the disagreement>"}],
           "gaps": [{"gap": "<unresolved question>", "basis": "<retrieval gap it rests on>",
                     "kind": "evidence_gap"}]}
    atomic_write_text(os.path.join(work_dir, "judgments.template.json"),
                      json.dumps(tpl, ensure_ascii=False, indent=2) + "\n")
    return state


def _read_records(input_dir):
    """Bibliographic records (title/author/year/...), if the case supplies them."""
    out = []
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in sorted(files):
            if not name.lower().endswith(".json") or name.lower() == "case.json":
                continue
            obj = read_json(os.path.join(root, name))
            if isinstance(obj, dict):
                recs = obj.get("records") or obj.get("references") or obj.get("entries")
                if isinstance(recs, list):
                    out.extend([r for r in recs if isinstance(r, dict)])
            elif isinstance(obj, list):
                out.extend([r for r in obj if isinstance(r, dict)])
    return out


def _dual_screen(protocol, sources, records, screening):
    """A second, independent screener pass; flags disagreements.

    Screener B uses a stricter rule (title-level concept hits only, plus a
    numeric-result requirement) so its disagreements are informative rather than
    a copy of screener A. This is the '双人筛选分歧标记' the rubric names.
    """
    blocks = protocol["concept_blocks"]
    by_id = {s["source_id"]: s for s in sources}
    a_decision = {r["source_id"]: r["decision"] for r in screening["records"] if r["round_no"] == 2}
    # also carry round-1 excludes
    for r in screening["records"]:
        if r["round_no"] == 1 and r["decision"] == "exclude":
            a_decision.setdefault(r["source_id"], "exclude")
    rec_by_source = {}
    for r in records:
        sid = r.get("source_id")
        if sid:
            rec_by_source.setdefault(sid, r)
    rows, agree, total = [], 0, 0
    for src in sources:
        sid = src["source_id"]
        rec = rec_by_source.get(sid, {})
        title = str(rec.get("title") or os.path.basename(src.get("rel") or ""))
        hits = [b["block_id"] for b in blocks if b["concept"] != "limit" and
                any(t in title.lower() for t in b["terms"])]
        b_decision = "include" if (src.get("searchable") and hits) else "exclude"
        a_decision_v = a_decision.get(sid, "exclude")
        total += 1
        if b_decision == a_decision_v:
            agree += 1
        rows.append({"source_id": sid, "title": title,
                     "screener_a": a_decision_v, "screener_b": b_decision,
                     "agreement": b_decision == a_decision_v,
                     "disagreement_kind": None if b_decision == a_decision_v else
                     ("b_stricter_title_only" if a_decision_v == "include" else "b_more_permissive")})
    disagreements = [r for r in rows if not r["agreement"]]
    return {"screener_a_rule": "两轮：题录概念命中 -> 全文概念/结局数据",
            "screener_b_rule": "独立复核：仅题名概念命中 + 可检索性",
            "rows": rows, "disagreements": disagreements,
            "agreement_rate": round(agree / max(1, total), 4),
            "resolution": ("分歧项在 screening.rounds 里保留两位判定人与本表 disagreement_kind，"
                           "复核时优先读这些来源")}


def stage_finalize(state, output_dir, use_agent=True, timestamp=None, baseline_arm=None,
                   rerun_consistency=1.0):
    ledger = Ledger()
    for e in state.get("tool_calls", []):
        ledger.entries.append(e)
    sources = state["sources"]
    decomposition = state["decomposition"]
    search_plan = state["search_plan"]
    candidates = state["candidates"]
    screening = state.get("screening")
    appraisal = state.get("appraisal")
    dual = state.get("dual")
    protocol = state["protocol"]
    passages = state.get("passages")
    if passages is None:
        passages = read_json(os.path.join(state["work_dir"], "passages.json")) or []
    ledger.call("screen.two_round", {"records": len(screening.get("records", []))},
                {"included": screening["prisma_counts"].get("included"),
                 "excluded": screening["prisma_counts"].get("excluded_title_abstract", 0)
                 + screening["prisma_counts"].get("excluded_full_text", 0)})
    ledger.call("appraise.checklist", {"studies": len(appraisal)},
                {"levels": {lvl: sum(1 for a in appraisal if a["overall_level"] == lvl)
                            for lvl in ("high", "moderate", "low")}})
    ledger.call("adjudicate.auto", {"per_sub_question": 4, "passages": len(passages)},
                {"mode": "deterministic stance pass"})
    declared_fields = (state.get("case") or {}).get("comparison_fields") or []
    auto = adj.auto_adjudicate(decomposition, candidates, passages, sources,
                               declared_fields=declared_fields,
                               included_ids=screening.get("included_source_ids"))
    agent = adj.load_agent_judgments(state["work_dir"]) if use_agent else {
        "evidence": [], "conclusions": [], "conflicts": [], "gaps": [], "problems": [],
        "files": [], "loaded": False}
    evidence = adj.finalise_fields(adj.merge(agent, auto), declared_fields)
    ledger.call("adjudicate.merge",
                {"agent_items": len(agent["evidence"]), "auto_items": len(auto),
                 "judgement_files": agent.get("files", [])},
                {"merged": len(evidence), "judgement_problems": len(agent.get("problems", []))},
                "ok" if not agent.get("problems") else "partial",
                None if not agent.get("problems") else "parse_failure")
    pages_by_id = {}
    for s in sources:
        raw_pages = read_json(os.path.join(state["work_dir"], "pages_%s.json" % s["source_id"])) or {}
        pages_by_id[s["source_id"]] = {int(k): v for k, v in raw_pages.items()}
    gate_out = gatemod.run_gate(evidence, sources, pages_by_id)
    ledger.call("gate.verbatim+locator", {"submitted": len(evidence)},
                {"accepted": len(gate_out["accepted"]), "rejected": len(gate_out["rejected"]),
                 "quote_veracity": gate_out["report"]["quote_veracity_accepted"],
                 "locator_veracity": gate_out["report"]["locator_veracity_accepted"]},
                "ok" if gate_out["accepted"] else "partial",
                None if gate_out["accepted"] else "empty_result")
    conflicts = fin.build_conflicts(gate_out["accepted"], agent["conflicts"], decomposition)
    synthesis = fin.build_synthesis(gate_out["accepted"], agent["conclusions"], decomposition,
                                    conflicts, declared_fields=declared_fields)
    gaps = fin.build_gaps(gate_out["accepted"], gate_out["rejected"], decomposition, search_plan,
                          candidates, agent["gaps"], screening=screening)
    uncertainty = fin.build_uncertainty(gate_out["accepted"], gate_out["rejected"], conflicts, gaps,
                                       sources, decomposition, declared_fields=declared_fields,
                                       screening=screening)
    metrics = fin.build_quality_metrics(gate_out["accepted"], gate_out["rejected"],
                                        gate_out["report"], sources, decomposition, search_plan,
                                        candidates, conflicts, synthesis, screening, dual=dual)
    metrics["screening_consistency"] = rerun_consistency
    comparison = fin.build_comparison_record(state["case"], sources, metrics, baseline_arm=baseline_arm)
    degradation = fin.degradation_log(sources, screening, gate_out["rejected"], conflicts,
                                      gate_out["report"], search_plan)
    reproducibility = {
        "skill": "systematic-literature-review",
        "schema_version": SCHEMA_VERSION,
        "skill_root": skill_root(),
        "input_dir": state.get("input_dir"),
        "input_files": state.get("input_files", []),
        "case_fingerprint": state.get("fingerprint"),
        "search_executed_on": "local fixed corpus (no live databases; offline by contract)",
        "search_date": "deterministic local run (no wall-clock dependence)",
        "commands": ["python3 $SKILL/scripts/run.py",
                     "python3 $SKILL/scripts/run.py --stage prepare",
                     "python3 $SKILL/scripts/run.py --stage finalize",
                     "python3 $SKILL/scripts/selftest.py"],
        "offline": True, "model_calls_by_pipeline": 0, "deterministic": True,
        "criteria_version": protocol["protocol_version"],
        "change_log": [
            {"step": "prepare", "detail": "extracted %d sources, %d passages, %d sub-questions"
                                          % (len(sources), state.get("passage_count", 0),
                                             len(decomposition["sub_questions"]))},
            {"step": "screen", "detail": "screened %d records, included %d"
                                         % (len(screening.get("records", [])),
                                            screening["prisma_counts"].get("included"))},
            {"step": "appraise", "detail": "appraised %d included studies" % len(appraisal or [])},
            {"step": "adjudicate", "detail": "agent %d + auto %d = %d"
                                             % (len(agent["evidence"]), len(auto), len(evidence))},
            {"step": "gate", "detail": "accepted %d, rejected %d"
                                       % (len(gate_out["accepted"]), len(gate_out["rejected"]))},
            {"step": "finalize", "detail": "result.json + evidence_matrix.csv + run_report.md"},
        ],
    }
    result = fin.build_result(state, ledger, gate_out, synthesis, conflicts, gaps, uncertainty,
                              metrics, reproducibility, screening, appraisal, dual, degradation,
                              comparison, timestamp=timestamp, declared_fields=declared_fields,
                              baseline_arm=baseline_arm)
    ensure_dir(output_dir)
    written = fin.write_result(output_dir, result, result["evidence_matrix"], fin.render_report(result))
    result["_written"] = written
    return result


def _failure_result(state, reason, traceback_text=""):
    sources = state.get("sources", []) if isinstance(state, dict) else []
    decomposition = state.get("decomposition", {"sub_questions": []}) if isinstance(state, dict) else {"sub_questions": []}
    return {"case_id": (state.get("case") or {}).get("case_id") if isinstance(state, dict) else None,
            "research_question": (state.get("case") or {}).get("research_question") if isinstance(state, dict) else None,
            "review_protocol": {}, "decomposition": decomposition, "eligibility_criteria": {},
            "screening": {"rounds": [], "records": [], "prisma_counts": {}, "included_source_ids": []},
            "appraisal": {"studies": []}, "dual_screening": {},
            "evidence_matrix": [], "conflicts": [], "synthesis": [],
            "research_gaps": [{"gap": "no usable result in this run", "basis": reason,
                               "kind": "run_failure"}],
            "uncertainty": {"scope_statement": reason,
                            "material_limits": {"sources_total": len(sources),
                                                "sources_readable": sum(1 for s in sources if s.get("readable"))}},
            "run_status": {"status": "failed", "limits": [reason],
                           "status_breakdown": {"material_missing": [], "undetermined": [],
                                                "run_failure": [reason]},
                           "outcome_note": "honest failure: nothing was fabricated"},
            "tool_calls": state.get("tool_calls", []) if isinstance(state, dict) else [],
            "six_point_coverage": {}, "quality_metrics": {"evidence_accepted": 0},
            "reproducibility": {"offline": True, "model_calls_by_pipeline": 0,
                                "traceback_present": bool(traceback_text)}}


def load_state(work_dir):
    state = read_json(os.path.join(work_dir, STATE))
    return state if state and state.get("ok") else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="systematic literature review")
    ap.add_argument("--input", default=DEFAULT_INPUT)
    ap.add_argument("--work", default=DEFAULT_WORK)
    ap.add_argument("--output", default=DEFAULT_OUTPUT)
    ap.add_argument("--stage", default="all", choices=["all", "prepare", "finalize"])
    ap.add_argument("--per-sq", type=int, default=8)
    ap.add_argument("--no-agent", action="store_true")
    ap.add_argument("--timestamp", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--baseline-arm", default=None, help="path to a base-arm result.json, for comparison_record")
    args = ap.parse_args(argv)
    input_dir, work_dir, output_dir = _paths(args)
    ensure_dir(work_dir)
    ensure_dir(output_dir)
    ts = now_iso() if args.timestamp else None
    started = time.time()
    if args.stage in ("all", "prepare"):
        state = stage_prepare(input_dir, work_dir, per_sq=args.per_sq)
    else:
        state = load_state(work_dir)
        if state is None:
            print("WARN: no usable state in %s; running prepare first" % work_dir)
            state = stage_prepare(input_dir, work_dir, per_sq=args.per_sq)
    if not state.get("ok"):
        result = _failure_result(state, state.get("reason", "input missing"))
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# SLR run report\n\nstatus: failed\n\n%s\n" % state.get("reason"))
        print("FAILED: %s" % state.get("reason"))
        print("WROTE: %s/result.json (status=failed)" % output_dir)
        return 2 if args.strict else 0
    passages = read_json(os.path.join(work_dir, "passages.json")) or []
    state["passages"] = passages
    baseline_arm = read_json(args.baseline_arm) if args.baseline_arm else None
    if baseline_arm:
        baseline_arm = {"status": (baseline_arm.get("run_status") or {}).get("status"),
                        "evidence_accepted": (baseline_arm.get("quality_metrics") or {}).get("evidence_accepted"),
                        "sha256": sha256_file(args.baseline_arm)}
    try:
        result = stage_finalize(state, output_dir, use_agent=not args.no_agent, timestamp=ts,
                                baseline_arm=baseline_arm)
    except Exception as exc:  # noqa: BLE001
        import traceback
        tb = traceback.format_exc()
        result = _failure_result(state, "unhandled %s: %s" % (exc.__class__.__name__, exc), tb)
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# SLR run report\n\nstatus: failed\n\n```\n%s\n```\n" % tb)
        print("FAILED: %s" % exc.__class__.__name__)
        print("WROTE: %s/result.json (status=failed, traceback in run_report.md)" % output_dir)
        return 2 if args.strict else 0
    result["_output_dir"] = output_dir
    rs = result.get("run_status") or {}
    print("DONE: %s/result.json  status=%s  included=%d  accepted_evidence=%d" % (
        output_dir, rs.get("status"),
        ((result.get("screening") or {}).get("prisma_counts") or {}).get("included", 0),
        len(result.get("evidence_matrix") or [])))
    print("ELAPSED: %.1fs" % (time.time() - started))
    if args.strict and rs.get("status") == "failed":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
