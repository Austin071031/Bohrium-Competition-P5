#!/usr/bin/env python3
"""Project exact feasibility facts into original output-contract fields.

The projection is additive: agent-authored scientific narrative remains intact,
while reserved certificate slots are regenerated from the Decimal audit.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

PROJECTED_FIELDS = ("optimization_summary", "parameters", "cost", "search_strategy")


def load(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def compact_evaluation(row):
    return {
        "plan_id": row["plan_id"],
        "version": row["version"],
        "state": row["state"],
        "reasons": deepcopy(row["reasons"]),
        "total_cost": row["total_cost"],
        "currency": row["currency"],
        "total_minutes": row["total_minutes"],
    }


def expected_slots(certificate):
    evaluations = certificate["plan_evaluations"]
    selected = certificate.get("selected_plan")
    domains = {
        row["id"]: deepcopy(row)
        for row in certificate.get("parameter_domains", [])
    }
    summaries = [compact_evaluation(row) for row in evaluations]
    parameter_certificates = {}
    for row in evaluations:
        parameter_certificates[row["plan_id"]] = {
            "state": row["state"],
            "reasons": deepcopy(row["reasons"]),
            "is_certified_selection": row["plan_id"] == selected,
            "scalar_checks": deepcopy(row["scalar_checks"]),
            "linear_checks": deepcopy(row["linear_checks"]),
            "feasible_domains": {
                check["parameter_id"]: deepcopy(domains.get(check["parameter_id"], {}))
                for check in row["scalar_checks"]
            },
        }
    return {
        "optimization_summary": {
            "source_artifact": "feasibility_certificate.json",
            "requested_selected_plan": certificate.get("requested_selected_plan"),
            "requested_selection_disposition": certificate.get("requested_selection_disposition"),
            "certified_selected_plan": selected,
            "selection_basis": certificate.get("selection_basis"),
            "fallback_applied": certificate.get("fallback_applied", False),
            "feasible_plan_ids": [row["plan_id"] for row in evaluations if row["state"] == "feasible"],
            "candidate_evaluations": summaries,
            "scientific_no_feasible_solution": certificate.get("scientific_no_feasible_solution"),
            "no_feasible_declared_candidate": certificate.get("no_feasible_declared_candidate"),
            "selection_scope": certificate.get("selection_scope", "Feasibility among the declared fixed candidates only; no measured-response superiority or global-optimality claim."),
        },
        "parameters": parameter_certificates,
        "cost": {
            "source_artifact": "feasibility_certificate.json",
            "plan_accounting": [
                {
                    "plan_id": row["plan_id"],
                    "total_cost": row["total_cost"],
                    "currency": row["currency"],
                    "total_minutes": row["total_minutes"],
                    "resource_breakdown": deepcopy(row["resource_breakdown"]),
                    "budget_checks": deepcopy(row["budget_checks"]),
                }
                for row in evaluations
            ],
        },
        "search_strategy": {
            "audit_rounds": [
                {
                    "round": 1,
                    "type": "exhaustive_fixed_candidate_constraint_audit_not_an_experimental_round",
                    "evaluations": [
                        {
                            "plan_id": row["plan_id"],
                            "state": row["state"],
                            "reasons": deepcopy(row["reasons"]),
                        }
                        for row in evaluations
                    ],
                }
            ],
            "stop_outcome": {
                "reason": "Every declared candidate has scalar, linear, resource, and budget outcomes; selection recovery is resolved without hiding a rejected request.",
                "certified_selected_plan": selected,
                "requested_selection_disposition": certificate.get("requested_selection_disposition"),
                "selection_basis": certificate.get("selection_basis"),
                "fallback_applied": certificate.get("fallback_applied", False),
                "next_fixed_candidate": None,
            },
        },
    }


def apply_projection(values, descriptors, certificate):
    """Return a deep copy with deterministic reserved certificate slots."""
    projected = deepcopy(values)
    slots = expected_slots(certificate)
    for name in PROJECTED_FIELDS:
        if name not in descriptors:
            continue
        descriptor = descriptors[name]
        kind = descriptor.get("shape", descriptor.get("type", "object")) if isinstance(descriptor, dict) else descriptor
        if name == "optimization_summary" and kind == "object" and isinstance(projected.get(name), dict):
            projected[name]["certified_candidate_review"] = deepcopy(slots[name])
        elif name == "parameters" and kind == "array" and isinstance(projected.get(name), list):
            by_plan = {
                row.get("plan_id"): row
                for row in projected[name]
                if isinstance(row, dict) and isinstance(row.get("plan_id"), str)
            }
            for evaluation in certificate["plan_evaluations"]:
                pid = evaluation["plan_id"]
                if pid not in by_plan:
                    row = {
                        "plan_id": pid,
                        "version": evaluation["version"],
                        "values": {
                            check["parameter_id"]: (
                                f"{check['value']} {check['unit']}"
                                if check["unit"] != "1" else str(check["value"])
                            )
                            for check in evaluation["scalar_checks"]
                        },
                    }
                    projected[name].append(row)
                    by_plan[pid] = row
                by_plan[pid]["certificate"] = deepcopy(slots[name][pid])
        elif name == "cost" and kind == "object" and isinstance(projected.get(name), dict):
            projected[name]["certificate"] = deepcopy(slots[name])
        elif name == "search_strategy" and kind == "object" and isinstance(projected.get(name), dict):
            projected[name]["certificate"] = deepcopy(slots[name])
    return projected


def projection_errors(result, certificate, case):
    errors = []
    if result.get("case_id") != case.get("case_id") or certificate.get("case_id") != case.get("case_id"):
        return [{"code": "projection_case_id", "message": "case/result/certificate case_id values differ"}]
    values = result.get("contract_results")
    if not isinstance(values, dict):
        return [{"code": "projection_contract_results", "message": "result.contract_results must be an object"}]
    slots = expected_slots(certificate)
    for name in PROJECTED_FIELDS:
        value = values.get(name)
        if not isinstance(result.get(name), type(value)) and name in result:
            errors.append({"code": "projection_top_level", "message": f"Top-level {name} differs in type from contract_results"})
        if name == "optimization_summary" and isinstance(value, dict):
            if value.get("certified_candidate_review") != slots[name]:
                errors.append({"code": "projection_summary", "message": "optimization_summary certificate slot is missing, stale, or altered"})
        elif name == "parameters" and isinstance(value, list):
            by_plan = {
                row.get("plan_id"): row
                for row in value
                if isinstance(row, dict) and isinstance(row.get("plan_id"), str)
            }
            for evaluation in certificate["plan_evaluations"]:
                pid = evaluation["plan_id"]
                if pid not in by_plan or by_plan[pid].get("certificate") != slots[name][pid]:
                    errors.append({"code": "projection_parameters", "message": f"parameters certificate slot for {pid} is missing, stale, or altered"})
        elif name == "cost" and isinstance(value, dict):
            if value.get("certificate") != slots[name]:
                errors.append({"code": "projection_cost", "message": "cost certificate slot is missing, stale, or altered"})
        elif name == "search_strategy" and isinstance(value, dict):
            if value.get("certificate") != slots[name]:
                errors.append({"code": "projection_search", "message": "search_strategy certificate slot is missing, stale, or altered"})
        if name in result and result[name] != value:
            errors.append({"code": "projection_top_level", "message": f"Top-level {name} is not identical to contract_results.{name}"})
    if result.get("selected_plan") != certificate.get("selected_plan"):
        errors.append({"code": "projection_selection", "message": "result and certificate selected_plan values differ"})
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--certificate", required=True)
    args = parser.parse_args(argv)
    try:
        case = load(args.case)
        result = load(args.result)
        certificate = load(args.certificate)
        errors = projection_errors(result, certificate, case)
    except Exception as exc:
        errors = [{"code": "projection_read", "message": f"{type(exc).__name__}: {exc}"}]
    report = {"valid": not errors, "errors": errors, "checked_fields": list(PROJECTED_FIELDS)}
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
