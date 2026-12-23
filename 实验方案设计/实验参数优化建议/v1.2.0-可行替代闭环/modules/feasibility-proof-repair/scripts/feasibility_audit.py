#!/usr/bin/env python3
"""Deterministic, Decimal-exact audit of three versioned candidate plans."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from pathlib import Path, PurePosixPath
import sys

from contract_projection import apply_projection, projection_errors

VERSION = "1.2.0"
AUDIT_NAME = "feasibility_audit.normalized.json"


class AuditFailure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def fail(code, message):
    raise AuditFailure(code, message)


def decimal_text(value):
    return format(value, "f")


def json_value(value):
    if isinstance(value, Decimal):
        return decimal_text(value)
    if isinstance(value, dict):
        return {k: json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_value(v) for v in value]
    return value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(json_value(value), ensure_ascii=False, sort_keys=True,
                      indent=2, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")


def load_json(path, decimals=False):
    kwargs = {"parse_float": Decimal} if decimals else {}
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle, **kwargs)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory(root):
    root = Path(root)
    records = []
    if not root.is_dir():
        return records
    for path in sorted((p for p in root.rglob("*") if p.is_file()),
                       key=lambda p: p.relative_to(root).as_posix()):
        records.append({"path": path.relative_to(root).as_posix(),
                        "sha256": sha256(path), "size_bytes": path.stat().st_size})
    return records


def dec(value, label):
    if isinstance(value, bool) or value is None:
        fail("numeric_type", f"{label} must be a JSON number or decimal string")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception:
        fail("numeric_type", f"{label} is not a valid decimal: {value!r}")
    if not result.is_finite():
        fail("numeric_finite", f"{label} must be finite")
    if len(result.as_tuple().digits) > 100 or abs(result.adjusted()) > 100:
        fail("numeric_size", f"{label} exceeds the documented decimal size bound")
    return result


def nonempty(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return False
    if isinstance(value, (list, dict)) and not value:
        return False
    if isinstance(value, dict):
        return any(nonempty(v) for v in value.values())
    if isinstance(value, list):
        return any(nonempty(v) for v in value)
    return True


def expected_shape(descriptor):
    if isinstance(descriptor, list):
        return "array"
    if isinstance(descriptor, dict):
        kind = descriptor.get("shape", descriptor.get("type"))
        if kind:
            return kind
        return "object"
    if isinstance(descriptor, str) and descriptor in {
            "object", "array", "string", "number", "integer", "boolean"}:
        return descriptor
    return "string"


def empty_shape(descriptor):
    kind = expected_shape(descriptor)
    if isinstance(descriptor, dict) and "default" in descriptor:
        return descriptor["default"]
    return {"object": {}, "array": [], "string": "", "number": None,
            "integer": None, "boolean": None}.get(kind, {})


def contract_descriptors(case):
    contract = case.get("output_contract", {})
    if isinstance(contract, dict):
        for container_key in ("fields", "properties", "outputs"):
            if isinstance(contract.get(container_key), dict):
                return contract[container_key]
        for list_key in ("required_fields", "required"):
            if isinstance(contract.get(list_key), list):
                return {name: "string" for name in contract[list_key] if isinstance(name, str)}
        return {name: descriptor for name, descriptor in contract.items()
                if name not in {"title", "description", "$schema", "additionalProperties"}}
    if isinstance(contract, list):
        result = {}
        for item in contract:
            if isinstance(item, str):
                result[item] = "string"
            elif isinstance(item, dict) and isinstance(item.get("name", item.get("key")), str):
                result[item.get("name", item.get("key"))] = item
        return result
    fail("output_contract", "output_contract must be an object or a list of named fields")


def merged_contract(case, audit):
    descriptors = contract_descriptors(case)
    fallback = audit.get("contract_fields", {}) if isinstance(audit, dict) else {}
    authored = audit.get("contract_results", {}) if isinstance(audit, dict) else {}
    if not isinstance(fallback, dict) or not isinstance(authored, dict):
        fail("contract_mapping", "contract_fields and contract_results must be objects")
    unknown = (set(fallback) | set(authored)) - set(descriptors)
    if unknown:
        fail("contract_unknown", f"Unknown output_contract fields: {sorted(unknown)}")
    values = {}
    origins = {}
    for name, descriptor in descriptors.items():
        if name in authored:
            values[name] = authored[name]
            origins[name] = "contract_results"
        elif name in fallback:
            values[name] = fallback[name]
            origins[name] = "contract_fields_fallback"
        else:
            values[name] = empty_shape(descriptor)
            origins[name] = "empty_shape_fallback"
    return descriptors, values, origins


def shape_ok(value, kind):
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind in ("number", "integer"):
        if isinstance(value, bool):
            return False
        try:
            number = dec(value, "contract number")
        except AuditFailure:
            return False
        return kind == "number" or number == number.to_integral_value()
    return True


def initial_result(case=None, descriptors=None, values=None, origins=None):
    case = case or {}
    descriptors = descriptors or contract_descriptors(case) if case else {}
    values = values or {name: empty_shape(desc) for name, desc in descriptors.items()}
    result = {"case_id": case.get("case_id"), "status": "partial",
              "synthetic": bool(case.get("synthetic", False)),
              "sources": {"input_inventory": [], "evidence_anchors": []},
              "uncertainty": ["Audit has not been finalized; values are not certified."],
              "change_records": [{"stage": "prepare", "action": "partial_result_written"}],
              "selected_plan": None, "output_contract": case.get("output_contract", {}),
              "contract_field_origins": origins or {}}
    for name, value in values.items():
        result[name] = value
    return result


def resolve_citation_file(name, input_dir, work):
    if not isinstance(name, str) or not name:
        fail("citation_path", "Citation file must be a nonempty relative path string")
    pure = PurePosixPath(name)
    if pure.is_absolute() or ".." in pure.parts:
        fail("citation_path", f"Unsafe citation path: {name!r}")
    candidates = [Path(input_dir).joinpath(*pure.parts), Path(work).joinpath(*pure.parts)]
    for candidate in candidates:
        if candidate.is_file():
            # Relative paths are checked again after symlink resolution.
            resolved = candidate.resolve()
            root = (Path(input_dir) if candidate == candidates[0] else Path(work)).resolve()
            if root != resolved and root not in resolved.parents:
                fail("citation_path", f"Citation resolves outside input/work: {name}")
            return candidate
    fail("citation_missing", f"Citation file not found under input/work: {name}")


def pointer_get(document, pointer):
    if pointer == "":
        return document
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        fail("citation_pointer", f"Invalid JSON Pointer: {pointer!r}")
    current = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            try:
                current = current[int(token)]
            except (ValueError, IndexError):
                fail("citation_pointer", f"JSON Pointer does not resolve: {pointer}")
        elif isinstance(current, dict) and token in current:
            current = current[token]
        else:
            fail("citation_pointer", f"JSON Pointer does not resolve: {pointer}")
    return current


def canonical(value):
    return json.dumps(json_value(value), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def validate_citations(audit, input_dir, work):
    citations = audit.get("citations")
    if not isinstance(citations, list) or not citations:
        fail("citations_required", "citations must be a nonempty array")
    known = set()
    sources = []
    for index, cite in enumerate(citations):
        if not isinstance(cite, dict) or not isinstance(cite.get("id"), str):
            fail("citation_schema", f"citations[{index}] needs a string id")
        cid = cite["id"]
        if cid in known:
            fail("duplicate_id", f"Duplicate citation id: {cid}")
        known.add(cid)
        target = resolve_citation_file(cite.get("file", ""), input_dir, work)
        has_pointer = "pointer" in cite
        has_lines = "lines" in cite
        if has_pointer == has_lines or not isinstance(cite.get("verbatim"), str):
            fail("citation_locator", f"{cid}: specify exactly one of pointer/lines and verbatim")
        if has_pointer:
            document = load_json(target, decimals=True)
            actual = pointer_get(document, cite["pointer"])
            expected = actual if isinstance(actual, str) else canonical(actual)
        else:
            lines = cite["lines"]
            import re
            match = re.fullmatch(r"L([1-9][0-9]*)-L([1-9][0-9]*)", lines)
            if not match:
                fail("citation_lines", f"{cid}: lines must use Lx-Ly")
            start, end = map(int, match.groups())
            raw_lines = target.read_text(encoding="utf-8").splitlines()
            if end < start or end > len(raw_lines):
                fail("citation_lines", f"{cid}: line range outside file")
            expected = "\n".join(raw_lines[start - 1:end])
        if cite["verbatim"] != expected:
            fail("citation_verbatim", f"{cid}: verbatim does not match {cite['file']}")
        source = dict(cite)
        source["checked"] = True
        sources.append(source)

    def walk(value, path="$" ):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ("evidence", "citation_ids"):
                    if not isinstance(child, list) or not all(isinstance(x, str) for x in child):
                        fail("evidence_schema", f"{path}.{key} must be an array of citation ids")
                    unknown = set(child) - known
                    if unknown:
                        fail("evidence_unknown", f"{path}.{key} has unknown citations: {sorted(unknown)}")
                walk(child, f"{path}.{key}")
        elif isinstance(value, list):
            for i, child in enumerate(value):
                walk(child, f"{path}[{i}]")
    walk(audit)
    return sources


def require_evidence(value, label):
    if not isinstance(value.get("evidence"), list) or not value["evidence"]:
        fail("evidence_required", f"{label} requires at least one evidence citation")


def unique_objects(values, label):
    if not isinstance(values, list):
        fail("schema", f"{label} must be an array")
    seen = set()
    for i, value in enumerate(values):
        if not isinstance(value, dict) or not isinstance(value.get("id"), str) or not value["id"]:
            fail("schema", f"{label}[{i}] requires a nonempty string id")
        if value["id"] in seen:
            fail("duplicate_id", f"Duplicate {label} id: {value['id']}")
        seen.add(value["id"])
    return seen


def parameter_equal(domain, left, right):
    if domain["kind"] == "numeric":
        return dec(left, domain["id"]) == dec(right, domain["id"])
    return isinstance(left, str) and isinstance(right, str) and left == right


def validate_and_normalize(audit, case):
    if not isinstance(audit, dict) or audit.get("schema_version") != "1.0":
        fail("schema_version", "Normalized audit schema_version must be '1.0'")
    if audit.get("case_id") != case.get("case_id"):
        fail("case_id", "Normalized audit case_id does not match case.json")
    if not isinstance(case.get("case_id"), str) or not case["case_id"]:
        fail("case_id", "case.json requires a nonempty string case_id")
    for key in ("uncertainty", "change_records"):
        if not isinstance(audit.get(key, []), list):
            fail("schema", f"{key} must be an array")
    if "emit_repairs" in audit and not isinstance(audit["emit_repairs"], bool):
        fail("schema", "emit_repairs must be boolean")
    if bool(audit.get("synthetic", False)) != bool(case.get("synthetic", False)):
        fail("synthetic_flag", "Audit and case synthetic flags must match")
    if audit.get("review_status") not in {"complete", "missing_material", "cannot_judge"}:
        fail("review_status", "review_status must be complete, missing_material, or cannot_judge")
    if audit["review_status"] != "complete":
        if (audit.get("selected_plan") is not None or
                not isinstance(audit.get("limitations"), list) or not nonempty(audit.get("limitations"))):
            fail("incomplete_review", "Non-complete review needs a limitations array and null selected_plan")
        return None

    domains = audit.get("domains")
    unique_objects(domains, "domains")
    if not domains:
        fail("domains_required", "At least one domain is required")
    domain_map = {}
    for domain in domains:
        require_evidence(domain, f"domain {domain['id']}")
        if not isinstance(domain.get("unit"), str) or not domain["unit"]:
            fail("unit", f"domain {domain['id']} requires a unit (use '1' for dimensionless)")
        kind = domain.get("kind")
        if kind not in ("numeric", "enum"):
            fail("domain_kind", f"domain {domain['id']} kind must be numeric or enum")
        normalized = dict(domain)
        if kind == "enum":
            allowed = domain.get("allowed")
            if not isinstance(allowed, list) or not allowed or not all(isinstance(x, str) for x in allowed):
                fail("domain_allowed", f"enum {domain['id']} needs nonempty string allowed values")
            if len({canonical(x) for x in allowed}) != len(allowed):
                fail("domain_allowed", f"enum {domain['id']} has duplicate allowed values")
            if any(k in domain for k in ("min", "max", "step", "origin")):
                fail("domain_allowed", f"enum {domain['id']} cannot have numeric bounds/step/origin")
        else:
            allowed = domain.get("allowed")
            has_range = "min" in domain or "max" in domain
            if not has_range and not allowed:
                fail("domain_finite", f"numeric {domain['id']} needs min/max or finite allowed")
            if has_range and not ("min" in domain and "max" in domain):
                fail("domain_finite", f"numeric {domain['id']} needs both finite min and max")
            if allowed is not None:
                if not isinstance(allowed, list) or not allowed:
                    fail("domain_allowed", f"numeric {domain['id']} allowed must be nonempty")
                normalized["allowed"] = [dec(x, f"{domain['id']}.allowed") for x in allowed]
                if len(set(normalized["allowed"])) != len(normalized["allowed"]):
                    fail("domain_allowed", f"numeric {domain['id']} has duplicate allowed values")
            if has_range:
                normalized["min"] = dec(domain["min"], f"{domain['id']}.min")
                normalized["max"] = dec(domain["max"], f"{domain['id']}.max")
                if normalized["min"] > normalized["max"]:
                    fail("domain_bounds", f"numeric {domain['id']} min exceeds max")
                for key in ("min_inclusive", "max_inclusive"):
                    if key in domain and not isinstance(domain[key], bool):
                        fail("domain_inclusive", f"{domain['id']}.{key} must be boolean")
            if "step" in domain:
                normalized["step"] = dec(domain["step"], f"{domain['id']}.step")
                if normalized["step"] <= 0:
                    fail("domain_step", f"{domain['id']}.step must be positive")
                normalized["origin"] = dec(domain.get("origin", 0), f"{domain['id']}.origin")
            elif "origin" in domain:
                fail("domain_step", f"{domain['id']}.origin requires step")
        domain_map[domain["id"]] = normalized

    plans = audit.get("plans")
    unique_objects(plans, "plans")
    if len(plans) != 3:
        fail("plan_count", "Exactly three versioned candidate plans are required")
    plan_map = {}
    versions = set()
    for plan in plans:
        require_evidence(plan, f"plan {plan['id']}")
        if plan.get("version") is None or canonical(plan["version"]) in versions:
            fail("duplicate_id", f"Missing or duplicate plan version on {plan['id']}")
        versions.add(canonical(plan["version"]))
        params, units = plan.get("parameters"), plan.get("parameter_units")
        if not isinstance(params, dict) or set(params) != set(domain_map):
            fail("parameters", f"plan {plan['id']} parameters must exactly match domain ids")
        if not isinstance(units, dict) or set(units) != set(domain_map):
            fail("unit", f"plan {plan['id']} parameter_units must exactly match domain ids")
        for pid, domain in domain_map.items():
            if units[pid] != domain["unit"]:
                fail("unit", f"plan {plan['id']} unit mismatch for {pid}")
            if domain["kind"] == "numeric":
                dec(params[pid], f"plan {plan['id']}.{pid}")
            elif not isinstance(params[pid], str):
                fail("enum_value", f"plan {plan['id']}.{pid} must be a string")
        unknowns = plan.get("unknowns", [])
        if not isinstance(unknowns, list) or not all(nonempty(x) for x in unknowns):
            fail("unknowns", f"plan {plan['id']}.unknowns must contain nonempty reasons")
        plan_map[plan["id"]] = plan

    constraints = audit.get("linear_constraints")
    unique_objects(constraints, "linear_constraints")
    for constraint in constraints:
        require_evidence(constraint, f"constraint {constraint['id']}")
        coeffs, terms = constraint.get("coefficients"), constraint.get("term_units")
        if not isinstance(coeffs, dict) or not coeffs or set(coeffs) - set(domain_map):
            fail("constraint_parameters", f"constraint {constraint['id']} has empty/unknown coefficients")
        if not isinstance(terms, dict) or set(terms) != set(coeffs):
            fail("unit", f"constraint {constraint['id']} term_units must match coefficient ids")
        if constraint.get("sense") not in ("<=", ">=", "=="):
            fail("constraint_sense", f"constraint {constraint['id']} has invalid sense")
        unit = constraint.get("unit")
        if not isinstance(unit, str) or not unit or any(terms[p] != unit for p in coeffs):
            fail("unit", f"constraint {constraint['id']} term units must all equal its unit")
        for pid in coeffs:
            if domain_map[pid]["kind"] != "numeric":
                fail("constraint_parameters", f"constraint {constraint['id']} uses enum {pid}")
            dec(coeffs[pid], f"constraint {constraint['id']}.{pid}")
        dec(constraint.get("rhs"), f"constraint {constraint['id']}.rhs")

    resources = audit.get("resources")
    unique_objects(resources, "resources")
    if not resources:
        fail("resources_required", "At least one resource is required")
    resource_map = {}
    currencies = set()
    for resource in resources:
        require_evidence(resource, f"resource {resource['id']}")
        if not isinstance(resource.get("unit"), str) or not resource["unit"]:
            fail("unit", f"resource {resource['id']} requires a unit")
        for key in ("unit_cost", "setup_cost", "minutes_per_unit"):
            if dec(resource.get(key), f"resource {resource['id']}.{key}") < 0:
                fail("resource_negative", f"resource {resource['id']}.{key} cannot be negative")
        if not isinstance(resource.get("currency"), str) or not resource["currency"]:
            fail("currency", f"resource {resource['id']} requires currency")
        currencies.add(resource["currency"])
        resource_map[resource["id"]] = resource
    for plan in plans:
        quantities = plan.get("resource_quantities")
        if not isinstance(quantities, dict) or set(quantities) != set(resource_map):
            fail("resource_quantities", f"plan {plan['id']} quantities must exactly match resource ids")
        for rid, quantity in quantities.items():
            if dec(quantity, f"plan {plan['id']}.{rid}") < 0:
                fail("resource_negative", f"plan {plan['id']}.{rid} cannot be negative")
        if dec(plan.get("fixed_minutes", 0), f"plan {plan['id']}.fixed_minutes") < 0:
            fail("resource_negative", f"plan {plan['id']}.fixed_minutes cannot be negative")

    budgets = audit.get("budgets")
    if not isinstance(budgets, dict):
        fail("budgets", "budgets must be an object")
    require_evidence(budgets, "budgets")
    if budgets.get("currency") not in currencies or len(currencies) != 1:
        fail("currency", "Budget currency must match the single resource currency")
    for key in ("total_cost", "total_minutes"):
        if dec(budgets.get(key), f"budgets.{key}") < 0:
            fail("budget_negative", f"budgets.{key} cannot be negative")
    quantities = budgets.get("quantities", {})
    if not isinstance(quantities, dict) or set(quantities) - set(resource_map):
        fail("budget_parameters", "budgets.quantities has unknown resource ids")
    for rid, value in quantities.items():
        if dec(value, f"budgets.quantities.{rid}") < 0:
            fail("budget_negative", f"budget {rid} cannot be negative")

    selected = audit.get("selected_plan")
    if selected is not None and not isinstance(selected, str):
        fail("selected_plan", "selected_plan must be null or a plan id string")
    if selected is not None and selected not in plan_map:
        fail("selected_plan", "selected_plan must be null or a declared plan id")
    changes = audit.get("version_changes")
    if not isinstance(changes, list) or not changes:
        fail("version_changes", "version_changes must be a nonempty array")
    for change in changes:
        if not isinstance(change, dict):
            fail("version_changes", "Each version change must be an object")
        require_evidence(change, "version change")
        source, target = change.get("from_plan"), change.get("to_plan")
        if not isinstance(source, str) or not isinstance(target, str):
            fail("version_changes", "Version change endpoints must be plan id strings")
        if source not in plan_map or target not in plan_map or source == target:
            fail("version_changes", "Version change endpoints must be distinct declared plans")
        declared = change.get("parameter_changes")
        if not isinstance(declared, dict):
            fail("version_changes", "parameter_changes must be an object")
        actual = {pid for pid in domain_map
                  if not parameter_equal(domain_map[pid], plan_map[source]["parameters"][pid],
                                         plan_map[target]["parameters"][pid])}
        if set(declared) != actual:
            fail("version_changes", f"{source}->{target} declared changes do not equal computed changed ids")
        for pid, value in declared.items():
            if not parameter_equal(domain_map[pid], value, plan_map[target]["parameters"][pid]):
                fail("version_changes", f"{source}->{target} has wrong target value for {pid}")
    return {"domains": domain_map, "plans": plans, "plan_map": plan_map,
            "constraints": constraints, "resources": resource_map, "budgets": budgets}


def scalar_check(domain, raw):
    pid = domain["id"]
    if domain["kind"] == "enum":
        passed = raw in domain["allowed"]
        return {"parameter_id": pid, "value": raw, "unit": domain["unit"],
                "status": "pass" if passed else "fail",
                "reason": "allowed value" if passed else "not in finite allowed set"}
    value = dec(raw, pid)
    reasons = []
    if "min" in domain:
        inclusive = domain.get("min_inclusive", True)
        if value < domain["min"] or (value == domain["min"] and not inclusive):
            reasons.append(f"below {'inclusive' if inclusive else 'exclusive'} minimum {decimal_text(domain['min'])}")
    if "max" in domain:
        inclusive = domain.get("max_inclusive", True)
        if value > domain["max"] or (value == domain["max"] and not inclusive):
            reasons.append(f"above {'inclusive' if inclusive else 'exclusive'} maximum {decimal_text(domain['max'])}")
    if "allowed" in domain and value not in domain["allowed"]:
        reasons.append("not in finite numeric allowed set")
    if "step" in domain:
        if (value - domain["origin"]) % domain["step"] != 0:
            reasons.append(f"off step {decimal_text(domain['step'])} from origin {decimal_text(domain['origin'])}")
    return {"parameter_id": pid, "value": decimal_text(value), "unit": domain["unit"],
            "status": "pass" if not reasons else "fail",
            "reason": "within certified scalar domain" if not reasons else "; ".join(reasons)}


def in_domain(domain, value):
    return scalar_check(domain, decimal_text(value))["status"] == "pass"


def nearest_repair(domain, raw):
    value = dec(raw, domain["id"])
    if "step" not in domain and "allowed" not in domain:
        open_lower = ("min" in domain and not domain.get("min_inclusive", True) and value <= domain["min"])
        open_upper = ("max" in domain and not domain.get("max_inclusive", True) and value >= domain["max"])
        if open_lower or open_upper:
            return {"status": "unavailable",
                    "reason": "no attained nearest point exists beyond an open continuous boundary"}
    candidates = set(domain.get("allowed", []))
    if "step" in domain:
        step, origin = domain["step"], domain["origin"]
        quotient = (value - origin) / step
        indices = {int(quotient.to_integral_value(rounding=ROUND_FLOOR)),
                   int(quotient.to_integral_value(rounding=ROUND_CEILING))}
        for bound in ("min", "max"):
            if bound in domain:
                q = (domain[bound] - origin) / step
                indices.add(int(q.to_integral_value(rounding=ROUND_FLOOR)))
                indices.add(int(q.to_integral_value(rounding=ROUND_CEILING)))
        candidates.update(origin + index * step for index in indices)
    else:
        candidates.update(domain[k] for k in ("min", "max") if k in domain)
    valid = sorted((candidate for candidate in candidates if in_domain(domain, candidate)),
                   key=lambda x: (abs(x - value), x))
    if not valid:
        return {"status": "unavailable", "reason": "no exact nearest point exists in the declared domain"}
    nearest = valid[0]
    return {"status": "proposed_not_adopted", "parameter_id": domain["id"],
            "current_value": decimal_text(value), "proposed_value": decimal_text(nearest),
            "distance": decimal_text(abs(nearest - value)), "unit": domain["unit"],
            "scalar_domain_certified": True, "cross_constraint_recheck": "required_separately"}


def compare(lhs, sense, rhs):
    return {"<=": lhs <= rhs, ">=": lhs >= rhs, "==": lhs == rhs}[sense]


def constraint_eval(constraints, parameters):
    results = []
    for constraint in constraints:
        lhs = Decimal(0)
        for pid, raw_coefficient in constraint["coefficients"].items():
            lhs += dec(parameters[pid], pid) * dec(raw_coefficient, "coefficient")
        rhs = dec(constraint["rhs"], "rhs")
        passed = compare(lhs, constraint["sense"], rhs)
        difference = lhs - rhs
        results.append({"constraint_id": constraint["id"], "lhs": decimal_text(lhs),
                        "sense": constraint["sense"], "rhs": decimal_text(rhs),
                        "unit": constraint["unit"], "status": "pass" if passed else "fail",
                        "signed_lhs_minus_rhs": decimal_text(difference),
                        "reason": "linear constraint satisfied" if passed else "linear constraint violated"})
    return results


def evaluate(audit, normalized):
    domains = normalized["domains"]
    resources = normalized["resources"]
    budgets = normalized["budgets"]
    evaluations, repairs = [], []
    for plan in normalized["plans"]:
        scalars = [scalar_check(domains[pid], plan["parameters"][pid]) for pid in domains]
        linear = constraint_eval(normalized["constraints"], plan["parameters"])
        quantities = plan["resource_quantities"]
        cost = Decimal(0)
        minutes = dec(plan.get("fixed_minutes", 0), "fixed_minutes")
        resource_rows = []
        for rid, resource in resources.items():
            quantity = dec(quantities[rid], rid)
            unit_cost = dec(resource["unit_cost"], "unit_cost")
            setup = dec(resource["setup_cost"], "setup_cost") if quantity > 0 else Decimal(0)
            resource_minutes = quantity * dec(resource["minutes_per_unit"], "minutes_per_unit")
            extended = quantity * unit_cost + setup
            cost += extended
            minutes += resource_minutes
            resource_rows.append({"resource_id": rid, "quantity": decimal_text(quantity),
                                  "unit": resource["unit"], "unit_cost": decimal_text(unit_cost),
                                  "applied_setup_cost": decimal_text(setup),
                                  "extended_cost": decimal_text(extended),
                                  "minutes": decimal_text(resource_minutes)})
        budget_checks = [
            {"budget_id": "total_cost", "actual": decimal_text(cost),
             "limit": decimal_text(dec(budgets["total_cost"], "total_cost")),
             "unit": budgets["currency"],
             "status": "pass" if cost <= dec(budgets["total_cost"], "total_cost") else "fail"},
            {"budget_id": "total_minutes", "actual": decimal_text(minutes),
             "limit": decimal_text(dec(budgets["total_minutes"], "total_minutes")),
             "unit": "min", "status": "pass" if minutes <= dec(budgets["total_minutes"], "total_minutes") else "fail"}]
        for rid, limit in budgets.get("quantities", {}).items():
            actual = dec(quantities[rid], rid)
            budget_checks.append({"budget_id": f"quantity:{rid}", "actual": decimal_text(actual),
                                  "limit": decimal_text(dec(limit, rid)), "unit": resources[rid]["unit"],
                                  "status": "pass" if actual <= dec(limit, rid) else "fail"})
        reasons = [f"scalar:{row['parameter_id']}:{row['reason']}" for row in scalars if row["status"] == "fail"]
        reasons += [f"linear:{row['constraint_id']}:{row['lhs']}{row['sense']}{row['rhs']} {row['unit']}"
                    for row in linear if row["status"] == "fail"]
        reasons += [f"budget:{row['budget_id']}:{row['actual']}>{row['limit']} {row['unit']}"
                    for row in budget_checks if row["status"] == "fail"]
        unknowns = plan.get("unknowns", [])
        state = "infeasible" if reasons else ("unknown" if unknowns else "feasible")
        if state == "feasible":
            reasons = ["all scalar domains, linear constraints, and resource budgets pass"]
        elif state == "unknown":
            reasons = [f"unknown:{canonical(item)}" for item in unknowns]
        evaluation = {"plan_id": plan["id"], "version": plan["version"], "state": state,
                      "reasons": reasons, "unknowns": unknowns, "scalar_checks": scalars,
                      "linear_checks": linear, "resource_breakdown": resource_rows,
                      "total_cost": decimal_text(cost), "currency": budgets["currency"],
                      "total_minutes": decimal_text(minutes), "budget_checks": budget_checks}
        evaluations.append(evaluation)
        if audit.get("emit_repairs", True):
            for check in scalars:
                if check["status"] != "fail" or domains[check["parameter_id"]]["kind"] != "numeric":
                    continue
                repair = nearest_repair(domains[check["parameter_id"]], plan["parameters"][check["parameter_id"]])
                repair["plan_id"] = plan["id"]
                if repair["status"] == "proposed_not_adopted":
                    changed = dict(plan["parameters"])
                    changed[check["parameter_id"]] = repair["proposed_value"]
                    recheck = constraint_eval(normalized["constraints"], changed)
                    repair["cross_constraint_recheck"] = {
                        "state": "feasible" if all(x["status"] == "pass" for x in recheck) else "infeasible",
                        "checks": recheck,
                        "note": "single-parameter what-if only; not adopted and not a new selected plan"}
                repairs.append(repair)
    return evaluations, repairs


def comparisons(audit, normalized, evaluations):
    states = {row["plan_id"]: row for row in evaluations}
    output = []
    for change in audit["version_changes"]:
        source, target = change["from_plan"], change["to_plan"]
        p = normalized["plan_map"][source]["parameters"]
        q = normalized["plan_map"][target]["parameters"]
        diffs = {pid: {"from": p[pid], "to": q[pid],
                       "unit": normalized["domains"][pid]["unit"]}
                 for pid in normalized["domains"]
                 if not parameter_equal(normalized["domains"][pid], p[pid], q[pid])}
        output.append({"from_plan": source, "to_plan": target,
                       "from_state": states[source]["state"], "to_state": states[target]["state"],
                       "computed_parameter_changes": diffs,
                       "declared_parameter_changes_match": True,
                       "cost_change": decimal_text(dec(states[target]["total_cost"], "cost") - dec(states[source]["total_cost"], "cost")),
                       "minutes_change": decimal_text(dec(states[target]["total_minutes"], "minutes") - dec(states[source]["total_minutes"], "minutes")),
                       "reason": change.get("reason", "")})
    return output


def resolve_selection(requested, normalized, evaluations):
    """Reject a bad request without discarding other complete feasibility results.

    The source plan array is required to be oldest-to-newest. A fallback is the
    latest feasible declared version, never a repair or a response-optimum claim.
    """
    states = {row["plan_id"]: row["state"] for row in evaluations}
    feasible_ids = [plan["id"] for plan in normalized["plans"]
                    if states[plan["id"]] == "feasible"]
    fallback = requested is None or states.get(requested) != "feasible"
    if not fallback:
        selected = requested
        basis = "requested_plan_is_feasible"
    elif feasible_ids:
        selected = feasible_ids[-1]
        basis = ("sole_feasible_declared_plan" if len(feasible_ids) == 1
                 else "latest_feasible_declared_version_after_request_rejection")
    else:
        selected = None
        basis = "no_feasible_declared_plan"
    if requested is None:
        disposition = "not_requested"
    elif states[requested] == "feasible":
        disposition = "accepted"
    else:
        disposition = f"rejected_{states[requested]}"
    return {
        "requested_selected_plan": requested,
        "requested_selection_disposition": disposition,
        "selected_plan": selected,
        "selection_basis": basis,
        "fallback_applied": bool(fallback and selected is not None),
        "feasible_plan_ids": feasible_ids,
        "no_feasible_declared_candidate": not feasible_ids,
        "selection_scope": ("Constraint-feasible recommendation among the three declared versions only; "
                            "not measured-response superiority, global optimality, execution, or safety approval."),
    }


def markdown_report(case, evaluations, repairs, comparison, selected, validation_errors, selection):
    lines = ["# SYNTHETIC feasibility certificate report" if case.get("synthetic") else "# Feasibility certificate report",
             "", f"Case: `{case.get('case_id')}`", "",
             "This is an exact constraint audit, not a sequential surrogate optimizer. Repairs are proposals only and are never adopted automatically.", ""]
    if validation_errors:
        lines += ["**VALIDATION FAILED; no plan selection is certified.**", ""]
    if all(row["state"] == "infeasible" for row in evaluations):
        lines += ["All declared candidates are infeasible. This is a scientific no-feasible-candidate result, not an execution failure.", ""]
    if selection["fallback_applied"]:
        lines += [f"Requested selection `{selection['requested_selected_plan']}` was not certified ({selection['requested_selection_disposition']}); "
                  f"the complete audit instead recommends `{selected}` by {selection['selection_basis']}. "
                  "This fallback does not assert response superiority.", ""]
    lines += ["| Plan | Version | State | Exact cost | Exact minutes | Reasons |", "|---|---:|---|---:|---:|---|"]
    for row in evaluations:
        reasons = "<br>".join(row["reasons"]).replace("|", "\\|")
        lines.append(f"| {row['plan_id']} | {row['version']} | {row['state']} | {row['total_cost']} {row['currency']} | {row['total_minutes']} min | {reasons} |")
    lines += ["", f"Certified selected_plan: `{selected}`" if selected else "Certified selected_plan: `null`",
              f"Selection basis: `{selection['selection_basis']}`.", "", "## Linear constraints", ""]
    for row in evaluations:
        lines.append(f"### {row['plan_id']}")
        for check in row["linear_checks"]:
            lines.append(f"- `{check['constraint_id']}`: {check['lhs']} {check['sense']} {check['rhs']} {check['unit']} — **{check['status']}**.")
        lines.append("")
    lines += ["## Version comparison", ""]
    for change in comparison:
        lines.append(f"- `{change['from_plan']}` → `{change['to_plan']}`: {change['from_state']} → {change['to_state']}; cost change {change['cost_change']}; minutes change {change['minutes_change']}. {change['reason']}")
    lines += ["", "## Proposed scalar repairs (not adopted)", ""]
    if not repairs:
        lines.append("No numeric scalar repairs were needed or requested.")
    for repair in repairs:
        if repair["status"] == "proposed_not_adopted":
            cross = repair["cross_constraint_recheck"]["state"]
            lines.append(f"- `{repair['plan_id']}` / `{repair['parameter_id']}`: {repair['current_value']} → **proposed** {repair['proposed_value']} {repair['unit']}; distance {repair['distance']}; scalar certificate pass; separate cross-constraint recheck: **{cross}**.")
        else:
            lines.append(f"- `{repair['plan_id']}`: repair unavailable: {repair['reason']}")
    lines += ["", "Human confirmation remains required for source provenance, equipment availability, controls, response measurement definitions, safety/ethics, and any proposed repair.", ""]
    return "\n".join(lines)


def write_csv(path, case, evaluations, repairs):
    repair_map = {(r["plan_id"], r.get("parameter_id")): r for r in repairs}
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["synthetic", "case_id", "plan_id", "version", "parameter_id", "unit",
                         "declared_value", "scalar_status", "reason", "proposed_repair",
                         "repair_distance", "repair_scalar_certified", "separate_cross_recheck"])
        for plan in evaluations:
            for check in plan["scalar_checks"]:
                repair = repair_map.get((plan["plan_id"], check["parameter_id"]), {})
                cross = repair.get("cross_constraint_recheck", {})
                writer.writerow([str(bool(case.get("synthetic"))).lower(), case.get("case_id"),
                                 plan["plan_id"], plan["version"], check["parameter_id"], check["unit"],
                                 check["value"], check["status"], check["reason"],
                                 repair.get("proposed_value", ""), repair.get("distance", ""),
                                 repair.get("scalar_domain_certified", ""),
                                 cross.get("state", "") if isinstance(cross, dict) else ""])


def output_hashes(output):
    root = Path(output)
    return [{"path": p.name, "sha256": sha256(p)} for p in sorted(root.iterdir(), key=lambda x: x.name)
            if p.is_file() and p.name != "run_manifest.json"]


def prepare(args):
    input_dir, work, output = Path(args.input), Path(args.work), Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    audit_path = Path(args.audit) if args.audit else work / AUDIT_NAME
    write_json(output / "result.json", {"case_id": None, "status": "partial", "synthetic": False,
               "sources": {"input_inventory": []}, "uncertainty": ["Input reading is incomplete."],
               "change_records": [{"stage": "prepare", "action": "early_partial_written"}],
               "selected_plan": None})
    required = [input_dir / "case.json", input_dir / "task.md"]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        result = {"case_id": None, "status": "missing_material", "synthetic": False,
                  "sources": {"input_inventory": inventory(input_dir)},
                  "uncertainty": [f"Missing required input: {Path(path).name}" for path in missing],
                  "change_records": [{"stage": "prepare", "action": "input_check_failed"}],
                  "selected_plan": None}
        write_json(output / "result.json", result)
        write_json(output / "validation.json", {"valid": False, "status": "missing_material",
                   "errors": [{"code": "missing_input", "message": f"Missing {path}"} for path in missing]})
        return 2
    case = load_json(input_dir / "case.json", decimals=True)
    (input_dir / "task.md").read_text(encoding="utf-8")
    descriptors = contract_descriptors(case)
    existing_audit = None
    if audit_path.is_file():
        try:
            existing_audit = load_json(audit_path, decimals=True)
        except Exception:
            existing_audit = None
    if existing_audit is not None:
        try:
            descriptors, values, origins = merged_contract(case, existing_audit)
        except AuditFailure:
            values = {name: empty_shape(desc) for name, desc in descriptors.items()}
            origins = {}
    else:
        values = {name: empty_shape(desc) for name, desc in descriptors.items()}
        origins = {}
    result = initial_result(case, descriptors, values, origins)
    result["sources"]["input_inventory"] = inventory(input_dir)
    write_json(output / "result.json", result)
    if existing_audit is None:
        template = {"schema_version": "1.0", "case_id": case.get("case_id"),
                    "synthetic": bool(case.get("synthetic", False)), "review_status": "cannot_judge",
                    "limitations": ["Normalized evidence and exact values have not been authored yet."],
                    "citations": [], "domains": [], "plans": [], "linear_constraints": [],
                    "resources": [], "budgets": {}, "selected_plan": None,
                    "version_changes": [], "emit_repairs": True,
                    "uncertainty": [], "change_records": [],
                    "contract_fields": {name: empty_shape(desc) for name, desc in descriptors.items()},
                    "contract_results": {}}
        write_json(audit_path, template)
    write_json(work / "prepare_state.json", {"case_id": case.get("case_id"),
               "input_inventory": result["sources"]["input_inventory"],
               "audit_path": str(audit_path), "script_version": VERSION})
    print(f"Prepared partial result and normalized audit path: {audit_path}")
    return 0


def finalize(args):
    input_dir, work, output = Path(args.input), Path(args.work), Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    audit_path = Path(args.audit) if args.audit else work / AUDIT_NAME
    state_path = work / "prepare_state.json"
    if not state_path.is_file() or not audit_path.is_file():
        fail("missing_material", "Run prepare first and provide the normalized audit file")
    case = load_json(input_dir / "case.json", decimals=True)
    (input_dir / "task.md").read_text(encoding="utf-8")
    state = load_json(state_path)
    audit = load_json(audit_path, decimals=True)
    descriptors, values, origins = merged_contract(case, audit)
    result = initial_result(case, descriptors, values, origins)
    result["contract_results"] = values
    result["uncertainty"] = audit.get("uncertainty", [])
    result["change_records"] += audit.get("change_records", [])
    current_inventory = inventory(input_dir)
    result["sources"]["input_inventory"] = current_inventory
    if current_inventory != state.get("input_inventory"):
        fail("input_changed", "Input hashes changed after prepare; rerun prepare and review citations")
    if audit.get("review_status") in ("missing_material", "cannot_judge"):
        validate_and_normalize(audit, case)
        result["status"] = audit["review_status"]
        result["uncertainty"] = list(result["uncertainty"]) + audit.get("limitations", [])
        validation = {"valid": True, "status": result["status"], "synthetic": result["synthetic"],
                      "errors": [], "warnings": ["Review was not certified complete; see limitations."]}
        write_json(output / "validation.json", validation)
        write_json(output / "result.json", result)
        write_json(output / "run_manifest.json", {"script_version": VERSION, "synthetic": result["synthetic"],
                   "input_inventory": current_inventory, "normalized_audit_sha256": sha256(audit_path),
                   "artifacts": output_hashes(output), "deterministic": True})
        return 0

    evidence = validate_citations(audit, input_dir, work)
    normalized = validate_and_normalize(audit, case)
    with localcontext() as context:
        context.prec = 500
        evaluations, repairs = evaluate(audit, normalized)
        comparison = comparisons(audit, normalized, evaluations)
    states = {row["plan_id"]: row["state"] for row in evaluations}
    requested = audit.get("selected_plan")
    selection = resolve_selection(requested, normalized, evaluations)
    errors = []
    warnings = []
    if selection["fallback_applied"]:
        warnings.append({"code": "feasible_alternative_selected",
                         "message": (f"Requested selection {requested!r} was {selection['requested_selection_disposition']}; "
                                     f"certified feasible alternative {selection['selected_plan']} selected by "
                                     f"{selection['selection_basis']}")})
    elif requested is not None and states.get(requested) != "feasible":
        warnings.append({"code": "requested_selection_rejected_no_feasible_alternative",
                         "message": f"Requested selected_plan {requested} is {states.get(requested)}; no feasible declared alternative exists"})
    for name, descriptor in descriptors.items():
        if not nonempty(values[name]):
            errors.append({"code": "required_contract_field", "message": f"Required field {name} is empty"})
        if not shape_ok(values[name], expected_shape(descriptor)):
            errors.append({"code": "contract_shape", "message": f"Field {name} does not match shape {expected_shape(descriptor)}"})
    selected = selection["selected_plan"] if not errors else None
    result["selected_plan"] = selected
    result["requested_selected_plan"] = requested
    result["requested_selection_disposition"] = selection["requested_selection_disposition"]
    result["selection_basis"] = selection["selection_basis"] if not errors else "withheld_due_to_validation_errors"
    result["feasibility_summary"] = {"plan_states": states,
        "scientific_no_feasible_solution": all(state == "infeasible" for state in states.values()),
        "no_feasible_declared_candidate": selection["no_feasible_declared_candidate"],
        "feasible_plan_ids": selection["feasible_plan_ids"],
        "fallback_applied": selection["fallback_applied"] and not errors,
        "selected_plan_certified": selected is not None}
    certificate = {"case_id": case.get("case_id"), "synthetic": result["synthetic"],
                   "arithmetic": {"type": "Decimal", "context_precision": 500, "float_used": False},
                   "parameter_domains": list(normalized["domains"].values()),
                   "plan_evaluations": evaluations, "version_comparisons": comparison,
                   "requested_selected_plan": requested, "selected_plan": selected,
                   "requested_selection_disposition": selection["requested_selection_disposition"],
                   "selection_basis": result["selection_basis"],
                   "fallback_applied": result["feasibility_summary"]["fallback_applied"],
                   "feasible_plan_ids": selection["feasible_plan_ids"],
                   "no_feasible_declared_candidate": selection["no_feasible_declared_candidate"],
                   "selection_scope": selection["selection_scope"],
                   "scientific_no_feasible_solution": result["feasibility_summary"]["scientific_no_feasible_solution"],
                   "repairs": repairs, "repair_policy": "proposed_not_adopted; cross constraints rechecked separately"}
    values = apply_projection(values, descriptors, certificate)
    result["contract_results"] = values
    for name, value in values.items():
        result[name] = value
    errors.extend(projection_errors(result, certificate, case))
    result["sources"]["evidence_anchors"] = evidence
    result["sources"]["normalized_audit"] = {"path": audit_path.name, "sha256": sha256(audit_path)}
    result["uncertainty"] = list(result["uncertainty"]) + [
        "Exact arithmetic certifies declared constraints only; it does not establish future response performance or real-world safety approval.",
        "Scalar repairs are proposed, independently rechecked, and not adopted.",
        "A fallback selection is the latest feasible declared version, not a measured-response optimum."]
    result["status"] = "cannot_judge" if errors else "complete"
    result["change_records"].append({"stage": "finalize",
        "action": "validation_failed_selection_not_certified" if errors else (
            "requested_selection_rejected_feasible_alternative_certified" if selection["fallback_applied"]
            else "exact_audit_and_contract_projection_complete")})
    write_json(output / "feasibility_certificate.json", certificate)
    write_csv(output / "parameter_audit.csv", case, evaluations, repairs)
    (output / "constraint_report.md").write_text(markdown_report(case, evaluations, repairs, comparison, selected, errors, selection), encoding="utf-8")
    validation = {"valid": not errors, "status": result["status"], "synthetic": result["synthetic"],
                  "errors": errors, "warnings": warnings, "checked_plan_count": len(evaluations),
                  "required_contract_field_count": len(descriptors),
                  "citation_count": len(evidence), "input_hashes_match_prepare": True,
                  "contract_projection_valid": not any(error["code"].startswith("projection_") for error in errors)}
    write_json(output / "validation.json", validation)
    write_json(output / "result.json", result)
    write_json(output / "run_manifest.json", {"script_version": VERSION, "synthetic": result["synthetic"],
               "input_inventory": current_inventory, "normalized_audit_sha256": sha256(audit_path),
               "artifacts": output_hashes(output), "deterministic": True,
               "decimal_exact": True, "selected_plan_certified": selected is not None})
    if errors:
        for error in errors:
            print(f"validation error [{error['code']}]: {error['message']}", file=sys.stderr)
        return 2
    return 0


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    sub = root.add_subparsers(dest="command", required=True)
    for name in ("prepare", "finalize", "run"):
        command = sub.add_parser(name)
        command.add_argument("--input", default="/input")
        command.add_argument("--work", default="/app/work")
        command.add_argument("--output", default="/app/output")
        command.add_argument("--audit", help="normalized audit JSON; default WORK/feasibility_audit.normalized.json")
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "prepare":
            return prepare(args)
        if args.command == "finalize":
            return finalize(args)
        code = prepare(args)
        return code if code else finalize(args)
    except AuditFailure as error:
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        try:
            result_path = output / "result.json"
            result = load_json(result_path) if result_path.is_file() else {"case_id": None, "synthetic": False}
            result["status"] = "missing_material" if error.code in ("missing_material", "missing_input") else "cannot_judge"
            result["selected_plan"] = None
            result.setdefault("uncertainty", []).append(error.message)
            result.setdefault("change_records", []).append({"stage": args.command, "action": "validation_failed"})
            write_json(result_path, result)
            write_json(output / "validation.json", {"valid": False, "status": result["status"],
                       "synthetic": bool(result.get("synthetic", False)),
                       "errors": [{"code": error.code, "message": error.message}], "warnings": []})
        except Exception as nested:
            print(f"could not retain partial output: {nested}", file=sys.stderr)
        print(f"validation error [{error.code}]: {error.message}", file=sys.stderr)
        return 2
    except Exception as error:
        output = Path(args.output)
        try:
            output.mkdir(parents=True, exist_ok=True)
            result_path = output / "result.json"
            result = load_json(result_path) if result_path.is_file() else {"case_id": None, "synthetic": False}
            result["status"] = "execution_failure"
            result["selected_plan"] = None
            result.setdefault("uncertainty", []).append(f"Execution failure: {type(error).__name__}: {error}")
            result.setdefault("change_records", []).append({"stage": args.command, "action": "execution_failure"})
            write_json(result_path, result)
            write_json(output / "validation.json", {"valid": False, "status": "execution_failure",
                       "errors": [{"code": "execution_failure", "message": f"{type(error).__name__}: {error}"}]})
        except Exception as nested:
            print(f"could not write failure output: {nested}", file=sys.stderr)
        print(f"execution failure: {type(error).__name__}: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
