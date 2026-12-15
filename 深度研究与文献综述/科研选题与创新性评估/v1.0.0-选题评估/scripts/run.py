#!/usr/bin/env python3
"""Deep research + literature evidence synthesis - single entry point.

One command writes the main artifact:

    python3 "$SKILL/scripts/run.py"

Flow (prepare -> adjudicate -> gate -> finalize):

  prepare    discover materials, extract text with locators, decompose the
             research question, plan retrieval, select bounded candidates
  adjudicate the agent writes judgments/*.json (optional). Auto-adjudication
             fills whatever the agent did not cover, monotonically.
  gate       verbatim-quote and locator verification, fail closed
  finalize   write /app/output/result.json filling every output_contract key,
             plus evidence_matrix.csv and run_report.md

Stages can be re-run individually; nothing depends on wall-clock time.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

# never write __pycache__ into the skill directory: the package must stay text-only
sys.dont_write_bytecode = True

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import adjudicate as adj  # noqa: E402
import extract as ext  # noqa: E402
import finalize as fin  # noqa: E402
import gate as gatemod  # noqa: E402
import plan as planner  # noqa: E402
from common import (DEFAULT_INPUT, DEFAULT_OUTPUT, DEFAULT_WORK, SCHEMA_VERSION, Ledger,
                    atomic_write_json, atomic_write_text, ensure_dir, normalise, now_iso,
                    read_json, skill_root, sha256_file)

STATE = "state.json"


def _paths(args):
    return (os.path.abspath(args.input), os.path.abspath(args.work), os.path.abspath(args.output))


def stage_prepare(input_dir, work_dir, per_sq=6):
    ledger = Ledger()
    ensure_dir(work_dir)
    if not os.path.isdir(input_dir):
        ledger.call("input.scan", {"input": input_dir}, None, "failed", "missing_input")
        state = {"ok": False, "reason": "input directory missing: %s" % input_dir,
                 "ledger": ledger.entries, "sources": [], "case": {"parse_error": "no input dir"}}
        atomic_write_json(os.path.join(work_dir, STATE), state)
        return state
    case, raw_case = planner.load_case(input_dir)
    if not case.get("research_question"):
        case["research_question"] = planner.infer_question_from_task(input_dir)
    if not case.get("case_id"):
        base = normalise(os.path.basename(input_dir.rstrip(os.sep))) or "case"
        case["case_id"] = planner.case_fingerprint(case, []) if base in ("input", "in") else base
    task_text = ""
    for name in ("task.md", "task.txt"):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            from common import read_text
            task_text = read_text(p) or ""
            break
    sources, passages, files, pages_by_source = ext.build_corpus(input_dir, ledger)
    decomposition = planner.decompose(case.get("research_question") or "", task_text)
    retrieval_plan = planner.plan_retrieval(decomposition, sources)
    candidates = planner.select_candidates(decomposition, retrieval_plan, passages, sources,
                                           per_sq=per_sq)
    state = {
        "ok": True,
        "input_dir": input_dir,
        "work_dir": work_dir,
        "case": case,
        "case_keys": case.get("keys_seen", []),
        "task_text_chars": len(task_text),
        "sources": sources,
        "tool_calls": ledger.entries,
        "decomposition": decomposition,
        "retrieval_plan": retrieval_plan,
        "candidates": candidates,
        "fingerprint": planner.case_fingerprint(case, sources),
        "passage_count": len(passages),
        "pages_files": sorted(pages_by_source.keys()),
        "input_files": [{"rel": f["rel"], "sha256": sha256_file(f["path"]), "bytes": os.path.getsize(f["path"])}
                        for f in files],
    }
    for sid, pages in pages_by_source.items():
        atomic_write_json(os.path.join(work_dir, "pages_%s.json" % sid), pages)
    atomic_write_json(os.path.join(work_dir, "case_normalised.json"), case)
    atomic_write_json(os.path.join(work_dir, "sources.json"), sources)
    atomic_write_json(os.path.join(work_dir, "decomposition.json"), decomposition)
    atomic_write_json(os.path.join(work_dir, "retrieval_plan.json"), retrieval_plan)
    atomic_write_json(os.path.join(work_dir, "candidate_bundles.json"), candidates)
    atomic_write_json(os.path.join(work_dir, "passages.json"), passages)
    atomic_write_json(os.path.join(work_dir, "tool_calls.json"), ledger.entries)
    atomic_write_json(os.path.join(work_dir, STATE), state)
    tpl = {
        "sub_question_id": "SQ1",
        "evidence": [
            {
                "source_id": "S01",
                "page": 1,
                "line": 12,
                "quote": "<verbatim text copied from the source file, no paraphrase>",
                "claim": "<one sentence this quote supports or challenges>",
                "stance": "supports|challenges|qualifies|neutral",
                "confidence": "high|medium|low",
                "scope": "<where this holds and where it does not>"
            }
        ],
        "conclusions": [
            {"statement": "<conclusion>", "sub_question_id": "SQ1",
             "evidence_ids": ["A0001"], "confidence": "medium",
             "scope": "<applicability>", "caveats": []}
        ],
        "conflicts": [
            {"topic": "<what is in dispute>", "side_a": ["A0001"], "side_b": ["A0002"],
             "strength_note": "<which side has stronger evidence and why>",
             "scope_note": "<settings that explain the disagreement>"}
        ],
        "gaps": [{"gap": "<unresolved question>", "basis": "<retrieval gap it rests on>",
                  "kind": "evidence_gap"}],
        "problem_definition": {"problem_statement": "", "object": "",
                               "key_variables": [], "comparison_baseline": "",
                               "expected_conclusion": "", "falsification_condition": "",
                               "statements": []},
        "prior_work": {"comparison_matrix": [], "statements": []},
        "novelty": {"increment_ledger": []},
        "feasibility": {"premises": [], "risk_statements": [], "conditional_conclusion": {}},
    }
    atomic_write_text(os.path.join(work_dir, "judgments.template.json"),
                      json.dumps(tpl, ensure_ascii=False, indent=2) + "\n")
    return state


def stage_finalize(state, output_dir, use_agent=True, timestamp=None):
    ledger = Ledger()
    for e in state.get("ledger", []) or state.get("tool_calls", []):
        ledger.entries.append(e)
    for e in state.get("tool_calls", []):
        if e not in ledger.entries:
            ledger.entries.append(e)
    sources = state["sources"]
    decomposition = state["decomposition"]
    retrieval_plan = state["retrieval_plan"]
    candidates = state["candidates"]
    passages = state.get("passages")
    if passages is None:
        passages = read_json(os.path.join(state["work_dir"], "passages.json")) or []
    ledger.call("adjudicate.auto", {"per_sub_question": 4, "passages": len(passages)},
                {"mode": "deterministic stance pass"})
    declared_fields = (state.get("case") or {}).get("comparison_fields") or []
    auto = adj.auto_adjudicate(decomposition, candidates, passages, sources,
                               declared_fields=declared_fields)
    agent = adj.load_agent_judgments(state["work_dir"]) if use_agent else {
        "evidence": [], "conclusions": [], "conflicts": [], "gaps": [], "problems": [],
        "files": [], "loaded": False, "topic": {}}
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
    ledger.call("gate.verbatim+locator",
                {"submitted": len(evidence)},
                {"accepted": len(gate_out["accepted"]), "rejected": len(gate_out["rejected"]),
                 "quote_veracity": gate_out["report"]["quote_veracity_accepted"],
                 "locator_veracity": gate_out["report"]["locator_veracity_accepted"]},
                "ok" if gate_out["accepted"] else "partial",
                None if gate_out["accepted"] else "empty_result")
    conflicts = fin.build_conflicts(gate_out["accepted"], agent["conflicts"], decomposition)
    synthesis = fin.build_synthesis(gate_out["accepted"], agent["conclusions"], decomposition,
                                    conflicts, declared_fields=declared_fields)
    gaps = fin.build_gaps(gate_out["accepted"], gate_out["rejected"], decomposition,
                          retrieval_plan, candidates, agent["gaps"])
    uncertainty = fin.build_uncertainty(gate_out["accepted"], gate_out["rejected"], conflicts,
                                       gaps, sources, decomposition,
                                       declared_fields=declared_fields)
    metrics = fin.build_quality_metrics(gate_out["accepted"], gate_out["rejected"],
                                        gate_out["report"], sources, decomposition,
                                        retrieval_plan, candidates, conflicts, synthesis)
    reproducibility = {
        "skill": "research-topic-novelty-assessment",
        "schema_version": SCHEMA_VERSION,
        "skill_root": skill_root(),
        "input_dir": state.get("input_dir"),
        "input_files": state.get("input_files", []),
        "case_fingerprint": state.get("fingerprint"),
        "commands": ["python3 $SKILL/scripts/run.py",
                     "python3 $SKILL/scripts/run.py --stage prepare",
                     "python3 $SKILL/scripts/run.py --stage finalize"],
        "offline": True,
        "model_calls_by_pipeline": 0,
        "deterministic": True,
        "change_log": [
            {"step": "prepare", "detail": "extracted %d sources, %d passages, %d sub-questions" % (
                len(sources), state.get("passage_count", 0), len(decomposition["sub_questions"]))},
            {"step": "adjudicate", "detail": "agent evidence %d, auto evidence %d, merged %d" % (
                len(agent["evidence"]), len(auto), len(evidence))},
            {"step": "gate", "detail": "accepted %d, rejected %d" % (
                len(gate_out["accepted"]), len(gate_out["rejected"]))},
            {"step": "finalize", "detail": "result.json + evidence_matrix.csv + run_report.md"},
        ],
    }
    result = fin.build_result(state["case"], decomposition, retrieval_plan, candidates, ledger,
                              gate_out, sources, synthesis, conflicts, gaps, uncertainty,
                              metrics, reproducibility, timestamp=timestamp,
                              declared_fields=declared_fields, agent_blocks=agent.get("topic"))
    ensure_dir(output_dir)
    written = fin.write_result(output_dir, result, result["evidence_matrix"],
                               fin.render_report(result))
    result["_written"] = written
    return result


def _print_next_actions(state, result=None):
    w = state.get("work_dir")
    print("NEXT-ACTION: adjudicate the candidate bundles in %s/candidate_bundles.json" % w)
    print("  Write one judgments/<sub_question_id>.json per bundle following %s/judgments.template.json" % w)
    print("  Locate each quote with source_id + page + line taken from the bundle (do not paraphrase).")
    print("  Then re-run: python3 $SKILL/scripts/run.py --stage finalize")
    if result is not None:
        print("DONE: %s/result.json  status=%s  accepted_evidence=%d"
              % (result.get("_output_dir", ""), (result.get("run_status") or {}).get("status"),
                 len(result.get("evidence_matrix") or [])))


def load_state(work_dir):
    state = read_json(os.path.join(work_dir, STATE))
    if state and state.get("ok"):
        return state
    return None


def _failure_result(state, reason, traceback_text=""):
    """An honest main artifact for a run that could not produce findings."""
    sources = state.get("sources", []) if isinstance(state, dict) else []
    decomposition = state.get("decomposition", {"sub_questions": []}) if isinstance(state, dict) else {"sub_questions": []}
    empty_deliverable = {"status": "no_evidence", "statements": []}
    return {
        "case_id": (state.get("case") or {}).get("case_id") if isinstance(state, dict) else None,
        "research_question": (state.get("case") or {}).get("research_question") if isinstance(state, dict) else None,
        "decomposition": decomposition,
        "retrieval_plan": {},
        "evidence_matrix": [],
        "conflicts": [],
        "synthesis": [],
        "topic_assessment": {
            "problem_definition": dict(empty_deliverable, deliverable="problem_definition"),
            "prior_work": dict(empty_deliverable, deliverable="prior_work_comparison"),
            "novelty": dict(empty_deliverable, deliverable="novelty"),
            "feasibility": dict(empty_deliverable, deliverable="feasibility"),
            "all_present": False,
        },
        "research_gaps": [{"gap": "no usable result in this run", "basis": reason,
                           "kind": "run_failure"}],
        "uncertainty": {"scope_statement": reason,
                        "material_limits": {"sources_total": len(sources),
                                            "sources_readable": sum(1 for s in sources if s.get("readable"))}},
        "run_status": {"status": "failed", "limits": [reason],
                       "outcome_note": "honest failure: nothing was fabricated"},
        "tool_calls": state.get("tool_calls", []) if isinstance(state, dict) else [],
        "six_point_coverage": {},
        "quality_metrics": {"evidence_accepted": 0},
        "reproducibility": {"offline": True, "model_calls_by_pipeline": 0,
                            "traceback_present": bool(traceback_text)},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="deep research evidence synthesis")
    ap.add_argument("--input", default=DEFAULT_INPUT)
    ap.add_argument("--work", default=DEFAULT_WORK)
    ap.add_argument("--output", default=DEFAULT_OUTPUT)
    ap.add_argument("--stage", default="all",
                    choices=["all", "prepare", "finalize"])
    ap.add_argument("--per-sq", type=int, default=6)
    ap.add_argument("--no-agent", action="store_true")
    ap.add_argument("--timestamp", action="store_true")
    ap.add_argument("--strict", action="store_true")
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
        # Degradation: still land an honest main artifact.
        result = _failure_result(state, state.get("reason", "input missing"))
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# Deep research run report\n\nstatus: failed\n\n%s\n" % state.get("reason"))
        print("FAILED: %s" % state.get("reason"))
        print("WROTE: %s/result.json (status=failed)" % output_dir)
        return 2 if args.strict else 0

    passages = read_json(os.path.join(work_dir, "passages.json")) or []
    state["passages"] = passages
    try:
        result = stage_finalize(state, output_dir, use_agent=not args.no_agent, timestamp=ts)
    except Exception as exc:  # noqa: BLE001 - an unexpected crash must still land a main artifact
        import traceback
        tb = traceback.format_exc()
        result = _failure_result(state, "unhandled %s: %s" % (exc.__class__.__name__, exc), tb)
        atomic_write_json(os.path.join(output_dir, "result.json"), result)
        atomic_write_text(os.path.join(output_dir, "run_report.md"),
                          "# Deep research run report\n\nstatus: failed\n\n```\n%s\n```\n" % tb)
        print("FAILED: %s" % exc.__class__.__name__)
        print("WROTE: %s/result.json (status=failed, traceback in run_report.md)" % output_dir)
        return 2 if args.strict else 0
    result["_output_dir"] = output_dir
    if args.stage == "all":
        _print_next_actions(state, result)
    else:
        print("DONE: %s/result.json  status=%s  accepted_evidence=%d"
              % (output_dir, (result.get("run_status") or {}).get("status"),
                 len(result.get("evidence_matrix") or [])))
    print("ELAPSED: %.1fs" % (time.time() - started))
    if args.strict and (result.get("run_status") or {}).get("status") == "failed":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
