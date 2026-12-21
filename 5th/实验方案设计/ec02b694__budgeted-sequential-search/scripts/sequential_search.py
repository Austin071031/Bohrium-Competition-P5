#!/usr/bin/env python3
"""Deterministic, budgeted multi-response sequential experimental search.

Standard library only. Decimal arithmetic is used for all scientific calculations.
This tool ranks finite-domain candidates; it does not execute experiments or claim
statistical convergence.
"""

import argparse
import csv
import hashlib
import itertools
import json
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path

getcontext().prec = 50
D0 = Decimal("0")
D1 = Decimal("1")
ABSOLUTE_CANDIDATE_CAP = 50000
DEFAULT_CANDIDATE_CAP = 10000


class SearchError(Exception):
    def __init__(self, code, message, path="", error_class="cannot_judge"):
        super().__init__(message)
        self.code = code
        self.message = message
        self.path = path
        self.error_class = error_class

    def as_dict(self):
        return {
            "code": self.code,
            "message": self.message,
            "path": self.path,
            "error_class": self.error_class,
        }


def dec(value, path="value"):
    if isinstance(value, bool) or value is None:
        raise SearchError("invalid_number", "Expected a finite number, not bool/null.", path)
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise SearchError("invalid_number", "Expected a finite number.", path)
    if not result.is_finite():
        raise SearchError("invalid_number", "Expected a finite number.", path)
    return result


def integer(value, path, minimum=None):
    number = dec(value, path)
    if number != number.to_integral_value():
        raise SearchError("invalid_integer", "Expected an integer.", path)
    result = int(number)
    if minimum is not None and result < minimum:
        raise SearchError("invalid_integer", "Integer is below its minimum.", path)
    return result


def decimal_text(value):
    value = dec(value)
    if value == 0:
        return "0"
    rounded = value.quantize(Decimal("0.000000000001")).normalize()
    text = format(rounded, "f")
    return text


def json_ready(value):
    if isinstance(value, Decimal):
        text = decimal_text(value)
        if "." not in text:
            return int(text)
        return float(text)
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    return value


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(json_ready(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


def read_json(path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle, parse_float=Decimal)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_params(parameters):
    return json.dumps(json_ready(parameters), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def contract_fields(output_contract):
    """Return (original_name, specification) pairs without renaming fields."""
    if output_contract is None:
        return []
    fields = output_contract
    if isinstance(output_contract, dict):
        if "fields" in output_contract:
            fields = output_contract["fields"]
        elif "properties" in output_contract:
            fields = output_contract["properties"]
    result = []
    if isinstance(fields, dict):
        for name, spec in fields.items():
            if name in {"required", "additionalProperties", "$schema"} and fields is not output_contract:
                continue
            result.append((str(name), spec))
    elif isinstance(fields, list):
        for item in fields:
            if isinstance(item, str):
                result.append((item, {"type": "string"}))
            elif isinstance(item, dict):
                name = item.get("name", item.get("key", item.get("field")))
                if name is not None:
                    result.append((str(name), item))
    return result


def expected_shape(spec):
    if not isinstance(spec, dict):
        return "string"
    for key in ("default", "example", "value"):
        value = spec.get(key)
        if isinstance(value, dict):
            return "object"
        if isinstance(value, list):
            return "array"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, (int, float, Decimal)):
            return "number"
        if isinstance(value, str):
            return "string"
    kind = spec.get("type", spec.get("shape"))
    if isinstance(kind, list) and kind:
        kind = next((entry for entry in kind if entry != "null"), kind[0])
    if isinstance(kind, str) and kind.lower() in {"object", "array", "string", "number", "integer", "boolean"}:
        return {"integer": "number"}.get(kind.lower(), kind.lower())
    if "properties" in spec:
        return "object"
    if "items" in spec:
        return "array"
    return "string"


def category_for(name):
    lowered = name.lower()
    if any(token in lowered for token in ("confirm", "approval", "expert")) or "确认" in name:
        return "confirmation_items"
    if any(token in lowered for token in ("risk", "evidence", "rationale", "source")) or any(token in name for token in ("风险", "依据")):
        return "evidence_and_risks"
    if any(token in lowered for token in ("plan", "experiment", "design", "proposal", "scheme")) or "方案" in name:
        return "experiment_plan"
    if any(token in lowered for token in ("search", "batch", "optim", "recommend", "parameter")) or "参数" in name:
        return "search_summary"
    return "deliverable_summary"


def as_lines(value):
    if value is None:
        return []
    if isinstance(value, list):
        output = []
        for item in value:
            if isinstance(item, dict):
                output.append(json.dumps(json_ready(item), ensure_ascii=False, sort_keys=True))
            else:
                output.append(str(item))
        return output
    if isinstance(value, dict):
        return [f"{key}: {value[key]}" for key in sorted(value)]
    return [str(value)]


def canonical_contract_values(plan, computation=None, partial_reason=None):
    if computation is None:
        summary = {"status": "pending", "limitations": [partial_reason or "Search has not run."]}
        return {
            "experiment_plan": summary,
            "evidence_and_risks": summary,
            "confirmation_items": ["Expert confirmation is pending because the search is incomplete."],
            "search_summary": summary,
            "deliverable_summary": summary,
        }
    stop = computation["stop"]
    measurements = []
    for response in plan["responses"]:
        measurements.append({
            "name": response["name"],
            "direction": response["direction"],
            "unit": response["unit"],
            "measurement": response["measurement"],
            "normalization": response["normalization"],
            "weight": response["weight"],
        })
    next_points = [item["parameters"] for item in computation["next_batch"]]
    experiment_plan = {
        "objective": plan.get("objective", "Budgeted multi-response sequential search"),
        "assumptions": plan.get("assumptions", []),
        "variables": plan["parameters"],
        "controls": plan.get("controls", []),
        "steps": plan.get("execution_steps", []),
        "response_measurements": measurements,
        "resources": plan.get("resources", []),
        "judgement_criteria": {
            "acquisition_threshold": plan["budget"]["acquisition_threshold"],
            "target_utility": plan["budget"].get("target_utility"),
            "stop_decision": stop,
        },
        "next_batch": next_points,
        "note": "Predicted responses require measurement; they are not historical observations.",
    }
    evidence = {
        "evidence": plan.get("evidence", []),
        "historical_observations": computation["observations_public"],
        "prediction_method": "Deterministic inverse-distance-weighted interpolation; see acquisition-method.md.",
        "risks": plan.get("risks", []),
        "exceptions": plan.get("exceptions", []),
        "per_round_trace": "search_trace.json",
    }
    search_summary = {
        "next_batch": next_points,
        "stop_decision": stop,
        "budget": computation["budget_public"],
        "candidate_scores": "candidate_scores.csv",
        "trace": "search_trace.json",
    }
    return {
        "experiment_plan": experiment_plan,
        "evidence_and_risks": evidence,
        "confirmation_items": plan.get("expert_confirmation", []),
        "search_summary": search_summary,
        "deliverable_summary": {
            "experiment_plan": experiment_plan,
            "evidence_and_risks": evidence,
            "confirmation_items": plan.get("expert_confirmation", []),
            "search_summary": search_summary,
        },
    }


def contract_text(category, values):
    value = values[category]
    if category == "confirmation_items":
        return "\n".join(f"- {line}" for line in as_lines(value))
    return json.dumps(json_ready(value), ensure_ascii=False, sort_keys=True)


def apply_contract(result, fields, values):
    contract_results = {}
    for name, spec in fields:
        category = category_for(name)
        value = values[category]
        shape = expected_shape(spec)
        if shape == "string":
            value = contract_text(category, values)
        elif shape == "array":
            if category == "confirmation_items":
                value = as_lines(value)
            elif isinstance(value, list):
                value = value
            else:
                lines = as_lines(value.get("risks", [])) if isinstance(value, dict) else as_lines(value)
                value = lines or [contract_text(category, values)]
            if isinstance(spec, dict) and isinstance(spec.get("items"), dict):
                item_type = spec["items"].get("type")
                if item_type == "object" and value and not isinstance(value[0], dict):
                    value = [{"description": line} for line in value]
        elif shape == "object":
            if not isinstance(value, dict):
                value = {"items": as_lines(value)}
        elif shape == "boolean":
            value = False
        elif shape == "number":
            value = None
        result[name] = value
        contract_results[name] = value
    result["contract_results"] = contract_results


def input_sources(input_dir):
    return [
        {"file": "case.json", "sha256": sha256(input_dir / "case.json")},
        {"file": "task.md", "sha256": sha256(input_dir / "task.md")},
    ]


def base_result(case, fields, sources, status, reason, synthetic=False):
    result = {
        "case_id": str(case.get("case_id", "unknown_case")),
        "status": status,
        "sources": sources,
        "uncertainty": [reason],
        "change_records": [{"sequence": 1, "change": "Read actual case.json and task.md; wrote an honest partial result before search validation."}],
        "synthetic": bool(synthetic),
    }
    values = canonical_contract_values({}, computation=None, partial_reason=reason)
    apply_contract(result, fields, values)
    return result


def manifest(output_dir, phase, input_hashes, plan_path=None, script_path=None):
    artifacts = {}
    for path in sorted(output_dir.iterdir(), key=lambda p: p.name):
        if path.is_file() and path.name != "run_manifest.json":
            artifacts[path.name] = sha256(path)
    data = {
        "phase": phase,
        "deterministic": True,
        "random_seed": None,
        "case_id": "unknown_case",
        "synthetic": False,
        "input_hashes": input_hashes,
        "normalized_search_plan": {
            "file": plan_path.name if plan_path else None,
            "sha256": sha256(plan_path) if plan_path and plan_path.is_file() else None,
        },
        "implementation": {
            "file": "sequential_search.py",
            "sha256": sha256(script_path) if script_path else None,
            "external_dependencies": [],
        },
        "artifact_hashes": artifacts,
    }
    result_path = output_dir / "result.json"
    if result_path.is_file():
        try:
            existing_result = read_json(result_path)
            data["case_id"] = str(existing_result.get("case_id", "unknown_case"))
            data["synthetic"] = bool(existing_result.get("synthetic", False))
        except Exception:
            data["label_warning"] = "Could not read result.json for case/synthetic labels."
    write_json(output_dir / "run_manifest.json", data)


def prepare(args):
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    plan_path = Path(args.search_plan)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case = {}
    fields = []
    hashes = {}
    try:
        if not (input_dir / "case.json").is_file():
            raise SearchError("missing_case", "Actual /input/case.json is required.", "case.json", "missing_material")
        if not (input_dir / "task.md").is_file():
            raise SearchError("missing_task", "Actual /input/task.md is required.", "task.md", "missing_material")
        hashes = {"case.json": sha256(input_dir / "case.json"), "task.md": sha256(input_dir / "task.md")}
        case = read_json(input_dir / "case.json")
        if not isinstance(case, dict):
            raise SearchError("invalid_case", "case.json must contain an object.", "case.json")
        fields = contract_fields(case.get("output_contract"))
        synthetic = bool(case.get("synthetic", False))
        partial = base_result(case, fields, input_sources(input_dir), "missing_material", "Normalized finite-domain search plan has not yet been validated.", synthetic)
        write_json(output_dir / "result.json", partial)
        write_json(output_dir / "validation.json", {
            "valid": None,
            "status": "prepared_partial",
            "errors": [],
            "checks": ["input hashes recorded", "partial result written"],
        })
        write_json(work_dir / "prepare_snapshot.json", {
            "case_id": partial["case_id"],
            "input_hashes": hashes,
            "normalized_search_plan": str(plan_path),
            "contract_field_names": [name for name, _ in fields],
        })
        if not plan_path.exists() and isinstance(case.get("search_plan"), dict):
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            write_json(plan_path, case["search_plan"])
        manifest(output_dir, "prepared_partial", hashes, plan_path if plan_path.exists() else None, Path(__file__))
        return 0
    except SearchError as exc:
        result = base_result(case, fields, [], exc.error_class, exc.message, bool(case.get("synthetic", False)))
        write_json(output_dir / "result.json", result)
        write_json(output_dir / "validation.json", {"valid": False, "status": exc.error_class, "errors": [exc.as_dict()], "checks": []})
        manifest(output_dir, "partial_error", hashes, None, Path(__file__))
        return 2
    except Exception as exc:
        result = base_result(case, fields, [], "execution_failure", f"Could not read or decode required input: {exc}")
        write_json(output_dir / "result.json", result)
        write_json(output_dir / "validation.json", {"valid": False, "status": "execution_failure", "errors": [{"code": "input_read_failure", "message": str(exc), "path": "input", "error_class": "execution_failure"}], "checks": []})
        manifest(output_dir, "partial_error", hashes, None, Path(__file__))
        return 3


def resolve_pointer(document, pointer, path):
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise SearchError("invalid_evidence_pointer", "JSON Pointer must be empty or start with '/'.", path)
    current = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and token in current:
            current = current[token]
        elif isinstance(current, list):
            try:
                index = int(token)
                current = current[index]
            except (ValueError, IndexError):
                raise SearchError("evidence_pointer_not_found", "JSON Pointer does not resolve.", path)
        else:
            raise SearchError("evidence_pointer_not_found", "JSON Pointer does not resolve.", path)
    return current


def validate_evidence(plan, input_dir):
    citations = plan.get("evidence", [])
    if not isinstance(citations, list):
        raise SearchError("invalid_evidence", "evidence must be an array.", "evidence", "missing_material")
    verified = []
    identifiers = set()
    input_root = input_dir.resolve()
    for index, citation in enumerate(citations):
        path = f"evidence[{index}]"
        if not isinstance(citation, dict) or not citation.get("id") or not citation.get("file"):
            raise SearchError("invalid_evidence", "Each citation needs id and file.", path, "missing_material")
        evidence_id = str(citation["id"])
        if evidence_id in identifiers:
            raise SearchError("duplicate_evidence_id", "Evidence ids must be unique.", path)
        identifiers.add(evidence_id)
        candidate = (input_dir / str(citation["file"])).resolve()
        try:
            candidate.relative_to(input_root)
        except ValueError:
            raise SearchError("evidence_outside_input", "Evidence must refer to a file inside the actual input directory.", path)
        if not candidate.is_file():
            raise SearchError("missing_evidence_file", "Evidence file does not exist.", path, "missing_material")
        record = dict(citation)
        record["sha256"] = sha256(candidate)
        if "json_pointer" in citation:
            try:
                document = read_json(candidate)
            except json.JSONDecodeError:
                raise SearchError("evidence_not_json", "JSON Pointer evidence must reference valid JSON.", path)
            resolve_pointer(document, str(citation["json_pointer"]), path)
            record["verified_locator"] = {"json_pointer": str(citation["json_pointer"])}
        elif "line_start" in citation or "line_end" in citation:
            start = integer(citation.get("line_start"), path + ".line_start", 1)
            end = integer(citation.get("line_end", start), path + ".line_end", 1)
            lines = candidate.read_text(encoding="utf-8").splitlines()
            if end < start or end > len(lines):
                raise SearchError("evidence_lines_not_found", "Line anchor is outside the actual file.", path)
            record["verified_locator"] = {"line_start": start, "line_end": end}
        else:
            raise SearchError("missing_evidence_locator", "Evidence needs json_pointer or line_start/line_end.", path)
        verified.append(record)
    return verified


def parameter_domain(parameter, index):
    path = f"parameters[{index}]"
    if not isinstance(parameter, dict) or not parameter.get("name"):
        raise SearchError("invalid_parameter", "Each parameter needs a name and finite domain.", path, "missing_material")
    kind = parameter.get("type", "number")
    if kind not in {"number", "integer", "enum"}:
        raise SearchError("invalid_parameter_type", "Parameter type must be number, integer, or enum.", path + ".type")
    if "allowed_values" in parameter:
        raw = parameter["allowed_values"]
        if not isinstance(raw, list) or not raw:
            raise SearchError("empty_domain", "allowed_values must be a nonempty finite array.", path + ".allowed_values", "missing_material")
        if len(raw) > ABSOLUTE_CANDIDATE_CAP:
            raise SearchError("candidate_cap_exceeded", "A domain exceeds the hard candidate cap.", path + ".allowed_values")
        values = []
        for item_index, item in enumerate(raw):
            if kind == "enum":
                if not isinstance(item, str) or not item:
                    raise SearchError("invalid_enum", "Enum values must be nonempty strings.", f"{path}.allowed_values[{item_index}]")
                values.append(item)
            else:
                value = dec(item, f"{path}.allowed_values[{item_index}]")
                if kind == "integer":
                    value = Decimal(integer(value, f"{path}.allowed_values[{item_index}]"))
                values.append(value)
    elif kind in {"number", "integer"} and all(key in parameter for key in ("min", "max", "step")):
        low = dec(parameter["min"], path + ".min")
        high = dec(parameter["max"], path + ".max")
        step = dec(parameter["step"], path + ".step")
        if step <= 0 or high < low:
            raise SearchError("invalid_domain", "Require step > 0 and max >= min.", path)
        values = []
        current = low
        while current <= high:
            if kind == "integer":
                integer(current, path)
            values.append(current)
            if len(values) > ABSOLUTE_CANDIDATE_CAP:
                raise SearchError("candidate_cap_exceeded", "Generated domain exceeds the hard candidate cap.", path)
            current += step
    else:
        raise SearchError("missing_domain", "Use allowed_values, or numeric min/max/step.", path, "missing_material")
    unique = []
    seen = set()
    for value in values:
        key = str(value) if kind == "enum" else decimal_text(value)
        if key not in seen:
            seen.add(key)
            unique.append(value)
    if not unique:
        raise SearchError("empty_domain", "Domain has no values.", path, "missing_material")
    if kind != "enum":
        unique.sort()
    parameter["type"] = kind
    parameter["_domain"] = unique
    return parameter


def validate_plan(plan, case, input_dir):
    if not isinstance(plan, dict):
        raise SearchError("invalid_plan", "Normalized search plan must be an object.", "search_plan")
    if "case_id" not in plan:
        raise SearchError("missing_case_id", "Normalized plan needs case_id.", "case_id", "missing_material")
    if str(plan["case_id"]) != str(case.get("case_id")):
        raise SearchError("case_id_mismatch", "Plan case_id must equal actual case.json case_id.", "case_id")
    raw_parameters = plan.get("parameters")
    if not isinstance(raw_parameters, list) or not raw_parameters:
        raise SearchError("missing_parameters", "At least one finite parameter domain is required.", "parameters", "missing_material")
    parameters = []
    names = set()
    for index, raw in enumerate(raw_parameters):
        parameter = parameter_domain(dict(raw), index)
        name = str(parameter["name"])
        if name in names:
            raise SearchError("duplicate_parameter", "Parameter names must be unique.", f"parameters[{index}]")
        names.add(name)
        parameters.append(parameter)
    cap = integer(plan.get("candidate_cap", DEFAULT_CANDIDATE_CAP), "candidate_cap", 1)
    if cap > ABSOLUTE_CANDIDATE_CAP:
        raise SearchError("candidate_cap_exceeded", f"candidate_cap cannot exceed {ABSOLUTE_CANDIDATE_CAP}.", "candidate_cap")
    total = 1
    for parameter in parameters:
        total *= len(parameter["_domain"])
        if total > cap or total > ABSOLUTE_CANDIDATE_CAP:
            raise SearchError("candidate_cap_exceeded", f"Cartesian product has more than {min(cap, ABSOLUTE_CANDIDATE_CAP)} candidates; no candidates were generated.", "parameters")
    responses = plan.get("responses")
    if not isinstance(responses, list) or not responses:
        raise SearchError("missing_responses", "At least one measured response specification is required.", "responses", "missing_material")
    response_map = {}
    for index, response in enumerate(responses):
        path = f"responses[{index}]"
        if not isinstance(response, dict) or not response.get("name"):
            raise SearchError("invalid_response", "Response needs a name.", path, "missing_material")
        name = str(response["name"])
        if name in response_map:
            raise SearchError("duplicate_response", "Response names must be unique.", path)
        if response.get("direction") not in {"minimize", "maximize"}:
            raise SearchError("invalid_direction", "Response direction must be minimize or maximize.", path + ".direction")
        if not isinstance(response.get("unit"), str) or not response["unit"]:
            raise SearchError("missing_response_unit", "Response unit is required.", path + ".unit", "missing_material")
        if not isinstance(response.get("measurement"), str) or not response["measurement"].strip():
            raise SearchError("missing_measurement", "Response measurement definition is required.", path + ".measurement", "missing_material")
        normalization = response.get("normalization")
        if not isinstance(normalization, dict) or "min" not in normalization or "max" not in normalization:
            raise SearchError("missing_normalization", "Response normalization min/max are required.", path + ".normalization", "missing_material")
        low = dec(normalization["min"], path + ".normalization.min")
        high = dec(normalization["max"], path + ".normalization.max")
        if high <= low:
            raise SearchError("invalid_normalization", "Normalization max must be greater than min.", path + ".normalization")
        weight = dec(response.get("weight"), path + ".weight")
        if weight <= 0:
            raise SearchError("invalid_weight", "Response weight must be positive.", path + ".weight")
        response["_weight"] = weight
        response["_norm_min"] = low
        response["_norm_max"] = high
        response_map[name] = response
    observations = plan.get("observations")
    if not isinstance(observations, list) or not observations:
        raise SearchError("missing_observations", "Real historical measured observations are required; predictions cannot replace them.", "observations", "missing_material")
    observation_ids = set()
    for index, observation in enumerate(observations):
        path = f"observations[{index}]"
        if not isinstance(observation, dict) or not observation.get("id"):
            raise SearchError("invalid_observation", "Observation needs an id.", path, "missing_material")
        if str(observation["id"]) in observation_ids:
            raise SearchError("duplicate_observation", "Observation ids must be unique.", path)
        observation_ids.add(str(observation["id"]))
        settings = observation.get("parameters")
        if not isinstance(settings, dict) or set(settings) != names:
            raise SearchError("invalid_observation_parameters", "Observation must have exactly all declared parameter settings.", path + ".parameters")
        for parameter in parameters:
            name = str(parameter["name"])
            value = settings[name]
            if parameter["type"] == "enum":
                valid = isinstance(value, str) and value in parameter["_domain"]
            else:
                value = dec(value, path + ".parameters." + name)
                valid = any(value == domain_value for domain_value in parameter["_domain"])
            if not valid:
                raise SearchError("observation_out_of_domain", "Historical observation setting is outside its finite domain.", path + ".parameters." + name)
        measured = observation.get("responses")
        if not isinstance(measured, dict) or set(measured) != set(response_map):
            raise SearchError("missing_observed_response", "Observation must contain exactly all required measured responses.", path + ".responses", "missing_material")
        for response_name, response in response_map.items():
            item = measured[response_name]
            item_path = f"{path}.responses.{response_name}"
            if not isinstance(item, dict) or "value" not in item or "unit" not in item:
                raise SearchError("missing_observed_response", "Measured response needs value and unit.", item_path, "missing_material")
            dec(item["value"], item_path + ".value")
            if item["unit"] != response["unit"]:
                raise SearchError("response_unit_mismatch", f"Measured unit must exactly equal '{response['unit']}'.", item_path + ".unit")
        observation["_cost"] = dec(observation.get("cost", 0), path + ".cost")
        observation["_minutes"] = dec(observation.get("minutes", 0), path + ".minutes")
        if observation["_cost"] < 0 or observation["_minutes"] < 0:
            raise SearchError("negative_cost", "Historical cost and minutes must be nonnegative.", path)
        integer(observation.get("round", 0), path + ".round", 0)
    budget = plan.get("budget")
    if not isinstance(budget, dict):
        raise SearchError("missing_budget", "Budget and search controls are required.", "budget", "missing_material")
    required_budget = ("per_run_cost", "per_run_minutes", "max_cost", "max_minutes", "batch_size", "rounds_run", "max_rounds", "exploration_weight", "cost_weight", "acquisition_threshold", "diversity_penalty")
    for key in required_budget:
        if key not in budget:
            raise SearchError("missing_budget_field", f"Missing budget.{key}.", "budget." + key, "missing_material")
    for key in ("per_run_cost", "per_run_minutes", "max_cost", "max_minutes", "exploration_weight", "cost_weight", "diversity_penalty"):
        value = dec(budget[key], "budget." + key)
        if value < 0:
            raise SearchError("negative_cost", f"budget.{key} must be nonnegative.", "budget." + key)
        budget["_" + key] = value
    if budget["_per_run_cost"] <= 0 and budget["_per_run_minutes"] <= 0:
        raise SearchError("zero_run_resource", "A run must consume positive cost or minutes.", "budget")
    if budget["_max_cost"] > 0:
        pass
    elif budget["_per_run_cost"] > 0:
        raise SearchError("invalid_cost_fraction", "max_cost must be positive when per_run_cost is positive.", "budget.max_cost")
    for key, minimum in (("batch_size", 1), ("rounds_run", 0), ("max_rounds", 1)):
        budget["_" + key] = integer(budget[key], "budget." + key, minimum)
    budget["_acquisition_threshold"] = dec(budget["acquisition_threshold"], "budget.acquisition_threshold")
    if "target_utility" in budget and budget["target_utility"] is not None:
        budget["_target_utility"] = dec(budget["target_utility"], "budget.target_utility")
    observed_cost = sum((item["_cost"] for item in observations), D0)
    observed_minutes = sum((item["_minutes"] for item in observations), D0)
    budget["_spent_cost"] = dec(budget.get("spent_cost", observed_cost), "budget.spent_cost")
    budget["_spent_minutes"] = dec(budget.get("spent_minutes", observed_minutes), "budget.spent_minutes")
    if budget["_spent_cost"] < 0 or budget["_spent_minutes"] < 0:
        raise SearchError("negative_cost", "Spent cost/minutes must be nonnegative.", "budget")
    if not isinstance(plan.get("previous_rounds", []), list):
        raise SearchError("invalid_previous_rounds", "previous_rounds must be an array.", "previous_rounds")
    if not isinstance(plan.get("replication_requested", False), bool):
        raise SearchError("invalid_replication", "replication_requested must be boolean.", "replication_requested")
    verified_evidence = validate_evidence(plan, input_dir)
    evidence_ids = {str(item["id"]) for item in verified_evidence}
    for index, observation in enumerate(observations):
        links = observation.get("evidence_ids", [])
        if not isinstance(links, list) or any(str(link) not in evidence_ids for link in links):
            raise SearchError("unknown_observation_evidence", "Observation evidence_ids must be declared evidence citation ids.", f"observations[{index}].evidence_ids", "missing_material")
    return {
        "parameters": parameters,
        "responses": responses,
        "observations": observations,
        "budget": budget,
        "candidate_count": total,
        "verified_evidence": verified_evidence,
    }


def coordinate(value, parameter):
    domain = parameter["_domain"]
    if len(domain) == 1:
        return D0
    if parameter["type"] == "enum":
        return Decimal(domain.index(value)) / Decimal(len(domain) - 1)
    value = dec(value)
    return (value - domain[0]) / (domain[-1] - domain[0])


def normalized_distance(left, right, parameters):
    total = D0
    for parameter in parameters:
        name = str(parameter["name"])
        delta = coordinate(left[name], parameter) - coordinate(right[name], parameter)
        total += delta * delta
    return (total / Decimal(len(parameters))).sqrt()


def normalized_utility(value, response):
    value = dec(value)
    low = response["_norm_min"]
    high = response["_norm_max"]
    if response["direction"] == "maximize":
        score = (value - low) / (high - low)
    else:
        score = (high - value) / (high - low)
    return max(D0, min(D1, score))


def combined_utility(values, responses):
    numerator = D0
    denominator = D0
    for response in responses:
        name = str(response["name"])
        raw = values[name]["value"] if isinstance(values[name], dict) else values[name]
        numerator += response["_weight"] * normalized_utility(raw, response)
        denominator += response["_weight"]
    return numerator / denominator


def compute(plan, case, input_dir):
    checked = validate_plan(plan, case, input_dir)
    parameters = checked["parameters"]
    responses = checked["responses"]
    observations = checked["observations"]
    budget = checked["budget"]
    replication = plan["replication_requested"] if "replication_requested" in plan else plan.get("replication_requested", False)
    historical_keys = {canonical_params(observation["parameters"]) for observation in observations}
    candidates = []
    excluded = 0
    for values in itertools.product(*(parameter["_domain"] for parameter in parameters)):
        setting = {str(parameter["name"]): value for parameter, value in zip(parameters, values)}
        key = canonical_params(setting)
        evaluated = key in historical_keys
        if evaluated and not replication:
            excluded += 1
            continue
        distances = [normalized_distance(setting, observation["parameters"], parameters) for observation in observations]
        nearest = min(distances)
        predictions = {}
        normalized_scores = {}
        for response in responses:
            response_name = str(response["name"])
            exact = [index for index, distance in enumerate(distances) if distance == 0]
            if exact:
                predicted = sum((dec(observations[index]["responses"][response_name]["value"]) for index in exact), D0) / Decimal(len(exact))
            else:
                weighted = D0
                weights = D0
                for index, distance in enumerate(distances):
                    weight = D1 / (distance * distance)
                    weighted += weight * dec(observations[index]["responses"][response_name]["value"])
                    weights += weight
                predicted = weighted / weights
            predictions[response_name] = {"value": predicted, "unit": response["unit"], "record_type": "prediction"}
            normalized_scores[response_name] = normalized_utility(predicted, response)
        utility = combined_utility(predictions, responses)
        cost_fraction = budget["_per_run_cost"] / budget["_max_cost"] if budget["_max_cost"] > 0 else D0
        acquisition = utility + budget["_exploration_weight"] * nearest - budget["_cost_weight"] * cost_fraction
        candidates.append({
            "candidate_key": key,
            "parameters": setting,
            "predicted_responses": predictions,
            "normalized_response_scores": normalized_scores,
            "predicted_utility": utility,
            "nearest_normalized_distance": nearest,
            "cost_fraction": cost_fraction,
            "acquisition": acquisition,
            "already_evaluated": evaluated,
            "record_type": "prediction_not_measurement",
        })
    candidates.sort(key=lambda item: (-item["acquisition"], item["candidate_key"]))
    measured_utilities = [combined_utility(observation["responses"], responses) for observation in observations]
    best_measured = max(measured_utilities)
    stop = {"should_stop": False, "reasons": [], "target_reached": False, "best_measured_utility": best_measured}
    target = budget.get("_target_utility")
    if target is not None and best_measured >= target:
        stop["should_stop"] = True
        stop["reasons"].append("target_reached")
        stop["target_reached"] = True
    if not candidates:
        stop["should_stop"] = True
        stop["reasons"].append("exhausted_candidates")
    if budget["_rounds_run"] >= budget["_max_rounds"]:
        stop["should_stop"] = True
        stop["reasons"].append("max_rounds")
    remaining_cost = budget["_max_cost"] - budget["_spent_cost"]
    remaining_minutes = budget["_max_minutes"] - budget["_spent_minutes"]
    if remaining_cost < budget["_per_run_cost"] or remaining_minutes < budget["_per_run_minutes"]:
        stop["should_stop"] = True
        stop["reasons"].append("insufficient_budget")
    if candidates and candidates[0]["acquisition"] < budget["_acquisition_threshold"]:
        stop["should_stop"] = True
        stop["reasons"].append("low_acquisition")
    selected = []
    selection_events = []
    pool = list(candidates)
    if not stop["should_stop"]:
        for slot in range(budget["_batch_size"]):
            proposed_cost = budget["_spent_cost"] + Decimal(len(selected) + 1) * budget["_per_run_cost"]
            proposed_minutes = budget["_spent_minutes"] + Decimal(len(selected) + 1) * budget["_per_run_minutes"]
            if proposed_cost > budget["_max_cost"] or proposed_minutes > budget["_max_minutes"]:
                selection_events.append({"slot": slot + 1, "event": "budget_limit_no_additional_run"})
                break
            if not pool:
                selection_events.append({"slot": slot + 1, "event": "candidate_pool_empty"})
                break
            ranked = []
            for candidate in pool:
                if selected:
                    selected_distance = min(normalized_distance(candidate["parameters"], prior["parameters"], parameters) for prior in selected)
                    diversity_component = budget["_diversity_penalty"] * (D1 - selected_distance)
                else:
                    selected_distance = None
                    diversity_component = D0
                adjusted = candidate["acquisition"] - diversity_component
                ranked.append((adjusted, candidate, selected_distance, diversity_component))
            ranked.sort(key=lambda item: (-item[0], item[1]["candidate_key"]))
            adjusted, chosen, selected_distance, diversity_component = ranked[0]
            selected.append(chosen)
            pool = [candidate for candidate in pool if candidate["candidate_key"] != chosen["candidate_key"]]
            selection_events.append({
                "slot": slot + 1,
                "event": "selected",
                "candidate_key": chosen["candidate_key"],
                "base_acquisition": chosen["acquisition"],
                "nearest_selected_distance": selected_distance,
                "diversity_penalty": diversity_component,
                "diversity_adjusted_acquisition": adjusted,
            })
    if not stop["should_stop"] and not selected:
        stop["should_stop"] = True
        stop["reasons"].append("insufficient_budget")
    stop["reasons"] = sorted(set(stop["reasons"]))
    batch_public = []
    events_by_candidate = {event.get("candidate_key"): event for event in selection_events if event.get("event") == "selected"}
    for item in selected:
        event = events_by_candidate[item["candidate_key"]]
        batch_public.append({
            "candidate_key": item["candidate_key"],
            "parameters": item["parameters"],
            "predicted_responses": item["predicted_responses"],
            "predicted_utility": item["predicted_utility"],
            "base_acquisition": item["acquisition"],
            "diversity_adjusted_acquisition": event["diversity_adjusted_acquisition"],
            "estimated_cost": budget["_per_run_cost"],
            "estimated_minutes": budget["_per_run_minutes"],
            "record_type": "planned_prediction_requires_measurement",
        })
    observations_public = []
    for observation, utility in zip(observations, measured_utilities):
        public = {key: value for key, value in observation.items() if not key.startswith("_")}
        public["record_type"] = "historical_measured_observation"
        public["measured_utility"] = utility
        observations_public.append(public)
    budget_public = {
        "per_run_cost": budget["_per_run_cost"],
        "per_run_minutes": budget["_per_run_minutes"],
        "max_cost": budget["_max_cost"],
        "max_minutes": budget["_max_minutes"],
        "spent_cost": budget["_spent_cost"],
        "spent_minutes": budget["_spent_minutes"],
        "remaining_cost_before_batch": remaining_cost,
        "remaining_minutes_before_batch": remaining_minutes,
        "batch_committed_cost": Decimal(len(selected)) * budget["_per_run_cost"],
        "batch_committed_minutes": Decimal(len(selected)) * budget["_per_run_minutes"],
        "remaining_cost_after_batch": remaining_cost - Decimal(len(selected)) * budget["_per_run_cost"],
        "remaining_minutes_after_batch": remaining_minutes - Decimal(len(selected)) * budget["_per_run_minutes"],
        "rounds_run": budget["_rounds_run"],
        "max_rounds": budget["_max_rounds"],
    }
    return {
        "candidates": candidates,
        "excluded_evaluated": excluded,
        "candidate_count": checked["candidate_count"],
        "next_batch": batch_public,
        "selection_events": selection_events,
        "stop": stop,
        "observations_public": observations_public,
        "budget_public": budget_public,
        "verified_evidence": checked["verified_evidence"],
    }


def write_candidate_csv(path, candidates, responses, synthetic):
    response_names = [str(response["name"]) for response in responses]
    header = ["synthetic", "rank", "candidate_key", "parameters_json"]
    for name in response_names:
        header.extend([f"predicted_{name}", f"unit_{name}", f"normalized_{name}"])
    header.extend(["predicted_utility", "nearest_normalized_distance", "cost_fraction", "acquisition", "already_evaluated", "record_type"])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for rank, candidate in enumerate(candidates, 1):
            row = [str(bool(synthetic)).lower(), rank, candidate["candidate_key"], canonical_params(candidate["parameters"])]
            for name in response_names:
                row.extend([
                    decimal_text(candidate["predicted_responses"][name]["value"]),
                    candidate["predicted_responses"][name]["unit"],
                    decimal_text(candidate["normalized_response_scores"][name]),
                ])
            row.extend([
                decimal_text(candidate["predicted_utility"]),
                decimal_text(candidate["nearest_normalized_distance"]),
                decimal_text(candidate["cost_fraction"]),
                decimal_text(candidate["acquisition"]),
                str(candidate["already_evaluated"]).lower(),
                candidate["record_type"],
            ])
            writer.writerow(row)


def markdown_list(value):
    lines = as_lines(value)
    return "\n".join(f"- {line}" for line in lines) if lines else "- Not supplied; requires expert completion."


def write_report(path, plan, computation, status):
    budget = computation["budget_public"]
    stop = computation["stop"]
    synthetic_label = "SYNTHETIC EXAMPLE — fictional data; not a formal case result." if plan.get("synthetic", False) else "Actual input case; predictions remain unmeasured."
    lines = [
        "# Budgeted sequential search report",
        "",
        f"**{synthetic_label}**",
        "",
        f"- case_id: `{plan['case_id']}`",
        f"- result status: `{status}`",
        f"- candidates generated: {computation['candidate_count']}; evaluated settings excluded: {computation['excluded_evaluated']}",
        "- surrogate: deterministic inverse-distance-weighted interpolation (power 2), with normalized nearest-distance exploration and cost penalty",
        "- interpretation: exploration distance is a heuristic score, not a confidence interval; no model convergence is claimed",
        "",
        "## Response measurements",
        "",
    ]
    for response in plan["responses"]:
        lines.append(f"- **{response['name']}** ({response['direction']}), unit `{response['unit']}`, weight {response['weight']}: {response['measurement']} Normalization [{response['normalization']['min']}, {response['normalization']['max']}].")
    lines.extend(["", "## Historical measured observations", ""])
    for observation in computation["observations_public"]:
        lines.append(f"- `{observation['id']}`: parameters `{canonical_params(observation['parameters'])}`; measured responses `{json.dumps(json_ready(observation['responses']), ensure_ascii=False, sort_keys=True)}`; measured utility {decimal_text(observation['measured_utility'])}.")
    lines.extend(["", "## Candidate predictions and selected batch", ""])
    if computation["next_batch"]:
        for item in computation["next_batch"]:
            lines.append(f"- Select `{canonical_params(item['parameters'])}`: predicted utility {decimal_text(item['predicted_utility'])}, base acquisition {decimal_text(item['base_acquisition'])}, diversity-adjusted acquisition {decimal_text(item['diversity_adjusted_acquisition'])}. These are predictions requiring measurement.")
    else:
        lines.append("- Next batch is empty because the stopping decision is active; review is still complete when validation passed.")
    lines.extend([
        "",
        "## Selection and stopping",
        "",
        f"- Base acquisition: `predicted utility + exploration_weight * nearest normalized distance - cost_weight * per_run_cost / max_cost`.",
        f"- Greedy batch diversity adjustment: `base acquisition - diversity_penalty * (1 - nearest normalized distance to an already selected point)`; first point has zero diversity penalty.",
        f"- Acquisition threshold: {plan['budget']['acquisition_threshold']}; target utility: {plan['budget'].get('target_utility', 'not set')}.",
        f"- Stop: `{stop['should_stop']}`; reasons: `{', '.join(stop['reasons']) or 'none'}`; best measured utility: {decimal_text(stop['best_measured_utility'])}.",
        "",
        "## Budget",
        "",
        f"- Spent before batch: cost {decimal_text(budget['spent_cost'])}, minutes {decimal_text(budget['spent_minutes'])}.",
        f"- This batch: cost {decimal_text(budget['batch_committed_cost'])}, minutes {decimal_text(budget['batch_committed_minutes'])}.",
        f"- Remaining after batch: cost {decimal_text(budget['remaining_cost_after_batch'])}, minutes {decimal_text(budget['remaining_minutes_after_batch'])}.",
        "",
        "## Controls",
        "",
        markdown_list(plan.get("controls")),
        "",
        "## Execution steps",
        "",
        markdown_list(plan.get("execution_steps")),
        "",
        "## Resources",
        "",
        markdown_list(plan.get("resources")),
        "",
        "## Assumptions",
        "",
        markdown_list(plan.get("assumptions")),
        "",
        "## Risks",
        "",
        markdown_list(plan.get("risks")),
        "",
        "## Exceptions",
        "",
        markdown_list(plan.get("exceptions")),
        "",
        "## Expert confirmation required",
        "",
        markdown_list(plan.get("expert_confirmation")),
        "",
        "## Reproducibility",
        "",
        "See `candidate_scores.csv` for every remaining candidate, `search_trace.json` for previous and current rounds, `validation.json` for checks, and `run_manifest.json` for hashes.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def execute(args, case, fields):
    input_dir = Path(args.input)
    output_dir = Path(args.output)
    plan_path = Path(args.search_plan)
    if not plan_path.is_file():
        raise SearchError("missing_search_plan", "Normalized search plan is absent. Author it from actual case evidence at the declared --search-plan path, or embed search_plan in case.json for prepare to materialize.", str(plan_path), "missing_material")
    plan = read_json(plan_path)
    computation = compute(plan, case, input_dir)
    if "synthetic" not in plan:
        plan["synthetic"] = bool(case.get("synthetic", False))
    if bool(plan["synthetic"]) != bool(case.get("synthetic", False)):
        raise SearchError("synthetic_flag_mismatch", "case.json and normalized plan synthetic flags must agree.", "synthetic")
    write_candidate_csv(output_dir / "candidate_scores.csv", computation["candidates"], plan["responses"], plan["synthetic"])
    next_payload = {
        "case_id": str(case["case_id"]),
        "synthetic": bool(plan["synthetic"]),
        "status": "complete",
        "stop_decision": computation["stop"],
        "next_batch": computation["next_batch"],
        "budget": computation["budget_public"],
        "selection_events": computation["selection_events"],
    }
    write_json(output_dir / "next_batch.json", next_payload)
    trace = {
        "case_id": str(case["case_id"]),
        "synthetic": bool(plan["synthetic"]),
        "historical_observations": computation["observations_public"],
        "previous_rounds": plan.get("previous_rounds", []),
        "current_round": {
            "round": int(plan["budget"]["rounds_run"]) + 1,
            "candidate_count_before_exclusions": computation["candidate_count"],
            "excluded_evaluated_settings": computation["excluded_evaluated"],
            "scored_candidates": computation["candidates"],
            "selection_events": computation["selection_events"],
            "stop_decision": computation["stop"],
        },
    }
    write_json(output_dir / "search_trace.json", trace)
    write_report(output_dir / "optimization_report.md", plan, computation, "complete")
    sources = input_sources(input_dir) + computation["verified_evidence"]
    sources.append({"file": "normalized_search_plan:" + plan_path.name, "sha256": sha256(plan_path)})
    result = {
        "case_id": str(case["case_id"]),
        "status": "complete",
        "sources": sources,
        "uncertainty": [
            "IDW outputs are deterministic surrogate predictions, not measured responses.",
            "Nearest-distance exploration is a heuristic diversity score, not statistical uncertainty or a confidence interval.",
            "No model convergence is claimed; stopping reflects only budget, round cap, acquisition threshold, candidate exhaustion, and measured target utility.",
        ] + as_lines(plan.get("uncertainty", [])),
        "change_records": [
            {"sequence": 1, "change": "Read actual case.json and task.md; wrote partial result before validation."},
            {"sequence": 2, "change": "Verified domains, observations, response units, costs, normalization, evidence locators, and candidate cap."},
            {"sequence": 3, "change": f"Scored {len(computation['candidates'])} remaining candidates; excluded {computation['excluded_evaluated']} evaluated settings; selected {len(computation['next_batch'])} runs."},
            {"sequence": 4, "change": "Preserved measured observations separately from predictions and appended the current round after previous_rounds."},
        ],
        "synthetic": bool(plan["synthetic"]),
        "search_summary": {
            "candidate_count": computation["candidate_count"],
            "remaining_candidate_count": len(computation["candidates"]),
            "excluded_evaluated": computation["excluded_evaluated"],
            "next_batch": computation["next_batch"],
            "stop_decision": computation["stop"],
            "budget": computation["budget_public"],
        },
    }
    values = canonical_contract_values(plan, computation)
    apply_contract(result, fields, values)
    write_json(output_dir / "result.json", result)
    write_json(output_dir / "validation.json", {
        "case_id": str(case["case_id"]),
        "synthetic": bool(plan["synthetic"]),
        "valid": True,
        "status": "complete",
        "errors": [],
        "checks": [
            "actual input files read and hashed",
            "partial result written before validation",
            "finite Cartesian product within hard cap",
            "observation settings and response units verified",
            "nonnegative costs and valid normalization verified",
            "evidence JSON Pointers/line anchors verified against actual files",
            "all remaining candidates scored deterministically",
            "strict batch cost/minute budgets checked",
            "all original output_contract fields populated",
            "stopping state reviewed even when next_batch is empty",
        ],
        "contract_fields": [name for name, _ in fields],
        "candidate_count": computation["candidate_count"],
        "remaining_candidate_count": len(computation["candidates"]),
    })
    return computation


def finalize(args):
    output_dir = Path(args.output)
    input_dir = Path(args.input)
    plan_path = Path(args.search_plan)
    hashes = {}
    for name in ("case.json", "task.md"):
        path = input_dir / name
        if path.is_file():
            hashes[name] = sha256(path)
    try:
        result = read_json(output_dir / "result.json")
        validation = read_json(output_dir / "validation.json")
        case = read_json(input_dir / "case.json")
        fields = contract_fields(case.get("output_contract"))
        errors = []
        for key in ("case_id", "status", "sources", "uncertainty", "change_records", "synthetic", "contract_results"):
            if key not in result:
                errors.append({"code": "missing_result_field", "message": f"Missing result.{key}.", "path": key, "error_class": "execution_failure"})
        for name, _ in fields:
            if name not in result or name not in result.get("contract_results", {}):
                errors.append({"code": "missing_contract_field", "message": f"Original contract field {name} was not preserved.", "path": name, "error_class": "execution_failure"})
            elif result.get("status") == "complete" and (result[name] is None or result[name] == "" or result[name] == [] or result[name] == {}):
                errors.append({"code": "empty_contract_field", "message": f"Contract field {name} is empty and cannot be marked complete.", "path": name, "error_class": "execution_failure"})
        if result.get("status") == "complete":
            for name in ("next_batch.json", "candidate_scores.csv", "search_trace.json", "optimization_report.md"):
                if not (output_dir / name).is_file():
                    errors.append({"code": "missing_artifact", "message": f"Missing {name}.", "path": name, "error_class": "execution_failure"})
            if validation.get("valid") is not True:
                errors.append({"code": "validation_incomplete", "message": "Complete status requires completed validation.", "path": "validation.valid", "error_class": "execution_failure"})
        else:
            errors.append({"code": "partial_result", "message": "Search did not reach complete status; see existing validation errors.", "path": "result.status", "error_class": result.get("status", "execution_failure")})
        if errors:
            # Preserve the original detailed validation errors when finalization only sees a partial result.
            if not (len(errors) == 1 and errors[0]["code"] == "partial_result"):
                validation = {"valid": False, "status": errors[0]["error_class"], "errors": errors, "checks": validation.get("checks", [])}
                write_json(output_dir / "validation.json", validation)
                if result.get("status") == "complete":
                    result["status"] = "execution_failure"
                    result.setdefault("uncertainty", []).append("Final audit failed; complete status was withdrawn.")
                    write_json(output_dir / "result.json", result)
            manifest(output_dir, "finalized_partial", hashes, plan_path if plan_path.is_file() else None, Path(__file__))
            return 2
        validation["finalized"] = True
        write_json(output_dir / "validation.json", validation)
        manifest(output_dir, "finalized_complete", hashes, plan_path if plan_path.is_file() else None, Path(__file__))
        return 0
    except Exception as exc:
        error = {"code": "finalize_failure", "message": str(exc), "path": "output", "error_class": "execution_failure"}
        write_json(output_dir / "validation.json", {"valid": False, "status": "execution_failure", "errors": [error], "checks": []})
        if (output_dir / "result.json").is_file():
            try:
                result = read_json(output_dir / "result.json")
                result["status"] = "execution_failure"
                result.setdefault("uncertainty", []).append(str(exc))
                write_json(output_dir / "result.json", result)
            except Exception:
                pass
        manifest(output_dir, "finalized_partial", hashes, plan_path if plan_path.is_file() else None, Path(__file__))
        return 3


def run(args):
    prepared = prepare(args)
    if prepared:
        return prepared
    input_dir = Path(args.input)
    output_dir = Path(args.output)
    plan_path = Path(args.search_plan)
    case = read_json(input_dir / "case.json")
    fields = contract_fields(case.get("output_contract"))
    hashes = {"case.json": sha256(input_dir / "case.json"), "task.md": sha256(input_dir / "task.md")}
    try:
        execute(args, case, fields)
    except SearchError as exc:
        result = base_result(case, fields, input_sources(input_dir), exc.error_class, exc.message, bool(case.get("synthetic", False)))
        result["change_records"].append({"sequence": 2, "change": f"Validation stopped with {exc.code}; partial outputs preserved."})
        write_json(output_dir / "result.json", result)
        write_json(output_dir / "validation.json", {"valid": False, "status": exc.error_class, "errors": [exc.as_dict()], "checks": ["partial result preserved", "validation failed before complete status"]})
        manifest(output_dir, "partial_validation_error", hashes, plan_path if plan_path.is_file() else None, Path(__file__))
        return 2
    except Exception as exc:
        error = SearchError("execution_failure", f"Execution failed without fabricating a result: {exc}", "search_plan", "execution_failure")
        result = base_result(case, fields, input_sources(input_dir), "execution_failure", error.message, bool(case.get("synthetic", False)))
        write_json(output_dir / "result.json", result)
        write_json(output_dir / "validation.json", {"valid": False, "status": "execution_failure", "errors": [error.as_dict()], "checks": ["partial result preserved"]})
        manifest(output_dir, "partial_execution_error", hashes, plan_path if plan_path.is_file() else None, Path(__file__))
        return 3
    return finalize(args)


def parser():
    root = argparse.ArgumentParser(description="Deterministic finite-domain, multi-response, budgeted sequential search.")
    subparsers = root.add_subparsers(dest="command", required=True)
    for command in ("prepare", "finalize", "run"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--input", default="/input", help="Actual input directory containing case.json and task.md (default: /input).")
        sub.add_argument("--work", default="/app/work", help="Work directory (default: /app/work).")
        sub.add_argument("--output", default="/app/output", help="Output directory (default: /app/output).")
        sub.add_argument("--search-plan", default="/app/work/search_plan.json", help="Normalized search-plan JSON path (default: /app/work/search_plan.json).")
    return root


def main():
    args = parser().parse_args()
    if args.command == "prepare":
        return prepare(args)
    if args.command == "finalize":
        return finalize(args)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
