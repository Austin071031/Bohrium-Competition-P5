#!/usr/bin/env python3
"""Build decision-ready, source-linked release routes without changing audit verdicts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DIMENSIONS = {
    "assumptions_variables", "controls", "equipment_materials", "time_samples_cost",
    "parameter_ranges", "risks_exceptions", "ethics_safety",
}
DECISIONS = {"go", "conditional_go", "no_go", "unknown"}
OPEN_RESOURCE_STATES = {"purchase", "unavailable", "unknown"}


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def clean(value) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ").strip()


def array(value) -> list:
    return value if isinstance(value, list) else []


def joined(value) -> str:
    return ", ".join(clean(item) for item in array(value))


def build_outputs(review: dict, synthetic: bool = False):
    errors: list[str] = []
    warnings: list[str] = []
    collections = {}
    for field in ("plan_reviews", "resource_matches", "release_actions", "release_routes", "sources"):
        value = review.get(field, [])
        if not isinstance(value, list):
            errors.append(f"{field} must be an array")
            value = []
        collections[field] = value
    reviews = collections["plan_reviews"]
    resources = collections["resource_matches"]
    actions = collections["release_actions"]
    routes = collections["release_routes"]
    sources = collections["sources"]
    evidence_ids = {item.get("evidence_id") for item in sources if isinstance(item, dict)}
    evidence_ids.discard(None)
    version_order = [str(item.get("version")) for item in reviews if isinstance(item, dict)]
    review_by_version = {str(item.get("version")): item for item in reviews if isinstance(item, dict)}

    action_by_id = {}
    for index, action in enumerate(actions):
        prefix = f"release_actions[{index}]"
        if not isinstance(action, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        action_id = action.get("action_id")
        version = str(action.get("plan_version", ""))
        if not isinstance(action_id, str) or not action_id.strip() or action_id in action_by_id:
            errors.append(f"{prefix}: action_id must be a unique nonempty string")
            continue
        action_by_id[action_id] = action
        if version not in review_by_version:
            errors.append(f"{prefix}: unknown plan_version {version!r}")
        for field in ("action_type", "action", "owner", "completion_evidence", "resource_time_cost_impact"):
            if not clean(action.get(field)):
                errors.append(f"{prefix}: {field} is required")
        dimensions = action.get("dimensions", [])
        requirements = action.get("resource_requirements", [])
        if not isinstance(dimensions, list) or not isinstance(requirements, list) or not (dimensions or requirements):
            errors.append(f"{prefix}: identify at least one addressed dimension or resource requirement")
        for dimension in dimensions if isinstance(dimensions, list) else []:
            if dimension not in DIMENSIONS:
                errors.append(f"{prefix}: unknown dimension {dimension!r}")
            elif version in review_by_version and dimension not in review_by_version[version].get("dimensions", {}):
                errors.append(f"{prefix}: dimension {dimension!r} is absent from plan {version}")
        known_requirements = {
            str(item.get("requirement")) for item in resources
            if isinstance(item, dict) and str(item.get("plan_version", "")) == version
        }
        for requirement in requirements if isinstance(requirements, list) else []:
            if requirement not in known_requirements:
                errors.append(f"{prefix}: resource requirement {requirement!r} is absent from plan {version}")
        refs = action.get("evidence_ids", [])
        if not isinstance(refs, list) or not refs:
            errors.append(f"{prefix}: evidence_ids are required")
        for ref in refs if isinstance(refs, list) else []:
            if ref not in evidence_ids:
                errors.append(f"{prefix}: unknown evidence_id {ref}")

    routes_by_version: dict[str, list] = {version: [] for version in version_order}
    route_ids = set()
    for index, route in enumerate(routes):
        prefix = f"release_routes[{index}]"
        if not isinstance(route, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        route_id = route.get("route_id")
        version = str(route.get("plan_version", ""))
        if not isinstance(route_id, str) or not route_id.strip() or route_id in route_ids:
            errors.append(f"{prefix}: route_id must be a unique nonempty string")
        else:
            route_ids.add(route_id)
        if version not in review_by_version:
            errors.append(f"{prefix}: unknown plan_version {version!r}")
            continue
        routes_by_version.setdefault(version, []).append(route)
        if route.get("prospective_decision") not in DECISIONS:
            errors.append(f"{prefix}: invalid prospective_decision")
        if not clean(route.get("rationale")):
            errors.append(f"{prefix}: rationale is required")
        action_ids = route.get("action_ids", [])
        if not isinstance(action_ids, list):
            errors.append(f"{prefix}: action_ids must be an array")
            continue
        for action_id in action_ids:
            if not isinstance(action_id, str):
                errors.append(f"{prefix}: action_ids entries must be strings")
                continue
            action = action_by_id.get(action_id)
            if action is None:
                errors.append(f"{prefix}: unknown action_id {action_id}")
            elif str(action.get("plan_version")) != version:
                errors.append(f"{prefix}: action {action_id} belongs to another plan")
        residual = route.get("residual_conditions", [])
        if not isinstance(residual, list):
            errors.append(f"{prefix}: residual_conditions must be an array")
            residual = []
        projected = route.get("prospective_decision")
        if projected == "conditional_go" and not residual:
            errors.append(f"{prefix}: conditional_go requires residual_conditions")
        if projected == "go" and residual:
            errors.append(f"{prefix}: go cannot retain residual_conditions")
        if projected == "go":
            selected_actions = [action_by_id[item] for item in action_ids if item in action_by_id]
            covered_dimensions = {dim for action in selected_actions for dim in array(action.get("dimensions")) if isinstance(dim, str)}
            covered_requirements = {req for action in selected_actions for req in array(action.get("resource_requirements")) if isinstance(req, str)}
            open_dimensions = {
                name for name, item in review_by_version[version].get("dimensions", {}).items()
                if isinstance(item, dict) and item.get("status") in {"issue", "unknown"}
            }
            open_requirements = {
                str(item.get("requirement")) for item in resources
                if isinstance(item, dict) and str(item.get("plan_version")) == version
                and item.get("state") in OPEN_RESOURCE_STATES
            }
            for dimension in sorted(open_dimensions - covered_dimensions):
                errors.append(f"{prefix}: prospective go leaves dimension {dimension} unaddressed")
            for requirement in sorted(open_requirements - covered_requirements):
                errors.append(f"{prefix}: prospective go leaves resource {requirement!r} unaddressed")

    referenced_actions = {
        item for route in routes if isinstance(route, dict) and isinstance(route.get("action_ids", []), list)
        for item in route.get("action_ids", []) if isinstance(item, str)
    }
    for action_id in sorted(set(action_by_id) - referenced_actions):
        warnings.append(f"release action {action_id} is not used by any route")

    plan_rows = []
    for version in version_order:
        item = review_by_version[version]
        open_dimensions = [
            name for name in sorted(DIMENSIONS)
            if item.get("dimensions", {}).get(name, {}).get("status") in {"issue", "unknown"}
        ]
        open_resources = [
            {"requirement": resource.get("requirement"), "state": resource.get("state"),
             "resource_ref": resource.get("resource_ref"), "evidence_ids": resource.get("evidence_ids", [])}
            for resource in resources if isinstance(resource, dict)
            and str(resource.get("plan_version")) == version and resource.get("state") in OPEN_RESOURCE_STATES
        ]
        version_routes = routes_by_version.get(version, [])
        version_actions = [action for action in actions if isinstance(action, dict) and str(action.get("plan_version")) == version]
        if item.get("overall") != "go" and not version_routes:
            warnings.append(f"plan {version}: no release route supplied; current decision is unchanged")
        plan_rows.append({
            "plan_version": version,
            "current_decision": item.get("overall", "unknown"),
            "current_release_conditions": item.get("conditions", []),
            "open_dimensions": open_dimensions,
            "open_resources": open_resources,
            "release_actions": version_actions,
            "routes": version_routes,
            "route_structure": "checked" if version_routes else ("not_required" if item.get("overall") == "go" else "not_provided"),
        })

    selection = review.get("selection")
    if selection is not None:
        if not isinstance(selection, dict):
            errors.append("selection must be an object")
            selection = None
        else:
            preferred = str(selection.get("preferred_version", ""))
            if preferred not in review_by_version:
                errors.append(f"selection: unknown preferred_version {preferred!r}")
            if not clean(selection.get("basis")):
                errors.append("selection: basis is required")
            refs = selection.get("evidence_ids", [])
            if not isinstance(refs, list) or not refs:
                errors.append("selection: evidence_ids are required")
            for ref in refs if isinstance(refs, list) else []:
                if ref not in evidence_ids:
                    errors.append(f"selection: unknown evidence_id {ref}")
    elif reviews:
        warnings.append("selection is absent; no preferred version is inferred")

    document = {
        "synthetic_example": bool(synthetic),
        "decision_rule": "Current decisions remain unchanged. Prospective decisions apply only after every listed completion evidence is obtained and rechecked.",
        "selection": selection,
        "plans": plan_rows,
    }
    validation = {
        "status": "complete" if not errors else "partial",
        "scope": "release-route structure only; not scientific approval or a change to the resource-audit verdict",
        "errors": errors,
        "warnings": warnings,
        "plans_reviewed": len(plan_rows),
        "actions_reviewed": len(actions),
        "routes_reviewed": len(routes),
    }
    return document, validation, render_markdown(document)


def render_markdown(document: dict) -> str:
    lines = ["# Feasibility decision and release routes", ""]
    if document.get("synthetic_example"):
        lines.extend(["**SYNTHETIC EXAMPLE — not a formal case result.**", ""])
    lines.extend([document["decision_rule"], ""])
    selection = document.get("selection")
    if isinstance(selection, dict):
        lines.extend([
            "## Version selection", "",
            f"Preferred version: **{clean(selection.get('preferred_version'))}**", "",
            clean(selection.get("basis")), "",
            f"Evidence: {joined(selection.get('evidence_ids'))}", "",
        ])
    lines.extend([
        "## Current decisions", "",
        "Fewer open items do not by themselves establish scientific superiority.", "",
        "| Plan | Current decision | Open dimensions | Open resources | Route structure |",
        "|---|---|---|---|---|",
    ])
    for plan in document["plans"]:
        resources = "; ".join(f"{clean(item.get('requirement'))} ({clean(item.get('state'))})" for item in plan["open_resources"])
        lines.append(
            f"| {clean(plan['plan_version'])} | {clean(plan['current_decision'])} | "
            f"{clean(', '.join(plan['open_dimensions']) or 'none')} | {clean(resources or 'none')} | {clean(plan['route_structure'])} |"
        )
    for plan in document["plans"]:
        lines.extend(["", f"## Plan {clean(plan['plan_version'])}: release actions", ""])
        conditions = plan.get("current_release_conditions", [])
        if conditions:
            lines.extend(["Current release conditions:"] + [f"- {clean(item)}" for item in conditions] + [""])
        if not plan["release_actions"]:
            lines.append("No release action supplied; do not infer a prospective decision.")
        for action in plan["release_actions"]:
            lines.extend([
                f"### {clean(action.get('action_id'))}: {clean(action.get('action_type'))}", "",
                f"- Action: {clean(action.get('action'))}",
                f"- Owner: {clean(action.get('owner'))}",
                f"- Completion evidence: {clean(action.get('completion_evidence'))}",
                f"- Addresses dimensions: {clean(joined(action.get('dimensions')) or 'none')}",
                f"- Addresses resources: {clean(joined(action.get('resource_requirements')) or 'none')}",
                f"- Resource/time/cost impact: {clean(action.get('resource_time_cost_impact'))}",
                f"- Evidence: {joined(action.get('evidence_ids'))}", "",
            ])
        for route in plan["routes"]:
            lines.extend([
                f"Route `{clean(route.get('route_id'))}`: current **{clean(plan['current_decision'])}**; "
                f"prospective **{clean(route.get('prospective_decision'))}** only after completion evidence is verified.", "",
                clean(route.get("rationale")), "",
            ])
            residual = route.get("residual_conditions", [])
            if residual:
                lines.extend(["Residual conditions:"] + [f"- {clean(item)}" for item in residual] + [""])
    return "\n".join(lines).rstrip() + "\n"


def write_outputs(output_dir: Path, document, validation, markdown) -> None:
    write_json(output_dir / "release_routes.json", document)
    write_json(output_dir / "route_validation.json", validation)
    output_dir.mkdir(parents=True, exist_ok=True)
    temporary = output_dir / "decision_brief.md.tmp"
    temporary.write_text(markdown, encoding="utf-8")
    temporary.replace(output_dir / "decision_brief.md")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    try:
        review = read_json(Path(args.review))
        if not isinstance(review, dict):
            raise ValueError("review root must be an object")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: cannot read review: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    document, validation, markdown = build_outputs(review, args.synthetic)
    write_outputs(Path(args.output), document, validation, markdown)
    print(json.dumps({"status": validation["status"], "errors": len(validation["errors"]),
                      "warnings": len(validation["warnings"])}, ensure_ascii=False))
    return 1 if validation["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
