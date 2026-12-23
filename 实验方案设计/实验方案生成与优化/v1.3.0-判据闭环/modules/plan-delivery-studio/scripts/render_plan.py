#!/usr/bin/env python3
"""Deterministically render a structured experiment plan into text artifacts.

Standard library only. This tool checks delivery structure, not scientific truth.
"""

import argparse
import copy
import csv
import hashlib
import io
import json
import sys
from decimal import Decimal, InvalidOperation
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
LIST_SECTIONS = (
    "hypotheses",
    "variables",
    "controls",
    "steps",
    "resources",
    "risks",
    "sources",
    "uncertainty",
    "change_records",
)
ALLOWED_SOURCE_STATUSES = {"verified", "unverified", "inaccessible", "not_applicable"}
CORE_PROJECTION_SECTIONS = ("hypotheses", "variables", "controls", "steps", "resources", "risks")
SCHEDULE_HEADER = (
    "step_id",
    "title",
    "depends_on",
    "duration_minutes",
    "earliest_start_minutes",
    "earliest_end_minutes",
    "schedule_status",
)
BUDGET_HEADER = (
    "row_type",
    "resource_id",
    "name",
    "quantity",
    "unit",
    "unit_price",
    "currency",
    "line_total",
    "status",
    "notes",
)
PARAMETER_HEADER = (
    "category",
    "item_id",
    "name",
    "role",
    "value",
    "unit",
    "step_id",
    "notes",
)
RISK_HEADER = (
    "risk_id",
    "description",
    "trigger",
    "likelihood",
    "impact",
    "mitigation",
    "stop_criterion",
    "diagnostic",
    "contingency",
    "owner",
    "status",
)


class Issues:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, code, message, pointer=""):
        self.errors.append({"code": code, "message": message, "pointer": pointer})

    def warning(self, code, message, pointer=""):
        self.warnings.append({"code": code, "message": message, "pointer": pointer})


def reject_constant(value):
    raise ValueError("non-finite JSON number: " + value)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key: " + key)
        result[key] = value
    return result


def load_json(path, role, issues):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        issues.error("INPUT_READ_ERROR", "%s could not be read as UTF-8: %s" % (role, exc.strerror or type(exc).__name__), "/" + role)
        return {}
    try:
        value = json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        issues.error("INPUT_JSON_ERROR", "%s is not valid, unique-key JSON: %s" % (role, exc), "/" + role)
        return {}
    if not isinstance(value, dict):
        issues.error("INPUT_ROOT_ERROR", role + " must be a JSON object.", "/" + role)
        return {}
    return value


def as_list(value):
    return value if isinstance(value, list) else []


def as_dict(value):
    return value if isinstance(value, dict) else {}


def text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return str(value)


def decimal_value(value):
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def decimal_text(value):
    if value is None:
        return ""
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return "0" if rendered in ("", "-0") else rendered


def markdown_text(value):
    return text(value).replace("|", "\\|").replace("\r", " ").replace("\n", "<br>")


def csv_bytes(header, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def select_output_contract(case, plan, issues):
    """Return the original contract without imposing a private file schema."""
    deliverable = as_dict(plan.get("deliverable"))
    case_has = "output_contract" in case
    plan_has = "output_contract" in deliverable
    case_contract = case.get("output_contract")
    plan_contract = deliverable.get("output_contract")
    if case_has and plan_has and case_contract != plan_contract:
        issues.error(
            "OUTPUT_CONTRACT_MISMATCH",
            "case and plan.deliverable output_contract copies differ; the case copy is authoritative.",
            "/plan/deliverable/output_contract",
        )
    selected = case_contract if case_has else plan_contract
    if not case_has:
        issues.error(
            "OUTPUT_CONTRACT_MISSING",
            "The original case has no output_contract; any fallback remains partial.",
            "/case/output_contract",
        )
    if selected is None:
        issues.error("OUTPUT_CONTRACT_NULL", "output_contract must not be null.", "/case/output_contract")
        return {}
    return copy.deepcopy(selected)


def contract_field_names(contract):
    """Discover top-level result fields in common output_contract shapes."""
    names = []

    def add_collection(collection):
        if isinstance(collection, list):
            for item in collection:
                if isinstance(item, str) and item.strip():
                    names.append(item.strip())
                elif isinstance(item, dict):
                    candidate = next((item.get(key) for key in ("name", "field", "key", "id") if isinstance(item.get(key), str) and item.get(key).strip()), None)
                    if candidate:
                        names.append(candidate.strip())
                    elif len(item) == 1 and isinstance(next(iter(item)), str):
                        names.append(next(iter(item)))
        elif isinstance(collection, dict):
            names.extend(str(name) for name in collection)

    if isinstance(contract, list):
        add_collection(contract)
    elif isinstance(contract, dict):
        if "fields" in contract:
            add_collection(contract["fields"])
        elif "properties" in contract:
            add_collection(contract["properties"])
        else:
            add_collection(contract)
    return list(dict.fromkeys(names))


def normalize_sources(raw_sources, issues):
    normalized = []
    for index, raw in enumerate(as_list(raw_sources)):
        pointer = "/plan/sources/%d" % index
        if not isinstance(raw, dict):
            issues.error("SOURCE_RECORD_TYPE", "Source entries must be objects; raw value retained.", pointer)
            normalized.append({"raw_value": copy.deepcopy(raw), "verification_status": "unverified"})
            continue
        item = copy.deepcopy(raw)
        original = item.get("verification_status", "unverified")
        if not isinstance(original, str) or original not in ALLOWED_SOURCE_STATUSES:
            issues.error("SOURCE_STATUS", "Unknown source status was conservatively changed to unverified.", pointer + "/verification_status")
            item["original_verification_status"] = copy.deepcopy(original)
            item["verification_status"] = "unverified"
        elif "verification_status" not in item:
            issues.warning("SOURCE_STATUS_DEFAULT", "Missing source status recorded as unverified.", pointer + "/verification_status")
            item["verification_status"] = "unverified"
        normalized.append(item)
    return normalized


def build_schedule(steps, issues):
    entries = []
    by_id = {}
    for index, raw in enumerate(as_list(steps)):
        pointer = "/plan/steps/%d" % index
        if not isinstance(raw, dict):
            issues.error("STEP_RECORD_TYPE", "Step entries must be objects.", pointer)
            continue
        step_id = raw.get("id")
        if not isinstance(step_id, str) or not step_id.strip():
            issues.error("STEP_ID", "Each step needs a non-empty string id.", pointer + "/id")
            continue
        step_id = step_id.strip()
        if step_id in by_id:
            issues.error("STEP_ID_DUPLICATE", "Duplicate step id: " + step_id, pointer + "/id")
            continue
        duration = decimal_value(raw.get("duration_minutes"))
        duration_valid = duration is not None and duration >= 0
        if not duration_valid:
            issues.error("STEP_DURATION", "duration_minutes must be a finite non-negative number.", pointer + "/duration_minutes")
        raw_dependencies = raw.get("depends_on")
        dependencies = []
        blocked = not duration_valid
        if not isinstance(raw_dependencies, list) or any(not isinstance(item, str) or not item.strip() for item in raw_dependencies):
            issues.error("STEP_DEPENDENCIES", "depends_on must be a list of non-empty step ids.", pointer + "/depends_on")
            blocked = True
        else:
            dependencies = [item.strip() for item in raw_dependencies]
            if len(dependencies) != len(set(dependencies)):
                issues.error("STEP_DEPENDENCIES", "Duplicate dependencies are not allowed.", pointer + "/depends_on")
                dependencies = list(dict.fromkeys(dependencies))
        entry = {
            "index": index,
            "id": step_id,
            "title": text(raw.get("title", step_id)),
            "duration": duration if duration_valid else None,
            "dependencies": dependencies,
            "blocked": blocked,
            "start": None,
            "end": None,
            "status": "invalid_duration" if not duration_valid else "pending",
        }
        entries.append(entry)
        by_id[step_id] = entry
    if not entries:
        issues.error("STEPS_EMPTY", "At least one valid step is required for scheduling.", "/plan/steps")

    for entry in entries:
        for dependency in entry["dependencies"]:
            if dependency not in by_id:
                issues.error(
                    "DEPENDENCY_MISSING",
                    "Step %s depends on missing step %s." % (entry["id"], dependency),
                    "/plan/steps/%d/depends_on" % entry["index"],
                )
                entry["blocked"] = True
                entry["status"] = "missing_dependency"

    # Detect cycles independently of missing dependencies so diagnostics stay specific.
    state = {}
    stack = []
    cycle_nodes = set()

    def visit(step_id):
        state[step_id] = 1
        stack.append(step_id)
        for dependency in by_id[step_id]["dependencies"]:
            if dependency not in by_id:
                continue
            if state.get(dependency, 0) == 0:
                visit(dependency)
            elif state.get(dependency) == 1:
                start = stack.index(dependency)
                cycle_nodes.update(stack[start:])
        stack.pop()
        state[step_id] = 2

    for entry in entries:
        if state.get(entry["id"], 0) == 0:
            visit(entry["id"])
    if cycle_nodes:
        ordered_cycle = [entry["id"] for entry in entries if entry["id"] in cycle_nodes]
        issues.error("DEPENDENCY_CYCLE", "Dependency cycle involves: " + ", ".join(ordered_cycle), "/plan/steps")

    indegree = {
        entry["id"]: sum(1 for dependency in entry["dependencies"] if dependency in by_id)
        for entry in entries
    }
    children = {entry["id"]: [] for entry in entries}
    for entry in entries:
        for dependency in entry["dependencies"]:
            if dependency in by_id:
                children[dependency].append(entry["id"])
    processed = set()
    while True:
        ready = [
            entry for entry in entries
            if entry["id"] not in processed and not entry["blocked"] and indegree[entry["id"]] == 0
        ]
        if not ready:
            break
        entry = ready[0]
        dependency_ends = [by_id[item]["end"] for item in entry["dependencies"]]
        start = max(dependency_ends) if dependency_ends else Decimal(0)
        entry["start"] = start
        entry["end"] = start + entry["duration"]
        entry["status"] = "scheduled"
        processed.add(entry["id"])
        for child in children[entry["id"]]:
            indegree[child] -= 1

    rows = []
    for entry in entries:
        if entry["id"] not in processed:
            if entry["id"] in cycle_nodes:
                entry["status"] = "cycle"
            elif entry["status"] == "pending":
                entry["status"] = "unresolved_dependency"
        rows.append((
            entry["id"],
            entry["title"],
            ";".join(entry["dependencies"]),
            decimal_text(entry["duration"]),
            decimal_text(entry["start"]),
            decimal_text(entry["end"]),
            entry["status"],
        ))
    return rows


def build_budget(resources, issues):
    rows = []
    groups = {}
    seen_ids = set()
    for index, raw in enumerate(as_list(resources)):
        pointer = "/plan/resources/%d" % index
        if not isinstance(raw, dict):
            issues.error("RESOURCE_RECORD_TYPE", "Resource entries must be objects.", pointer)
            continue
        resource_id = text(raw.get("id")).strip()
        if not resource_id:
            issues.error("RESOURCE_ID", "Each resource needs a non-empty id.", pointer + "/id")
        elif resource_id in seen_ids:
            issues.error("RESOURCE_ID_DUPLICATE", "Duplicate resource id: " + resource_id, pointer + "/id")
        seen_ids.add(resource_id)
        name = text(raw.get("name"))
        unit = text(raw.get("unit"))
        currency = text(raw.get("currency")).strip().upper()
        quantity = decimal_value(raw.get("quantity"))
        quantity_valid = quantity is not None and quantity >= 0
        if not quantity_valid:
            issues.error("RESOURCE_QUANTITY", "quantity must be a finite non-negative number.", pointer + "/quantity")
        price = decimal_value(raw.get("unit_price"))
        price_valid = price is not None and price >= 0
        price_missing = raw.get("unit_price") is None or raw.get("unit_price") == ""
        if price_missing:
            issues.error("RESOURCE_PRICE_MISSING", "unit_price is unknown; no price was invented.", pointer + "/unit_price")
        elif not price_valid:
            issues.error("RESOURCE_PRICE", "unit_price must be a finite non-negative number or null when unknown.", pointer + "/unit_price")
        if not currency:
            issues.error("RESOURCE_CURRENCY", "A currency code is required; no conversion is performed.", pointer + "/currency")
        total = quantity * price if quantity_valid and price_valid else None
        if total is not None and currency:
            status = "priced"
        elif price_missing:
            status = "price_missing"
        else:
            status = "invalid_cost"
        if currency:
            group = groups.setdefault(currency, {"total": Decimal(0), "complete": True, "known": False})
            if total is None:
                group["complete"] = False
            else:
                group["total"] += total
                group["known"] = True
        rows.append((
            "item",
            resource_id,
            name,
            decimal_text(quantity) if quantity_valid else "",
            unit,
            decimal_text(price) if price_valid else "",
            currency,
            decimal_text(total),
            status,
            text(raw.get("notes")),
        ))
    for currency in sorted(groups):
        group = groups[currency]
        rows.append((
            "currency_total",
            "",
            "Currency subtotal",
            "",
            "",
            "",
            currency,
            decimal_text(group["total"]) if group["known"] else "",
            "complete" if group["complete"] else "incomplete",
            "Known line items only" if not group["complete"] else "No currency conversion",
        ))
    return rows


def build_parameters(variables, controls, steps, issues):
    rows = []

    def add_records(raw_records, category):
        for index, raw in enumerate(as_list(raw_records)):
            if not isinstance(raw, dict):
                issues.error("PARAMETER_RECORD_TYPE", category + " entries must be objects.", "/plan/%s/%d" % (category, index))
                continue
            rows.append((
                "variable" if category == "variables" else "control",
                text(raw.get("id")),
                text(raw.get("name")),
                text(raw.get("role")),
                text(raw.get("value")),
                text(raw.get("unit")),
                "",
                text(raw.get("notes")),
            ))

    add_records(variables, "variables")
    add_records(controls, "controls")
    for step_index, step in enumerate(as_list(steps)):
        if not isinstance(step, dict):
            continue
        parameters = step.get("parameters", [])
        if not isinstance(parameters, list):
            issues.error("STEP_PARAMETERS", "step.parameters must be a list when present.", "/plan/steps/%d/parameters" % step_index)
            continue
        for parameter_index, raw in enumerate(parameters):
            if not isinstance(raw, dict):
                issues.error("PARAMETER_RECORD_TYPE", "Step parameter entries must be objects.", "/plan/steps/%d/parameters/%d" % (step_index, parameter_index))
                continue
            rows.append((
                "step_parameter",
                text(raw.get("id")),
                text(raw.get("name")),
                text(raw.get("role", "parameter")),
                text(raw.get("value")),
                text(raw.get("unit")),
                text(step.get("id")),
                text(raw.get("notes")),
            ))
    return rows


def build_risks(risks, issues):
    rows = []
    for index, raw in enumerate(as_list(risks)):
        if not isinstance(raw, dict):
            issues.error("RISK_RECORD_TYPE", "Risk entries must be objects.", "/plan/risks/%d" % index)
            continue
        rows.append(tuple(text(raw.get(key)) for key in ("id", "description", "trigger", "likelihood", "impact", "mitigation", "stop_criterion", "diagnostic", "contingency", "owner", "status")))
    return rows


def validate_hypothesis_decisions(hypotheses, variables, controls, issues):
    """Require an executable, linked decision rule for every hypothesis."""
    variable_records = {}
    for index, raw in enumerate(as_list(variables)):
        if not isinstance(raw, dict):
            continue
        variable_id = raw.get("id")
        if not isinstance(variable_id, str) or not variable_id.strip():
            issues.error("VARIABLE_ID", "Each hypothesis-linked variable needs a non-empty string id.", "/plan/variables/%d/id" % index)
            continue
        variable_id = variable_id.strip()
        if variable_id in variable_records:
            issues.error("VARIABLE_ID_DUPLICATE", "Duplicate variable id: " + variable_id, "/plan/variables/%d/id" % index)
            continue
        variable_records[variable_id] = raw

    control_ids = set()
    for index, raw in enumerate(as_list(controls)):
        if not isinstance(raw, dict):
            continue
        control_id = raw.get("id")
        if not isinstance(control_id, str) or not control_id.strip():
            issues.error("CONTROL_ID", "Each hypothesis-linked control needs a non-empty string id.", "/plan/controls/%d/id" % index)
            continue
        control_id = control_id.strip()
        if control_id in control_ids:
            issues.error("CONTROL_ID_DUPLICATE", "Duplicate control id: " + control_id, "/plan/controls/%d/id" % index)
        control_ids.add(control_id)

    hypothesis_ids = set()
    decision_fields = ("comparison", "effect_rule", "null_rule", "inconclusive_rule", "exclusion_rule", "scope")
    for index, raw in enumerate(as_list(hypotheses)):
        pointer = "/plan/hypotheses/%d" % index
        if not isinstance(raw, dict):
            issues.error("HYPOTHESIS_RECORD_TYPE", "Hypothesis entries must be objects.", pointer)
            continue
        hypothesis_id = raw.get("id")
        if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
            issues.error("HYPOTHESIS_ID", "Each hypothesis needs a non-empty string id.", pointer + "/id")
            hypothesis_id = "index %d" % index
        else:
            hypothesis_id = hypothesis_id.strip()
            if hypothesis_id in hypothesis_ids:
                issues.error("HYPOTHESIS_ID_DUPLICATE", "Duplicate hypothesis id: " + hypothesis_id, pointer + "/id")
            hypothesis_ids.add(hypothesis_id)
        if not isinstance(raw.get("statement"), str) or not raw.get("statement").strip():
            issues.error("HYPOTHESIS_STATEMENT", "A hypothesis needs a testable statement.", pointer + "/statement")
        for field in decision_fields:
            if not isinstance(raw.get(field), str) or not raw.get(field).strip():
                issues.error(
                    "HYPOTHESIS_DECISION_FIELD",
                    "Hypothesis %s needs non-empty %s." % (hypothesis_id, field),
                    pointer + "/" + field,
                )

        linked_variables = {}
        for field, expected_role in (("independent_variable_id", "independent"), ("dependent_variable_id", "dependent")):
            variable_id = raw.get(field)
            if not isinstance(variable_id, str) or not variable_id.strip():
                issues.error("HYPOTHESIS_VARIABLE_LINK", "Hypothesis %s needs %s." % (hypothesis_id, field), pointer + "/" + field)
                continue
            variable_id = variable_id.strip()
            variable = variable_records.get(variable_id)
            if variable is None:
                issues.error("HYPOTHESIS_VARIABLE_LINK", "Hypothesis %s references unknown variable %s." % (hypothesis_id, variable_id), pointer + "/" + field)
                continue
            actual_role = variable.get("role")
            if actual_role != expected_role:
                issues.error(
                    "HYPOTHESIS_VARIABLE_ROLE",
                    "Hypothesis %s links %s as %s, but its role is %s." % (hypothesis_id, variable_id, expected_role, text(actual_role)),
                    pointer + "/" + field,
                )
            linked_variables[expected_role] = variable
        if raw.get("independent_variable_id") == raw.get("dependent_variable_id") and raw.get("independent_variable_id") is not None:
            issues.error("HYPOTHESIS_VARIABLE_LINK", "Independent and dependent variables must be distinct.", pointer)

        independent = linked_variables.get("independent")
        if independent is not None:
            if not text(independent.get("value")).strip() or not isinstance(independent.get("unit"), str) or not independent.get("unit").strip():
                issues.error("INDEPENDENT_OPERATION", "Independent variable %s needs explicit levels/value and string unit." % raw.get("independent_variable_id"), pointer + "/independent_variable_id")
        dependent = linked_variables.get("dependent")
        if dependent is not None:
            if not isinstance(dependent.get("measurement"), str) or not dependent.get("measurement").strip() or not isinstance(dependent.get("unit"), str) or not dependent.get("unit").strip():
                issues.error("DEPENDENT_MEASUREMENT", "Dependent variable %s needs measurement and string unit." % raw.get("dependent_variable_id"), pointer + "/dependent_variable_id")

        raw_controls = raw.get("control_ids")
        if not isinstance(raw_controls, list) or not raw_controls:
            issues.error("HYPOTHESIS_CONTROL_LINK", "Hypothesis %s needs a non-empty control_ids list." % hypothesis_id, pointer + "/control_ids")
        else:
            for control_index, control_id in enumerate(raw_controls):
                if not isinstance(control_id, str) or not control_id.strip() or control_id.strip() not in control_ids:
                    issues.error("HYPOTHESIS_CONTROL_LINK", "Hypothesis %s references an unknown or invalid control." % hypothesis_id, pointer + "/control_ids/%d" % control_index)


def markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    if rows:
        for row in rows:
            lines.append("| " + " | ".join(markdown_text(value) for value in row) + " |")
    else:
        lines.append("| " + " | ".join("(none)" if index == 0 else "" for index in range(len(header))) + " |")
    return lines


def build_markdown(case, result, schedule_rows, budget_rows, parameter_rows, risk_rows):
    plan = result
    lines = [
        "# 实验计划交付：" + text(case.get("title") or result.get("case_id") or "未命名案例"),
        "",
        "> 本文件是结构化计划的确定性渲染；机检只证明交付结构与内部一致性，不证明科学真实性、来源真实性或可执行安全性。",
        "",
        "- case_id：`" + text(result.get("case_id")) + "`",
        "- 交付状态：`" + result["status"] + "`",
        "- 合成示例：`" + text(bool(case.get("synthetic") or plan.get("synthetic"))) + "`",
        "",
        "## Objective",
        "",
        text(plan.get("objective")) or "（缺失）",
        "",
        "## Hypotheses and precommitted decision rules",
        "",
    ]
    hypotheses = as_list(plan.get("hypotheses"))
    if hypotheses:
        for item in hypotheses:
            if not isinstance(item, dict):
                lines.extend(["- 无效假设记录：" + text(item), ""])
                continue
            lines.extend([
                "### " + text(item.get("id", "未命名假设")),
                "",
                text(item.get("statement")),
                "",
                "- Comparison：" + text(item.get("comparison")),
                "- Independent variable：`" + text(item.get("independent_variable_id")) + "`",
                "- Dependent variable：`" + text(item.get("dependent_variable_id")) + "`",
                "- Controls：" + text(item.get("control_ids")),
                "- Effect rule：" + text(item.get("effect_rule")),
                "- Scientifically valid null：" + text(item.get("null_rule")),
                "- Technically inconclusive：" + text(item.get("inconclusive_rule")),
                "- Exclusion rule：" + text(item.get("exclusion_rule")),
                "- Scope：" + text(item.get("scope")),
                "",
            ])
    else:
        lines.append("- （无）")
    lines.extend(["", "## Variables", ""])
    variable_rows = [(text(item.get("id")), text(item.get("name")), text(item.get("role")), text(item.get("value")), text(item.get("unit"))) for item in as_list(plan.get("variables")) if isinstance(item, dict)]
    lines.extend(markdown_table(("ID", "Name", "Role", "Value", "Unit"), variable_rows))
    lines.extend(["", "## Controls", ""])
    control_rows = [(text(item.get("id")), text(item.get("name")), text(item.get("value")), text(item.get("unit")), text(item.get("notes"))) for item in as_list(plan.get("controls")) if isinstance(item, dict)]
    lines.extend(markdown_table(("ID", "Name", "Value", "Unit", "Notes"), control_rows))
    lines.extend(["", "## Steps and dependency schedule", ""])
    for index, step in enumerate(as_list(plan.get("steps")), 1):
        if isinstance(step, dict):
            lines.append("%d. **%s** (`%s`)：%s" % (index, text(step.get("title", step.get("id"))), text(step.get("id")), text(step.get("description"))))
        else:
            lines.append("%d. 无效步骤记录：%s" % (index, text(step)))
    lines.extend(["", markdown_table(SCHEDULE_HEADER, schedule_rows)[0], markdown_table(SCHEDULE_HEADER, schedule_rows)[1]])
    lines.extend(markdown_table(SCHEDULE_HEADER, schedule_rows)[2:])
    lines.extend(["", "## Resources and budget", ""])
    lines.extend(markdown_table(BUDGET_HEADER, budget_rows))
    lines.extend(["", "## Parameter register", ""])
    lines.extend(markdown_table(PARAMETER_HEADER, parameter_rows))
    lines.extend(["", "## Risk register", ""])
    lines.extend(markdown_table(RISK_HEADER, risk_rows))
    lines.extend(["", "## Sources（保留声明，不自动核实）", ""])
    sources = as_list(plan.get("sources"))
    if sources:
        for source in sources:
            if isinstance(source, dict):
                lines.append("- `%s` **%s** — `%s`；%s；%s" % (
                    text(source.get("id")),
                    text(source.get("title")),
                    text(source.get("verification_status", "unverified")),
                    text(source.get("locator")) or "无定位信息",
                    text(source.get("notes")),
                ))
            else:
                lines.append("- " + text(source))
    else:
        lines.append("- （无；不得据此推断已有证据支持）")
    lines.extend(["", "## Uncertainty", ""])
    uncertainty = as_list(plan.get("uncertainty"))
    lines.extend(["- " + text(item.get("description", item)) if isinstance(item, dict) else "- " + text(item) for item in uncertainty] or ["- （未记录）"])
    lines.extend(["", "## Change records", ""])
    changes = as_list(plan.get("change_records"))
    lines.extend(["- " + text(item) for item in changes] or ["- （未记录）"])
    lines.extend(["", "## Deliverable / output_contract", "", "```json", json.dumps(result.get("output_contract", {}), ensure_ascii=False, indent=2, allow_nan=False), "```", ""])
    return "\n".join(lines).encode("utf-8")


def projection_tokens(pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/") or pointer == "/":
        raise ValueError("projection pointers must name a value below the document root")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer.split("/")[1:]]


def projection_source(document, pointer):
    current = document
    for token in projection_tokens(pointer):
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def project_deliverable(plan, deliverable, contract_fields, issues):
    """Populate scored contract values from one canonical scientific source."""
    bindings = plan.get("deliverable_bindings")
    if not isinstance(bindings, list):
        issues.error(
            "DELIVERABLE_BINDINGS",
            "plan.deliverable_bindings must be a list covering all six scientific core sections.",
            "/plan/deliverable_bindings",
        )
        bindings = []
    declared_fields = set(contract_fields)
    covered = set()
    destinations = set()
    for index, binding in enumerate(bindings):
        pointer = "/plan/deliverable_bindings/" + str(index)
        if not isinstance(binding, dict):
            issues.error("DELIVERABLE_BINDING", "Every projection binding must be an object.", pointer)
            continue
        source_pointer = binding.get("from")
        destination_pointer = binding.get("to")
        try:
            source_tokens = projection_tokens(source_pointer)
            destination_tokens = projection_tokens(destination_pointer)
            source_value = projection_source(plan, source_pointer)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            issues.error("DELIVERABLE_BINDING_POINTER", "Invalid projection binding: " + str(exc), pointer)
            continue
        if not destination_tokens or destination_tokens[0] not in declared_fields:
            issues.error(
                "DELIVERABLE_BINDING_CONTRACT",
                "Projection destination must start with an original output_contract field.",
                pointer + "/to",
            )
            continue
        if destination_pointer in destinations:
            issues.error("DELIVERABLE_BINDING_DUPLICATE", "Projection destinations must be unique.", pointer + "/to")
            continue
        destinations.add(destination_pointer)
        if len(source_tokens) == 1 and source_tokens[0] in CORE_PROJECTION_SECTIONS:
            section = source_tokens[0]
            if section in covered:
                issues.error("DELIVERABLE_BINDING_DUPLICATE", "A core section is projected more than once.", pointer + "/from")
                continue
            if not isinstance(source_value, list) or not source_value:
                issues.error(
                    "DELIVERABLE_BINDING_EMPTY",
                    "Core scientific projections require a non-empty canonical list: " + section,
                    pointer + "/from",
                )
                continue
            covered.add(section)
        current = deliverable
        try:
            for token in destination_tokens[:-1]:
                if token not in current:
                    current[token] = {}
                if not isinstance(current[token], dict):
                    raise TypeError("destination parent is not an object")
                current = current[token]
            current[destination_tokens[-1]] = copy.deepcopy(source_value)
        except (TypeError, AttributeError) as exc:
            issues.error("DELIVERABLE_BINDING_DESTINATION", str(exc), pointer + "/to")
    for section in CORE_PROJECTION_SECTIONS:
        if section not in covered:
            issues.error(
                "DELIVERABLE_BINDING_MISSING",
                "Original contract payload lacks a canonical projection for " + section + ".",
                "/plan/deliverable_bindings",
            )


def render(case_path, plan_path, output_dir):
    issues = Issues()
    case = load_json(case_path, "case", issues)
    plan = load_json(plan_path, "plan", issues)

    case_id = case.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        issues.error("CASE_ID", "case.case_id must be a non-empty string.", "/case/case_id")
        case_id = case_id if isinstance(case_id, str) else None
    else:
        case_id = case_id.strip()

    objective = plan.get("objective", "")
    if not isinstance(objective, str) or not objective.strip():
        issues.error("OBJECTIVE", "plan.objective must be a non-empty string.", "/plan/objective")
        objective = text(objective)
    for section in LIST_SECTIONS:
        if section not in plan or not isinstance(plan.get(section), list):
            issues.error("PLAN_SECTION", "plan.%s must be present as a list." % section, "/plan/" + section)
    if not isinstance(plan.get("deliverable"), dict):
        issues.error("DELIVERABLE", "plan.deliverable must be an object.", "/plan/deliverable")
    for section in ("hypotheses", "variables", "controls", "resources", "risks", "sources", "uncertainty", "change_records"):
        if isinstance(plan.get(section), list) and not plan.get(section):
            issues.warning("SECTION_EMPTY", "plan.%s is empty; review whether this is intentional." % section, "/plan/" + section)

    validate_hypothesis_decisions(plan.get("hypotheses"), plan.get("variables"), plan.get("controls"), issues)

    output_contract = select_output_contract(case, plan, issues)
    fields = contract_field_names(output_contract)
    deliverable = copy.deepcopy(as_dict(plan.get("deliverable")))
    project_deliverable(plan, deliverable, fields, issues)
    deliverable["output_contract"] = copy.deepcopy(output_contract)
    sources = normalize_sources(plan.get("sources"), issues)
    schedule_rows = build_schedule(plan.get("steps"), issues)
    budget_rows = build_budget(plan.get("resources"), issues)
    parameter_rows = build_parameters(plan.get("variables"), plan.get("controls"), plan.get("steps"), issues)
    risk_rows = build_risks(plan.get("risks"), issues)

    # Contract-defined deliverable keys are projected to result.json's top level.
    # Canonical plan fields are defaults; authoritative identity and honest
    # runtime status cannot be overwritten by a deliverable payload.
    result = copy.deepcopy(deliverable)
    defaults = {
        "schema_version": "1.0",
        "synthetic": bool(case.get("synthetic") or plan.get("synthetic")),
        "objective": objective,
        "hypotheses": copy.deepcopy(as_list(plan.get("hypotheses"))),
        "variables": copy.deepcopy(as_list(plan.get("variables"))),
        "controls": copy.deepcopy(as_list(plan.get("controls"))),
        "steps": copy.deepcopy(as_list(plan.get("steps"))),
        "resources": copy.deepcopy(as_list(plan.get("resources"))),
        "risks": copy.deepcopy(as_list(plan.get("risks"))),
        "deliverable": deliverable,
    }
    for key, value in defaults.items():
        if key not in result:
            result[key] = value
    result["case_id"] = case_id
    result["sources"] = sources
    result["uncertainty"] = copy.deepcopy(as_list(plan.get("uncertainty")))
    result["change_records"] = copy.deepcopy(as_list(plan.get("change_records")))
    result["output_contract"] = copy.deepcopy(output_contract)
    if not fields:
        issues.error("OUTPUT_CONTRACT_FIELDS", "No result fields could be discovered from output_contract.", "/case/output_contract")
    for field in fields:
        if field not in result:
            issues.error("OUTPUT_FIELD_MISSING", "Original output_contract field is missing from result: " + field, "/result/" + field)
    status = "partial" if issues.errors else "success"
    result["status"] = status
    result["validation_summary"] = {
        "error_count": len(issues.errors),
        "warning_count": len(issues.warnings),
        "scientific_truth_validated": False,
    }
    report = {
        "schema_version": "1.0",
        "case_id": case_id,
        "status": status,
        "scope": "delivery_structure_and_hypothesis_decision_linkage",
        "scientific_truth_validated": False,
        "errors": issues.errors,
        "warnings": issues.warnings,
        "checks": {
            "case_id": "checked",
            "required_plan_sections": "checked",
            "hypothesis_decision_traceability": "checked",
            "output_contract_preserved": "checked",
            "canonical_contract_projection": "checked",
            "dependency_dag": "checked",
            "decimal_budget": "checked",
            "source_status_upgrade": "not_performed",
            "deterministic_timestamps": "none",
        },
        "expected_artifacts": list(ARTIFACTS),
    }

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    # Write a usable result and report before any non-zero validation exit.
    (output / "result.json").write_bytes(json_bytes(result))
    (output / "validation-report.json").write_bytes(json_bytes(report))
    (output / "experiment-plan.md").write_bytes(build_markdown(case, result, schedule_rows, budget_rows, parameter_rows, risk_rows))
    (output / "schedule.csv").write_bytes(csv_bytes(SCHEDULE_HEADER, schedule_rows))
    (output / "budget.csv").write_bytes(csv_bytes(BUDGET_HEADER, budget_rows))
    (output / "parameter-register.csv").write_bytes(csv_bytes(PARAMETER_HEADER, parameter_rows))
    (output / "risk-register.csv").write_bytes(csv_bytes(RISK_HEADER, risk_rows))

    files = []
    for name in sorted(set(ARTIFACTS) - {"manifest.json"}):
        data = (output / name).read_bytes()
        files.append({"path": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    manifest = {
        "manifest_version": "1.0",
        "case_id": case_id,
        "status": status,
        "hash_algorithm": "SHA-256",
        "manifest_excludes": ["manifest.json"],
        "files": files,
    }
    (output / "manifest.json").write_bytes(json_bytes(manifest))
    print("render status=%s errors=%d warnings=%d output=%s" % (status, len(issues.errors), len(issues.warnings), output))
    return 1 if issues.errors else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, help="UTF-8 case.json")
    parser.add_argument("--plan", required=True, help="UTF-8 plan.json")
    parser.add_argument("--output-dir", required=True, help="artifact output directory")
    args = parser.parse_args()
    try:
        return render(args.case, args.plan, args.output_dir)
    except (OSError, UnicodeError) as exc:
        print("render could not write/read delivery files: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
