#!/usr/bin/env python3
"""Source-anchored experimental-result interpretation and anomaly audit.

Standard-library only. The Agent supplies scientific interpretation; this program
checks source anchors and recomputes declared quantitative decisions.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import posixpath
import re
import shutil
import statistics
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

ARTIFACTS = [
    "source_inventory.json",
    "anomaly_calculations.csv",
    "cause_matrix.csv",
    "provenance_audit.json",
    "result.json",
    "review.md",
    "analysis_manifest.json",
]
OBSERVATION_STATUSES = {"measured", "missing", "saturated", "above_range", "below_range"}
CAUSE_STATUSES = {"supported", "weakened", "not_tested", "excluded"}
CAUSAL_SCOPES = {"hypothesis", "association", "established"}


def dump_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def safe_input_path(input_dir: Path, relative: Any) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("evidence path must be a non-empty relative path")
    root = input_dir.resolve()
    candidate = (input_dir / relative).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("evidence path escapes input directory")
    return candidate


def contract_fields(case: dict[str, Any]) -> list[str]:
    contract = case.get("output_contract", {})
    if isinstance(contract, list):
        fields = []
        for item in contract:
            if isinstance(item, str):
                fields.append(item)
            elif isinstance(item, dict) and isinstance(item.get("name"), str):
                fields.append(item["name"])
        return list(dict.fromkeys(fields))
    if isinstance(contract, dict):
        if set(contract) == {"fields"}:
            return contract_fields({"output_contract": contract["fields"]})
        return list(contract)
    return []


def xml_local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def xlsx_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    values = []
    for item in root.iter():
        if xml_local(item.tag) == "si":
            values.append("".join(node.text or "" for node in item.iter() if xml_local(node.tag) == "t"))
    return values


def xlsx_sheets(path: Path) -> dict[str, dict[str, Any]]:
    """Read XLSX cached cell values; formulas and dates are not evaluated."""
    with zipfile.ZipFile(path) as archive:
        shared = xlsx_shared_strings(archive)
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {rel.attrib.get("Id"): rel.attrib.get("Target", "") for rel in relationships}
        sheets: dict[str, dict[str, Any]] = {}
        for node in workbook.iter():
            if xml_local(node.tag) != "sheet":
                continue
            name = node.attrib.get("name", "")
            relation_id = next((v for k, v in node.attrib.items() if xml_local(k) == "id"), "")
            target = targets.get(relation_id, "")
            if target.startswith("/"):
                member = target.lstrip("/")
            else:
                member = posixpath.normpath(posixpath.join("xl", target))
            cells: dict[str, Any] = {}
            formulas: dict[str, str] = {}
            if member in archive.namelist():
                sheet_root = ET.fromstring(archive.read(member))
                for cell in sheet_root.iter():
                    if xml_local(cell.tag) != "c":
                        continue
                    coordinate = cell.attrib.get("r", "")
                    cell_type = cell.attrib.get("t", "")
                    formula_node = next((x for x in cell if xml_local(x.tag) == "f"), None)
                    value_node = next((x for x in cell if xml_local(x.tag) == "v"), None)
                    inline_node = next((x for x in cell if xml_local(x.tag) == "is"), None)
                    raw = value_node.text if value_node is not None else None
                    if formula_node is not None:
                        formulas[coordinate] = formula_node.text or ""
                    if cell_type == "inlineStr" and inline_node is not None:
                        value: Any = "".join(x.text or "" for x in inline_node.iter() if xml_local(x.tag) == "t")
                    elif cell_type == "s" and raw is not None:
                        try:
                            value = shared[int(raw)]
                        except (ValueError, IndexError):
                            value = None
                    elif cell_type == "b":
                        value = raw == "1"
                    elif raw is None:
                        value = None
                    else:
                        number = finite_number(raw)
                        value = number if number is not None else raw
                    cells[coordinate] = value
            sheets[name] = {"cells": cells, "formulas": formulas, "member": member}
        return sheets


def read_delimited(path: Path) -> tuple[list[str], list[list[str]]]:
    text = path.read_text(encoding="utf-8-sig")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    rows = list(csv.reader(text.splitlines(), dialect))
    return (rows[0] if rows else [], rows)


def json_pointer(document: Any, pointer: str) -> Any:
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise ValueError("JSON pointer must be empty or begin with /")
    current = document
    for raw_part in pointer[1:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            current = current[int(part)]
        elif isinstance(current, dict):
            current = current[part]
        else:
            raise KeyError(part)
    return current


def inventory_inputs(input_dir: Path) -> dict[str, Any]:
    records = []
    for path in sorted(input_dir.rglob("*")):
        if not path.is_file() and not path.is_symlink():
            continue
        relative = path.relative_to(input_dir).as_posix()
        record: dict[str, Any] = {"path": relative, "kind": "file", "size_bytes": None, "sha256": None}
        if path.is_symlink():
            record.update({"kind": "symlink", "readable": False, "detail": "Symbolic links are not followed."})
            records.append(record)
            continue
        record["size_bytes"] = path.stat().st_size
        record["sha256"] = sha256(path)
        suffix = path.suffix.lower()
        try:
            if suffix in {".csv", ".tsv", ".txt", ".log"}:
                headers, rows = read_delimited(path) if suffix in {".csv", ".tsv"} else ([], path.read_text(encoding="utf-8-sig").splitlines())
                record.update({"kind": "delimited" if suffix in {".csv", ".tsv"} else "text", "rows_including_header": len(rows), "columns": headers})
            elif suffix == ".json":
                value = load_json(path)
                record.update({"kind": "json", "json_type": type(value).__name__, "top_level_keys": list(value) if isinstance(value, dict) else None})
            elif suffix == ".xlsx":
                sheets = xlsx_sheets(path)
                record.update({"kind": "xlsx", "sheets": {name: {"cells_with_cached_values": len(data["cells"]), "formula_cells": len(data["formulas"])} for name, data in sheets.items()}, "formula_evaluation": False})
            elif suffix in {".md", ".m", ".xml", ".yaml", ".yml", ".py"}:
                record.update({"kind": "text", "lines": len(path.read_text(encoding="utf-8-sig").splitlines())})
            elif suffix == ".pdf":
                record.update({"kind": "pdf", "readable": True, "parser": "Agent must read actual PDF pages; this inventory does not extract text."})
            elif suffix == ".mat":
                record.update({"kind": "matlab", "readable": True, "parser": "Hash only; Agent must use an actual MAT reader or retain an explicit limitation."})
            else:
                record.update({"kind": suffix.lstrip(".") or "unknown"})
        except Exception as exc:
            record.update({"readable": False, "parse_error": f"{type(exc).__name__}: {exc}"})
        records.append(record)
    return {"input_root": "/input", "file_count": len(records), "files": records}


def values_equal(actual: Any, expected: Any, match: str) -> bool:
    actual_number = finite_number(actual)
    expected_number = finite_number(expected)
    if actual_number is not None and expected_number is not None and not isinstance(expected, str):
        return math.isclose(actual_number, expected_number, rel_tol=1e-12, abs_tol=1e-12)
    if match == "contains":
        return str(expected) in str(actual)
    return actual == expected or str(actual) == str(expected)


def check_anchor(anchor: Any, input_dir: Path, inventory_map: dict[str, Any], label: str) -> dict[str, Any]:
    result: dict[str, Any] = {"label": label, "status": "fail", "actual": None, "detail": ""}
    if not isinstance(anchor, dict):
        result["detail"] = "evidence anchor must be an object"
        return result
    try:
        relative = anchor.get("path")
        path = safe_input_path(input_dir, relative)
        if relative not in inventory_map or not path.is_file() or path.is_symlink():
            raise ValueError("source file is absent from the readable input inventory")
        kind = anchor.get("kind")
        match = anchor.get("match", "exact")
        if match not in {"exact", "contains"}:
            raise ValueError("match must be exact or contains")
        has_expected = "expected" in anchor
        if kind == "csv_cell":
            _, rows = read_delimited(path)
            row = anchor.get("row")
            if not isinstance(row, int) or row < 1 or row > len(rows):
                raise ValueError("CSV row is outside the physical file rows")
            headers = rows[0] if rows else []
            column = anchor.get("column")
            if isinstance(column, str):
                if column not in headers:
                    raise ValueError("CSV header is absent")
                index = headers.index(column)
            elif isinstance(column, int) and column >= 1:
                index = column - 1
            else:
                raise ValueError("CSV column must be a header or 1-based index")
            values = rows[row - 1]
            actual = values[index] if index < len(values) else None
        elif kind == "xlsx_cell":
            sheets = xlsx_sheets(path)
            sheet = anchor.get("sheet")
            cell = anchor.get("cell")
            if sheet not in sheets:
                raise ValueError("XLSX sheet is absent")
            if not isinstance(cell, str) or not re.fullmatch(r"[A-Za-z]+[1-9][0-9]*", cell):
                raise ValueError("XLSX cell must be an A1 coordinate")
            actual = sheets[sheet]["cells"].get(cell)
        elif kind == "json_pointer":
            actual = json_pointer(load_json(path), anchor.get("pointer", ""))
        elif kind == "text_line":
            lines = path.read_text(encoding="utf-8-sig").splitlines()
            line = anchor.get("line")
            if not isinstance(line, int) or line < 1 or line > len(lines):
                raise ValueError("text line is outside the file")
            actual = lines[line - 1]
        elif kind in {"pdf_page", "mat_value", "agent_read"}:
            if anchor.get("agent_checked") is not True or not str(anchor.get("note", "")).strip():
                raise ValueError(f"{kind} requires agent_checked=true and a concrete reading note")
            result.update({"status": "agent_checked", "detail": anchor["note"], "locator": {k: v for k, v in anchor.items() if k not in {"expected", "match"}}})
            return result
        elif kind == "file":
            actual = inventory_map[relative]["sha256"]
        else:
            raise ValueError("unsupported evidence kind")
        if has_expected and not values_equal(actual, anchor.get("expected"), match):
            result.update({"actual": actual, "detail": f"expected {anchor.get('expected')!r}; actual {actual!r}"})
            return result
        result.update({"status": "pass", "actual": actual, "detail": "source locator and expected value agree" if has_expected else "source locator resolved; no value assertion supplied"})
        return result
    except Exception as exc:
        result["detail"] = f"{type(exc).__name__}: {exc}"
        return result


def median_and_mad(values: list[float]) -> tuple[float, float]:
    center = statistics.median(values)
    mad = statistics.median(abs(value - center) for value in values)
    return float(center), float(mad)


def nonempty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, (str, list, dict)):
        return bool(value)
    return True


def analysis_template(case: dict[str, Any]) -> dict[str, Any]:
    fields = contract_fields(case)
    return {
        "case_id": case.get("case_id"),
        "requested_status": "partial",
        "deliverable": {field: None for field in fields},
        "sources": [],
        "uncertainty": ["Analysis has not yet been supplied."],
        "change_records": [],
        "design": {key: [] for key in ["hypotheses", "variables", "controls", "parameters", "resources", "time_cost", "risks", "confirmation_items"]},
        "observations": [],
        "baselines": [],
        "anomaly_rules": [],
        "trend_checks": [],
        "cause_candidates": [],
        "verification_steps": [],
        "followup_experiments": [],
    }


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def render_value(value: Any) -> list[str]:
    if isinstance(value, list):
        if not value:
            return ["- 未提供。"]
        lines = []
        for item in value:
            if isinstance(item, str):
                lines.append(f"- {item}")
            elif isinstance(item, dict):
                identity = item.get("id") or item.get("label") or item.get("name") or "条目"
                lines.append(f"- **{identity}**：{json.dumps(item, ensure_ascii=False, sort_keys=True)}")
            else:
                lines.append(f"- {json.dumps(item, ensure_ascii=False)}")
        return lines
    if isinstance(value, dict):
        return [f"- **{key}**：{json.dumps(item, ensure_ascii=False, sort_keys=True)}" for key, item in value.items()]
    return [str(value) if value is not None else "未提供。"]


def build_review(result: dict[str, Any], analysis: dict[str, Any]) -> str:
    deliverable = analysis.get("deliverable", {}) if isinstance(analysis.get("deliverable"), dict) else {}
    sections = [
        ("结果趋势", "trends", "trend_checks"),
        ("异常点", "anomalies", "anomalies"),
        ("可能原因", "cause_candidates", "cause_candidates"),
        ("复核步骤", "verification_steps", "verification_steps"),
        ("后续实验建议", "followup_experiments", "followup_experiments"),
    ]
    lines = ["# 实验结果判读与异常归因", "", f"- case_id：`{result.get('case_id')}`", f"- status：`{result.get('status')}`", "", "本报告仅陈述输入分析及其复算结果；来源定位与不确定性见 `result.json` 和 `provenance_audit.json`。", ""]
    for title, contract_name, analysis_name in sections:
        lines.extend([f"## {title}", ""])
        value = deliverable.get(contract_name, analysis.get(analysis_name))
        lines.extend(render_value(value))
        lines.append("")
    lines.extend(["## 假设、变量与执行边界", ""])
    for key, value in analysis.get("design", {}).items() if isinstance(analysis.get("design"), dict) else []:
        lines.extend([f"### {key}", ""])
        lines.extend(render_value(value))
        lines.append("")
    lines.extend(["## 不确定性", ""])
    lines.extend(render_value(result.get("uncertainty", [])))
    lines.append("")
    return "\n".join(lines)


def audit_analysis(input_dir: Path, case_path: Path, analysis_path: Path, work_dir: Path, output_dir: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case = load_json(case_path)
    analysis = load_json(analysis_path)
    if not isinstance(case, dict) or not isinstance(analysis, dict):
        raise ValueError("case.json and analysis.json must contain JSON objects")
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, Any]] = []
    anchor_results: list[dict[str, Any]] = []
    inventory = inventory_inputs(input_dir)
    dump_json(output_dir / "source_inventory.json", inventory)
    inventory_map = {item["path"]: item for item in inventory["files"]}
    fields = contract_fields(case)
    if not fields:
        errors.append("case.output_contract has no declared fields")
    if "case_id" in fields:
        errors.append("case_id is reserved and must not be an output_contract field")
    if analysis.get("case_id") != case.get("case_id"):
        errors.append("analysis.case_id does not exactly match case.case_id")
    requested_status = analysis.get("requested_status", "partial")
    if requested_status not in {"complete", "partial"}:
        errors.append("analysis.requested_status must be complete or partial")
        requested_status = "partial"
    deliverable = analysis.get("deliverable")
    if not isinstance(deliverable, dict):
        errors.append("analysis.deliverable must be an object")
        deliverable = {}
    for field in fields:
        if field not in deliverable:
            errors.append(f"output_contract field is absent from deliverable: {field}")
        elif requested_status == "complete" and not nonempty(deliverable[field]):
            errors.append(f"complete result has an empty output_contract field: {field}")

    def anchors(value: Any, label: str, required: bool = True) -> None:
        if not isinstance(value, list) or (required and not value):
            errors.append(f"{label}: evidence must be a non-empty list")
            return
        for index, anchor in enumerate(value):
            checked = check_anchor(anchor, input_dir, inventory_map, f"{label}[{index}]")
            anchor_results.append(checked)
            if checked["status"] == "fail":
                errors.append(f"{checked['label']}: {checked['detail']}")

    observations = analysis.get("observations", [])
    if not isinstance(observations, list):
        observations = []
        errors.append("observations must be a list")
    observation_map: dict[str, dict[str, Any]] = {}
    for index, observation in enumerate(observations):
        label = f"observations[{index}]"
        if not isinstance(observation, dict):
            errors.append(f"{label} must be an object")
            continue
        observation_id = observation.get("id")
        if not isinstance(observation_id, str) or not observation_id:
            errors.append(f"{label}.id must be non-empty")
            continue
        if observation_id in observation_map:
            errors.append(f"duplicate observation id: {observation_id}")
        observation_map[observation_id] = observation
        status = observation.get("status", "measured")
        if status not in OBSERVATION_STATUSES:
            errors.append(f"{observation_id}: unsupported status {status!r}")
        value = finite_number(observation.get("value"))
        if status == "measured" and value is None:
            errors.append(f"{observation_id}: measured observation requires a finite numeric value")
        if status != "measured":
            warnings.append(f"{observation_id}: {status} is excluded from quantitative baseline and trend calculations")
        anchors(observation.get("evidence"), f"{observation_id}.evidence")

    baselines = analysis.get("baselines", [])
    baseline_map = {item.get("id"): item for item in baselines if isinstance(item, dict) and isinstance(item.get("id"), str)} if isinstance(baselines, list) else {}
    calculations: list[dict[str, Any]] = []
    flagged: list[dict[str, Any]] = []
    rules = analysis.get("anomaly_rules", [])
    if not isinstance(rules, list):
        rules = []
        errors.append("anomaly_rules must be a list")
    for rule_index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            errors.append(f"anomaly_rules[{rule_index}] must be an object")
            continue
        rule_id = str(rule.get("id", f"rule_{rule_index}"))
        baseline = baseline_map.get(rule.get("baseline_id"))
        if baseline is None:
            errors.append(f"{rule_id}: baseline_id does not resolve")
            continue
        baseline_ids = baseline.get("observation_ids", [])
        target_ids = rule.get("observation_ids", baseline_ids)
        if not isinstance(target_ids, list) or not target_ids:
            errors.append(f"{rule_id}: observation_ids must be non-empty")
            continue
        threshold = finite_number(rule.get("threshold", 3.5))
        if threshold is None or threshold <= 0:
            errors.append(f"{rule_id}: threshold must be positive")
            continue
        min_n = rule.get("min_n", 4)
        if not isinstance(min_n, int) or min_n < 3:
            errors.append(f"{rule_id}: min_n must be an integer >= 3")
            continue
        leave_one_out = rule.get("leave_one_out", False)
        if not isinstance(leave_one_out, bool):
            errors.append(f"{rule_id}: leave_one_out must be boolean")
            continue
        zero_mad_threshold = finite_number(rule.get("zero_mad_absolute_threshold"))
        metrics = {observation_map.get(item, {}).get("metric") for item in target_ids}
        units = {observation_map.get(item, {}).get("unit") for item in target_ids}
        if len(metrics) != 1 or None in metrics:
            errors.append(f"{rule_id}: targets must share one declared metric")
        if len(units) != 1 or None in units:
            errors.append(f"{rule_id}: targets must share one declared unit")
        for observation_id in target_ids:
            observation = observation_map.get(observation_id)
            row: dict[str, Any] = {"rule_id": rule_id, "observation_id": observation_id, "entity": observation.get("entity", "") if observation else "", "batch": observation.get("batch", "") if observation else "", "channel": observation.get("channel", "") if observation else "", "metric": observation.get("metric", "") if observation else "", "unit": observation.get("unit", "") if observation else "", "value": observation.get("value", "") if observation else "", "threshold": threshold, "flagged": False}
            if observation is None:
                errors.append(f"{rule_id}: unknown observation {observation_id}")
                row["calculation_status"] = "unknown_observation"
                calculations.append(row)
                continue
            value = finite_number(observation.get("value"))
            if observation.get("status", "measured") != "measured" or value is None:
                row["calculation_status"] = f"excluded_{observation.get('status', 'non_numeric')}"
                calculations.append(row)
                continue
            peer_ids = [item for item in baseline_ids if item != observation_id or not leave_one_out]
            peer_values = [finite_number(observation_map.get(item, {}).get("value")) for item in peer_ids]
            peer_values = [item for item in peer_values if item is not None]
            row["baseline_n"] = len(peer_values)
            if len(peer_values) < min_n:
                row["calculation_status"] = "insufficient_baseline"
                warnings.append(f"{rule_id}/{observation_id}: only {len(peer_values)} usable baseline values; no anomaly decision")
                calculations.append(row)
                continue
            center, mad = median_and_mad(peer_values)
            deviation = value - center
            row.update({"baseline_median": center, "baseline_mad": mad, "deviation": deviation, "relative_deviation": deviation / abs(center) if center else "", "leave_one_out": leave_one_out})
            score: float | None = None
            if mad > 0:
                score = 0.6744897501960817 * deviation / mad
                is_flagged = abs(score) >= threshold
                row["calculation_status"] = "robust_z"
            elif zero_mad_threshold is not None and zero_mad_threshold >= 0:
                is_flagged = abs(deviation) > zero_mad_threshold
                row["calculation_status"] = "zero_mad_absolute"
            else:
                is_flagged = False
                row["calculation_status"] = "zero_mad_indeterminate"
                warnings.append(f"{rule_id}/{observation_id}: MAD=0 without zero_mad_absolute_threshold; no anomaly decision")
            row["robust_z"] = score if score is not None else ""
            row["flagged"] = is_flagged
            calculations.append(row)
            if is_flagged:
                flagged.append({"rule_id": rule_id, "observation_id": observation_id, "robust_z": score, "deviation": deviation, "threshold": threshold, "entity": observation.get("entity"), "batch": observation.get("batch"), "channel": observation.get("channel"), "calculation_status": row["calculation_status"]})

    anomaly_claims = deliverable.get("anomalies", [])
    if not isinstance(anomaly_claims, list):
        anomaly_claims = []
        if requested_status == "complete":
            errors.append("deliverable.anomalies must be a list")
    claim_map = {(item.get("rule_id"), item.get("observation_id")): item for item in anomaly_claims if isinstance(item, dict)}
    for finding in flagged:
        key = (finding["rule_id"], finding["observation_id"])
        claim = claim_map.get(key)
        if claim is None:
            errors.append(f"computed anomaly lacks a matching deliverable claim: {key[0]}/{key[1]}")
            continue
        claim_deviation = finite_number(claim.get("deviation"))
        if claim_deviation is None or not math.isclose(claim_deviation, finding["deviation"], rel_tol=1e-9, abs_tol=1e-9):
            errors.append(f"anomaly claim deviation disagrees with recomputation: {key[0]}/{key[1]}")
        claim_threshold = finite_number(claim.get("threshold"))
        if claim_threshold is None or not math.isclose(claim_threshold, finding["threshold"], rel_tol=1e-12, abs_tol=1e-12):
            errors.append(f"anomaly claim threshold disagrees with rule: {key[0]}/{key[1]}")
        if finding["robust_z"] is not None:
            claim_score = finite_number(claim.get("robust_z"))
            if claim_score is None or not math.isclose(claim_score, finding["robust_z"], rel_tol=1e-9, abs_tol=1e-9):
                errors.append(f"anomaly claim robust_z disagrees with recomputation: {key[0]}/{key[1]}")
    flagged_keys = {(item["rule_id"], item["observation_id"]) for item in flagged}
    for key, claim in claim_map.items():
        if key[0] is not None and key not in flagged_keys:
            errors.append(f"deliverable claims an anomaly not recomputed by its declared rule: {key[0]}/{key[1]}")

    trend_results = []
    trend_claims = deliverable.get("trends", [])
    trend_claim_map = {item.get("id"): item for item in trend_claims if isinstance(item, dict)} if isinstance(trend_claims, list) else {}
    trend_checks = analysis.get("trend_checks", [])
    if not isinstance(trend_checks, list):
        trend_checks = []
        errors.append("trend_checks must be a list")
    for index, check in enumerate(trend_checks):
        if not isinstance(check, dict):
            errors.append(f"trend_checks[{index}] must be an object")
            continue
        claim_id = check.get("claim_id")
        ids = check.get("observation_ids", [])
        expected = check.get("expected_deltas", [])
        if claim_id not in trend_claim_map:
            errors.append(f"trend check has no matching deliverable trend id: {claim_id}")
            continue
        if not isinstance(ids, list) or len(ids) < 2 or not isinstance(expected, list) or len(expected) != len(ids) - 1:
            errors.append(f"trend check {claim_id}: observation_ids and expected_deltas lengths are invalid")
            continue
        values = [finite_number(observation_map.get(item, {}).get("value")) for item in ids]
        if any(item is None for item in values):
            errors.append(f"trend check {claim_id}: every referenced observation must be measured and numeric")
            continue
        deltas = [values[i + 1] - values[i] for i in range(len(values) - 1)]
        percentages = [deltas[i] / abs(values[i]) * 100 if values[i] else None for i in range(len(deltas))]
        trend_results.append({"claim_id": claim_id, "observation_ids": ids, "deltas": deltas, "percent_deltas": percentages})
        for position, (actual, wanted) in enumerate(zip(deltas, expected)):
            wanted_number = finite_number(wanted)
            if wanted_number is None or not math.isclose(actual, wanted_number, rel_tol=1e-9, abs_tol=1e-9):
                errors.append(f"trend check {claim_id}: expected delta {position} disagrees with recomputation")
        claim_deltas = trend_claim_map[claim_id].get("deltas")
        if not isinstance(claim_deltas, list) or len(claim_deltas) != len(deltas):
            errors.append(f"deliverable trend {claim_id}: deltas must reproduce every consecutive difference")
        else:
            for position, (actual, reported) in enumerate(zip(deltas, claim_deltas)):
                reported_number = finite_number(reported)
                if reported_number is None or not math.isclose(actual, reported_number, rel_tol=1e-9, abs_tol=1e-9):
                    errors.append(f"deliverable trend {claim_id}: reported delta {position} disagrees with recomputation")

    causes = analysis.get("cause_candidates", [])
    cause_ids: set[str] = set()
    cause_rows = []
    if not isinstance(causes, list):
        causes = []
        errors.append("cause_candidates must be a list")
    ranks = []
    for index, cause in enumerate(causes):
        if not isinstance(cause, dict):
            errors.append(f"cause_candidates[{index}] must be an object")
            continue
        cause_id = str(cause.get("id", f"cause_{index}"))
        cause_ids.add(cause_id)
        rank = cause.get("rank")
        if not isinstance(rank, int) or rank < 1:
            errors.append(f"{cause_id}: rank must be a positive integer")
        else:
            ranks.append(rank)
        status = cause.get("status", "not_tested")
        scope = cause.get("causal_scope", "hypothesis")
        if status not in CAUSE_STATUSES:
            errors.append(f"{cause_id}: unsupported status {status!r}")
        if scope not in CAUSAL_SCOPES:
            errors.append(f"{cause_id}: unsupported causal_scope {scope!r}")
        if scope == "established" and cause.get("direct_intervention_evidence") is not True:
            errors.append(f"{cause_id}: established causation requires direct_intervention_evidence=true")
        support = cause.get("supporting_evidence", [])
        exclusion = cause.get("excluding_evidence", [])
        if status == "supported" and not support:
            errors.append(f"{cause_id}: supported candidate needs supporting evidence")
        if status == "excluded" and not exclusion:
            errors.append(f"{cause_id}: excluded candidate needs excluding evidence")
        if not str(cause.get("falsification_test", "")).strip():
            errors.append(f"{cause_id}: falsification_test is required")
        for evidence_kind, items in (("supporting", support), ("excluding", exclusion)):
            if not isinstance(items, list):
                errors.append(f"{cause_id}: {evidence_kind}_evidence must be a list")
                continue
            for item_index, item in enumerate(items):
                if not isinstance(item, dict) or not str(item.get("note", "")).strip():
                    errors.append(f"{cause_id}.{evidence_kind}_evidence[{item_index}]: object with note required")
                    continue
                if item.get("observation_id") is not None and item.get("observation_id") not in observation_map:
                    errors.append(f"{cause_id}: unknown evidence observation {item.get('observation_id')}")
                if item.get("observation_id") is None and item.get("evidence") is None:
                    errors.append(f"{cause_id}.{evidence_kind}_evidence[{item_index}]: observation_id or evidence anchors required")
                if item.get("evidence") is not None:
                    anchors(item.get("evidence"), f"{cause_id}.{evidence_kind}_evidence[{item_index}].evidence")
        cause_rows.append({"rank": rank, "id": cause_id, "label": cause.get("label", ""), "status": status, "causal_scope": scope, "support_count": len(support) if isinstance(support, list) else 0, "excluding_count": len(exclusion) if isinstance(exclusion, list) else 0, "falsification_test": cause.get("falsification_test", ""), "verification_step_ids": json.dumps(cause.get("verification_step_ids", []), ensure_ascii=False)})
    if len(ranks) != len(set(ranks)):
        errors.append("cause candidate ranks must be unique")
    cause_rows.sort(key=lambda row: (row["rank"] if isinstance(row["rank"], int) else 10**9, row["id"]))

    steps = analysis.get("verification_steps", [])
    step_ids = set()
    if not isinstance(steps, list):
        steps = []
        errors.append("verification_steps must be a list")
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            errors.append(f"verification_steps[{index}] must be an object")
            continue
        step_id = str(step.get("id", f"step_{index}"))
        step_ids.add(step_id)
        for field in ["action", "target", "expected_disambiguation"]:
            if not str(step.get(field, "")).strip():
                errors.append(f"{step_id}: {field} is required for an executable verification step")
        if str(step.get("action", "")).strip().lower() in {"check data quality", "检查数据质量", "review data", "检查数据"}:
            errors.append(f"{step_id}: action is too vague to execute")
        linked = step.get("cause_ids", [])
        if not isinstance(linked, list) or not linked or any(item not in cause_ids for item in linked):
            errors.append(f"{step_id}: cause_ids must link at least one declared cause")
    for cause in causes:
        if isinstance(cause, dict):
            linked = cause.get("verification_step_ids", [])
            if not isinstance(linked, list) or not linked or any(item not in step_ids for item in linked):
                errors.append(f"{cause.get('id')}: verification_step_ids must link at least one declared step")

    followups = analysis.get("followup_experiments", [])
    if not isinstance(followups, list):
        followups = []
        errors.append("followup_experiments must be a list")
    for index, experiment in enumerate(followups):
        if not isinstance(experiment, dict):
            errors.append(f"followup_experiments[{index}] must be an object")
            continue
        experiment_id = str(experiment.get("id", f"experiment_{index}"))
        for field in ["change", "controls", "replication_unit", "readouts", "decision_rule", "time_cost", "risk"]:
            if not nonempty(experiment.get(field)):
                errors.append(f"{experiment_id}: {field} is required")
        linked = experiment.get("cause_ids", [])
        if not isinstance(linked, list) or not linked or any(item not in cause_ids for item in linked):
            errors.append(f"{experiment_id}: cause_ids must link declared causes")
        replicates = experiment.get("replicates")
        if not isinstance(replicates, int) or replicates < 1:
            errors.append(f"{experiment_id}: replicates must be a positive integer")
        elif replicates < 3 and not str(experiment.get("replicate_justification", "")).strip():
            warnings.append(f"{experiment_id}: fewer than 3 replicates requires replicate_justification")

    design = analysis.get("design")
    required_design = ["hypotheses", "variables", "controls", "parameters", "resources", "time_cost", "risks", "confirmation_items"]
    if not isinstance(design, dict):
        design = {}
        errors.append("design must be an object")
    if requested_status == "complete":
        for key in required_design:
            if not nonempty(design.get(key)):
                errors.append(f"complete analysis requires design.{key}")
        for key in ["sources", "uncertainty", "change_records"]:
            if not nonempty(analysis.get(key)):
                errors.append(f"complete analysis requires {key}")
        if not causes:
            errors.append("complete analysis requires at least one cause candidate, including not_tested when justified")
        if not steps:
            errors.append("complete analysis requires verification_steps")
        if not followups:
            errors.append("complete analysis requires followup_experiments")

    calculation_fields = ["rule_id", "observation_id", "entity", "batch", "channel", "metric", "unit", "value", "baseline_n", "baseline_median", "baseline_mad", "deviation", "relative_deviation", "robust_z", "threshold", "leave_one_out", "calculation_status", "flagged"]
    write_csv(output_dir / "anomaly_calculations.csv", calculation_fields, calculations)
    write_csv(output_dir / "cause_matrix.csv", ["rank", "id", "label", "status", "causal_scope", "support_count", "excluding_count", "falsification_test", "verification_step_ids"], cause_rows)
    status = "complete" if requested_status == "complete" and not errors else "partial"
    result: dict[str, Any] = {"case_id": case.get("case_id")}
    for field in fields:
        result[field] = deliverable.get(field)
    result.update({
        "status": status,
        "sources": analysis.get("sources", []),
        "uncertainty": analysis.get("uncertainty", []),
        "change_records": analysis.get("change_records", []),
        "audit_status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
        "analysis_summary": {"observations": len(observations), "calculation_rows": len(calculations), "computed_anomalies": len(flagged), "trend_checks": len(trend_results), "cause_candidates": len(causes), "source_files": len(inventory["files"]), "agent_checked_anchors": sum(item["status"] == "agent_checked" for item in anchor_results)},
    })
    audit = {"case_id": case.get("case_id"), "status": "fail" if errors else "pass", "requested_status": requested_status, "errors": errors, "warnings": warnings, "checks": {"contract_fields": fields, "source_anchors": anchor_results, "computed_anomalies": flagged, "trend_calculations": trend_results}, "scientific_scope": "Mechanical agreement does not establish scientific truth or causation; the Agent remains responsible for reading actual materials and recording limitations."}
    dump_json(output_dir / "provenance_audit.json", audit)
    dump_json(output_dir / "result.json", result)
    (output_dir / "review.md").write_text(build_review(result, analysis), encoding="utf-8")
    manifest_inputs = {item["path"]: item["sha256"] for item in inventory["files"] if item.get("sha256")}
    manifest = {"case_sha256": sha256(case_path), "analysis_sha256": sha256(analysis_path), "input_sha256": manifest_inputs, "outputs": {}}
    for name in ARTIFACTS:
        if name == "analysis_manifest.json":
            continue
        artifact = output_dir / name
        manifest["outputs"][name] = {"bytes": artifact.stat().st_size, "sha256": sha256(artifact)}
    dump_json(output_dir / "analysis_manifest.json", manifest)
    checks.extend([{"id": "contract", "status": "pass" if not any("output_contract" in item or "deliverable" in item for item in errors) else "fail"}, {"id": "source_anchors", "status": "pass" if all(item["status"] != "fail" for item in anchor_results) else "fail"}, {"id": "quantitative_recompute", "status": "pass" if not any("recompute" in item or "delta" in item or "anomaly" in item for item in errors) else "fail"}])
    return 0 if not errors else 2


def prepare(input_dir: Path, case_path: Path, work_dir: Path, output_dir: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case = load_json(case_path)
    if not isinstance(case, dict):
        raise ValueError("case.json must contain an object")
    inventory = inventory_inputs(input_dir)
    dump_json(work_dir / "source_inventory.json", inventory)
    dump_json(output_dir / "source_inventory.json", inventory)
    template = analysis_template(case)
    dump_json(work_dir / "analysis.template.json", template)
    result_path = output_dir / "result.json"
    if not result_path.exists():
        result = {"case_id": case.get("case_id"), **{field: None for field in contract_fields(case)}, "status": "partial", "sources": [], "uncertainty": ["Awaiting actual source reading and analysis."], "change_records": [], "audit_status": "pending", "errors": ["analysis.json has not yet been supplied"], "warnings": []}
        dump_json(result_path, result)
        (output_dir / "review.md").write_text("# 实验结果判读与异常归因\n\n当前为早期 `partial`：尚未提交实际分析。\n", encoding="utf-8")
    print(json.dumps({"prepare": "ok", "files_inventoried": inventory["file_count"], "template": str(work_dir / "analysis.template.json"), "early_partial": str(result_path)}, ensure_ascii=False))
    return 0


def verify(input_dir: Path, case_path: Path, analysis_path: Path, work_dir: Path, output_dir: Path) -> int:
    missing = [name for name in ARTIFACTS if not (output_dir / name).is_file()]
    if missing:
        print(json.dumps({"verify": "fail", "missing": missing}, ensure_ascii=False))
        return 2
    original_result = load_json(output_dir / "result.json")
    temp_root = Path(tempfile.mkdtemp(prefix="provenance-verify-", dir=work_dir))
    try:
        rerun_code = audit_analysis(input_dir, case_path, analysis_path, temp_root / "work", temp_root / "output")
        mismatches = [name for name in ARTIFACTS if (output_dir / name).read_bytes() != (temp_root / "output" / name).read_bytes()]
        passed = rerun_code == 0 and not mismatches and original_result.get("status") == "complete"
        print(json.dumps({"verify": "pass" if passed else "fail", "rerun_exit": rerun_code, "text_artifacts": "identical" if not mismatches else "different", "mismatches": mismatches}, ensure_ascii=False))
        return 0 if passed else 2
    finally:
        shutil.rmtree(temp_root)


def fatal_partial(input_dir: Path, case_path: Path, output_dir: Path, exc: Exception) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    case: dict[str, Any] = {}
    try:
        value = load_json(case_path)
        if isinstance(value, dict):
            case = value
    except Exception:
        pass
    result = {"case_id": case.get("case_id"), **{field: None for field in contract_fields(case)}, "status": "partial", "sources": [], "uncertainty": ["Execution could not complete; see errors."], "change_records": [], "audit_status": "fail", "errors": [f"{type(exc).__name__}: {exc}"], "warnings": []}
    dump_json(output_dir / "result.json", result)
    dump_json(output_dir / "provenance_audit.json", {"case_id": case.get("case_id"), "status": "fail", "errors": result["errors"], "warnings": []})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ["prepare", "run", "verify"]:
        sub = subparsers.add_parser(command)
        sub.add_argument("--input", type=Path, default=Path("/input"))
        sub.add_argument("--case", type=Path, default=None)
        sub.add_argument("--work", type=Path, default=Path("/app/work"))
        sub.add_argument("--output", type=Path, default=Path("/app/output"))
        if command != "prepare":
            sub.add_argument("--analysis", type=Path, default=None)
    args = parser.parse_args(argv)
    case_path = args.case or args.input / "case.json"
    analysis_path = getattr(args, "analysis", None) or args.work / "analysis.json"
    try:
        if args.command == "prepare":
            return prepare(args.input, case_path, args.work, args.output)
        if args.command == "run":
            code = audit_analysis(args.input, case_path, analysis_path, args.work, args.output)
            print(json.dumps({"run": "pass" if code == 0 else "fail", "exit": code, "result": str(args.output / "result.json")}, ensure_ascii=False))
            return code
        return verify(args.input, case_path, analysis_path, args.work, args.output)
    except Exception as exc:
        fatal_partial(args.input, case_path, args.output, exc)
        print(json.dumps({"run": "fail", "error": f"{type(exc).__name__}: {exc}", "partial": str(args.output / "result.json")}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
