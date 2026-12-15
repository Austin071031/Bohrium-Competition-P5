#!/usr/bin/env python3
"""One-command novelty boundary dossier.

profile -> delta -> classify -> coverage -> decide

Writes result.json with every output_contract key, plus comparison_matrix.csv
and dossier.md. Standard library only; no network, no model calls.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import traceback
from collections import OrderedDict

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compare        # noqa: E402
import library        # noqa: E402
from library import (AXES, contract_keys, find_key, load_contribution_raw,   # noqa: E402
                     load_works, idea_profile, read_case, read_task)

FALLBACK_CONTRACT = ("case_id", "idea_profile", "comparison_matrix",
                     "increment_ledger", "coverage_verdicts", "decision",
                     "findings", "uncertainty", "run_status")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="novelty boundary dossier")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args(argv)


def analyse(envelope):
    idea = idea_profile(envelope)
    works = load_works(envelope)
    deltas = [compare.delta(idea, work) for work in works]

    contributions = []
    for raw in load_contribution_raw(envelope):
        increment, how = compare.classify(raw)
        coverage = compare.coverage(raw, increment, deltas, idea)
        contributions.append({
            "contribution_id": raw["contribution_id"],
            "text": raw["text"],
            "increment_type": increment,
            "type_origin": how,
            "claimed_axis": coverage["axis"],
            "coverage": coverage,
        })

    decision, reason = compare.decide(contributions, deltas)
    nearest = compare.nearest(deltas)
    return idea, works, deltas, contributions, decision, reason, nearest


def findings_of(idea, works, deltas, contributions, decision):
    out = []
    if not works:
        out.append({"severity": "blocker", "area": "library",
                    "detail": "no prior work is supplied; novelty is unmeasurable"})
    for entry in deltas:
        if entry["relation"] == "duplicate":
            out.append({"severity": "blocker", "area": "comparison",
                        "detail": "%s is not distinguishable from the idea on any stated axis"
                                  % entry["work_id"]})
        elif entry["relation"] == "thin_comparison":
            out.append({"severity": "major", "area": "comparison",
                        "detail": "%s differs on only one axis (%s)"
                                  % (entry["work_id"], ", ".join(entry["differs_on"]))})
        elif entry["relation"] == "near_duplicate":
            out.append({"severity": "major", "area": "comparison",
                        "detail": "%s is not differentiated: no axis difference is stated"
                                  % entry["work_id"]})
        elif entry["relation"] == "not_directly_comparable":
            out.append({"severity": "info", "area": "comparison",
                        "detail": "%s cannot be compared: %s"
                                  % (entry["work_id"], entry["why_not_direct"])})
    for item in contributions:
        cov = item["coverage"]
        if cov["status"] == "covered_by":
            out.append({"severity": "blocker", "area": "novelty",
                        "contribution_id": item["contribution_id"],
                        "detail": "covered by %s on the %s axis; drop or sharpen the claim"
                                  % (cov["covered_by"], cov["axis"])})
        elif cov["status"] == "partially_covered":
            out.append({"severity": "major", "area": "novelty",
                        "contribution_id": item["contribution_id"],
                        "detail": "partially covered by %s; state which axis still moves"
                                  % cov["covered_by"]})
        elif cov["status"] == "unverifiable":
            out.append({"severity": "open", "area": "novelty",
                        "contribution_id": item["contribution_id"],
                        "detail": cov["reason"]})
    for axis in AXES:
        if not idea["axes"].get(axis):
            out.append({"severity": "open", "area": "profile",
                        "detail": "the idea states nothing about its %s axis" % axis})
    order = {"blocker": 0, "major": 1, "info": 2, "open": 3}
    out.sort(key=lambda f: (order.get(f["severity"], 9),
                            str(f.get("contribution_id") or f.get("detail"))))
    return out


def uncertainty_of(idea, works, deltas, contributions, decision):
    unprofiled = [w["work_id"] for w in works if w["coverage"] < len(AXES)]
    unknown_axis = {w["work_id"]: [a for a in AXES if not w["axes"].get(a)]
                    for w in works if w["coverage"] < len(AXES)}
    unverifiable = [c["contribution_id"] for c in contributions
                    if c["coverage"]["status"] == "unverifiable"]
    partial = [c["contribution_id"] for c in contributions
               if c["coverage"]["status"] == "partially_covered"]
    thin = [d["work_id"] for d in deltas if d["relation"] in
            ("thin_comparison", "near_duplicate", "not_directly_comparable")]
    return {
        "works_with_unstated_axes": unprofiled,
        "which_axes_unstated": unknown_axis,
        "unverifiable_contributions": unverifiable,
        "partially_covered_contributions": partial,
        "weak_comparisons": thin,
        "idea_axes_unstated": [a for a in AXES if not idea["axes"].get(a)],
        "scope": "novelty is relative to the prior works supplied in this case only; "
                 "no search was performed and no global novelty is claimed",
        "decision_basis": decision,
    }


def status_of(works, contributions, failed_reason=None):
    if failed_reason:
        return {"status": "failed", "reason": failed_reason,
                "status_breakdown": {"failed": 1}}
    if not works:
        return {"status": "partial", "reason": "no prior work supplied",
                "status_breakdown": {"partial": 1, "failed": 0, "success": 0}}
    if not contributions:
        return {"status": "partial", "reason": "no contribution supplied",
                "status_breakdown": {"partial": 1, "failed": 0, "success": 0}}
    unprofiled = [w for w in works if w["coverage"] == 0]
    if len(unprofiled) == len(works):
        return {"status": "partial", "reason": "no prior work states any axis",
                "status_breakdown": {"partial": 1, "failed": len(unprofiled), "success": 0}}
    if unprofiled:
        return {"status": "partial", "reason": "some prior works state no axis",
                "status_breakdown": {"partial": 1, "failed": len(unprofiled),
                                     "success": len(works) - len(unprofiled)}}
    return {"status": "success", "reason": None,
            "status_breakdown": {"partial": 0, "failed": 0, "success": len(works)}}


def matrix_rows(idea, deltas):
    rows = []
    for entry in deltas:
        row = {"work_id": entry["work_id"], "title": entry["title"],
               "year": entry["year"], "relation": entry["relation"],
               "delta_score": entry["delta_score"]}
        for axis in AXES:
            cell = entry["per_axis"][axis]
            row["idea_" + axis] = cell["idea"]
            row[axis] = cell["work"]
            row[axis + "_relation"] = cell["relation"]
        row["why_not_direct"] = entry["why_not_direct"]
        rows.append(row)
    return rows


def write_matrix_csv(path, idea, deltas):
    header = ["work_id", "title", "year", "relation", "delta_score"]
    for axis in AXES:
        header += ["idea_" + axis, "work_" + axis, axis + "_relation"]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for entry in deltas:
            line = [entry["work_id"], entry["title"], entry["year"] or "",
                    entry["relation"], entry["delta_score"]]
            for axis in AXES:
                cell = entry["per_axis"][axis]
                line += [cell["idea"] or "", cell["work"] or "", cell["relation"]]
            writer.writerow(line)


def write_dossier(path, case_id, idea, deltas, contributions, decision, reason,
                  nearest, status):
    lines = ["# Novelty boundary dossier - %s" % case_id, "",
             "Decision: **%s**" % decision, "", reason, ""]
    if nearest:
        lines += ["Nearest work: **%s** (delta %d on %s)"
                  % (nearest["work_id"], nearest["delta_score"],
                     ", ".join(nearest["differs_on"]) or "no axis"), ""]
    lines += ["## Comparison matrix", "",
              "| work | task | method | data | eval | conclusion | delta |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for entry in deltas:
        cells = []
        for axis in AXES:
            cells.append(entry["per_axis"][axis]["relation"][:4])
        lines.append("| %s | %s | %d |" % (entry["work_id"], " | ".join(cells),
                                           entry["delta_score"]))
    lines += ["", "## Increments", "", "| id | type | axis | coverage | by |",
              "| --- | --- | --- | --- | --- |"]
    for item in contributions:
        cov = item["coverage"]
        lines.append("| %s | %s | %s | %s | %s |"
                     % (item["contribution_id"], item["increment_type"],
                        cov["axis"], cov["status"], cov["covered_by"] or "-"))
    lines += ["", "## Idea axes", ""]
    for axis in AXES:
        lines.append("- **%s**: %s" % (axis, idea["axes"].get(axis) or "_unstated_"))
    lines += ["", "Run status: %s%s"
              % (status["status"],
                 (" - " + status["reason"]) if status.get("reason") else "")]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv=None):
    args = parse_args(argv)
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.output, exist_ok=True)

    envelope = read_case(args.input)
    task_text = read_task(args.input)

    failed_reason = None
    idea = {"title": "", "axes": {a: None for a in AXES}, "origin": {}, "terms": {},
            "coverage": 0}
    works, deltas, contributions = [], [], []
    decision, reason, nearest = "undetermined", "", None
    try:
        idea, works, deltas, contributions, decision, reason, nearest = analyse(envelope)
    except Exception as exc:                                   # noqa: BLE001
        failed_reason = "%s: %s" % (type(exc).__name__, exc)
        with open(os.path.join(args.output, "dossier.md"), "a", encoding="utf-8") as fh:
            fh.write("\n```\n%s\n```\n" % traceback.format_exc())

    status = status_of(works, contributions, failed_reason)
    case_id = envelope.get("case_id") or find_key(envelope, "case_id") or "unknown"
    contract = contract_keys(envelope, FALLBACK_CONTRACT)

    with open(os.path.join(args.work, "profiles.json"), "w", encoding="utf-8") as fh:
        json.dump({"idea": idea, "works": works}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    verdict = {
        "decision": decision,
        "reason": reason,
        "nearest_work": nearest["work_id"] if nearest else None,
        "nearest_delta": nearest["delta_score"] if nearest else 0,
        "must_revise": [c["contribution_id"] for c in contributions
                        if c["coverage"]["status"] in ("covered_by", "partially_covered")],
        "unverifiable": [c["contribution_id"] for c in contributions
                         if c["coverage"]["status"] == "unverifiable"],
    }
    metrics = {
        "works_total": len(works),
        "works_comparable": sum(1 for d in deltas
                                if d["relation"] != "not_directly_comparable"),
        "max_delta": max([d["delta_score"] for d in deltas], default=0),
        "contributions_total": len(contributions),
        "covered": sum(1 for c in contributions if c["coverage"]["status"] == "covered_by"),
        "partially_covered": sum(1 for c in contributions
                                 if c["coverage"]["status"] == "partially_covered"),
        "not_covered": sum(1 for c in contributions
                           if c["coverage"]["status"] == "not_covered"),
        "unverifiable": sum(1 for c in contributions
                            if c["coverage"]["status"] == "unverifiable"),
        "idea_axes_stated": idea["coverage"],
    }

    core = OrderedDict([
        ("case_id", case_id),
        ("research_question", find_key(envelope, "research_question") or ""),
        ("idea_profile", {k: v for k, v in idea.items() if k != "terms"}),
        ("comparison_matrix", matrix_rows(idea, deltas)),
        ("increment_ledger", [{
            "contribution_id": c["contribution_id"],
            "text": c["text"],
            "increment_type": c["increment_type"],
            "type_origin": c["type_origin"],
            "axis": c["claimed_axis"],
        } for c in contributions]),
        ("coverage_verdicts", [{
            "contribution_id": c["contribution_id"],
            "axis": c["coverage"]["axis"],
            "status": c["coverage"]["status"],
            "covered_by": c["coverage"]["covered_by"],
            "reason": c["coverage"]["reason"],
        } for c in contributions]),
        ("decision", verdict),
        ("metrics", metrics),
        ("findings", findings_of(idea, works, deltas, contributions, decision)),
        ("uncertainty", uncertainty_of(idea, works, deltas, contributions, reason)),
        ("run_status", status),
    ])
    result = OrderedDict()
    result["case_id"] = case_id
    for key in contract:
        result[key] = core.get(key, None)
    for key, value in core.items():
        if key not in result:
            result[key] = value
    result["contract_map"] = {k: {"present": k in result,
                                  "status": "reported" if result.get(k) is not None
                                  else "absent"}
                              for k in contract}
    result["reproducibility"] = {
        "command": "python3 scripts/run.py --input %s" % args.input,
        "deterministic": True, "model_calls": 0, "network": False,
        "task_present": bool(task_text),
    }

    out_path = os.path.join(args.output, "result.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2, sort_keys=False)
        fh.write("\n")
    write_matrix_csv(os.path.join(args.output, "comparison_matrix.csv"), idea, deltas)
    write_dossier(os.path.join(args.output, "dossier.md"), case_id, idea, deltas,
                  contributions, decision, reason, nearest, status)

    print("DONE: %s  decision=%s  works=%d  contributions=%d"
          % (out_path, decision, len(works), len(contributions)))
    return 0 if status["status"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
