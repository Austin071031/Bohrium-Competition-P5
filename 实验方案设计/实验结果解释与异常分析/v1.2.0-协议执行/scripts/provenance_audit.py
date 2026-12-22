#!/usr/bin/env python3
"""Source-anchored experimental-result interpretation and anomaly audit.

Standard-library only. The Agent supplies scientific interpretation; this program
checks source anchors and recomputes declared quantitative decisions.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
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
from functools import lru_cache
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


@lru_cache(maxsize=8)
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


@lru_cache(maxsize=8)
def read_delimited(path: Path) -> tuple[list[str], list[list[str]]]:
    text = path.read_text(encoding="utf-8-sig")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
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
    read_delimited.cache_clear()
    xlsx_sheets.cache_clear()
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


def check_anchor(anchor: Any, input_dir: Path, inventory_map: dict[str, Any], label: str, work_dir: Path | None = None) -> dict[str, Any]:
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
        elif kind == "work_text_line":
            if work_dir is None:
                raise ValueError("work_text_line requires an explicit work directory")
            extracted = anchor.get("extracted_path")
            if not isinstance(extracted, str) or not extracted:
                raise ValueError("work_text_line requires extracted_path")
            extracted_path = Path(extracted)
            if not extracted_path.is_absolute():
                extracted_path = work_dir / extracted_path
            extracted_path = extracted_path.resolve()
            allowed_roots = [work_dir.resolve(), Path("/app/work").resolve()]
            if not any(extracted_path == root or root in extracted_path.parents for root in allowed_roots):
                raise ValueError("extracted_path escapes the authorized work directories")
            lines = extracted_path.read_text(encoding="utf-8-sig").splitlines()
            line = anchor.get("line")
            if not isinstance(line, int) or line < 1 or line > len(lines):
                raise ValueError("extracted text line is outside the file")
            actual = lines[line - 1]
        elif kind == "work_csv_cell":
            if work_dir is None:
                raise ValueError("work_csv_cell requires an explicit work directory")
            extracted = anchor.get("extracted_path")
            if not isinstance(extracted, str) or not extracted:
                raise ValueError("work_csv_cell requires extracted_path")
            extracted_path = Path(extracted)
            if not extracted_path.is_absolute():
                extracted_path = work_dir / extracted_path
            extracted_path = extracted_path.resolve()
            allowed_roots = [work_dir.resolve(), Path("/app/work").resolve()]
            if not any(extracted_path == root or root in extracted_path.parents for root in allowed_roots):
                raise ValueError("extracted_path escapes the authorized work directories")
            headers, rows = read_delimited(extracted_path)
            row = anchor.get("row")
            column = anchor.get("column")
            if not isinstance(row, int) or row < 1 or row >= len(rows):
                raise ValueError("work CSV data row is outside the file")
            if not isinstance(column, str) or column not in headers:
                raise ValueError("work CSV column is missing")
            actual = rows[row][headers.index(column)]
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


def projection_consistent(projected: Any, audited: Any) -> bool:
    """Allow omission of audited detail, never contradictory or extra content."""
    if isinstance(projected, dict):
        return isinstance(audited, dict) and all(key in audited and projection_consistent(value, audited[key]) for key, value in projected.items())
    if isinstance(projected, list):
        return isinstance(audited, list) and len(projected) == len(audited) and all(projection_consistent(value, audited[index]) for index, value in enumerate(projected))
    return projected == audited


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
        "coverage": [],
        "observations": [],
        "baselines": [],
        "anomaly_rules": [],
        "trend_checks": [],
        "paired_checks": [],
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
        value = deliverable.get(contract_name)
        if value is None:
            value = analysis.get(analysis_name)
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
    if requested_status == "complete":
        unreadable = [item["path"] for item in inventory["files"] if item.get("parse_error")]
        if unreadable:
            errors.append(f"complete result has unreadable or failed inputs: {unreadable}")
    deliverable = analysis.get("deliverable")
    if not isinstance(deliverable, dict):
        errors.append("analysis.deliverable must be an object")
        deliverable = {}
    for field in fields:
        if field not in deliverable:
            errors.append(f"output_contract field is absent from deliverable: {field}")
        elif requested_status == "complete" and field != "anomalies" and not nonempty(deliverable[field]):
            errors.append(f"complete result has an empty output_contract field: {field}")

    def anchors(value: Any, label: str, required: bool = True) -> list[dict[str, Any]]:
        checked_results: list[dict[str, Any]] = []
        if not isinstance(value, list) or (required and not value):
            errors.append(f"{label}: evidence must be a non-empty list")
            return checked_results
        for index, anchor in enumerate(value):
            checked = check_anchor(anchor, input_dir, inventory_map, f"{label}[{index}]", work_dir)
            anchor_results.append(checked)
            checked_results.append(checked)
            if checked["status"] == "fail":
                errors.append(f"{checked['label']}: {checked['detail']}")
        return checked_results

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
        checked_evidence = anchors(observation.get("evidence"), f"{observation_id}.evidence")
        if status == "measured" and value is not None:
            if observation.get("derived") is True:
                if not str(observation.get("derivation", "")).strip():
                    errors.append(f"{observation_id}: derived observations require a concrete derivation")
            else:
                value_matches = False
                for anchor, checked in zip(observation.get("evidence", []), checked_evidence):
                    actual_number = finite_number(checked.get("actual"))
                    if actual_number is None and checked.get("status") == "agent_checked" and isinstance(anchor, dict):
                        actual_number = finite_number(anchor.get("expected"))
                    if actual_number is not None and math.isclose(value, actual_number, rel_tol=1e-12, abs_tol=1e-12):
                        value_matches = True
                        break
                if not value_matches:
                    errors.append(f"{observation_id}: observation.value does not match any numeric source anchor; use derived=true with derivation for computed values")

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
        if not isinstance(baseline_ids, list) or not baseline_ids:
            errors.append(f"{rule_id}: baseline observation_ids must be non-empty")
            continue
        if not isinstance(target_ids, list) or not target_ids:
            errors.append(f"{rule_id}: observation_ids must be non-empty")
            continue
        if len(set(baseline_ids)) != len(baseline_ids):
            errors.append(f"{rule_id}: baseline observation_ids must be unique")
        if len(set(target_ids)) != len(target_ids):
            errors.append(f"{rule_id}: target observation_ids must be unique")
        unknown_baseline = [item for item in baseline_ids if item not in observation_map]
        if unknown_baseline:
            errors.append(f"{rule_id}: baseline contains unknown observations: {unknown_baseline}")
        threshold = finite_number(rule.get("threshold", 3.5))
        if threshold is None or threshold <= 0:
            errors.append(f"{rule_id}: threshold must be positive")
            continue
        min_n = rule.get("min_n", 4)
        if not isinstance(min_n, int) or min_n < 3:
            errors.append(f"{rule_id}: min_n must be an integer >= 3")
            continue
        leave_one_out = rule.get("leave_one_out", True)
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
        baseline_metrics = {observation_map.get(item, {}).get("metric") for item in baseline_ids}
        baseline_units = {observation_map.get(item, {}).get("unit") for item in baseline_ids}
        if baseline_metrics != metrics:
            errors.append(f"{rule_id}: baseline and targets must share one declared metric")
        if baseline_units != units:
            errors.append(f"{rule_id}: baseline and targets must share one declared unit")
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
            peer_values = [
                finite_number(observation_map[item].get("value"))
                for item in peer_ids
                if item in observation_map and observation_map[item].get("status", "measured") == "measured"
            ]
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
                row["threshold"] = zero_mad_threshold
                row["calculation_status"] = "zero_mad_absolute"
            else:
                is_flagged = False
                row["calculation_status"] = "zero_mad_indeterminate"
                warnings.append(f"{rule_id}/{observation_id}: MAD=0 without zero_mad_absolute_threshold; no anomaly decision")
            row["robust_z"] = score if score is not None else ""
            row["flagged"] = is_flagged
            calculations.append(row)
            if is_flagged:
                flagged.append({"rule_id": rule_id, "observation_id": observation_id, "robust_z": score, "deviation": deviation, "threshold": row["threshold"], "entity": observation.get("entity"), "batch": observation.get("batch"), "channel": observation.get("channel"), "calculation_status": row["calculation_status"]})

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
    for index, claim in enumerate(anomaly_claims):
        if not isinstance(claim, dict):
            errors.append(f"deliverable.anomalies[{index}] must be an object")
            continue
        if claim.get("status") == "none_detected":
            for field in ["method", "scope"]:
                if not nonempty(claim.get(field)):
                    errors.append(f"none_detected anomaly record {claim.get('id', index)} requires {field}")
            if flagged or len(anomaly_claims) != 1:
                errors.append("none_detected must be the sole anomaly record and no computed anomaly may be present")
            indeterminate = [row for row in calculations if row.get("calculation_status") in {"insufficient_baseline", "zero_mad_indeterminate", "unknown_observation"}]
            if indeterminate:
                errors.append("none_detected is invalid when any anomaly rule is indeterminate")
            if not any(row.get("calculation_status") in {"robust_z", "zero_mad_absolute"} for row in calculations):
                errors.append("none_detected requires at least one determinate quantitative screening decision")
        elif claim.get("rule_id") is None:
            for field in ["method", "threshold", "interpretation"]:
                if not nonempty(claim.get(field)):
                    errors.append(f"custom anomaly {claim.get('id', index)} requires {field} when rule_id is absent")
            if claim.get("observation_id") not in observation_map:
                errors.append(f"custom anomaly {claim.get('id', index)} requires a declared observation_id")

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
        statuses = [observation_map.get(item, {}).get("status", "measured") for item in ids]
        if any(item is None for item in values) or any(status != "measured" for status in statuses):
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

    paired_results: list[dict[str, Any]] = []
    paired_checks = analysis.get("paired_checks", [])
    if not isinstance(paired_checks, list):
        paired_checks = []
        errors.append("paired_checks must be a list")
    paired_claim_deltas: dict[str, list[float]] = {}
    pair_ids: set[str] = set()
    pair_observation_pairs: set[tuple[str, str]] = set()
    for index, check in enumerate(paired_checks):
        if not isinstance(check, dict):
            errors.append(f"paired_checks[{index}] must be an object")
            continue
        pair_id = check.get("pair_id")
        claim_id = check.get("claim_id")
        left_id = check.get("left_observation_id")
        right_id = check.get("right_observation_id")
        if not isinstance(pair_id, str) or not pair_id:
            errors.append(f"paired_checks[{index}].pair_id must be non-empty")
            continue
        if pair_id in pair_ids:
            errors.append(f"duplicate paired check pair_id: {pair_id}")
        pair_ids.add(pair_id)
        if claim_id not in trend_claim_map:
            errors.append(f"paired check {pair_id} has no matching deliverable trend id: {claim_id}")
            continue
        left = observation_map.get(left_id)
        right = observation_map.get(right_id)
        if left is None or right is None:
            errors.append(f"paired check {pair_id}: both observations must be declared")
            continue
        if left_id == right_id:
            errors.append(f"paired check {pair_id}: left and right observations must differ")
        observation_pair = tuple(sorted((left_id, right_id)))
        if observation_pair in pair_observation_pairs:
            errors.append(f"paired check {pair_id}: the same observation pair is declared more than once")
        pair_observation_pairs.add(observation_pair)
        for field in ["entity", "batch", "channel", "split", "seed"]:
            if field in left or field in right:
                if field not in left or field not in right or left.get(field) != right.get(field):
                    errors.append(f"paired check {pair_id}: paired observations must share {field}")
        left_value = finite_number(left.get("value"))
        right_value = finite_number(right.get("value"))
        if left.get("status", "measured") != "measured" or right.get("status", "measured") != "measured" or left_value is None or right_value is None:
            errors.append(f"paired check {pair_id}: both observations must be measured and numeric")
            continue
        if left.get("metric") != right.get("metric") or left.get("unit") != right.get("unit"):
            errors.append(f"paired check {pair_id}: paired observations must share metric and unit")
        scale = finite_number(check.get("scale", 1.0))
        if scale is None or scale == 0:
            errors.append(f"paired check {pair_id}: scale must be finite and nonzero")
            continue
        delta = left_value - right_value * scale
        expected_delta = finite_number(check.get("expected_delta"))
        if expected_delta is None or not math.isclose(delta, expected_delta, rel_tol=1e-9, abs_tol=1e-9):
            errors.append(f"paired check {pair_id}: expected_delta disagrees with recomputation")
        paired_results.append({"pair_id": pair_id, "claim_id": claim_id, "left_observation_id": left_id, "right_observation_id": right_id, "scale": scale, "delta": delta})
        paired_claim_deltas.setdefault(claim_id, []).append(delta)
    for claim_id, deltas in paired_claim_deltas.items():
        reported = trend_claim_map[claim_id].get("deltas")
        if not isinstance(reported, list) or len(reported) != len(deltas):
            errors.append(f"deliverable paired trend {claim_id}: deltas must reproduce every paired difference")
            continue
        for position, (actual, wanted) in enumerate(zip(deltas, reported)):
            wanted_number = finite_number(wanted)
            if wanted_number is None or not math.isclose(actual, wanted_number, rel_tol=1e-9, abs_tol=1e-9):
                errors.append(f"deliverable paired trend {claim_id}: reported delta {position} disagrees with recomputation")
    quantitative_trend_ids = {item.get("claim_id") for item in trend_results} | set(paired_claim_deltas)
    for claim_id, claim in trend_claim_map.items():
        if claim.get("deltas") is not None and claim_id not in quantitative_trend_ids:
            errors.append(f"deliverable trend {claim_id}: numeric deltas lack a trend_check or paired_checks")

    protocol_runs = analysis.get("protocol_runs", [])
    if not isinstance(protocol_runs, list):
        errors.append("protocol_runs must be a list")
        protocol_runs = []
    for protocol in protocol_runs:
        protocol_id = str(protocol.get("id", ""))
        if protocol.get("kind") != "five_split_two_estimator_accuracy_v1":
            errors.append(f"protocol {protocol_id}: unsupported protocol kind")
            continue
        try:
            allowed_roots = [work_dir.resolve(), Path("/app/work").resolve()]
            def protocol_path(key: str) -> Path:
                value = protocol.get(key)
                if not isinstance(value, str) or not value:
                    raise ValueError(f"missing {key}")
                path = Path(value).resolve()
                if not any(path == root or root in path.parents for root in allowed_roots):
                    raise ValueError(f"{key} escapes authorized work directories")
                return path
            config_path = protocol_path("config_path")
            manifest_path = protocol_path("manifest_path")
            predictions_path = protocol_path("predictions_path")
            scores_path = protocol_path("scores_path")
            current_config = load_json(config_path)
            current_manifest = load_json(manifest_path)
            if current_manifest.get("config_sha256") != sha256(config_path):
                errors.append(f"protocol {protocol_id}: current config hash differs from run manifest")
            original_data = safe_input_path(input_dir, current_config["data_path"])
            if current_manifest.get("data_sha256") != sha256(original_data):
                errors.append(f"protocol {protocol_id}: current input data hash differs from run manifest")
            if current_manifest.get("predictions_sha256") != sha256(predictions_path):
                errors.append(f"protocol {protocol_id}: predictions hash differs from run manifest")
            if current_manifest.get("scores_sha256") != sha256(scores_path):
                errors.append(f"protocol {protocol_id}: scores hash differs from run manifest")
            score_observations = [item for item in observations if item.get("protocol_run_id") == protocol_id]
            combinations = {(str(item.get("split")), str(item.get("estimator"))) for item in score_observations}
            if len(score_observations) != 10 or len(combinations) != 10 or len({item.get("split") for item in score_observations}) != 5:
                errors.append(f"protocol {protocol_id}: exactly 10 unique score observations across 5 splits are required")
            for observation in score_observations:
                bound = False
                for anchor in observation.get("evidence", []):
                    if anchor.get("kind") == "work_csv_cell" and Path(str(anchor.get("extracted_path"))).resolve() == scores_path:
                        bound = True
                if not bound:
                    errors.append(f"protocol {protocol_id}: observation {observation.get('id')} is not bound to the protocol scores CSV")
            protocol_pairs = [item for item in paired_checks if item.get("protocol_run_id") == protocol_id]
            pair_splits = set()
            for check in protocol_pairs:
                left = observation_map.get(check.get("left_observation_id"), {})
                pair_splits.add(str(left.get("split")))
            if len(protocol_pairs) != 5 or len(pair_splits) != 5:
                errors.append(f"protocol {protocol_id}: exactly 5 unique same-split paired checks are required")
        except Exception as exc:
            errors.append(f"protocol {protocol_id}: validation failed: {type(exc).__name__}: {exc}")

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
    for cause in causes:
        if not isinstance(cause, dict):
            continue
        cause_id = cause.get("id")
        for step_id in cause.get("verification_step_ids", []):
            matching_steps = [step for step in steps if isinstance(step, dict) and step.get("id") == step_id]
            if matching_steps and cause_id not in matching_steps[0].get("cause_ids", []):
                errors.append(f"cause/step links are not bidirectional: {cause_id}/{step_id}")
    for step in steps:
        if not isinstance(step, dict):
            continue
        step_id = step.get("id")
        for cause_id in step.get("cause_ids", []):
            matching_causes = [cause for cause in causes if isinstance(cause, dict) and cause.get("id") == cause_id]
            if matching_causes and step_id not in matching_causes[0].get("verification_step_ids", []):
                errors.append(f"step/cause links are not bidirectional: {step_id}/{cause_id}")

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

    for key, audited_value in (("cause_candidates", causes), ("verification_steps", steps), ("followup_experiments", followups)):
        if key in deliverable and not projection_consistent(deliverable[key], audited_value):
            errors.append(f"deliverable.{key} must be a consistent projection of the audited top-level analysis records")

    coverage = analysis.get("coverage", [])
    if not isinstance(coverage, list):
        coverage = []
        errors.append("coverage must be a list")
    coverage_ids: set[str] = set()
    for index, item in enumerate(coverage):
        if not isinstance(item, dict):
            errors.append(f"coverage[{index}] must be an object")
            continue
        coverage_id = item.get("id")
        if not isinstance(coverage_id, str) or not coverage_id:
            errors.append(f"coverage[{index}].id must be non-empty")
            continue
        if coverage_id in coverage_ids:
            errors.append(f"duplicate coverage id: {coverage_id}")
        coverage_ids.add(coverage_id)
        expected = item.get("expected")
        accounted = item.get("accounted")
        if not isinstance(expected, int) or isinstance(expected, bool) or expected < 0:
            errors.append(f"coverage {coverage_id}: expected must be a nonnegative integer")
        if not isinstance(accounted, int) or isinstance(accounted, bool) or accounted < 0:
            errors.append(f"coverage {coverage_id}: accounted must be a nonnegative integer")
        if isinstance(expected, int) and isinstance(accounted, int) and expected != accounted:
            errors.append(f"coverage {coverage_id}: expected {expected} but accounted {accounted}")
        if not str(item.get("unit", "")).strip() or not str(item.get("basis", "")).strip():
            errors.append(f"coverage {coverage_id}: unit and basis are required")
        unresolved = item.get("unresolved", [])
        if not isinstance(unresolved, list):
            errors.append(f"coverage {coverage_id}: unresolved must be a list")
        elif unresolved and requested_status == "complete":
            errors.append(f"coverage {coverage_id}: complete result has unresolved items")

    source_records = analysis.get("sources", [])
    if isinstance(source_records, list):
        for index, source in enumerate(source_records):
            if not isinstance(source, dict) or source.get("path") not in inventory_map:
                errors.append(f"sources[{index}] must name an actual input path")
    elif requested_status == "complete":
        errors.append("sources must be a list")

    design = analysis.get("design")
    required_design = ["hypotheses", "variables", "controls", "parameters", "resources", "time_cost", "risks", "confirmation_items"]
    if not isinstance(design, dict):
        design = {}
        errors.append("design must be an object")
    for key, audited_value in design.items():
        if key in deliverable and not projection_consistent(deliverable[key], audited_value):
            errors.append(f"deliverable.{key} must be a consistent projection of the audited design record")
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
        if not coverage:
            errors.append("complete analysis requires an explicit coverage reconciliation")
        if not trend_results and not paired_results:
            errors.append("complete analysis requires at least one recomputed trend or paired comparison")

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
        "analysis_summary": {"observations": len(observations), "calculation_rows": len(calculations), "computed_anomalies": len(flagged), "trend_checks": len(trend_results), "paired_checks": len(paired_results), "coverage_items": len(coverage), "cause_candidates": len(causes), "source_files": len(inventory["files"]), "agent_checked_anchors": sum(item["status"] == "agent_checked" for item in anchor_results)},
    })
    audit = {"case_id": case.get("case_id"), "status": "fail" if errors else "pass", "requested_status": requested_status, "errors": errors, "warnings": warnings, "checks": {"contract_fields": fields, "coverage": coverage, "source_anchors": anchor_results, "computed_anomalies": flagged, "trend_calculations": trend_results, "paired_calculations": paired_results}, "scientific_scope": "Mechanical agreement does not establish scientific truth or causation; the Agent remains responsible for reading actual materials and recording limitations."}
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
    work_dir.mkdir(parents=True, exist_ok=True)
    missing = [name for name in ARTIFACTS if not (output_dir / name).is_file()]
    if missing:
        print(json.dumps({"verify": "fail", "missing": missing}, ensure_ascii=False))
        return 2
    original_result = load_json(output_dir / "result.json")
    temp_root = Path(tempfile.mkdtemp(prefix="provenance-verify-", dir=work_dir))
    try:
        protocol_errors: list[str] = []
        analysis_document = load_json(analysis_path)
        for protocol in analysis_document.get("protocol_runs", []):
            protocol_id = str(protocol.get("id", ""))
            try:
                config_path = Path(str(protocol["config_path"])).resolve()
                allowed_roots = [work_dir.resolve(), Path("/app/work").resolve()]
                if not any(config_path == root or root in config_path.parents for root in allowed_roots):
                    raise ValueError("config_path escapes authorized work directories")
                from iris_protocol import run_protocol
                rerun_work = temp_root / "protocol" / protocol_id
                run_protocol(input_dir, config_path, rerun_work)
                for key, filename in (("predictions_path", "iris_predictions.csv"), ("scores_path", "iris_scores.csv")):
                    original_path = Path(str(protocol[key])).resolve()
                    if original_path.read_bytes() != (rerun_work / filename).read_bytes():
                        raise ValueError(f"reexecuted {filename} differs from the recorded protocol output")
            except Exception as exc:
                protocol_errors.append(f"{protocol_id}: {type(exc).__name__}: {exc}")
        rerun_code = audit_analysis(input_dir, case_path, analysis_path, work_dir, temp_root / "output")
        mismatches = [name for name in ARTIFACTS if (output_dir / name).read_bytes() != (temp_root / "output" / name).read_bytes()]
        passed = rerun_code == 0 and not mismatches and not protocol_errors and original_result.get("status") == "complete"
        print(json.dumps({"verify": "pass" if passed else "fail", "rerun_exit": rerun_code, "protocol_reexecution": {"status": "pass" if not protocol_errors else "fail", "errors": protocol_errors}, "text_artifacts": "identical" if not mismatches else "different", "mismatches": mismatches}, ensure_ascii=False))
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
        if args.command != "verify":
            fatal_partial(args.input, case_path, args.output, exc)
        print(json.dumps({"run": "fail", "command": args.command, "error": f"{type(exc).__name__}: {exc}", "partial": str(args.output / "result.json")}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
