#!/usr/bin/env python3
"""Inventory actual input evidence and audit an evidence-bound experiment plan.

Only the Python standard library is used. The inventory hashes text and binary
inputs without parsing them. The audit report is written even when validation
fails. Exit status 0 means no errors (warnings/skips may remain); exit status 2
means validation or input errors; exit status 1 means the report could not be
written.
"""

import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys


SCHEMA_VERSION = "1.0"
SOURCE_KEYS = ("sources", "source_ids", "source_record_ids", "evidence_ids")
CANDIDATE_LIST_KEYS = {
    "candidate_plans",
    "candidates",
    "candidate_versions",
    "plan_candidates",
    "version_candidates",
}
CANDIDATE_ID_KEYS = ("candidate_id", "plan_id", "version_id", "id", "name")
DISPOSITIONS = {"retain", "revise", "reject"}
MISSING = object()


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_finite_number(value):
    return is_number(value) and math.isfinite(value)


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def read_json(path):
    def reject_constant(value):
        raise ValueError("non-standard/non-finite JSON number: " + value)

    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle, parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    return value


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


class Report:
    def __init__(self, mode):
        self.mode = mode
        self.checks = []

    def add(self, status, check, message, **details):
        if status not in {"pass", "error", "warning", "skipped"}:
            raise ValueError("invalid check status")
        item = {"check": check, "status": status, "message": message}
        if details:
            item["details"] = details
        self.checks.append(item)

    def passing(self, check, message, **details):
        self.add("pass", check, message, **details)

    def error(self, check, message, **details):
        self.add("error", check, message, **details)

    def warning(self, check, message, **details):
        self.add("warning", check, message, **details)

    def skipped(self, check, message, **details):
        self.add("skipped", check, message, **details)

    @property
    def error_count(self):
        return sum(item["status"] == "error" for item in self.checks)

    def as_dict(self):
        counts = {
            status: sum(item["status"] == status for item in self.checks)
            for status in ("error", "warning", "skipped", "pass")
        }
        if counts["error"]:
            outcome = "failed"
        elif counts["warning"] or counts["skipped"]:
            outcome = "passed_with_warnings_or_skips"
        else:
            outcome = "passed"
        return {
            "schema_version": SCHEMA_VERSION,
            "mode": self.mode,
            "outcome": outcome,
            "summary": counts,
            "checks": self.checks,
            "exit_meaning": "0=no errors; 2=one or more errors",
        }


def source_refs(container):
    """Return (field name, reference) pairs without inventing references."""
    found = []
    if not isinstance(container, dict):
        return found
    for key in SOURCE_KEYS:
        if key not in container:
            continue
        refs = container[key]
        if not isinstance(refs, list):
            found.append((key, refs))
            continue
        for ref in refs:
            found.append((key, ref))
    return found


def ref_id(ref):
    if nonempty_text(ref):
        return ref.strip()
    if isinstance(ref, dict):
        for key in ("source_id", "source_record_id", "id"):
            if nonempty_text(ref.get(key)):
                return ref[key].strip()
    return None


def record_id(record, keys=("id",)):
    if not isinstance(record, dict):
        return None
    for key in keys:
        if nonempty_text(record.get(key)):
            return record[key].strip()
    return None


def source_is_read(source):
    if source.get("read") is True:
        return True
    for key in ("read_status", "status"):
        value = source.get(key)
        if nonempty_text(value) and value.strip().lower() in {
            "read",
            "reviewed",
            "completed",
        }:
            return True
    return False


def source_has_locator(source):
    locator = source.get("locator")
    if nonempty_text(locator):
        return True
    if isinstance(locator, dict):
        return any(nonempty_text(value) for value in locator.values())
    return False


def contract_fields(contract):
    """Normalize common contract shapes to (name, specification, required).

    The third tuple item retains generic schema metadata for diagnostics. The
    task-level validator deliberately treats every discovered original field as
    mandatory, even when a generic JSON Schema marks it optional.
    """
    entries = []

    def parse_collection(collection, required_names=None, default_required=True):
        has_required_list = required_names is not None
        required_names = required_names if has_required_list else set()
        if isinstance(collection, list):
            for index, item in enumerate(collection):
                if nonempty_text(item):
                    entries.append((item.strip(), {}, default_required))
                elif isinstance(item, dict):
                    name = record_id(item, ("name", "field", "key", "id"))
                    if name is None and len(item) == 1:
                        only_name = next(iter(item))
                        if nonempty_text(only_name):
                            name = only_name.strip()
                            spec = item[only_name]
                            if not isinstance(spec, dict):
                                spec = {"type": spec}
                            entries.append((name, spec, default_required))
                            continue
                    if name is None:
                        entries.append((None, {"index": index}, default_required))
                    else:
                        required = item.get("required", default_required)
                        entries.append((name, item, required is True))
                else:
                    entries.append((None, {"index": index}, default_required))
        elif isinstance(collection, dict):
            for name, spec in collection.items():
                if has_required_list:
                    required = name in required_names
                elif isinstance(spec, dict) and "required" in spec:
                    required = spec["required"] is True
                else:
                    required = default_required
                if not isinstance(spec, dict):
                    spec = {"type": spec}
                entries.append((str(name), spec, required))
        else:
            entries.append((None, {"invalid_collection": True}, True))

    if isinstance(contract, list):
        parse_collection(contract)
    elif isinstance(contract, dict):
        recognized = False
        if "fields" in contract:
            recognized = True
            required_names = contract.get("required")
            parse_collection(
                contract["fields"],
                set(required_names) if isinstance(required_names, list) else None,
            )
        if "properties" in contract:
            recognized = True
            required_names = contract.get("required")
            parse_collection(
                contract["properties"],
                set(required_names) if isinstance(required_names, list) else None,
                default_required=not isinstance(required_names, list),
            )
        if not recognized:
            parse_collection(contract)
    else:
        entries.append((None, {"invalid_contract": True}, True))
    return entries


def value_matches_type(value, expected):
    if expected is None:
        return True
    if isinstance(expected, list):
        return any(value_matches_type(value, item) for item in expected)
    if not nonempty_text(expected):
        return True
    name = expected.strip().lower()
    checks = {
        "string": lambda: isinstance(value, str),
        "str": lambda: isinstance(value, str),
        "number": lambda: is_finite_number(value),
        "numeric": lambda: is_finite_number(value),
        "integer": lambda: isinstance(value, int) and not isinstance(value, bool),
        "int": lambda: isinstance(value, int) and not isinstance(value, bool),
        "boolean": lambda: isinstance(value, bool),
        "bool": lambda: isinstance(value, bool),
        "array": lambda: isinstance(value, list),
        "list": lambda: isinstance(value, list),
        "object": lambda: isinstance(value, dict),
        "mapping": lambda: isinstance(value, dict),
        "dict": lambda: isinstance(value, dict),
        "null": lambda: value is None,
        "any": lambda: True,
    }
    return checks.get(name, lambda: True)()


def validate_value_spec(value, spec, path, report, check_prefix):
    if not isinstance(spec, dict):
        return
    expected = spec.get("type")
    if expected is not None and not value_matches_type(value, expected):
        report.error(
            check_prefix,
            "Output field does not match its declared type.",
            field=path,
            declared_type=expected,
        )
        return
    for key in ("enum", "allowed_values"):
        if key in spec:
            allowed = spec[key]
            if not isinstance(allowed, list):
                report.error(
                    check_prefix,
                    "Contract field has a non-list allowed-value constraint.",
                    field=path,
                    constraint=key,
                )
            elif value not in allowed:
                report.error(
                    check_prefix,
                    "Output field is outside its declared allowed values.",
                    field=path,
                    allowed_values=allowed,
                )


def validate_contract(result, contract, report):
    check = "output_contract"
    entries = contract_fields(contract)
    if not entries:
        report.error(check, "The output contract declares no discoverable fields.")
        return
    malformed = [item for item in entries if item[0] is None]
    for _, spec, _ in malformed:
        report.error(check, "A contract field has no usable name.", specification=spec)
    valid_entries = [item for item in entries if item[0] is not None]
    seen = set()
    for name, spec, required in valid_entries:
        if name in seen:
            report.error(check, "The contract contains a duplicate field name.", field=name)
            continue
        seen.add(name)
        if name not in result:
            # The task requires every original output_contract field, including
            # fields that a generic JSON Schema might mark optional.
            report.error(check, "An original contract field is missing.", field=name)
            continue
        value = result[name]
        validate_value_spec(value, spec, name, report, check)
        if isinstance(spec, dict) and isinstance(spec.get("properties"), dict):
            if not isinstance(value, dict):
                report.error(check, "Nested contract fields need an object value.", field=name)
                continue
            nested_contract = {
                "properties": spec["properties"],
                "required": spec.get("required", []),
            }
            nested_entries = contract_fields(nested_contract)
            for nested_name, nested_spec, nested_required in nested_entries:
                nested_path = name + "." + str(nested_name)
                if nested_name is None:
                    report.error(check, "A nested contract field has no name.", field=name)
                elif nested_name not in value:
                    report.error(
                        check, "An original nested contract field is missing.", field=nested_path
                    )
                else:
                    validate_value_spec(
                        value[nested_name], nested_spec, nested_path, report, check
                    )
    if not malformed:
        report.passing(
            check,
            "All discoverable contract fields were examined; see any field-level issues.",
            discovered_fields=sorted(seen),
        )


def validate_references(container, section, index, source_records, report):
    for field, raw_ref in source_refs(container):
        if isinstance(raw_ref, list):
            report.error(
                "reference_integrity",
                "A source reference field must be a list, not a nested list.",
                section=section,
                index=index,
                field=field,
            )
            continue
        identifier = ref_id(raw_ref)
        if identifier is None:
            report.error(
                "reference_integrity",
                "A source reference is not a non-empty ID or recognized reference object.",
                section=section,
                index=index,
                field=field,
            )
        elif identifier not in source_records:
            report.error(
                "reference_integrity",
                "A cited source ID does not exist in source_records.",
                section=section,
                index=index,
                source_id=identifier,
            )


def anchored_source_file(record, input_dir, work_dir):
    """Resolve a citation only inside the declared input or work roots."""
    raw_path = record.get("file", record.get("path"))
    if not nonempty_text(raw_path):
        return None
    candidate = Path(raw_path)
    options = [candidate] if candidate.is_absolute() else [input_dir / candidate, work_dir / candidate]
    roots = (input_dir.resolve(), work_dir.resolve())
    for option in options:
        try:
            resolved = option.resolve()
        except OSError:
            continue
        if resolved.is_file() and any(resolved == root or root in resolved.parents for root in roots):
            return resolved
    return None


def json_pointer(document, anchor):
    if not anchor.startswith("/"):
        raise ValueError("JSON source anchors must be JSON Pointers")
    current = document
    for part in anchor.split("/")[1:]:
        token = part.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def validate_source_anchors(ledger, sources, report, input_dir, work_dir):
    """Verify exact source excerpts for every source_fact, fail closed."""
    required_ids = []
    for claim in ledger.get("claims", []):
        if not isinstance(claim, dict):
            continue
        is_source_fact = (
            claim.get("kind") == "source_fact"
            or claim.get("type") == "source_fact"
            or claim.get("source_fact") is True
        )
        if not is_source_fact:
            continue
        for key in SOURCE_KEYS:
            refs = claim.get(key, [])
            if isinstance(refs, list):
                for raw_ref in refs:
                    identifier = ref_id(raw_ref)
                    if identifier is not None and identifier not in required_ids:
                        required_ids.append(identifier)

    if not required_ids:
        report.skipped("source_anchor_coverage", "No source_fact references require exact excerpts.")
        return

    verified = 0
    for source_id in required_ids:
        source = sources.get(source_id)
        if source is None:
            # reference_integrity/source_fact already reports the missing record.
            continue
        path = anchored_source_file(source, input_dir, work_dir)
        if path is None:
            report.error(
                "source_anchor",
                "A source_fact record needs a readable file/path inside input-dir or work-dir.",
                source_id=source_id,
            )
            continue
        anchor = source.get("anchor")
        verbatim = source.get("verbatim")
        if not nonempty_text(anchor) or not nonempty_text(verbatim):
            report.error(
                "source_anchor",
                "A source_fact record needs non-empty anchor and verbatim fields.",
                source_id=source_id,
            )
            continue
        try:
            if path.suffix.lower() == ".json":
                target = json_pointer(read_json(path), anchor)
                anchored_text = (
                    target if isinstance(target, str) else json.dumps(target, ensure_ascii=False)
                )
            else:
                match = re.fullmatch(r"L(\d+)(?:-L?(\d+))?", anchor)
                if match is None:
                    raise ValueError("text source anchors must use L<n> or L<n>-L<m>")
                lines = path.read_text(encoding="utf-8").splitlines()
                first = int(match.group(1))
                last = int(match.group(2) or match.group(1))
                if first < 1 or last < first or last > len(lines):
                    raise ValueError("text source anchor is outside the file")
                anchored_text = "\n".join(lines[first - 1:last])
            if verbatim not in anchored_text:
                report.error(
                    "source_anchor",
                    "The verbatim excerpt is not present at the declared anchor.",
                    source_id=source_id,
                    anchor=anchor,
                )
                continue
        except (OSError, KeyError, IndexError, TypeError, ValueError, UnicodeError, json.JSONDecodeError) as exc:
            report.error(
                "source_anchor",
                "The source anchor could not be read: " + str(exc),
                source_id=source_id,
                anchor=anchor,
            )
            continue
        verified += 1
        report.passing(
            "source_anchor",
            "The exact excerpt was found at the declared source anchor.",
            source_id=source_id,
            anchor=anchor,
        )
    report.passing(
        "source_anchor_coverage",
        "Every resolvable source_fact citation was subjected to exact-excerpt validation; see field-level issues.",
        required_source_count=len(required_ids),
        verified_source_count=verified,
    )


def validate_sources(ledger, report):
    records = ledger.get("source_records")
    by_id = {}
    if not isinstance(records, list):
        report.skipped("source_records", "Source records cannot be checked without a list.")
        return by_id
    for index, source in enumerate(records):
        if not isinstance(source, dict):
            report.error("source_records", "A source record must be an object.", index=index)
            continue
        identifier = record_id(source, ("id", "source_id"))
        if identifier is None:
            report.error("source_records", "A source record has no ID.", index=index)
            continue
        if identifier in by_id:
            report.error(
                "source_records", "Source record IDs must be unique.", source_id=identifier
            )
            continue
        by_id[identifier] = source
        if "read" in source and not isinstance(source["read"], bool):
            report.error(
                "source_records", "The read flag must be boolean.", source_id=identifier
            )
        if source_is_read(source) and not source_has_locator(source):
            report.warning(
                "source_records",
                "A read source has no locator; source_fact claims using it will fail.",
                source_id=identifier,
            )
    report.passing(
        "source_records",
        "Source record IDs and read-flag shapes were examined.",
        record_count=len(records),
    )
    return by_id


def validate_claims(ledger, sources, report):
    claims = ledger.get("claims")
    if not isinstance(claims, list):
        report.skipped("claims", "Claims cannot be checked without a list.")
        return
    seen = set()
    source_fact_count = 0
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            report.error("claims", "A claim must be an object.", index=index)
            continue
        identifier = record_id(claim, ("id", "claim_id"))
        if identifier is None:
            report.error("claims", "A claim has no ID.", index=index)
        elif identifier in seen:
            report.error("claims", "Claim IDs must be unique.", claim_id=identifier)
        else:
            seen.add(identifier)
        validate_references(claim, "claims", index, sources, report)
        statement = claim.get("statement", claim.get("text", claim.get("fact")))
        if not nonempty_text(statement):
            report.error("claims", "A claim needs a non-empty statement.", index=index)
        is_source_fact = (
            claim.get("kind") == "source_fact"
            or claim.get("type") == "source_fact"
            or claim.get("source_fact") is True
        )
        if not is_source_fact:
            continue
        source_fact_count += 1
        refs = []
        malformed = False
        for key in SOURCE_KEYS:
            if key in claim:
                if isinstance(claim[key], list):
                    refs.extend(claim[key])
                else:
                    malformed = True
        if malformed or not refs:
            report.error(
                "source_fact",
                "A source_fact needs a non-empty list of source IDs.",
                claim_id=identifier,
                index=index,
            )
        for raw_ref in refs:
            source_id = ref_id(raw_ref)
            if source_id is None or source_id not in sources:
                continue  # reference_integrity already reports this
            source = sources[source_id]
            if not source_is_read(source):
                report.error(
                    "source_fact",
                    "A source_fact cites a source not explicitly marked as read.",
                    claim_id=identifier,
                    source_id=source_id,
                )
            if not source_has_locator(source):
                report.error(
                    "source_fact",
                    "A source_fact cites a source without a locator.",
                    claim_id=identifier,
                    source_id=source_id,
                )
    report.passing(
        "claims",
        "Claim IDs, statements, references, and source_fact requirements were examined.",
        claim_count=len(claims),
        source_fact_count=source_fact_count,
    )


def validate_parameters(ledger, sources, report):
    parameters = ledger.get("parameters")
    if not isinstance(parameters, list):
        report.skipped("parameters", "Parameters cannot be checked without a list.")
        return
    seen = set()
    for index, parameter in enumerate(parameters):
        if not isinstance(parameter, dict):
            report.error("parameters", "A parameter must be an object.", index=index)
            continue
        identifier = record_id(parameter, ("id", "parameter_id", "name"))
        if identifier is None:
            report.error("parameters", "A parameter has no ID or name.", index=index)
        elif identifier in seen:
            report.error("parameters", "Parameter IDs must be unique.", parameter_id=identifier)
        else:
            seen.add(identifier)
        validate_references(parameter, "parameters", index, sources, report)
        if "value" not in parameter:
            report.error("parameters", "A parameter has no value.", parameter_id=identifier)
            continue
        value = parameter["value"]
        if is_number(value) and not math.isfinite(value):
            report.error(
                "parameters", "A numeric parameter value must be finite.", parameter_id=identifier
            )
        unit = parameter.get("unit")
        if not nonempty_text(unit):
            report.error(
                "parameters",
                "Every parameter needs an explicit unit; use 'dimensionless' when appropriate.",
                parameter_id=identifier,
            )
        if "expected_unit" in parameter and unit != parameter["expected_unit"]:
            report.error(
                "parameters",
                "The parameter unit differs from expected_unit.",
                parameter_id=identifier,
                unit=unit,
                expected_unit=parameter["expected_unit"],
            )
        if "allowed_units" in parameter:
            allowed_units = parameter["allowed_units"]
            if not isinstance(allowed_units, list) or not allowed_units:
                report.error(
                    "parameters",
                    "allowed_units must be a non-empty list.",
                    parameter_id=identifier,
                )
            elif unit not in allowed_units:
                report.error(
                    "parameters",
                    "The parameter unit is not in allowed_units.",
                    parameter_id=identifier,
                    allowed_units=allowed_units,
                )
        lower = parameter.get("min", MISSING)
        upper = parameter.get("max", MISSING)
        for label, bound in (("min", lower), ("max", upper)):
            if bound is not MISSING and not is_finite_number(bound):
                report.error(
                    "parameters",
                    "A parameter bound must be a finite number.",
                    parameter_id=identifier,
                    bound=label,
                )
        if (
            lower is not MISSING
            and upper is not MISSING
            and is_finite_number(lower)
            and is_finite_number(upper)
            and lower > upper
        ):
            report.error(
                "parameters", "A parameter has min greater than max.", parameter_id=identifier
            )
        for label, bound in (("min", lower), ("max", upper)):
            if bound is MISSING or not is_finite_number(bound):
                continue
            if not is_finite_number(value):
                report.error(
                    "parameters",
                    "A bounded parameter value must be a finite number.",
                    parameter_id=identifier,
                )
                break
            if (label == "min" and value < bound) or (label == "max" and value > bound):
                report.error(
                    "parameters",
                    "A parameter value is outside its declared bounds.",
                    parameter_id=identifier,
                    bound=label,
                    bound_value=bound,
                    value=value,
                )
        if "allowed_values" in parameter:
            allowed = parameter["allowed_values"]
            if not isinstance(allowed, list) or not allowed:
                report.error(
                    "parameters",
                    "allowed_values must be a non-empty list.",
                    parameter_id=identifier,
                )
            else:
                for allowed_value in allowed:
                    if is_number(allowed_value) and not math.isfinite(allowed_value):
                        report.error(
                            "parameters",
                            "allowed_values contains a non-finite number.",
                            parameter_id=identifier,
                        )
                if value not in allowed:
                    report.error(
                        "parameters",
                        "A parameter value is not in allowed_values.",
                        parameter_id=identifier,
                        value=value,
                        allowed_values=allowed,
                    )
    report.passing(
        "parameters",
        "Parameter IDs, units, finite values, bounds, and allowed values were examined.",
        parameter_count=len(parameters),
    )


class SafeArithmetic:
    def __init__(self, variables):
        self.variables = variables

    def evaluate(self, expression):
        if not nonempty_text(expression):
            raise ValueError("expression must be a non-empty string")
        if len(expression) > 4000:
            raise ValueError("expression exceeds the 4000-character safety limit")
        tree = ast.parse(expression, mode="eval")
        nodes = list(ast.walk(tree))
        if len(nodes) > 128:
            raise ValueError("expression exceeds the 128-node safety limit")
        return self._eval(tree.body)

    def _number(self, value):
        if not is_finite_number(value):
            raise ValueError("arithmetic produced a non-real or non-finite number")
        return value

    def _eval(self, node):
        if isinstance(node, ast.Constant):
            if not is_number(node.value):
                raise ValueError("only numeric literals are allowed")
            return self._number(node.value)
        if isinstance(node, ast.Name):
            if node.id not in self.variables:
                raise ValueError("unknown variable: " + node.id)
            return self._number(self.variables[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = self._eval(node.operand)
            return self._number(value if isinstance(node.op, ast.UAdd) else -value)
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
        ):
            left = self._eval(node.left)
            right = self._eval(node.right)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            elif isinstance(node.op, ast.Div):
                value = left / right
            else:
                if abs(right) > 1000:
                    raise ValueError("power exponent exceeds the absolute limit of 1000")
                value = left ** right
            return self._number(value)
        raise ValueError("unsupported syntax: " + type(node).__name__)


def validate_calculations(ledger, sources, report):
    calculations = ledger.get("calculations")
    if not isinstance(calculations, list):
        report.skipped("calculations", "Calculations cannot be checked without a list.")
        return
    seen = set()
    for index, calculation in enumerate(calculations):
        if not isinstance(calculation, dict):
            report.error("calculations", "A calculation must be an object.", index=index)
            continue
        identifier = record_id(calculation, ("id", "calculation_id"))
        if identifier is None:
            report.error("calculations", "A calculation has no ID.", index=index)
        elif identifier in seen:
            report.error("calculations", "Calculation IDs must be unique.", calculation_id=identifier)
        else:
            seen.add(identifier)
        validate_references(calculation, "calculations", index, sources, report)
        variables = calculation.get("variables", {})
        if not isinstance(variables, dict):
            report.error(
                "calculations", "variables must be an object.", calculation_id=identifier
            )
            continue
        bad_variables = [
            name for name, value in variables.items() if not is_finite_number(value)
        ]
        if bad_variables:
            report.error(
                "calculations",
                "Every arithmetic variable must be a finite number.",
                calculation_id=identifier,
                invalid_variables=bad_variables,
            )
            continue
        if "reported" not in calculation or not is_finite_number(calculation["reported"]):
            report.error(
                "calculations",
                "reported must be present and a finite number.",
                calculation_id=identifier,
            )
            continue
        tolerance = calculation.get("tolerance")
        if not is_finite_number(tolerance) or tolerance < 0:
            report.error(
                "calculations",
                "tolerance must be a finite, non-negative absolute tolerance.",
                calculation_id=identifier,
            )
            continue
        try:
            computed = SafeArithmetic(variables).evaluate(calculation.get("expression"))
        except (ValueError, SyntaxError, ArithmeticError, OverflowError) as exc:
            report.error(
                "calculations",
                "Safe arithmetic evaluation failed: " + str(exc),
                calculation_id=identifier,
            )
            continue
        difference = abs(computed - calculation["reported"])
        if not math.isfinite(difference):
            report.error(
                "calculations",
                "The reported-versus-computed difference is non-finite.",
                calculation_id=identifier,
            )
        elif difference > tolerance:
            report.error(
                "calculations",
                "reported differs from the recomputed value beyond tolerance.",
                calculation_id=identifier,
                computed=computed,
                reported=calculation["reported"],
                absolute_difference=difference,
                tolerance=tolerance,
            )
        else:
            report.passing(
                "calculation_arithmetic",
                "reported matches safe recomputation within absolute tolerance.",
                calculation_id=identifier,
                computed=computed,
                absolute_difference=difference,
                tolerance=tolerance,
            )
    report.passing(
        "calculations",
        "Calculation IDs, variables, safe syntax, reported values, and tolerances were examined.",
        calculation_count=len(calculations),
    )


def candidate_id_from(item):
    if nonempty_text(item):
        return item.strip()
    return record_id(item, CANDIDATE_ID_KEYS)


def discover_candidates(case, result, report):
    candidates = {}
    malformed = []

    def visit(value, origin, path="$"):
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = path + "." + str(key)
                if key in CANDIDATE_LIST_KEYS:
                    if isinstance(child, list):
                        for index, item in enumerate(child):
                            identifier = candidate_id_from(item)
                            if identifier is None:
                                malformed.append(child_path + "[" + str(index) + "]")
                            else:
                                candidates.setdefault(identifier, origin + ":" + child_path)
                    elif isinstance(child, dict):
                        for key_id, item in child.items():
                            identifier = candidate_id_from(item) or str(key_id)
                            candidates.setdefault(identifier, origin + ":" + child_path)
                    else:
                        malformed.append(child_path)
                visit(child, origin, child_path)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, origin, path + "[" + str(index) + "]")

    visit(case, "case")
    for location in malformed:
        report.warning(
            "candidate_discovery",
            "A candidate-list entry has no usable ID or the collection is not a list/mapping.",
            location=location,
        )
    if candidates:
        report.passing(
            "candidate_discovery",
            "Candidate plan IDs were discovered from declared candidate lists.",
            candidate_ids=sorted(candidates),
            origins={key: candidates[key] for key in sorted(candidates)},
        )
    else:
        report.skipped(
            "candidate_discovery",
            "No candidate_plans/candidates-style list with usable IDs was discovered.",
        )
    return set(candidates)


def validate_candidate_revisions(ledger, sources, candidates, report):
    revisions = ledger.get("candidate_revisions")
    if not isinstance(revisions, list):
        report.skipped(
            "candidate_revisions", "Candidate dispositions cannot be checked without a list."
        )
        return
    counts = {identifier: 0 for identifier in candidates}
    for index, revision in enumerate(revisions):
        if not isinstance(revision, dict):
            report.error(
                "candidate_revisions", "A disposition must be an object.", index=index
            )
            continue
        identifier = record_id(revision, ("candidate_id", "plan_id", "version_id", "id"))
        if identifier is None:
            report.error(
                "candidate_revisions", "A disposition has no candidate ID.", index=index
            )
        else:
            counts[identifier] = counts.get(identifier, 0) + 1
            if candidates and identifier not in candidates:
                report.error(
                    "candidate_revisions",
                    "A disposition references an undiscovered candidate ID.",
                    candidate_id=identifier,
                )
        present = [key for key in ("disposition", "action", "decision") if key in revision]
        if len(present) != 1:
            report.error(
                "candidate_revisions",
                "Each candidate record must contain exactly one disposition/action/decision field.",
                candidate_id=identifier,
                fields=present,
            )
        else:
            disposition = revision[present[0]]
            if disposition not in DISPOSITIONS:
                report.error(
                    "candidate_revisions",
                    "A disposition must be exactly one of retain, revise, or reject.",
                    candidate_id=identifier,
                    disposition=disposition,
                )
        reason = revision.get("reason", revision.get("rationale"))
        if not nonempty_text(reason):
            report.error(
                "candidate_revisions",
                "Every candidate disposition needs a non-empty reason.",
                candidate_id=identifier,
            )
        validate_references(revision, "candidate_revisions", index, sources, report)
    if candidates:
        for identifier in sorted(candidates):
            if counts.get(identifier, 0) != 1:
                report.error(
                    "candidate_revisions",
                    "Each discovered candidate must have exactly one disposition.",
                    candidate_id=identifier,
                    actual_count=counts.get(identifier, 0),
                )
        report.passing(
            "candidate_revisions",
            "Every discovered candidate was checked for one reasoned disposition; see any issues.",
            candidate_count=len(candidates),
        )
    elif revisions:
        report.warning(
            "candidate_revisions",
            "Dispositions were checked syntactically but no original candidate IDs were discoverable.",
        )


def validate_open_questions(ledger, sources, report):
    questions = ledger.get("open_questions")
    if not isinstance(questions, list):
        report.skipped("open_questions", "Open questions cannot be checked without a list.")
        return
    seen = set()
    unresolved = 0
    for index, question in enumerate(questions):
        if not isinstance(question, dict):
            report.error("open_questions", "An open question must be an object.", index=index)
            continue
        identifier = record_id(question, ("id", "question_id"))
        if identifier is None:
            report.error("open_questions", "An open question has no ID.", index=index)
        elif identifier in seen:
            report.error("open_questions", "Open-question IDs must be unique.", question_id=identifier)
        else:
            seen.add(identifier)
        text = question.get("question", question.get("text"))
        if not nonempty_text(text):
            report.error("open_questions", "An open question needs question text.", index=index)
        if question.get("status", "open") == "open":
            unresolved += 1
        validate_references(question, "open_questions", index, sources, report)
    report.passing(
        "open_questions",
        "Open-question IDs, text, and references were examined.",
        question_count=len(questions),
        unresolved_count=unresolved,
    )


def validate_result_basics(result, sources, report):
    status = result.get("status", MISSING)
    if not nonempty_text(status):
        report.error("result.status", "status must be a non-empty string.")
    else:
        report.passing("result.status", "A non-empty result status is present.", result_status=status)

    result_sources = result.get("sources", MISSING)
    if not isinstance(result_sources, list):
        report.error("result.sources", "sources must be a list of source IDs.")
    else:
        if not result_sources:
            report.warning("result.sources", "The result cites no sources.")
        validate_references({"sources": result_sources}, "result", 0, sources, report)
        report.passing(
            "result.sources", "Result source IDs were checked against source_records."
        )

    uncertainty = result.get("uncertainty", MISSING)
    valid_uncertainty = nonempty_text(uncertainty)
    if isinstance(uncertainty, list) and uncertainty:
        valid_uncertainty = all(
            nonempty_text(item)
            or (isinstance(item, dict) and nonempty_text(item.get("statement", item.get("text"))))
            for item in uncertainty
        )
    if not valid_uncertainty:
        report.error(
            "result.uncertainty",
            "uncertainty must be non-empty text or a non-empty list of explicit statements.",
        )
    else:
        report.passing("result.uncertainty", "Residual uncertainty is explicitly recorded.")

    changes = result.get("change_records", MISSING)
    if not isinstance(changes, list):
        report.error("result.change_records", "change_records must be a list.")
    else:
        for index, change in enumerate(changes):
            if not isinstance(change, dict):
                report.error(
                    "result.change_records", "A change record must be an object.", index=index
                )
                continue
            if not nonempty_text(change.get("change", change.get("description"))):
                report.error(
                    "result.change_records", "A change needs change/description text.", index=index
                )
            if not nonempty_text(change.get("reason", change.get("rationale"))):
                report.error(
                    "result.change_records", "A change needs a reason/rationale.", index=index
                )
            validate_references(change, "result.change_records", index, sources, report)
        report.passing(
            "result.change_records",
            "Change-record shapes, reasons, and source references were examined.",
            change_count=len(changes),
        )


def audit(case_path, result_path, ledger_path, input_dir, work_dir):
    report = Report("audit")
    loaded = {}
    for label, path in (("case", case_path), ("result", result_path), ("ledger", ledger_path)):
        try:
            loaded[label] = read_json(path)
            report.passing("load_" + label, "Loaded a top-level JSON object.", file=path.name)
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
            loaded[label] = None
            report.error(
                "load_" + label,
                "Could not load a UTF-8 top-level JSON object: " + str(exc),
                file=path.name,
            )

    case = loaded["case"]
    result = loaded["result"]
    ledger = loaded["ledger"]

    case_id = case.get("case_id") if isinstance(case, dict) else None
    if not nonempty_text(case_id):
        report.error("case_id", "The case needs a non-empty top-level case_id.")
        report.skipped("case_id_comparison", "No valid original case_id is available.")
    else:
        for label, value in (("result", result), ("ledger", ledger)):
            if not isinstance(value, dict):
                report.skipped(
                    "case_id_comparison", "Cannot compare case_id without " + label + ".", target=label
                )
            elif value.get("case_id") != case_id:
                report.error(
                    "case_id_comparison",
                    "case_id does not exactly match the original case.",
                    target=label,
                    expected=case_id,
                    actual=value.get("case_id"),
                )
            else:
                report.passing(
                    "case_id_comparison", "case_id exactly matches the original case.", target=label
                )

    if not isinstance(result, dict):
        for check in ("output_contract", "result.status", "result.sources", "result.uncertainty", "result.change_records"):
            report.skipped(check, "Result validation was not possible.")
    else:
        if isinstance(case, dict) and "output_contract" in case:
            validate_contract(result, case["output_contract"], report)
        else:
            report.error(
                "output_contract", "The original case has no top-level output_contract to enforce."
            )
        if isinstance(ledger, dict):
            # Sources are built below; result reference semantics run after loading them.
            pass
        else:
            for check in ("result.status", "result.sources", "result.uncertainty", "result.change_records"):
                report.skipped(check, "Result validation needs a loadable ledger for references.")

    if not isinstance(ledger, dict):
        for section in (
            "source_records",
            "claims",
            "parameters",
            "calculations",
            "candidate_revisions",
            "open_questions",
        ):
            report.skipped(section, "Ledger validation was not possible.")
        if isinstance(result, dict):
            validate_result_basics(result, {}, report)
        return report

    required_sections = (
        "source_records",
        "claims",
        "parameters",
        "calculations",
        "candidate_revisions",
        "open_questions",
    )
    for section in required_sections:
        if section not in ledger:
            report.error("ledger_sections", "A required ledger section is missing.", section=section)
        elif not isinstance(ledger[section], list):
            report.error("ledger_sections", "A ledger section must be a list.", section=section)

    sources = validate_sources(ledger, report)
    validate_source_anchors(ledger, sources, report, input_dir, work_dir)
    validate_claims(ledger, sources, report)
    validate_parameters(ledger, sources, report)
    validate_calculations(ledger, sources, report)
    candidates = (
        discover_candidates(case, result, report)
        if isinstance(case, dict) and isinstance(result, dict)
        else set()
    )
    if not isinstance(case, dict) or not isinstance(result, dict):
        report.skipped("candidate_discovery", "Candidate discovery needs case and result objects.")
    validate_candidate_revisions(ledger, sources, candidates, report)
    validate_open_questions(ledger, sources, report)
    if isinstance(result, dict):
        validate_result_basics(result, sources, report)
    return report


def inventory(case_path, input_dir):
    report = Report("inventory")
    case = None
    try:
        case = read_json(case_path)
        report.passing("load_case", "Loaded a top-level JSON object.", file=case_path.name)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        report.error(
            "load_case",
            "Could not load a UTF-8 top-level JSON object: " + str(exc),
            file=case_path.name,
        )

    case_id = case.get("case_id") if isinstance(case, dict) else None
    case_id_found = nonempty_text(case_id)
    if case_id_found:
        report.passing("case_id", "Discovered the actual top-level case_id.", case_id=case_id)
    else:
        report.error("case_id", "No non-empty top-level case_id was discovered.")

    contract_found = isinstance(case, dict) and "output_contract" in case
    contract = case.get("output_contract") if contract_found else None
    discovered_fields = []
    if contract_found:
        entries = contract_fields(contract)
        discovered_fields = [name for name, _, _ in entries if name is not None]
        if len(discovered_fields) != len(entries):
            report.error("output_contract", "At least one contract field has no usable name.")
        report.passing(
            "output_contract",
            "Recorded the original output_contract without filling missing content.",
            discovered_fields=discovered_fields,
        )
    else:
        report.error("output_contract", "No top-level output_contract was discovered.")

    files = []
    non_text_files = []
    skipped_files = []
    if not input_dir.is_dir():
        report.error("input_directory", "The input directory does not exist or is not a directory.")
    else:
        for root, dir_names, file_names in os.walk(str(input_dir), followlinks=False):
            dir_names.sort()
            file_names.sort()
            root_path = Path(root)
            for directory in list(dir_names):
                candidate = root_path / directory
                if candidate.is_symlink():
                    skipped_files.append(
                        {"path": candidate.relative_to(input_dir).as_posix(), "reason": "symlink"}
                    )
                    dir_names.remove(directory)
            for filename in file_names:
                path = root_path / filename
                relative = path.relative_to(input_dir).as_posix()
                if path.is_symlink():
                    skipped_files.append({"path": relative, "reason": "symlink"})
                    continue
                try:
                    data = path.read_bytes()
                except OSError as exc:
                    report.error("input_file", "Could not read an input file: " + str(exc), path=relative)
                    continue
                is_utf8_text = True
                try:
                    data.decode("utf-8")
                except UnicodeDecodeError:
                    is_utf8_text = False
                    non_text_files.append({"path": relative, "reason": "not UTF-8 text"})
                if b"\x00" in data:
                    is_utf8_text = False
                    non_text_files.append({"path": relative, "reason": "NUL byte; treated as binary"})
                files.append(
                    {
                        "path": relative,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "utf8_text": is_utf8_text,
                    }
                )
        report.passing(
            "input_inventory",
            "Recursively hashed every readable input file; binary files are fingerprinted but not parsed.",
            file_count=len(files),
            non_text_file_count=len(non_text_files),
            skipped_file_count=len(skipped_files),
        )

    value = report.as_dict()
    value.update(
        {
            "case_id_found": case_id_found,
            "case_id": case_id if case_id_found else None,
            "output_contract_found": contract_found,
            "output_contract": contract,
            "output_contract_fields": discovered_fields,
            "input_root": ".",
            "files": files,
            "non_text_files": non_text_files,
            "skipped_files": skipped_files,
        }
    )
    return report, value


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory_parser = subparsers.add_parser(
        "inventory", help="hash actual UTF-8 inputs and record case contract discovery"
    )
    inventory_parser.add_argument("--case", required=True, type=Path, help="actual case.json")
    inventory_parser.add_argument(
        "--input-dir", "--inputs", dest="input_dir", required=True, type=Path, help="input root"
    )
    inventory_parser.add_argument("--out", required=True, type=Path, help="inventory JSON path")

    audit_parser = subparsers.add_parser(
        "audit", help="validate result and evidence ledger against the original case"
    )
    audit_parser.add_argument("--case", required=True, type=Path)
    audit_parser.add_argument("--result", required=True, type=Path)
    audit_parser.add_argument("--ledger", required=True, type=Path)
    audit_parser.add_argument(
        "--input-dir", type=Path, help="input root for exact source excerpts; defaults to case parent"
    )
    audit_parser.add_argument(
        "--work-dir", type=Path, help="work root for extracted text; defaults to ledger parent"
    )
    audit_parser.add_argument("--out", required=True, type=Path, help="audit report JSON path")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "inventory":
        report, value = inventory(args.case, args.input_dir)
    else:
        input_dir = args.input_dir or args.case.resolve().parent
        work_dir = args.work_dir or args.ledger.resolve().parent
        report = audit(args.case, args.result, args.ledger, input_dir, work_dir)
        value = report.as_dict()
    try:
        write_json(args.out, value)
    except (OSError, TypeError, ValueError) as exc:
        print("Could not write JSON report: " + str(exc), file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "mode": value["mode"],
                "outcome": value["outcome"],
                "summary": value["summary"],
                "report": args.out.name,
            },
            ensure_ascii=False,
        )
    )
    return 2 if report.error_count else 0


if __name__ == "__main__":
    sys.exit(main())
