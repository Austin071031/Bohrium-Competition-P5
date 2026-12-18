#!/usr/bin/env python3
"""Fail-closed parameter gates, exception routing, and plan-version control."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

REVIEW_AREAS = (
    "assumptions_variables", "controls", "equipment_materials", "time_samples_cost",
    "parameter_ranges", "risks_exceptions", "ethics_safety",
)
OBSERVATIONS = {"pass", "fail", "unknown", "not_applicable"}
CHOICES = {"go", "conditional_go", "no_go", "unknown"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".new")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def emit(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".new")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def load_case(path: Path):
    if not path.is_file():
        return {}, ["case.json missing"]
    try:
        case = load(path)
    except (json.JSONDecodeError, UnicodeError, OSError) as exc:
        return {}, [f"case.json unreadable: {type(exc).__name__}"]
    if not isinstance(case, dict):
        return {}, ["case.json root must be an object"]
    return case, []


def case_identifier(case):
    return str(case.get("case_id", case.get("id", "unknown"))) if isinstance(case, dict) else "unknown"


def output_names(case, review=None):
    contract = case.get("output_contract") if isinstance(case, dict) else None
    names = []
    containers = []
    if isinstance(contract, dict):
        containers = [contract[key] for key in ("properties", "fields", "outputs", "required_fields") if key in contract]
        if not containers:
            containers = [contract.get("required", [])] if isinstance(contract.get("required"), list) else [contract]
    elif isinstance(contract, list):
        containers = [contract]
    for container in containers:
        if isinstance(container, dict):
            names.extend(key for key in container if key not in {"title", "description", "required"})
        elif isinstance(container, list):
            for entry in container:
                if isinstance(entry, str):
                    names.append(entry)
                elif isinstance(entry, dict) and isinstance(entry.get("name", entry.get("key")), str):
                    names.append(entry.get("name", entry.get("key")))
    if isinstance(review, dict):
        names.extend(name for name in review.get("contract_fields", []) if isinstance(name, str) and name)
    return list(dict.fromkeys(names))


def output_defaults(case, review=None):
    contract = case.get("output_contract", {}) if isinstance(case, dict) else {}
    properties = contract.get("properties", {}) if isinstance(contract, dict) else {}
    result = {}
    for name in output_names(case, review):
        kind = properties.get(name, {}).get("type") if isinstance(properties, dict) else None
        result[name] = [] if kind == "array" else {} if kind == "object" else None
    result.update({"case_id": case_identifier(case), "status": "partial", "synthetic_example": bool(case.get("synthetic", False)),
                   "sources": [], "uncertainty": [], "change_records": []})
    return result


def inventory(input_dir: Path):
    if not input_dir.is_dir():
        return []
    rows = []
    for path in sorted(p for p in input_dir.rglob("*") if p.is_file()):
        rows.append({"file": path.relative_to(input_dir).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "bytes": path.stat().st_size})
    return rows


def plan_names(case):
    if not isinstance(case, dict):
        return []
    collections = []
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"plans", "candidate_plans", "plan_versions"} and isinstance(value, (list, dict)):
                    collections.append(value)
                if isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, (dict, list)):
                    walk(item)
    walk(case)
    for collection in collections:
        items = list(collection.values()) if isinstance(collection, dict) else collection
        found = []
        for item in items:
            if isinstance(item, str):
                found.append(item)
            elif isinstance(item, dict):
                identifier = next((item[key] for key in ("version", "plan_version", "plan_id", "id", "name") if key in item), None)
                if identifier is not None:
                    found.append(str(identifier))
        if found:
            return list(dict.fromkeys(found))
    return []


def allowed_file(name, input_dir: Path, work_dir: Path):
    candidate = Path(name)
    options = [candidate] if candidate.is_absolute() else [input_dir / candidate, work_dir / candidate]
    roots = (input_dir.resolve(), work_dir.resolve())
    for option in options:
        resolved = option.resolve()
        if resolved.is_file() and any(resolved == root or root in resolved.parents for root in roots):
            return resolved
    return None


def json_anchor(document, anchor):
    if not anchor.startswith("/"):
        return document
    current = document
    for part in anchor.split("/")[1:]:
        token = part.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def check_citations(citations, input_dir: Path, work_dir: Path):
    problems, known = [], set()
    for index, citation in enumerate(citations):
        label = citation.get("cite_id", f"citation[{index}]") if isinstance(citation, dict) else f"citation[{index}]"
        if not isinstance(citation, dict):
            problems.append(f"{label}: must be an object")
            continue
        cite_id = citation.get("cite_id")
        if not cite_id or cite_id in known:
            problems.append(f"{label}: missing or duplicate cite_id")
        known.add(cite_id)
        path = allowed_file(str(citation.get("file", "")), input_dir, work_dir)
        if path is None:
            problems.append(f"{label}: file is missing or outside input/work")
            continue
        anchor, verbatim = citation.get("anchor"), citation.get("verbatim")
        if not isinstance(anchor, str) or not anchor or not isinstance(verbatim, str) or not verbatim.strip():
            problems.append(f"{label}: anchor and verbatim are required")
            continue
        try:
            if path.suffix.lower() == ".json":
                target = json_anchor(load(path), anchor)
                text = target if isinstance(target, str) else json.dumps(target, ensure_ascii=False)
            else:
                lines = path.read_text(encoding="utf-8").splitlines()
                match = re.fullmatch(r"L(\d+)(?:-L?(\d+))?", anchor)
                text = "\n".join(lines[int(match.group(1)) - 1:int(match.group(2) or match.group(1))]) if match else "\n".join(lines)
            if verbatim not in text:
                problems.append(f"{label}: verbatim text not found at anchor")
        except (KeyError, IndexError, TypeError, ValueError, UnicodeError, json.JSONDecodeError) as exc:
            problems.append(f"{label}: unreadable anchor ({type(exc).__name__})")
    return problems, known


def citation_refs(rows, known, problems, label):
    for index, row in enumerate(rows):
        refs = row.get("cite_ids", []) if isinstance(row, dict) else []
        if not refs:
            problems.append(f"{label}[{index}]: cite_ids required")
        for ref in refs:
            if ref not in known:
                problems.append(f"{label}[{index}]: unknown cite_id {ref}")


def number(value):
    if isinstance(value, bool):
        raise InvalidOperation
    parsed = Decimal(str(value))
    if not parsed.is_finite():
        raise InvalidOperation
    return parsed


def evaluate_domain(check):
    value = check.get("value")
    domain = check.get("domain", {})
    if value is None:
        return "unknown", "value is missing"
    kind = domain.get("type", "number")
    if kind == "enum":
        allowed = domain.get("allowed", [])
        return ("pass" if value in allowed else "fail"), f"allowed={allowed}"
    if kind != "number":
        return "unknown", "unsupported domain type"
    try:
        observed = number(value)
        if "min" in domain and "max" in domain and number(domain["min"]) > number(domain["max"]):
            return "unknown", "minimum exceeds maximum"
        if "min" in domain:
            boundary = number(domain["min"])
            if observed < boundary or (observed == boundary and domain.get("include_min") is False):
                return "fail", f"{observed} below/excluded from minimum {boundary}"
        if "max" in domain:
            boundary = number(domain["max"])
            if observed > boundary or (observed == boundary and domain.get("include_max") is False):
                return "fail", f"{observed} above/excluded from maximum {boundary}"
        if "allowed" in domain:
            allowed = [number(item) for item in domain["allowed"]]
            if observed not in allowed:
                return "fail", f"{observed} not in finite numeric domain"
        if not any(key in domain for key in ("min", "max", "allowed")):
            return "unknown", "numeric domain has no boundary or allowed set"
        return "pass", "within declared finite domain"
    except (InvalidOperation, ValueError, TypeError):
        return "unknown", "non-numeric value or malformed domain"


def decision_for(plan, gates):
    relevant = [gate for gate in gates if gate.get("plan_version") == plan]
    if any(gate.get("observation") == "fail" and gate.get("blocking", True) for gate in relevant):
        return "no_go"
    if any(gate.get("observation") == "unknown" and gate.get("blocking", True) for gate in relevant):
        return "conditional_go"
    if any(gate.get("observation") == "fail" or gate.get("release_condition") for gate in relevant):
        return "conditional_go"
    if relevant and all(gate.get("observation") in {"pass", "not_applicable"} for gate in relevant):
        return "go"
    return "unknown"


def prepare(args):
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case_file = input_dir / "case.json"
    case, limitations = load_case(case_file)
    if not (input_dir / "task.md").is_file():
        limitations.append("task.md missing")
    if not output_names(case):
        limitations.append("output_contract names need reviewer-supplied contract_fields")
    limitations.append("Awaiting gate_review.json")
    result = output_defaults(case)
    result["uncertainty"] = limitations
    dump(output_dir / "result.json", result)
    dump(output_dir / "run_manifest.json", {"synthetic_example": bool(case.get("synthetic", False)), "input_inventory": inventory(input_dir)})
    template = {
        "contract_fields": output_names(case), "contract_results": {}, "completion_claim": "partial",
        "citations": [{"cite_id": "S1", "file": "case.json", "anchor": "/case_id", "verbatim": "REPLACE"}],
        "dimension_reviews": [{"plan_version": plan, "dimension": area, "state": "unknown", "assessment": "REPLACE", "cite_ids": ["S1"]}
                              for plan in plan_names(case) for area in REVIEW_AREAS],
        "parameter_checks": [], "gates": [], "risks": [], "decisions": [], "version_deltas": [], "uncertainty": limitations,
    }
    dump(work_dir / "gate_review.template.json", template)
    return 0


def report_text(result, dimensions, gates, parameters, decisions, risks, deltas):
    lines = ["# Risk gates and revision control", "", f"Case: `{result['case_id']}`  ", f"Run status: **{result['status']}**", "",
             "These are planning-scenario decisions; they do not constitute real-world safety or ethics approval.", "",
             "## Decisions", "", "| Plan | Reviewer | Computed | Release conditions |", "|---|---|---|---|"]
    if result.get("synthetic_example"):
        lines[1:1] = ["", "**SYNTHETIC EXAMPLE — not a formal case result.**"]
    computed = {item["plan_version"]: item["computed_decision"] for item in decisions}
    for row in decisions:
        plan = row.get("plan_version")
        conditions = [gate.get("release_condition") for gate in gates if gate.get("plan_version") == plan and gate.get("release_condition")]
        lines.append(f"| {plan} | {row.get('proposed_decision')} | {computed.get(plan)} | {'; '.join(conditions)} |")
    lines.extend(["", "## Parameter domains", "", "| Plan | Parameter | Value | Result | Explanation |", "|---|---|---|---|---|"])
    for row in parameters:
        lines.append(f"| {row.get('plan_version')} | {row.get('parameter')} | {row.get('value')} {row.get('unit', '')} | {row.get('computed_state')} | {row.get('explanation')} |")
    lines.extend(["", "## Gates", "", "| Plan | Gate | Category | Observation | Owner |", "|---|---|---|---|---|"])
    for gate in gates:
        lines.append(f"| {gate.get('plan_version')} | {gate.get('gate_id')} | {gate.get('category')} | {gate.get('observation')} | {gate.get('owner', '')} |")
    lines.extend(["", "## Seven-dimension review", "", "| Plan | Dimension | State | Assessment |", "|---|---|---|---|"])
    for row in dimensions:
        assessment = str(row.get("assessment", "")).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {row.get('plan_version')} | {row.get('dimension')} | {row.get('state')} | {assessment} |")
    lines.extend(["", "## Exception routes", ""])
    for risk in risks:
        lines.append(f"- **{risk.get('risk_id')} / {risk.get('plan_version')}**: trigger={risk.get('trigger')}; immediate={risk.get('immediate_action')}; fallback={risk.get('fallback')}; resume={risk.get('resume_criterion')}; owner={risk.get('human_owner')}")
    lines.extend(["", "## Adjacent-version changes", ""])
    for delta in deltas:
        lines.append(f"- {delta.get('from')} → {delta.get('to')}: {len(delta.get('changes', []))} recorded change(s)")
    lines.extend(["", "## Uncertainty", ""] + [f"- {item}" for item in result.get("uncertainty", [])])
    return "\n".join(lines) + "\n"


def finalize(args):
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    case_file = input_dir / "case.json"
    case, case_errors = load_case(case_file)
    review_file = Path(args.review)
    if not review_file.is_file():
        prepare(args)
        print(f"ERROR: missing review {review_file}", file=sys.stderr)
        return 1
    try:
        review = load(review_file)
    except (json.JSONDecodeError, UnicodeError) as exc:
        prepare(args)
        print(f"ERROR: malformed review: {exc}", file=sys.stderr)
        return 1
    problems, cautions = list(case_errors), []
    citations = review.get("citations", [])
    citation_problems, known = check_citations(citations, input_dir, work_dir)
    problems.extend(citation_problems)
    dimensions = review.get("dimension_reviews", [])
    parameters = review.get("parameter_checks", [])
    gates = review.get("gates", [])
    risks = review.get("risks", [])
    deltas = review.get("version_deltas", [])
    versions = plan_names(case)
    reviewed = {str(row.get("plan_version")) for row in dimensions if isinstance(row, dict)}
    if versions and set(versions) != reviewed:
        problems.append(f"dimension review plan mismatch: input={versions}, reviewed={sorted(reviewed)}")
    observed_pairs = set()
    for index, row in enumerate(dimensions):
        pair = (row.get("plan_version"), row.get("dimension"))
        if pair in observed_pairs:
            problems.append(f"dimension_reviews[{index}]: duplicate plan/dimension pair")
        observed_pairs.add(pair)
        if pair[1] not in REVIEW_AREAS or row.get("state") not in {"pass", "issue", "unknown", "not_applicable"}:
            problems.append(f"dimension_reviews[{index}]: invalid dimension or state")
        if not str(row.get("assessment", "")).strip():
            problems.append(f"dimension_reviews[{index}]: assessment required")
    for plan in reviewed:
        missing = set(REVIEW_AREAS) - {pair[1] for pair in observed_pairs if pair[0] == plan}
        if missing:
            problems.append(f"{plan}: missing dimensions {sorted(missing)}")
    parameter_by_id = {}
    for row in parameters:
        state, explanation = evaluate_domain(row)
        row["computed_state"], row["explanation"] = state, explanation
        check_id = row.get("check_id")
        if not check_id or check_id in parameter_by_id:
            problems.append(f"parameter check {check_id}: missing or duplicate check_id")
        parameter_by_id[check_id] = row
        if not row.get("plan_version") or not row.get("parameter") or not row.get("unit"):
            problems.append(f"parameter check {check_id}: plan_version, parameter and unit required")
    for gate in gates:
        if gate.get("observation") not in OBSERVATIONS:
            problems.append(f"gate {gate.get('gate_id')}: invalid observation")
        if gate.get("observation") in {"fail", "unknown"} and not gate.get("release_condition"):
            problems.append(f"gate {gate.get('gate_id')}: failure/unknown needs release_condition")
        if gate.get("observation") in {"fail", "unknown"} and not gate.get("owner"):
            problems.append(f"gate {gate.get('gate_id')}: failure/unknown needs owner")
        if gate.get("category") == "parameter":
            linked = parameter_by_id.get(gate.get("parameter_check_id"))
            if linked is None:
                problems.append(f"gate {gate.get('gate_id')}: valid parameter_check_id required")
            elif linked.get("plan_version") != gate.get("plan_version") or linked.get("computed_state") != gate.get("observation"):
                problems.append(f"gate {gate.get('gate_id')}: parameter observation/version mismatch")
    computed_decisions = [{"plan_version": plan, "computed_decision": decision_for(plan, gates)} for plan in versions or sorted({g.get("plan_version") for g in gates})]
    proposed = review.get("decisions", [])
    proposed_by_plan = {row.get("plan_version"): row.get("proposed_decision") for row in proposed}
    for row in computed_decisions:
        plan = row["plan_version"]
        row["proposed_decision"] = proposed_by_plan.get(plan)
        if row["proposed_decision"] not in CHOICES:
            problems.append(f"{plan}: missing/invalid proposed decision")
        elif row["proposed_decision"] != row["computed_decision"]:
            problems.append(f"{plan}: proposed {row['proposed_decision']} != computed {row['computed_decision']}")
    required_risk_fields = ("risk_id", "plan_version", "trigger", "consequence", "immediate_action", "fallback", "resume_criterion", "human_owner")
    for risk in risks:
        for field in required_risk_fields:
            if not str(risk.get(field, "")).strip():
                problems.append(f"risk {risk.get('risk_id')}: {field} required")
    if len(versions) >= 2 and len(deltas) != len(versions) - 1:
        problems.append("one version_deltas record is required per adjacent plan pair")
    for index, delta in enumerate(deltas):
        if index < len(versions) - 1 and (delta.get("from"), delta.get("to")) != (versions[index], versions[index + 1]):
            problems.append(f"version_deltas[{index}]: broken adjacent chain")
        if not delta.get("changes"):
            problems.append(f"version_deltas[{index}]: changes cannot be empty")
        for change in delta.get("changes", []):
            for field in ("path", "before", "after", "effect"):
                if field not in change:
                    problems.append(f"version_deltas[{index}]: change lacks {field}")
    for label, rows in (("dimension_reviews", dimensions), ("parameter_checks", parameters), ("gates", gates), ("risks", risks), ("version_deltas", deltas)):
        citation_refs(rows, known, problems, label)
    contract_results = review.get("contract_results", {})
    for name in output_names(case, review):
        if name not in contract_results:
            problems.append(f"contract_results missing {name}")
    result = output_defaults(case, review)
    if isinstance(contract_results, dict):
        result.update(contract_results)
    result.update({"case_id": case_identifier(case), "synthetic_example": bool(case.get("synthetic", False)),
                   "sources": citations, "uncertainty": review.get("uncertainty", []), "change_records": deltas})
    if problems:
        result["uncertainty"] = list(result["uncertainty"]) + [f"Validation: {item}" for item in problems]
    result["status"] = "complete" if not problems and review.get("completion_claim") == "complete" else "partial"
    if review.get("completion_claim") != "complete":
        cautions.append("completion_claim is not complete")
    dump(output_dir / "result.json", result)
    dump(output_dir / "gate_matrix.json", {"parameter_checks": parameters, "gates": gates, "decisions": computed_decisions})
    dump(output_dir / "risk_register.json", {"risks": risks})
    dump(output_dir / "validation.json", {"status": result["status"], "errors": problems, "warnings": cautions,
                                            "required_areas": list(REVIEW_AREAS), "input_inventory": inventory(input_dir)})
    emit(output_dir / "revision_report.md", report_text(result, dimensions, gates, parameters, computed_decisions, risks, deltas))
    print(json.dumps({"status": result["status"], "errors": len(problems), "warnings": len(cautions), "output": str(output_dir)}, ensure_ascii=False))
    return 1 if problems else 0


def arguments():
    main_parser = argparse.ArgumentParser(description=__doc__)
    commands = main_parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "finalize", "run"):
        sub = commands.add_parser(name)
        sub.add_argument("--input", required=True)
        sub.add_argument("--work", required=True)
        sub.add_argument("--output", required=True)
        sub.add_argument("--review")
    return main_parser


def main():
    args = arguments().parse_args()
    if args.command == "prepare":
        return prepare(args)
    if not args.review:
        print("ERROR: --review is required", file=sys.stderr)
        return 2
    if args.command == "run":
        prepare(args)
    return finalize(args)


if __name__ == "__main__":
    sys.exit(main())
