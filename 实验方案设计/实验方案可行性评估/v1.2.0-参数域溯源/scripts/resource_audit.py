#!/usr/bin/env python3
"""Contract-safe, source-verifiable resource audit. Standard library only."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from functools import reduce
from pathlib import Path

DIMENSIONS = (
    "assumptions_variables", "controls", "equipment_materials", "time_samples_cost",
    "parameter_ranges", "risks_exceptions", "ethics_safety",
)
STATES = {"available", "outsource", "purchase", "unavailable", "unknown"}
DECISIONS = {"go", "conditional_go", "no_go", "unknown"}


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_case(path: Path):
    if not path.is_file():
        return {}, ["case.json is missing; no substantive review was possible"]
    try:
        case = read_json(path)
    except (json.JSONDecodeError, UnicodeError, OSError) as exc:
        return {}, [f"case.json is unreadable: {type(exc).__name__}"]
    if not isinstance(case, dict):
        return {}, ["case.json root must be an object"]
    return case, []


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def schema_default(schema):
    if not isinstance(schema, dict):
        return None
    if "default" in schema:
        return schema["default"]
    kind = schema.get("type")
    if kind == "array":
        return []
    if kind == "object":
        return {}
    if kind == "boolean":
        return False
    if kind in {"string", "number", "integer"}:
        return "" if kind == "string" else None
    return None


def fields_from_container(container):
    if isinstance(container, list):
        names = []
        for item in container:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict) and isinstance(item.get("name", item.get("key")), str):
                names.append(item.get("name", item.get("key")))
        return names
    if isinstance(container, dict):
        return [key for key in container if key not in {"description", "title", "required"}]
    return []


def contract_fields(case, review=None):
    contract = case.get("output_contract") if isinstance(case, dict) else None
    names = []
    if isinstance(contract, dict):
        container = next((contract[key] for key in ("fields", "properties", "required_fields", "outputs") if key in contract), None)
        if container is not None:
            names = fields_from_container(container)
        elif isinstance(contract.get("required"), list):
            names = [item for item in contract["required"] if isinstance(item, str)]
        else:
            names = fields_from_container(contract)
    elif isinstance(contract, list):
        names = fields_from_container(contract)
    if isinstance(review, dict):
        for name in review.get("contract_fields", []):
            if isinstance(name, str) and name and name not in names:
                names.append(name)
    return list(dict.fromkeys(names))


def contract_schemas(case):
    contract = case.get("output_contract", {}) if isinstance(case, dict) else {}
    if not isinstance(contract, dict):
        return {}
    container = next((contract[key] for key in ("fields", "properties", "outputs") if key in contract), contract)
    return container if isinstance(container, dict) else {}


def input_manifest(input_dir: Path):
    records = []
    if not input_dir.is_dir():
        return records
    for path in sorted(item for item in input_dir.rglob("*") if item.is_file()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        records.append({"path": path.relative_to(input_dir).as_posix(), "bytes": path.stat().st_size, "sha256": digest})
    return records


def discover_versions(case):
    if not isinstance(case, dict):
        return []
    candidates = []
    def visit(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"plans", "candidate_plans", "plan_versions"} and isinstance(value, (list, dict)):
                    candidates.append(value)
                if isinstance(value, (dict, list)):
                    visit(value)
        elif isinstance(node, list):
            for value in node:
                if isinstance(value, (dict, list)):
                    visit(value)
    visit(case)
    for candidate in candidates:
        values = list(candidate.values()) if isinstance(candidate, dict) else candidate
        versions = []
        for index, item in enumerate(values):
            if isinstance(item, dict):
                value = next((item[key] for key in ("version", "plan_version", "plan_id", "id", "name") if key in item), None)
                if value is not None:
                    versions.append(str(value))
            elif isinstance(item, str):
                versions.append(item)
        if versions:
            return list(dict.fromkeys(versions))
    return []


def safe_source(path_text, input_dir: Path, work_dir: Path):
    path = Path(path_text)
    roots = [input_dir.resolve(), work_dir.resolve()]
    candidates = [path] if path.is_absolute() else [input_dir / path, work_dir / path]
    for candidate in candidates:
        resolved = candidate.resolve()
        if any(resolved == root or root in resolved.parents for root in roots) and resolved.is_file():
            return resolved
    return None


def pointer_target(document, locator):
    if not locator.startswith("/"):
        return document
    target = document
    for raw in locator.split("/")[1:]:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(target, list):
            target = target[int(token)]
        else:
            target = target[token]
    return target


def verify_sources(sources, input_dir: Path, work_dir: Path):
    errors = []
    identifiers = set()
    for index, source in enumerate(sources):
        label = source.get("evidence_id", f"source[{index}]") if isinstance(source, dict) else f"source[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{label}: source must be an object")
            continue
        evidence_id = source.get("evidence_id")
        if not evidence_id or evidence_id in identifiers:
            errors.append(f"{label}: missing or duplicate evidence_id")
        identifiers.add(evidence_id)
        path = safe_source(str(source.get("path", "")), input_dir, work_dir)
        if path is None:
            errors.append(f"{label}: source path is absent or outside input/work")
            continue
        quote = source.get("quote")
        locator = source.get("locator")
        if not isinstance(quote, str) or not quote.strip() or not isinstance(locator, str) or not locator:
            errors.append(f"{label}: quote and locator are required")
            continue
        try:
            if path.suffix.lower() == ".json":
                target = pointer_target(read_json(path), locator)
                haystack = target if isinstance(target, str) else json.dumps(target, ensure_ascii=False)
                matched = quote in haystack
            else:
                lines = path.read_text(encoding="utf-8").splitlines()
                match = re.fullmatch(r"L(\d+)(?:-L?(\d+))?", locator)
                if match:
                    first = int(match.group(1))
                    last = int(match.group(2) or first)
                    haystack = "\n".join(lines[first - 1:last])
                else:
                    haystack = "\n".join(lines)
                matched = quote in haystack
            if not matched:
                errors.append(f"{label}: verbatim quote not found at locator")
        except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError, UnicodeError) as exc:
            errors.append(f"{label}: cannot verify locator ({type(exc).__name__})")
    return errors, identifiers


def decimal_value(value):
    if isinstance(value, bool):
        raise InvalidOperation
    result = Decimal(str(value))
    if not result.is_finite():
        raise InvalidOperation
    return result


def calculate(record):
    operands = [decimal_value(item) for item in record.get("operands", [])]
    operation = record.get("operation")
    if operation in {"sum", "elapsed"}:
        return sum(operands, Decimal(0))
    if operation == "product":
        return reduce(lambda a, b: a * b, operands, Decimal(1))
    if operation == "multiply_add" and len(operands) == 3:
        return operands[0] * operands[1] + operands[2]
    if operation == "cost" and len(operands) == 3:
        return operands[0] * operands[1] + operands[2]
    if operation == "difference" and len(operands) == 2:
        return operands[0] - operands[1]
    if operation == "maximum" and operands:
        return max(operands)
    raise ValueError("unsupported operation or operand count")


def normalized_domain(domain):
    if not isinstance(domain, dict):
        return {}
    result = dict(domain)
    for canonical, aliases in {
        "min": ("minimum", "lower", "lower_bound"),
        "max": ("maximum", "upper", "upper_bound"),
        "allowed": ("values", "allowed_values"),
        "include_min": ("min_inclusive", "minimum_inclusive"),
        "include_max": ("max_inclusive", "maximum_inclusive"),
    }.items():
        for alias in aliases:
            if canonical not in result and alias in result:
                result[canonical] = result[alias]
    return result


def evaluate_domain(value, raw_domain):
    domain = normalized_domain(raw_domain)
    if value is None:
        return "unknown", "value is missing"
    kind = domain.get("type", "number")
    if kind == "enum":
        allowed = domain.get("allowed", [])
        return ("pass" if value in allowed else "fail"), f"allowed={allowed}"
    if kind != "number":
        return "unknown", "unsupported domain type"
    try:
        observed = decimal_value(value)
        if "min" in domain and "max" in domain and decimal_value(domain["min"]) > decimal_value(domain["max"]):
            return "unknown", "minimum exceeds maximum"
        if "min" in domain:
            boundary = decimal_value(domain["min"])
            if observed < boundary or (observed == boundary and domain.get("include_min") is False):
                return "fail", f"{observed} below/excluded from minimum {boundary}"
        if "max" in domain:
            boundary = decimal_value(domain["max"])
            if observed > boundary or (observed == boundary and domain.get("include_max") is False):
                return "fail", f"{observed} above/excluded from maximum {boundary}"
        if "allowed" in domain:
            allowed = [decimal_value(item) for item in domain["allowed"]]
            if observed not in allowed:
                return "fail", f"{observed} not in finite numeric domain"
        if not any(key in domain for key in ("min", "max", "allowed")):
            return "unknown", "numeric domain has no boundary or allowed set"
        return "pass", "within declared finite domain"
    except (InvalidOperation, ValueError, TypeError):
        return "unknown", "non-numeric value or malformed domain"


def evaluate_parameter(check, case):
    value_pointer = check.get("value_pointer")
    domain_pointer = check.get("domain_pointer")
    if not isinstance(value_pointer, str) or not value_pointer.startswith("/"):
        raise ValueError("value_pointer must be an absolute JSON Pointer into case.json")
    if not isinstance(domain_pointer, str) or not domain_pointer.startswith("/"):
        raise ValueError("domain_pointer must be an absolute JSON Pointer into case.json")
    try:
        value = pointer_target(case, value_pointer)
        domain = pointer_target(case, domain_pointer)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"cannot resolve value/domain pointer ({type(exc).__name__})") from exc
    computed, explanation = evaluate_domain(value, domain)
    return {
        "check_id": check.get("check_id"),
        "plan_version": check.get("plan_version"),
        "parameter": check.get("parameter"),
        "value": value,
        "unit": check.get("unit"),
        "value_pointer": value_pointer,
        "domain_pointer": domain_pointer,
        "domain": domain,
        "reported_status": check.get("reported_status"),
        "computed_status": {"pass": "pass", "fail": "issue", "unknown": "unknown"}[computed],
        "explanation": explanation,
        "evidence_ids": check.get("evidence_ids", []),
    }


def refs_valid(items, identifiers, errors, prefix):
    for item in items:
        refs = item.get("evidence_ids", []) if isinstance(item, dict) else []
        if not refs:
            errors.append(f"{prefix}: item lacks evidence_ids")
        for ref in refs:
            if ref not in identifiers:
                errors.append(f"{prefix}: unknown evidence_id {ref}")


def base_result(case, review=None):
    schemas = contract_schemas(case)
    result = {name: schema_default(schemas.get(name)) for name in contract_fields(case, review)}
    result.update({"case_id": str(case.get("case_id", case.get("id", "unknown"))), "status": "partial",
                   "synthetic_example": bool(case.get("synthetic", False)), "sources": [], "uncertainty": [], "change_records": []})
    return result


def prepare(args):
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case_path = input_dir / "case.json"
    case, missing = load_case(case_path)
    result = base_result(case)
    if not (input_dir / "task.md").is_file():
        missing.append("task.md is missing; output and task constraints need confirmation")
    if not contract_fields(case):
        missing.append("output_contract fields could not be discovered; supply exact contract_fields in the review")
    result["uncertainty"] = missing + ["Awaiting source-grounded resource_review.json"]
    write_json(output_dir / "result.json", result)
    write_json(output_dir / "source_manifest.json", {"synthetic_example": bool(case.get("synthetic", False)), "files": input_manifest(input_dir)})
    template = {
        "contract_fields": contract_fields(case), "contract_results": {}, "completion_claim": "partial",
        "sources": [{"evidence_id": "E1", "path": "case.json", "locator": "/case_id", "quote": "REPLACE"}],
        "plan_reviews": [{"version": version, "overall": "unknown", "conditions": [],
                          "dimensions": {name: {"status": "unknown", "finding": "REPLACE", "evidence_ids": ["E1"]} for name in DIMENSIONS}}
                         for version in discover_versions(case)],
        "resource_matches": [], "calculations": [], "parameter_checks": [], "uncertainty": missing, "change_records": [],
    }
    write_json(work_dir / "resource_review.template.json", template)
    return 0


def render_markdown(result, reviews, resources, calculations):
    lines = ["# Versioned resource and evidence audit", "", f"Case: `{result['case_id']}`  ", f"Run status: **{result['status']}**", "",
             "Feasibility decisions concern the supplied planning scenario, not actual laboratory authorization.", ""]
    if result.get("synthetic_example"):
        lines[1:1] = ["", "**SYNTHETIC EXAMPLE — not a formal case result.**"]
    for review in reviews:
        lines.extend([f"## Plan {review.get('version', 'unknown')}", "", f"Decision: **{review.get('overall', 'unknown')}**", ""])
        for condition in review.get("conditions", []):
            lines.append(f"- Release condition: {condition}")
        lines.extend(["", "| Dimension | Status | Finding | Evidence |", "|---|---|---|---|"])
        for dimension in DIMENSIONS:
            item = review.get("dimensions", {}).get(dimension, {})
            finding = str(item.get("finding", "missing")).replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {dimension} | {item.get('status', 'unknown')} | {finding} | {', '.join(item.get('evidence_ids', []))} |")
        lines.append("")
    lines.extend(["## Resource disposition", "", "| Plan | Requirement | State | Matched resource | Evidence |", "|---|---|---|---|---|"])
    for item in resources:
        lines.append(f"| {item.get('plan_version', '')} | {item.get('requirement', '')} | {item.get('state', 'unknown')} | {item.get('resource_ref', '')} | {', '.join(item.get('evidence_ids', []))} |")
    lines.extend(["", "## Recomputed arithmetic", "", "| Calculation | Plan | Formula | Recomputed | Unit |", "|---|---|---|---|---|"])
    for item in calculations:
        try:
            actual = calculate(item)
            value = format(actual, "f")
        except (ValueError, InvalidOperation):
            value = "INVALID"
        lines.append(f"| {item.get('calculation_id', '')} | {item.get('plan_version', '')} | {item.get('formula', '')} | {value} | {item.get('unit', '')} |")
    lines.extend(["", "## Uncertainty", ""] + [f"- {item}" for item in result.get("uncertainty", [])])
    return "\n".join(lines) + "\n"


def finalize(args):
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    review_path = Path(args.review)
    case_path = input_dir / "case.json"
    case, case_errors = load_case(case_path)
    if not review_path.is_file():
        prepare(args)
        print(f"ERROR: review not found: {review_path}", file=sys.stderr)
        return 1
    try:
        review = read_json(review_path)
    except (json.JSONDecodeError, UnicodeError) as exc:
        prepare(args)
        print(f"ERROR: invalid review JSON: {exc}", file=sys.stderr)
        return 1
    errors, warnings = list(case_errors), []
    sources = review.get("sources", [])
    source_errors, identifiers = verify_sources(sources, input_dir, work_dir)
    errors.extend(source_errors)
    reviews = review.get("plan_reviews", [])
    resources = review.get("resource_matches", [])
    calculations = review.get("calculations", [])
    parameters = review.get("parameter_checks", [])
    versions = discover_versions(case)
    reviewed_versions = [str(item.get("version")) for item in reviews if isinstance(item, dict)]
    if versions and set(versions) != set(reviewed_versions):
        errors.append(f"plan version coverage mismatch: input={versions}, review={reviewed_versions}")
    if not reviews:
        errors.append("plan_reviews is empty")
    for index, item in enumerate(reviews):
        prefix = f"plan_reviews[{index}]"
        if item.get("overall") not in DECISIONS:
            errors.append(f"{prefix}: invalid overall decision")
        if item.get("overall") == "conditional_go" and not item.get("conditions"):
            errors.append(f"{prefix}: conditional_go requires explicit release conditions")
        if item.get("overall") == "conditional_go" and not item.get("owner"):
            errors.append(f"{prefix}: conditional_go requires a responsible owner")
        dimensions = item.get("dimensions", {})
        for dimension in DIMENSIONS:
            check = dimensions.get(dimension)
            if not isinstance(check, dict):
                errors.append(f"{prefix}.{dimension}: missing")
                continue
            if check.get("status") not in {"pass", "issue", "unknown", "not_applicable"}:
                errors.append(f"{prefix}.{dimension}: invalid status")
            if not str(check.get("finding", "")).strip():
                errors.append(f"{prefix}.{dimension}: finding is required")
            refs = check.get("evidence_ids", [])
            if not refs:
                errors.append(f"{prefix}.{dimension}: evidence_ids required, including for absence claims")
            for ref in refs:
                if ref not in identifiers:
                    errors.append(f"{prefix}.{dimension}: unknown evidence_id {ref}")
    for index, item in enumerate(resources):
        state = item.get("state")
        if not item.get("plan_version") or not item.get("requirement"):
            errors.append(f"resource_matches[{index}]: plan_version and requirement are required")
        if state not in STATES:
            errors.append(f"resource_matches[{index}]: invalid state")
        if state in {"available", "outsource"} and not item.get("resource_ref"):
            errors.append(f"resource_matches[{index}]: {state} requires resource_ref")
        if not item.get("basis"):
            errors.append(f"resource_matches[{index}]: basis is required")
    refs_valid(resources, identifiers, errors, "resource_matches")
    recomputed = []
    calculation_ids = set()
    for index, item in enumerate(calculations):
        calculation_id = item.get("calculation_id")
        if not calculation_id or calculation_id in calculation_ids:
            errors.append(f"calculations[{index}]: missing or duplicate calculation_id")
        calculation_ids.add(calculation_id)
        if not item.get("plan_version"):
            errors.append(f"calculations[{index}]: plan_version is required")
        try:
            actual = calculate(item)
            expected = decimal_value(item.get("expected"))
            if actual != expected:
                errors.append(f"calculations[{index}]: expected {expected}, recomputed {actual}")
            recomputed.append({"calculation_id": item.get("calculation_id"), "actual": str(actual), "expected": str(expected), "matches": actual == expected})
        except (ValueError, InvalidOperation, TypeError) as exc:
            errors.append(f"calculations[{index}]: {exc}")
        if not item.get("formula") or not item.get("unit"):
            errors.append(f"calculations[{index}]: formula and unit are required")
    refs_valid(calculations, identifiers, errors, "calculations")
    if not isinstance(parameters, list):
        errors.append("parameter_checks must be an array")
        parameters = []
    if not parameters and any(key in case for key in ("parameter_contract", "parameter_domains", "finite_parameter_domains")):
        errors.append("parameter_checks is empty despite a declared finite parameter domain")
    parameter_results = []
    parameter_ids = set()
    parameter_versions = set()
    for index, item in enumerate(parameters):
        prefix = f"parameter_checks[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        check_id = item.get("check_id")
        if not check_id or check_id in parameter_ids:
            errors.append(f"{prefix}: missing or duplicate check_id")
        parameter_ids.add(check_id)
        for field in ("plan_version", "parameter", "unit"):
            if not str(item.get(field, "")).strip():
                errors.append(f"{prefix}: {field} is required")
        if item.get("reported_status") not in {"pass", "issue", "unknown"}:
            errors.append(f"{prefix}: reported_status must be pass, issue, or unknown")
        try:
            computed = evaluate_parameter(item, case)
            parameter_results.append(computed)
            parameter_versions.add(str(item.get("plan_version")))
            if item.get("reported_status") != computed["computed_status"]:
                errors.append(
                    f"{prefix}: reported {item.get('reported_status')} != "
                    f"computed {computed['computed_status']} ({computed['explanation']})"
                )
            domain = computed["domain"]
            if isinstance(domain, dict) and domain.get("unit") and item.get("unit") != domain.get("unit"):
                errors.append(f"{prefix}: unit {item.get('unit')} != domain unit {domain.get('unit')}")
        except ValueError as exc:
            errors.append(f"{prefix}: {exc}")
    if versions and parameters:
        missing_parameter_versions = set(versions) - parameter_versions
        if missing_parameter_versions:
            errors.append(f"parameter_checks missing plan versions: {sorted(missing_parameter_versions)}")
    refs_valid(parameters, identifiers, errors, "parameter_checks")
    changes = review.get("change_records", [])
    refs_valid(changes, identifiers, errors, "change_records")
    version_order = versions or reviewed_versions
    if len(version_order) >= 2 and len(changes) != len(version_order) - 1:
        errors.append("change_records must contain one record for each adjacent plan-version pair")
    for index, change in enumerate(changes):
        if index < len(version_order) - 1 and (change.get("from"), change.get("to")) != (version_order[index], version_order[index + 1]):
            errors.append(f"change_records[{index}]: broken adjacent version chain")
        for field in ("change", "reason", "impact"):
            if not str(change.get(field, "")).strip():
                errors.append(f"change_records[{index}]: {field} is required")
    required = contract_fields(case, review)
    contract_results = review.get("contract_results", {})
    for name in required:
        if name not in contract_results:
            errors.append(f"contract_results missing original output field: {name}")
    result = base_result(case, review)
    if isinstance(contract_results, dict):
        result.update(contract_results)
    result.update({"case_id": str(case.get("case_id", case.get("id", "unknown"))), "synthetic_example": bool(case.get("synthetic", False)),
                   "sources": sources, "uncertainty": review.get("uncertainty", []), "change_records": changes})
    if errors:
        result["uncertainty"] = list(result["uncertainty"]) + ["Validation failed: " + error for error in errors]
    result["status"] = "complete" if not errors and review.get("completion_claim") == "complete" else "partial"
    if review.get("completion_claim") != "complete":
        warnings.append("reviewer did not claim completion")
    write_json(output_dir / "result.json", result)
    write_json(output_dir / "resource_ledger.json", {"resource_matches": resources, "calculations": calculations, "recomputed": recomputed})
    write_json(output_dir / "parameter_ledger.json", {"parameter_checks": parameter_results})
    write_json(output_dir / "validation.json", {"status": result["status"], "errors": errors, "warnings": warnings,
                                                  "required_dimensions": list(DIMENSIONS), "parameter_checks": len(parameter_results),
                                                  "input_files": input_manifest(input_dir)})
    write_text(output_dir / "review.md", render_markdown(result, reviews, resources, calculations))
    print(json.dumps({"status": result["status"], "errors": len(errors), "warnings": len(warnings), "output": str(output_dir)}, ensure_ascii=False))
    return 1 if errors else 0


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    subcommands = result.add_subparsers(dest="command", required=True)
    for name in ("prepare", "finalize", "run"):
        command = subcommands.add_parser(name)
        command.add_argument("--input", required=True)
        command.add_argument("--work", required=True)
        command.add_argument("--output", required=True)
        command.add_argument("--review", help="Reviewer-authored resource_review.json")
    return result


def main():
    args = parser().parse_args()
    if args.command == "prepare":
        return prepare(args)
    if args.command == "finalize":
        if not args.review:
            print("ERROR: --review is required for finalize", file=sys.stderr)
            return 2
        return finalize(args)
    prepare(args)
    if not args.review:
        print("ERROR: --review is required for run", file=sys.stderr)
        return 2
    return finalize(args)


if __name__ == "__main__":
    sys.exit(main())
