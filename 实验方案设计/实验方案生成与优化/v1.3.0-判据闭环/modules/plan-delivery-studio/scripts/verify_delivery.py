#!/usr/bin/env python3
"""Independently verify a rendered plan delivery and byte-level determinism."""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ARTIFACTS = (
    "result.json",
    "experiment-plan.md",
    "schedule.csv",
    "budget.csv",
    "parameter-register.csv",
    "risk-register.csv",
    "validation-report.json",
    "manifest.json",
)
CSV_HEADERS = {
    "schedule.csv": [
        "step_id", "title", "depends_on", "duration_minutes",
        "earliest_start_minutes", "earliest_end_minutes", "schedule_status",
    ],
    "budget.csv": [
        "row_type", "resource_id", "name", "quantity", "unit", "unit_price",
        "currency", "line_total", "status", "notes",
    ],
    "parameter-register.csv": [
        "category", "item_id", "name", "role", "value", "unit", "step_id", "notes",
    ],
    "risk-register.csv": [
        "risk_id", "description", "trigger", "likelihood", "impact", "mitigation",
        "stop_criterion", "diagnostic", "contingency", "owner", "status",
    ],
}
ALLOWED_SOURCE_STATUSES = {"verified", "unverified", "inaccessible", "not_applicable"}
CORE_PROJECTION_SECTIONS = ("hypotheses", "variables", "controls", "steps", "resources", "risks")


class Verification:
    def __init__(self):
        self.errors = []
        self.checks = []

    def error(self, code, message):
        self.errors.append({"code": code, "message": message})

    def passed(self, name):
        self.checks.append(name)


def reject_constant(value):
    raise ValueError("non-finite JSON number: " + value)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key: " + key)
        result[key] = value
    return result


def read_json(path, label, verification):
    try:
        raw = path.read_text(encoding="utf-8")
        value = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        verification.error("JSON_READ", "%s is unreadable or invalid: %s" % (label, exc))
        return None
    if not isinstance(value, dict):
        verification.error("JSON_ROOT", label + " must contain a JSON object.")
        return None
    return value


def select_source_contract(case, plan, verification):
    case_contract = case.get("output_contract") if isinstance(case, dict) and "output_contract" in case else None
    deliverable = plan.get("deliverable") if isinstance(plan, dict) else None
    plan_contract = deliverable.get("output_contract") if isinstance(deliverable, dict) else None
    if case_contract is not None and plan_contract is not None and case_contract != plan_contract:
        verification.error("CONTRACT_MISMATCH", "case and plan output_contract copies differ.")
    if case_contract is None:
        verification.error("CONTRACT_MISSING", "The original case output_contract is unavailable.")
    return case_contract if case_contract is not None else plan_contract


def contract_fields(contract):
    names = []

    def collect(value):
        if isinstance(value, list):
            for item in value:
                if isinstance(item, str) and item.strip():
                    names.append(item.strip())
                elif isinstance(item, dict):
                    found = next((item.get(key) for key in ("name", "field", "key", "id") if isinstance(item.get(key), str) and item.get(key).strip()), None)
                    if found:
                        names.append(found.strip())
                    elif len(item) == 1:
                        names.append(str(next(iter(item))))
        elif isinstance(value, dict):
            names.extend(str(key) for key in value)

    if isinstance(contract, dict) and "fields" in contract:
        collect(contract["fields"])
    elif isinstance(contract, dict) and "properties" in contract:
        collect(contract["properties"])
    else:
        collect(contract)
    return list(dict.fromkeys(names))


def verify_hypothesis_decisions(plan, result, verification):
    """Independently reopen IDs, roles, measurements, controls, and decisions."""
    if not isinstance(plan, dict) or not isinstance(result, dict):
        return
    hypotheses = plan.get("hypotheses")
    variables = plan.get("variables")
    controls = plan.get("controls")
    if result.get("hypotheses") != hypotheses:
        verification.error("HYPOTHESIS_FIDELITY", "result.hypotheses differs from the canonical plan hypotheses.")
    if not isinstance(hypotheses, list) or not isinstance(variables, list) or not isinstance(controls, list):
        verification.error("HYPOTHESIS_SECTIONS", "Hypotheses, variables, and controls must be lists for decision verification.")
        return

    variable_by_id = {}
    for index, variable in enumerate(variables):
        if not isinstance(variable, dict):
            continue
        variable_id = variable.get("id")
        if not isinstance(variable_id, str) or not variable_id.strip():
            verification.error("VARIABLE_ID", "Variable %d has no non-empty string id." % index)
            continue
        variable_id = variable_id.strip()
        if variable_id in variable_by_id:
            verification.error("VARIABLE_ID_DUPLICATE", "Duplicate variable id: " + variable_id)
            continue
        variable_by_id[variable_id] = variable

    control_ids = set()
    for index, control in enumerate(controls):
        if not isinstance(control, dict):
            continue
        control_id = control.get("id")
        if not isinstance(control_id, str) or not control_id.strip():
            verification.error("CONTROL_ID", "Control %d has no non-empty string id." % index)
            continue
        control_id = control_id.strip()
        if control_id in control_ids:
            verification.error("CONTROL_ID_DUPLICATE", "Duplicate control id: " + control_id)
        control_ids.add(control_id)

    seen_hypotheses = set()
    required_decisions = ("comparison", "effect_rule", "null_rule", "inconclusive_rule", "exclusion_rule", "scope")
    for index, hypothesis in enumerate(hypotheses):
        if not isinstance(hypothesis, dict):
            verification.error("HYPOTHESIS_RECORD", "Hypothesis %d is not an object." % index)
            continue
        hypothesis_id = hypothesis.get("id")
        if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
            verification.error("HYPOTHESIS_ID", "Hypothesis %d has no non-empty string id." % index)
            hypothesis_id = "index %d" % index
        else:
            hypothesis_id = hypothesis_id.strip()
            if hypothesis_id in seen_hypotheses:
                verification.error("HYPOTHESIS_ID_DUPLICATE", "Duplicate hypothesis id: " + hypothesis_id)
            seen_hypotheses.add(hypothesis_id)
        if not isinstance(hypothesis.get("statement"), str) or not hypothesis.get("statement").strip():
            verification.error("HYPOTHESIS_STATEMENT", "Hypothesis %s has no testable statement." % hypothesis_id)
        for field in required_decisions:
            value = hypothesis.get(field)
            if not isinstance(value, str) or not value.strip():
                verification.error("HYPOTHESIS_DECISION", "Hypothesis %s lacks non-empty %s." % (hypothesis_id, field))

        for field, role in (("independent_variable_id", "independent"), ("dependent_variable_id", "dependent")):
            variable_id = hypothesis.get(field)
            variable = variable_by_id.get(variable_id) if isinstance(variable_id, str) else None
            if variable is None:
                verification.error("HYPOTHESIS_VARIABLE", "Hypothesis %s does not resolve %s to a declared variable." % (hypothesis_id, field))
                continue
            if variable.get("role") != role:
                verification.error("HYPOTHESIS_VARIABLE_ROLE", "Hypothesis %s links %s with the wrong role; expected %s." % (hypothesis_id, variable_id, role))
            if not isinstance(variable.get("unit"), str) or not variable.get("unit").strip():
                verification.error("VARIABLE_UNIT", "Hypothesis-linked variable %s has no explicit unit." % variable_id)
            if role == "independent" and (variable.get("value") is None or variable.get("value") == ""):
                verification.error("INDEPENDENT_LEVELS", "Independent variable %s has no levels/value." % variable_id)
            if role == "dependent" and (not isinstance(variable.get("measurement"), str) or not variable.get("measurement").strip()):
                verification.error("DEPENDENT_MEASUREMENT", "Dependent variable %s has no measurement definition." % variable_id)
        if hypothesis.get("independent_variable_id") == hypothesis.get("dependent_variable_id") and hypothesis.get("independent_variable_id") is not None:
            verification.error("HYPOTHESIS_VARIABLE", "Hypothesis %s uses the same independent and dependent variable." % hypothesis_id)

        linked_controls = hypothesis.get("control_ids")
        if not isinstance(linked_controls, list) or not linked_controls:
            verification.error("HYPOTHESIS_CONTROL", "Hypothesis %s has no non-empty control_ids list." % hypothesis_id)
        else:
            for control_id in linked_controls:
                if not isinstance(control_id, str) or control_id.strip() not in control_ids:
                    verification.error("HYPOTHESIS_CONTROL", "Hypothesis %s references unknown or invalid control %s." % (hypothesis_id, str(control_id)))
    verification.passed("hypothesis_decision_traceability")


def verify_csv(output, verification):
    for name, expected_header in CSV_HEADERS.items():
        path = output / name
        try:
            with path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames != expected_header:
                    verification.error("CSV_HEADER", name + " header differs from the delivery schema.")
                    continue
                for line_number, row in enumerate(reader, 2):
                    if None in row or any(value is None for value in row.values()):
                        verification.error("CSV_ROW", "%s has an inconsistent row at line %d." % (name, line_number))
        except (OSError, UnicodeError, csv.Error) as exc:
            verification.error("CSV_READ", "%s cannot be parsed as UTF-8 CSV: %s" % (name, exc))
    verification.passed("csv_parse_and_headers")


def verify_manifest(output, manifest, verification):
    if not isinstance(manifest, dict):
        return
    entries = manifest.get("files")
    if not isinstance(entries, list):
        verification.error("MANIFEST_FILES", "manifest.files must be a list.")
        return
    expected = set(ARTIFACTS) - {"manifest.json"}
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            verification.error("MANIFEST_ENTRY", "Every manifest file entry must be an object.")
            continue
        name = entry.get("path")
        digest = entry.get("sha256")
        size = entry.get("bytes")
        if not isinstance(name, str) or name in seen or name not in expected:
            verification.error("MANIFEST_PATH", "Manifest path is duplicate or unexpected: " + str(name))
            continue
        seen.add(name)
        if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            verification.error("MANIFEST_DIGEST", "Invalid SHA-256 digest for " + name + ".")
            continue
        try:
            data = (output / name).read_bytes()
        except OSError as exc:
            verification.error("MANIFEST_READ", "Cannot read %s: %s" % (name, exc))
            continue
        if hashlib.sha256(data).hexdigest() != digest:
            verification.error("MANIFEST_HASH", "SHA-256 mismatch for " + name + ".")
        if not isinstance(size, int) or isinstance(size, bool) or size != len(data):
            verification.error("MANIFEST_SIZE", "Byte count mismatch for " + name + ".")
    missing = sorted(expected - seen)
    if missing:
        verification.error("MANIFEST_MISSING", "Manifest omits: " + ", ".join(missing))
    if manifest.get("hash_algorithm") != "SHA-256":
        verification.error("MANIFEST_ALGORITHM", "hash_algorithm must be SHA-256.")
    if manifest.get("manifest_excludes") != ["manifest.json"]:
        verification.error("MANIFEST_SELF", "manifest_excludes must list only manifest.json.")
    verification.passed("manifest_sha256_and_sizes")


def projection_tokens(pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/") or pointer == "/":
        raise ValueError("projection pointers must name a value below the document root")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer.split("/")[1:]]


def projection_value(document, pointer):
    current = document
    for token in projection_tokens(pointer):
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def verify_deliverable_projection(plan, result, contract, verification):
    """Independently compare canonical records with both scored payload copies."""
    if not isinstance(plan, dict) or not isinstance(result, dict):
        return
    bindings = plan.get("deliverable_bindings")
    if not isinstance(bindings, list):
        verification.error("PROJECTION_BINDINGS", "plan.deliverable_bindings must cover all six scientific core sections.")
        bindings = []
    declared_fields = set(contract_fields(contract))
    covered = set()
    destinations = set()
    for index, binding in enumerate(bindings):
        if not isinstance(binding, dict):
            verification.error("PROJECTION_BINDING", "Projection binding %d is not an object." % index)
            continue
        source_pointer = binding.get("from")
        destination_pointer = binding.get("to")
        try:
            source_tokens = projection_tokens(source_pointer)
            destination_tokens = projection_tokens(destination_pointer)
            expected = projection_value(plan, source_pointer)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            verification.error("PROJECTION_POINTER", "Projection binding %d is invalid: %s" % (index, exc))
            continue
        if not destination_tokens or destination_tokens[0] not in declared_fields:
            verification.error("PROJECTION_CONTRACT", "Projection %d does not target an original contract field." % index)
            continue
        if destination_pointer in destinations:
            verification.error("PROJECTION_DUPLICATE", "Projection destination is repeated: " + destination_pointer)
            continue
        destinations.add(destination_pointer)
        if len(source_tokens) == 1 and source_tokens[0] in CORE_PROJECTION_SECTIONS:
            section = source_tokens[0]
            if section in covered:
                verification.error("PROJECTION_DUPLICATE", "Core section is projected more than once: " + section)
                continue
            if not isinstance(expected, list) or not expected:
                verification.error("PROJECTION_EMPTY", "Core projection must be a non-empty list: " + section)
                continue
            covered.add(section)
        try:
            scored_value = projection_value(result, destination_pointer)
            embedded_value = projection_value(result.get("deliverable"), destination_pointer)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            verification.error("PROJECTION_RESULT", "Projected result is missing at %s: %s" % (destination_pointer, exc))
            continue
        if scored_value != expected or embedded_value != expected:
            verification.error(
                "PROJECTION_MISMATCH",
                "Scored and embedded deliverable values differ from canonical source at " + destination_pointer,
            )
    for section in CORE_PROJECTION_SECTIONS:
        if section not in covered:
            verification.error("PROJECTION_MISSING", "No verified contract projection for " + section + ".")
    verification.passed("canonical_contract_projection")


def verify_source_fidelity(case, plan, result, verification):
    if not isinstance(result, dict) or not isinstance(case, dict) or not isinstance(plan, dict):
        return
    expected_case_id = case.get("case_id")
    if result.get("case_id") != expected_case_id or not isinstance(expected_case_id, str) or not expected_case_id.strip():
        verification.error("CASE_ID", "result.case_id does not match a valid case.case_id.")
    contract = select_source_contract(case, plan, verification)
    if result.get("output_contract") != contract:
        verification.error("CONTRACT_PRESERVATION", "result.output_contract does not deeply equal the source contract.")
    fields = contract_fields(contract)
    if not fields:
        verification.error("CONTRACT_FIELDS", "No result fields were discoverable from the original contract.")
    for field in fields:
        if field not in result:
            verification.error("CONTRACT_RESULT_FIELD", "result.json lacks original contract field: " + field)
    deliverable = result.get("deliverable")
    if not isinstance(deliverable, dict) or deliverable.get("output_contract") != contract:
        verification.error("CONTRACT_DELIVERABLE", "result.deliverable.output_contract does not preserve the source contract.")
    for field in ("uncertainty", "change_records"):
        expected = plan.get(field) if isinstance(plan.get(field), list) else []
        if result.get(field) != expected:
            verification.error("FIELD_FIDELITY", "result.%s differs from the plan records." % field)
    raw_sources = plan.get("sources") if isinstance(plan.get("sources"), list) else []
    rendered_sources = result.get("sources")
    if not isinstance(rendered_sources, list) or len(rendered_sources) != len(raw_sources):
        verification.error("SOURCE_COUNT", "result.sources does not retain one entry per plan source.")
    else:
        for index, raw in enumerate(raw_sources):
            rendered = rendered_sources[index]
            if not isinstance(rendered, dict):
                verification.error("SOURCE_ENTRY", "Rendered source %d is not an object." % index)
                continue
            if isinstance(raw, dict):
                original = raw.get("verification_status", "unverified")
                expected_status = original if isinstance(original, str) and original in ALLOWED_SOURCE_STATUSES else "unverified"
            else:
                expected_status = "unverified"
            if rendered.get("verification_status") != expected_status:
                verification.error("SOURCE_STATUS", "Source %d was upgraded or altered unexpectedly." % index)
    verification.passed("case_contract_and_record_fidelity")
    return contract


def verify_determinism(case_path, plan_path, output, result, verification):
    renderer = Path(__file__).resolve().with_name("render_plan.py")
    if not renderer.is_file():
        verification.error("RENDERER_MISSING", "Sibling render_plan.py is required for determinism checking.")
        return
    with tempfile.TemporaryDirectory(prefix="plan-delivery-verify-") as temporary:
        rerun = Path(temporary)
        command = [
            sys.executable,
            str(renderer),
            "--case", str(Path(case_path).resolve()),
            "--plan", str(Path(plan_path).resolve()),
            "--output-dir", str(rerun),
        ]
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        expected_status = result.get("status") if isinstance(result, dict) else None
        if expected_status == "success" and completed.returncode != 0:
            verification.error("DETERMINISM_RERUN", "Renderer rerun failed for a successful result: " + completed.stderr.strip())
        if expected_status == "partial" and completed.returncode != 1:
            verification.error("DETERMINISM_RERUN", "Renderer rerun for a partial result must exit 1.")
        for name in ARTIFACTS:
            try:
                original = (output / name).read_bytes()
                repeated = (rerun / name).read_bytes()
            except OSError as exc:
                verification.error("DETERMINISM_READ", "Cannot compare %s: %s" % (name, exc))
                continue
            if original != repeated:
                verification.error("DETERMINISM_BYTES", "Byte-level rerun mismatch for " + name + ".")
    verification.passed("clean_room_byte_determinism")


def verify(case_path, plan_path, output_dir):
    verification = Verification()
    output = Path(output_dir)
    case = read_json(Path(case_path), "case", verification)
    plan = read_json(Path(plan_path), "plan", verification)
    loaded = {name: read_json(output / name, name, verification) for name in ("result.json", "validation-report.json", "manifest.json")}
    result = loaded["result.json"]
    report = loaded["validation-report.json"]
    manifest = loaded["manifest.json"]

    for name in ARTIFACTS:
        if not (output / name).is_file():
            verification.error("ARTIFACT_MISSING", "Required artifact is missing: " + name)
    if isinstance(result, dict):
        status = result.get("status")
        if status != "success":
            verification.error("DELIVERY_STATUS", "result.status must be success for verification success; got " + str(status) + ".")
        if result.get("validation_summary", {}).get("scientific_truth_validated") is not False:
            verification.error("VALIDATION_SCOPE", "Result must not claim scientific truth validation.")
    if isinstance(report, dict):
        if report.get("status") != (result.get("status") if isinstance(result, dict) else None):
            verification.error("REPORT_STATUS", "validation-report.status differs from result.status.")
        if report.get("scope") != "delivery_structure_and_hypothesis_decision_linkage" or report.get("scientific_truth_validated") is not False:
            verification.error("REPORT_SCOPE", "Validation report scope must cover delivery structure and hypothesis decision linkage without claiming scientific truth.")
        if report.get("errors"):
            verification.error("REPORT_ERRORS", "validation-report.json contains renderer errors.")
    if isinstance(manifest, dict) and isinstance(result, dict):
        if manifest.get("case_id") != result.get("case_id") or manifest.get("status") != result.get("status"):
            verification.error("MANIFEST_IDENTITY", "Manifest case_id/status differs from result.json.")

    contract = verify_source_fidelity(case, plan, result, verification)
    verify_hypothesis_decisions(plan, result, verification)
    verify_deliverable_projection(plan, result, contract, verification)
    verify_csv(output, verification)
    verify_manifest(output, manifest, verification)
    verify_determinism(case_path, plan_path, output, result, verification)

    print("verification status=%s errors=%d checks=%s" % (
        "ok" if not verification.errors else "failed",
        len(verification.errors),
        ",".join(verification.checks),
    ))
    for error in verification.errors:
        print("%s: %s" % (error["code"], error["message"]), file=sys.stderr)
    return 0 if not verification.errors else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, help="original UTF-8 case.json")
    parser.add_argument("--plan", required=True, help="original UTF-8 plan.json")
    parser.add_argument("--output-dir", required=True, help="rendered delivery directory")
    args = parser.parse_args()
    try:
        return verify(args.case, args.plan, args.output_dir)
    except OSError as exc:
        print("verification I/O failure: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
