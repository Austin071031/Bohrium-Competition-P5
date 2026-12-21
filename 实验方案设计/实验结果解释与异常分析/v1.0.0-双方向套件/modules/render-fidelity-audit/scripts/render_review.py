#!/usr/bin/env python3
"""Reproducible scientific figure rendering with source-level audit trails.

Only the Python standard library and Matplotlib are used. The public contract is:
  python3 scripts/render_review.py run --input /input --case /input/case.json \
    --spec /app/work/visual_spec.json --work /app/work --output /app/output
  python3 scripts/render_review.py verify --input /input --case /input/case.json \
    --spec /app/work/visual_spec.json --work /app/work --output /app/output
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


SCHEMA_VERSION = "1.0"
FIXED_METADATA = "render-fidelity-audit"
ARTIFACTS = [
    "figure.svg",
    "figure.png",
    "figure.pdf",
    "figure-data.csv",
    "source-map.json",
    "render_audit.json",
    "result.json",
    "review.md",
]
TEXT_ARTIFACTS = [
    "figure.svg",
    "figure-data.csv",
    "source-map.json",
    "render_audit.json",
    "result.json",
    "review.md",
]
ALL_OUTPUTS = ARTIFACTS + ["render_manifest.json"]
FIGURE_DATA_FIELDS = [
    "panel_id",
    "series_id",
    "source_path",
    "sheet",
    "source_row",
    "source_json_pointer",
    "x_column",
    "y_column",
    "y_error_column",
    "status_column",
    "censor_direction_column",
    "x_value",
    "y_value",
    "y_error",
    "raw_status",
    "value_status",
    "censor_direction",
    "is_quantitative",
    "annotation_ids",
]
REPORT_SECTIONS = [
    ("trend", "趋势"),
    ("anomalies", "异常"),
    ("cause_candidates", "原因候选"),
    ("verification_steps", "复核步骤"),
    ("followup_experiments", "后续实验"),
]
DEFAULT_STATUS_MAP = {
    "ok": "normal",
    "normal": "normal",
    "": "missing",
    "na": "missing",
    "n/a": "missing",
    "nan": "missing",
    "missing": "missing",
    "saturated": "saturated",
    "censored": "saturated",
    "above_limit": "saturated",
    "below_limit": "saturated",
}
ALLOWED_MARKERS = {"o", "s", "D", ".", "x", "+", "*", "p", "h", "X", "P"}
ALLOWED_LINESTYLES = {"-", "--", "-.", ":", "none", "None", ""}


class AuditFailure(Exception):
    """An input, mapping, or output audit failure."""

    def __init__(self, errors: list[str] | str):
        self.errors = [errors] if isinstance(errors, str) else errors
        super().__init__("; ".join(self.errors))


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_json(path: Path, value: object) -> None:
    path.write_bytes(json_bytes(value))


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AuditFailure(f"Cannot read JSON {path.name}: {exc}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuditFailure(f"{label} must be a non-empty relative path")
    value = value.strip()
    pure = PurePosixPath(value)
    if pure.is_absolute() or ".." in pure.parts or "." in pure.parts or "\\" in value:
        raise AuditFailure(f"{label} is not a safe normalized relative path: {value}")
    return pure.as_posix()


def require_nonempty_string(value: object, label: str, errors: list[str]) -> str:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label} must be a non-empty string")
        return ""
    return value.strip()


def require_dict(value: object, label: str, errors: list[str]) -> dict:
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object")
        return {}
    return value


def require_list(value: object, label: str, errors: list[str]) -> list:
    if not isinstance(value, list):
        errors.append(f"{label} must be an array")
        return []
    return value


def normalize_header(value: object) -> str:
    return str(value).strip() if value is not None else ""


def scalar_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value).strip()


def missing_token(value: object) -> bool:
    return scalar_text(value).lower() in {"", "na", "n/a", "nan", "missing", "null", "none"}


def number_text(value: object, label: str, errors: list[str], allow_missing: bool = False) -> str:
    if missing_token(value):
        if allow_missing:
            return ""
        errors.append(f"{label} is missing")
        return ""
    try:
        parsed = float(scalar_text(value))
    except ValueError:
        errors.append(f"{label} is not numeric: {scalar_text(value)!r}")
        return ""
    if not math.isfinite(parsed):
        errors.append(f"{label} must be finite")
        return ""
    return repr(parsed)


def validate_headers(headers: list[str], label: str) -> None:
    if not headers or any(not header for header in headers):
        raise AuditFailure(f"{label} has an empty header")
    if len(headers) != len(set(headers)):
        raise AuditFailure(f"{label} has duplicate headers")


def read_delimited(path: Path, source_path: str) -> dict:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise AuditFailure(f"Cannot read delimited source {source_path}: {exc}") from exc
    if not text.strip():
        raise AuditFailure(f"Source {source_path} is empty")
    try:
        delimiter = csv.Sniffer().sniff(text[:8192], delimiters=",\t;|").delimiter
    except csv.Error:
        delimiter = {".tsv": "\t", ".csv": ",", ".txt": "\t"}.get(path.suffix.lower(), ",")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise AuditFailure(f"Source {source_path} has no header") from exc
    headers = [normalize_header(item) for item in raw_headers]
    validate_headers(headers, source_path)
    rows = []
    for values in reader:
        if not values or all(not scalar_text(value) for value in values):
            continue
        padded = list(values) + [""] * max(0, len(headers) - len(values))
        if len(padded) > len(headers):
            raise AuditFailure(f"Source {source_path} row {reader.line_num} has extra fields")
        rows.append({
            "source_row": reader.line_num,
            "source_json_pointer": "",
            "values": dict(zip(headers, padded)),
        })
    return {
        "source_path": source_path,
        "sheet": "",
        "headers": headers,
        "rows": rows,
        "delimiter": delimiter,
        "format": "delimited",
    }


def read_json_table(path: Path, source_path: str) -> dict:
    value = read_json(path)
    if not isinstance(value, list) or not value or any(not isinstance(row, dict) for row in value):
        raise AuditFailure(f"JSON source {source_path} must be a non-empty array of objects")
    headers: list[str] = []
    for row in value:
        for key in row:
            key = normalize_header(key)
            if key not in headers:
                headers.append(key)
    validate_headers(headers, source_path)
    rows = [{
        "source_row": index,
        "source_json_pointer": f"/{index}",
        "values": {header: row.get(header, "") for header in headers},
    } for index, row in enumerate(value)]
    return {
        "source_path": source_path,
        "sheet": "$",
        "headers": headers,
        "rows": rows,
        "delimiter": "",
        "format": "json-array",
    }


def xml_tag(local: str) -> str:
    return f"{{http://schemas.openxmlformats.org/spreadsheetml/2006/main}}{local}"


def column_number(reference: str) -> int:
    match = re.match(r"([A-Z]+)", reference.upper())
    if not match:
        raise AuditFailure(f"Invalid XLSX cell reference: {reference}")
    result = 0
    for char in match.group(1):
        result = result * 26 + ord(char) - ord("A") + 1
    return result


def read_xlsx(path: Path, source_path: str, requested_sheet: object) -> dict:
    """Read cached XLSX cell values without third-party libraries."""
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise AuditFailure(f"Cannot open XLSX source {source_path}: {exc}") from exc
    with archive:
        try:
            workbook = ET.fromstring(archive.read("xl/workbook.xml"))
            rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        except (KeyError, ET.ParseError) as exc:
            raise AuditFailure(f"XLSX source {source_path} lacks a valid workbook: {exc}") from exc
        rel_targets = {
            rel.attrib.get("Id"): rel.attrib.get("Target", "")
            for rel in rels
        }
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            try:
                shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            except ET.ParseError as exc:
                raise AuditFailure(f"Invalid shared strings in {source_path}: {exc}") from exc
            for item in shared_root.findall(xml_tag("si")):
                shared.append("".join(node.text or "" for node in item.iter(xml_tag("t"))))
        sheets = workbook.find(xml_tag("sheets"))
        if sheets is None:
            raise AuditFailure(f"XLSX source {source_path} has no sheets")
        candidates = []
        for sheet in sheets.findall(xml_tag("sheet")):
            name = sheet.attrib.get("name", "")
            rel_id = sheet.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", "")
            target = rel_targets.get(rel_id, "")
            if target.startswith("/"):
                member = target.lstrip("/")
            else:
                member = PurePosixPath("xl").joinpath(target).as_posix()
            member = str(PurePosixPath(member))
            candidates.append((name, member))
        if not candidates:
            raise AuditFailure(f"XLSX source {source_path} has no worksheets")
        if requested_sheet is None:
            sheet_name, member = candidates[0]
        else:
            matches = [item for item in candidates if item[0] == requested_sheet]
            if not matches:
                raise AuditFailure(f"XLSX source {source_path} has no sheet {requested_sheet!r}")
            sheet_name, member = matches[0]
        try:
            root = ET.fromstring(archive.read(member))
        except (KeyError, ET.ParseError) as exc:
            raise AuditFailure(f"Cannot read XLSX worksheet {sheet_name}: {exc}") from exc
        parsed_rows = []
        for row in root.iter(xml_tag("row")):
            row_number = int(row.attrib.get("r", len(parsed_rows) + 1))
            cells = {}
            for cell in row.findall(xml_tag("c")):
                reference = cell.attrib.get("r", "")
                col = column_number(reference)
                cell_type = cell.attrib.get("t", "n")
                if cell_type == "inlineStr":
                    inline = cell.find(xml_tag("is"))
                    value = "" if inline is None else "".join(node.text or "" for node in inline.iter(xml_tag("t")))
                else:
                    value_node = cell.find(xml_tag("v"))
                    value = "" if value_node is None or value_node.text is None else value_node.text
                    if cell_type == "s" and value:
                        try:
                            value = shared[int(value)]
                        except (ValueError, IndexError) as exc:
                            raise AuditFailure(f"Invalid shared string index in {source_path} cell {reference}") from exc
                cells[col] = value
            parsed_rows.append((row_number, cells))
        header_row = None
        header_cells = {}
        for row_number, cells in parsed_rows:
            if any(scalar_text(value) for value in cells.values()):
                header_row = row_number
                header_cells = cells
                break
        if header_row is None:
            raise AuditFailure(f"XLSX source {source_path}/{sheet_name} is empty")
        ordered_columns = sorted(header_cells)
        headers = [normalize_header(header_cells[col]) for col in ordered_columns]
        validate_headers(headers, f"{source_path}/{sheet_name}")
        rows = []
        for row_number, cells in parsed_rows:
            if row_number <= header_row:
                continue
            if not any(scalar_text(value) for value in cells.values()):
                continue
            values = {header: cells.get(col, "") for header, col in zip(headers, ordered_columns)}
            rows.append({"source_row": row_number, "source_json_pointer": "", "values": values})
        return {
            "source_path": source_path,
            "sheet": sheet_name,
            "headers": headers,
            "rows": rows,
            "delimiter": "",
            "format": "xlsx",
        }


def load_table(input_dir: Path, source_id: str, source: dict) -> dict:
    errors: list[str] = []
    source_path = safe_relative(source.get("path"), f"sources.{source_id}.path")
    path = input_dir.joinpath(*PurePosixPath(source_path).parts)
    if not path.is_file():
        raise AuditFailure(f"Source does not exist: {source_path}")
    declared_format = source.get("format")
    suffix = path.suffix.lower()
    actual_format = declared_format or {".json": "json", ".xlsx": "xlsx"}.get(suffix, "delimited")
    if actual_format in {"csv", "tsv", "txt", "delimited"}:
        if suffix not in {".csv", ".tsv", ".txt"}:
            errors.append(f"Source {source_path} must have a .csv, .tsv, or .txt extension")
    elif actual_format == "json":
        if suffix != ".json":
            errors.append(f"JSON source {source_path} must have a .json extension")
    elif actual_format == "xlsx":
        if suffix != ".xlsx":
            errors.append(f"XLSX source {source_path} must have a .xlsx extension")
    else:
        errors.append(f"Unsupported format for source {source_path}: {actual_format}")
    if errors:
        raise AuditFailure(errors)
    if actual_format == "json":
        return read_json_table(path, source_path)
    if actual_format == "xlsx":
        return read_xlsx(path, source_path, source.get("sheet"))
    return read_delimited(path, source_path)


def validate_report_sections(spec: dict) -> None:
    errors: list[str] = []
    sections = require_dict(spec.get("report_sections"), "report_sections", errors)
    for key, _heading in REPORT_SECTIONS:
        entries = require_list(sections.get(key), f"report_sections.{key}", errors)
        if not entries:
            errors.append(f"report_sections.{key} must not be empty")
        for index, entry in enumerate(entries):
            require_nonempty_string(entry, f"report_sections.{key}[{index}]", errors)
    extra = set(sections) - {key for key, _ in REPORT_SECTIONS}
    if extra:
        errors.append(f"report_sections has unsupported keys: {sorted(extra)}")
    if errors:
        raise AuditFailure(errors)


def validate_contract(case: dict, spec: dict) -> None:
    errors: list[str] = []
    require_nonempty_string(case.get("case_id"), "case.case_id", errors)
    contract = require_dict(case.get("output_contract"), "case.output_contract", errors)
    if not contract:
        errors.append("case.output_contract must not be empty")
    reserved = {"case_id", "status"}.intersection(contract)
    if reserved:
        errors.append(f"output_contract uses reserved keys: {sorted(reserved)}")
    requested = spec.get("requested_status", case.get("requested_status", "complete"))
    if requested not in {"complete", "partial"}:
        errors.append("requested_status in visual_spec or case must be 'complete' or 'partial'")
    projection = require_dict(spec.get("result_projection"), "result_projection", errors)
    for key, target in projection.items():
        if key not in contract:
            errors.append(f"result_projection key {key!r} is absent from output_contract")
        try:
            normalized = safe_relative(target, f"result_projection.{key}")
            if normalized not in ALL_OUTPUTS:
                errors.append(f"result_projection.{key} does not name a supported output: {normalized}")
        except AuditFailure as exc:
            errors.extend(exc.errors)
    if errors:
        raise AuditFailure(errors)


def filter_match(row: dict, filter_spec: object, series_id: str, headers: list[str], errors: list[str]) -> bool:
    if filter_spec is None:
        return True
    local_errors: list[str] = []
    filter_dict = require_dict(filter_spec, f"series {series_id}.filter", local_errors)
    column = require_nonempty_string(filter_dict.get("column"), f"series {series_id}.filter.column", local_errors)
    if column and column not in headers:
        local_errors.append(f"series {series_id} filter column is absent: {column}")
    if "equals" not in filter_dict:
        local_errors.append(f"series {series_id}.filter.equals is required")
    if local_errors:
        errors.extend(local_errors)
        return False
    return scalar_text(row.get(column)) == scalar_text(filter_dict.get("equals"))


def build_records(spec: dict, tables: dict[str, dict]) -> tuple[list[dict], list[dict], list[dict], dict]:
    errors: list[str] = []
    panels = require_list(spec.get("panels"), "panels", errors)
    if not panels:
        errors.append("panels must not be empty")
    records: list[dict] = []
    resolved_annotations: list[dict] = []
    encoding_checks: list[dict] = []
    per_series_counts: dict[str, dict] = {}
    series_locations: dict[str, dict] = {}
    global_series_ids: set[str] = set()
    panel_ids: set[str] = set()
    annotation_ids: set[str] = set()

    for panel_index, panel_value in enumerate(panels):
        panel = require_dict(panel_value, f"panels[{panel_index}]", errors)
        panel_id = require_nonempty_string(panel.get("id"), f"panels[{panel_index}].id", errors)
        if panel_id in panel_ids:
            errors.append(f"panel id must be globally unique: {panel_id}")
        panel_ids.add(panel_id)
        require_nonempty_string(panel.get("title"), f"panel {panel_id}.title", errors)
        for axis_name in ("x", "y"):
            axis = require_dict(panel.get(axis_name), f"panel {panel_id}.{axis_name}", errors)
            require_nonempty_string(axis.get("label"), f"panel {panel_id}.{axis_name}.label", errors)
            require_nonempty_string(axis.get("unit"), f"panel {panel_id}.{axis_name}.unit", errors)
        legend = require_dict(panel.get("legend"), f"panel {panel_id}.legend", errors)
        if not isinstance(legend.get("show"), bool):
            errors.append(f"panel {panel_id}.legend.show must be boolean")
        series_values = require_list(panel.get("series"), f"panel {panel_id}.series", errors)
        if not series_values:
            errors.append(f"panel {panel_id}.series must not be empty")
        if len(series_values) > 1 and legend.get("show") is False:
            errors.append(f"panel {panel_id} with multiple series must show a legend")
        local_labels: set[str] = set()
        local_encodings: dict[tuple[str, str], str] = {}
        for series_index, series_value in enumerate(series_values):
            series = require_dict(series_value, f"panel {panel_id}.series[{series_index}]", errors)
            series_id = require_nonempty_string(series.get("id"), f"panel {panel_id}.series[{series_index}].id", errors)
            label = require_nonempty_string(series.get("label"), f"series {series_id}.label", errors)
            if series_id in global_series_ids:
                errors.append(f"series id must be globally unique: {series_id}")
            global_series_ids.add(series_id)
            if label in local_labels:
                errors.append(f"panel {panel_id} has duplicate series label: {label}")
            local_labels.add(label)
            source_id = require_nonempty_string(series.get("source"), f"series {series_id}.source", errors)
            table = tables.get(source_id)
            if table is None:
                errors.append(f"series {series_id} references unknown source: {source_id}")
                continue
            x_column = require_nonempty_string(series.get("x_column"), f"series {series_id}.x_column", errors)
            y_column = require_nonempty_string(series.get("y_column"), f"series {series_id}.y_column", errors)
            y_error_column = series.get("y_error_column")
            if y_error_column is not None:
                y_error_column = require_nonempty_string(y_error_column, f"series {series_id}.y_error_column", errors)
                error_type = require_nonempty_string(series.get("error_type"), f"series {series_id}.error_type", errors)
                if not error_type:
                    errors.append(f"series {series_id} with y_error_column requires an explicit error_type")
            elif "error_type" in series:
                errors.append(f"series {series_id} has error_type but no y_error_column")
            status_column = series.get("status_column")
            if status_column is not None:
                status_column = require_nonempty_string(status_column, f"series {series_id}.status_column", errors)
            direction_column = series.get("censor_direction_column")
            if direction_column is not None:
                direction_column = require_nonempty_string(direction_column, f"series {series_id}.censor_direction_column", errors)
            for column_name, column in (("x_column", x_column), ("y_column", y_column), ("y_error_column", y_error_column), ("status_column", status_column), ("censor_direction_column", direction_column)):
                if column and column not in table["headers"]:
                    errors.append(f"series {series_id} {column_name} is absent from {source_id}: {column}")
            linestyle = series.get("linestyle", "-")
            marker = series.get("marker", "o")
            if linestyle not in ALLOWED_LINESTYLES:
                errors.append(f"series {series_id} has unsupported linestyle: {linestyle}")
            if marker not in ALLOWED_MARKERS:
                errors.append(f"series {series_id} has unsupported or censor-reserved marker: {marker}")
            encoding = (str(linestyle), str(marker))
            if encoding in local_encodings:
                errors.append(f"panel {panel_id} series {series_id} duplicates linestyle/marker of {local_encodings[encoding]}; color alone is insufficient")
            local_encodings[encoding] = series_id
            color = series.get("color", "#1f77b4")
            if not isinstance(color, str) or not re.match(r"^#[0-9a-fA-F]{6}$", color):
                errors.append(f"series {series_id}.color must be a six-digit hex color")
            status_map = dict(DEFAULT_STATUS_MAP)
            custom_status_map = series.get("status_map", {})
            if not isinstance(custom_status_map, dict):
                errors.append(f"series {series_id}.status_map must be an object")
                custom_status_map = {}
            for raw, mapped in custom_status_map.items():
                if mapped not in {"normal", "missing", "saturated"}:
                    errors.append(f"series {series_id} status_map has invalid target: {mapped}")
                status_map[scalar_text(raw).lower()] = mapped
            series_locations[series_id] = {"panel_id": panel_id, "series": series, "table": table}
            counts = {"normal": 0, "missing": 0, "saturated": 0, "upper": 0, "lower": 0}
            per_series_counts[series_id] = counts
            matched_rows = 0
            for row in table["rows"]:
                if not filter_match(row["values"], series.get("filter"), series_id, table["headers"], errors):
                    continue
                matched_rows += 1
                values = row["values"]
                raw_status = scalar_text(values.get(status_column, "ok")) if status_column else "ok"
                status = status_map.get(raw_status.lower())
                if status is None:
                    errors.append(f"series {series_id} row {row['source_row']} has unknown status: {raw_status!r}")
                    continue
                x_text = number_text(values.get(x_column), f"series {series_id} row {row['source_row']} x", errors, allow_missing=True)
                y_text = number_text(values.get(y_column), f"series {series_id} row {row['source_row']} y", errors, allow_missing=True)
                if status != "saturated" and (not x_text or not y_text):
                    status = "missing"
                direction = ""
                if status == "saturated":
                    direction = scalar_text(values.get(direction_column, "")).lower() if direction_column else ""
                    if not direction and raw_status.lower() in {"above_limit", "below_limit"}:
                        direction = "upper" if raw_status.lower() == "above_limit" else "lower"
                    direction = {"+": "upper", "-": "lower", "high": "upper", "low": "lower"}.get(direction, direction)
                    if direction not in {"upper", "lower"}:
                        errors.append(f"series {series_id} row {row['source_row']} saturated value requires upper/lower censor direction")
                    if not x_text or not y_text:
                        errors.append(f"series {series_id} row {row['source_row']} saturated value requires numeric x/y at the reported limit")
                error_text = ""
                if y_error_column and status == "normal":
                    error_text = number_text(values.get(y_error_column), f"series {series_id} row {row['source_row']} error", errors)
                    if error_text and float(error_text) < 0:
                        errors.append(f"series {series_id} row {row['source_row']} error must be non-negative")
                counts[status] += 1
                if status == "saturated" and direction in {"upper", "lower"}:
                    counts[direction] += 1
                records.append({
                    "panel_id": panel_id,
                    "series_id": series_id,
                    "source_path": table["source_path"],
                    "sheet": table["sheet"],
                    "source_row": row["source_row"],
                    "source_json_pointer": row["source_json_pointer"],
                    "x_column": x_column,
                    "y_column": y_column,
                    "y_error_column": y_error_column or "",
                    "status_column": status_column or "",
                    "censor_direction_column": direction_column or "",
                    "x_value": x_text,
                    "y_value": y_text,
                    "y_error": error_text,
                    "raw_status": raw_status,
                    "value_status": status,
                    "censor_direction": direction,
                    "is_quantitative": "true" if status == "normal" else "false",
                    "annotation_ids": "",
                })
            if matched_rows == 0:
                errors.append(f"series {series_id} filter matched no rows")
            if counts["normal"] == 0:
                errors.append(f"series {series_id} has no exact quantitative points")

        annotations = require_list(panel.get("annotations", []), f"panel {panel_id}.annotations", errors)
        for annotation_index, annotation_value in enumerate(annotations):
            annotation = require_dict(annotation_value, f"panel {panel_id}.annotations[{annotation_index}]", errors)
            annotation_id = require_nonempty_string(annotation.get("id"), f"panel {panel_id} annotation id", errors)
            if annotation_id in annotation_ids:
                errors.append(f"annotation id must be globally unique: {annotation_id}")
            annotation_ids.add(annotation_id)
            text = require_nonempty_string(annotation.get("text"), f"annotation {annotation_id}.text", errors)
            target = require_dict(annotation.get("target"), f"annotation {annotation_id}.target", errors)
            target_series = require_nonempty_string(target.get("series"), f"annotation {annotation_id}.target.series", errors)
            source_row = target.get("source_row")
            if not isinstance(source_row, int) or isinstance(source_row, bool):
                errors.append(f"annotation {annotation_id}.target.source_row must be an integer")
            offset = annotation.get("offset_points", [12, 12])
            if not isinstance(offset, list) or len(offset) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in offset):
                errors.append(f"annotation {annotation_id}.offset_points must contain two finite numbers")
            matches = [record for record in records if record["series_id"] == target_series and record["source_row"] == source_row]
            if target_series not in {item.get("id") for item in series_values if isinstance(item, dict)}:
                errors.append(f"annotation {annotation_id} targets a series outside panel {panel_id}: {target_series}")
            elif len(matches) != 1:
                errors.append(f"annotation {annotation_id} target must match exactly one source row; matched {len(matches)}")
            elif matches[0]["value_status"] == "missing" or not matches[0]["x_value"] or not matches[0]["y_value"]:
                errors.append(f"annotation {annotation_id} target has no plottable coordinates")
            else:
                matches[0]["annotation_ids"] = ";".join(filter(None, [matches[0]["annotation_ids"], annotation_id]))
                resolved_annotations.append({"id": annotation_id, "text": text, "record": matches[0], "offset_points": offset})
        encoding_checks.append({
            "panel_id": panel_id,
            "series": [
                {
                    "series_id": series.get("id"),
                    "label": series.get("label"),
                    "linestyle": series.get("linestyle", "-"),
                    "marker": series.get("marker", "o"),
                    "color": series.get("color", "#1f77b4"),
                }
                for series in series_values if isinstance(series, dict)
            ],
        })
    if not records:
        errors.append("No figure data records were produced")
    if errors:
        raise AuditFailure(errors)
    totals = {
        key: sum(counts[key] for counts in per_series_counts.values())
        for key in ("normal", "missing", "saturated", "upper", "lower")
    }
    return records, resolved_annotations, encoding_checks, {"totals": totals, "per_series": per_series_counts}


def figure_data_bytes(records: list[dict]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIGURE_DATA_FIELDS, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue().encode("utf-8")


def source_map_object(spec: dict, tables: dict[str, dict], records: list[dict]) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "sources": [
            {
                "source_id": source_id,
                "source_path": tables[source_id]["source_path"],
                "sheet": tables[source_id]["sheet"],
                "format": tables[source_id]["format"],
                "delimiter": tables[source_id]["delimiter"],
                "headers": tables[source_id]["headers"],
            }
            for source_id in sorted(tables)
        ],
        "row_semantics": "Delimited/XLSX source_row is one-based including the header; JSON source_row is the zero-based array index and source_json_pointer is authoritative.",
        "records": records,
    }


def render_review(spec: dict) -> bytes:
    lines = ["# 渲染复核报告", ""]
    for key, heading in REPORT_SECTIONS:
        lines.extend([f"## {heading}", ""])
        for entry in spec["report_sections"][key]:
            lines.extend([f"- {entry}", ""])
    return ("\n".join(lines).rstrip() + "\n").encode("utf-8")


def initial_audit(encoding_checks: list[dict], counts: dict, annotation_count: int) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "pass",
        "checks": [
            {"id": "source_mapping", "status": "pass", "detail": "Every figure-data row retains source path, sheet, row, and x/y column locators."},
            {"id": "axes_and_units", "status": "pass", "detail": "Every panel has non-empty x/y labels and explicit units."},
            {"id": "legend_and_encoding", "status": "pass", "detail": "Labels are unique within panels and linestyle/marker pairs differ; triangles are reserved for censoring.", "encodings": encoding_checks},
            {"id": "error_bars", "status": "pass", "detail": "Error columns require an explicit error_type and finite non-negative values for exact points."},
            {"id": "annotations", "status": "pass", "detail": "Every annotation resolves to one plottable series/source-row target.", "count": annotation_count},
            {"id": "missing_values", "status": "pass", "detail": "Missing values are non-quantitative and break line segments; no interpolation is applied.", "count": counts["totals"]["missing"]},
            {"id": "saturation_censoring", "status": "pass", "detail": "Saturated values are non-quantitative limits drawn as open triangles and excluded from exact-value lines/error bars.", "count": counts["totals"]["saturated"], "upper": counts["totals"]["upper"], "lower": counts["totals"]["lower"]},
        ],
        "counts": counts,
        "errors": [],
    }


def render_figure(spec: dict, records: list[dict], annotations: list[dict], output_dir: Path) -> None:
    os.environ["SOURCE_DATE_EPOCH"] = "0"
    plt.rcParams.update({
        "svg.hashsalt": FIXED_METADATA,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "font.family": "DejaVu Sans",
        "axes.unicode_minus": False,
    })
    panels = spec["panels"]
    figure, axes = plt.subplots(1, len(panels), figsize=(max(5.0, 5.5 * len(panels)), 4.8), squeeze=False)
    figure.suptitle(spec.get("title", "Scientific figure"))
    error_descriptions = []
    for panel_index, panel in enumerate(panels):
        used_censor_directions = set()
        axis = axes[0][panel_index]
        panel_id = panel["id"]
        for series in panel["series"]:
            series_id = series["id"]
            series_records = [record for record in records if record["series_id"] == series_id]
            series_records.sort(key=lambda record: float(record["x_value"]) if record["x_value"] else math.inf)
            color = series["color"]
            linestyle = series["linestyle"]
            marker = series["marker"]
            label = series["label"]
            if series.get("y_error_column"):
                error_descriptions.append(f"{label}: {series['error_type']}")
            segments = []
            segment = []
            censored = []
            for record in series_records:
                if record["value_status"] == "normal":
                    segment.append(record)
                else:
                    if segment:
                        segments.append(segment)
                        segment = []
                    if record["value_status"] == "saturated":
                        censored.append(record)
            if segment:
                segments.append(segment)
            labeled = False
            for segment in segments:
                x_values = [float(record["x_value"]) for record in segment]
                y_values = [float(record["y_value"]) for record in segment]
                segment_label = label if not labeled else None
                if series.get("y_error_column"):
                    y_errors = [float(record["y_error"]) for record in segment]
                    axis.errorbar(x_values, y_values, yerr=y_errors, color=color, linestyle=linestyle, marker=marker, capsize=3, linewidth=1.5, markersize=5, label=segment_label)
                else:
                    axis.plot(x_values, y_values, color=color, linestyle=linestyle, marker=marker, linewidth=1.5, markersize=5, label=segment_label)
                labeled = True
            for direction in ("upper", "lower"):
                points = [record for record in censored if record["censor_direction"] == direction]
                if not points:
                    continue
                used_censor_directions.add(direction)
                axis.scatter(
                    [float(record["x_value"]) for record in points],
                    [float(record["y_value"]) for record in points],
                    marker="^" if direction == "upper" else "v",
                    facecolors="none",
                    edgecolors=color,
                    linewidths=1.8,
                    s=90,
                    zorder=5,
                )
        for annotation in annotations:
            if annotation["record"]["panel_id"] != panel_id:
                continue
            record = annotation["record"]
            axis.annotate(
                annotation["text"],
                xy=(float(record["x_value"]), float(record["y_value"])),
                xytext=tuple(annotation["offset_points"]),
                textcoords="offset points",
                fontsize=8,
                arrowprops={"arrowstyle": "->", "linewidth": 0.8},
            )
        axis.set_xlabel(f"{panel['x']['label']} ({panel['x']['unit']})")
        axis.set_ylabel(f"{panel['y']['label']} ({panel['y']['unit']})")
        axis.set_title(panel["title"])
        axis.grid(True, linestyle=":", linewidth=0.6, alpha=0.6)
        handles, labels = axis.get_legend_handles_labels()
        for direction in sorted(used_censor_directions):
            censor_label = "Upper-limit censored (not exact)" if direction == "upper" else "Lower-limit censored (not exact)"
            if censor_label not in labels:
                handles.append(Line2D([0], [0], marker="^" if direction == "upper" else "v", linestyle="none", markerfacecolor="none", markeredgecolor="black", label=censor_label))
                labels.append(censor_label)
        if panel["legend"]["show"]:
            axis.legend(handles, labels, loc=panel["legend"].get("location", "best"), fontsize=8)
    if not error_descriptions:
        error_descriptions.append("none specified")
    figure.text(0.5, 0.01, "Error bars: " + "; ".join(error_descriptions), ha="center", fontsize=8)
    figure.tight_layout(rect=(0, 0.045, 1, 0.95))
    common = {"dpi": 160, "facecolor": "white"}
    figure.savefig(output_dir / "figure.svg", metadata={"Date": None, "Creator": FIXED_METADATA}, **common)
    figure.savefig(output_dir / "figure.png", metadata={"Software": FIXED_METADATA, "Creation Time": None}, **common)
    figure.savefig(output_dir / "figure.pdf", metadata={"Title": spec.get("title", "Scientific figure"), "Author": "", "Subject": "Audited rendering", "Keywords": "", "Creator": FIXED_METADATA, "Producer": "Matplotlib", "CreationDate": None, "ModDate": None}, **common)
    plt.close(figure)


def input_manifest(input_dir: Path, tables: dict[str, dict] | None = None, case_path: Path | None = None, spec_path: Path | None = None) -> list[dict]:
    entries = []
    case_path = case_path or input_dir / "case.json"
    spec_path = spec_path or input_dir / "visual_spec.json"
    names = ["case.json", "visual_spec.json"]
    if tables:
        names.extend(table["source_path"] for table in tables.values())
    for name in sorted(set(names)):
        if name == "case.json":
            path = case_path
        elif name == "visual_spec.json":
            path = spec_path
        else:
            path = input_dir.joinpath(*PurePosixPath(name).parts)
        if path.is_file():
            entries.append({"path": name, "sha256": sha256_file(path), "bytes": path.stat().st_size})
    return entries


def artifact_manifest(output_dir: Path) -> list[dict]:
    entries = []
    for name in ARTIFACTS:
        path = output_dir / name
        if path.is_file():
            entries.append({"path": name, "sha256": sha256_file(path), "bytes": path.stat().st_size})
    return entries


def projected_deliverables(case: dict, spec: dict, output_dir: Path, pending: bool) -> tuple[dict, list[str]]:
    result = {}
    errors = []
    contract = case.get("output_contract", {}) if isinstance(case, dict) else {}
    projection = spec.get("result_projection", {}) if isinstance(spec, dict) else {}
    if not isinstance(contract, dict):
        return {}, ["output_contract is unavailable"]
    if not isinstance(projection, dict):
        projection = {}
    for key in contract:
        target = projection.get(key)
        if not isinstance(target, str):
            result[key] = None
            errors.append(f"No result_projection for output_contract field {key}")
            continue
        try:
            target = safe_relative(target, f"result_projection.{key}")
        except AuditFailure as exc:
            result[key] = None
            errors.extend(exc.errors)
            continue
        allowed_pending = pending and target in {"result.json", "render_manifest.json"}
        if target in ALL_OUTPUTS and ((output_dir / target).is_file() or allowed_pending):
            result[key] = target
        else:
            result[key] = None
            errors.append(f"Projected deliverable is unavailable for {key}: {target}")
    return result, errors


def clean_fixed_outputs(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in ALL_OUTPUTS:
        path = output_dir / name
        if path.is_file() or path.is_symlink():
            path.unlink()


def failure_text_review(spec: dict | None) -> bytes:
    if isinstance(spec, dict):
        try:
            validate_report_sections(spec)
            return render_review(spec)
        except AuditFailure:
            pass
    lines = ["# 渲染复核报告", ""]
    for _key, heading in REPORT_SECTIONS:
        lines.extend([f"## {heading}", "", "- 未渲染：输入规范未通过审计，未生成科学结论。", ""])
    return ("\n".join(lines).rstrip() + "\n").encode("utf-8")


def write_failure(input_dir: Path, output_dir: Path, case: dict | None, spec: dict | None, tables: dict[str, dict] | None, errors: list[str], case_path: Path, spec_path: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    case = case if isinstance(case, dict) else {}
    spec = spec if isinstance(spec, dict) else {}
    audit = {
        "schema_version": SCHEMA_VERSION,
        "status": "fail",
        "checks": [{"id": "run", "status": "fail", "detail": "Rendering or validation failed; no scientific conclusion is inferred."}],
        "counts": {},
        "errors": errors,
    }
    write_json(output_dir / "render_audit.json", audit)
    (output_dir / "review.md").write_bytes(failure_text_review(spec))
    deliverables, projection_errors = projected_deliverables(case, spec, output_dir, pending=True)
    all_errors = errors + projection_errors
    result = {
        "case_id": case.get("case_id"),
        **deliverables,
        "status": "partial",
        "audit_status": "fail",
        "sources": [{"source_id": key, "path": value.get("path")} for key, value in spec.get("sources", {}).items() if isinstance(value, dict)],
        "uncertainty": spec.get("uncertainty", ["Rendering failed; scientific interpretation remains incomplete."]),
        "change_records": spec.get("change_records", []),
        "errors": all_errors,
    }
    write_json(output_dir / "result.json", result)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "metadata": {"creator": FIXED_METADATA, "source_date_epoch": "0", "svg_hashsalt": FIXED_METADATA},
        "inputs": input_manifest(input_dir, tables, case_path, spec_path),
        "artifacts": artifact_manifest(output_dir),
        "text_reproducibility": TEXT_ARTIFACTS,
    }
    write_json(output_dir / "render_manifest.json", manifest)


def run_render(input_dir: Path, work_dir: Path, output_dir: Path, case_path: Path, spec_path: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    clean_fixed_outputs(output_dir)
    case = None
    spec = None
    tables = None
    try:
        case_value = read_json(case_path)
        spec_value = read_json(spec_path)
        if not isinstance(case_value, dict) or not isinstance(spec_value, dict):
            raise AuditFailure("case.json and visual_spec.json must contain JSON objects")
        case, spec = case_value, spec_value
        validate_contract(case, spec)
        validate_report_sections(spec)
        title_errors: list[str] = []
        require_nonempty_string(spec.get("title"), "title", title_errors)
        if title_errors:
            raise AuditFailure(title_errors)
        sources = spec.get("sources")
        if not isinstance(sources, dict) or not sources:
            raise AuditFailure("sources must be a non-empty object")
        tables = {}
        for source_id, source in sources.items():
            if not isinstance(source, dict):
                raise AuditFailure(f"sources.{source_id} must be an object")
            tables[source_id] = load_table(input_dir, source_id, source)
        records, annotations, encodings, counts = build_records(spec, tables)
        (output_dir / "figure-data.csv").write_bytes(figure_data_bytes(records))
        write_json(output_dir / "source-map.json", source_map_object(spec, tables, records))
        audit = initial_audit(encodings, counts, len(annotations))
        render_figure(spec, records, annotations, output_dir)
        (output_dir / "review.md").write_bytes(render_review(spec))
        write_json(output_dir / "render_audit.json", audit)
        deliverables, projection_errors = projected_deliverables(case, spec, output_dir, pending=True)
        if projection_errors:
            audit["status"] = "fail"
            audit["errors"].extend(projection_errors)
            audit["checks"].append({"id": "output_projection", "status": "fail", "detail": projection_errors})
        else:
            audit["checks"].append({"id": "output_projection", "status": "pass", "detail": "Every output_contract field is projected by visual_spec to an existing or pending supported deliverable."})
        requested_status = spec.get("requested_status", case.get("requested_status", "complete"))
        status = requested_status if requested_status == "partial" or audit["status"] == "pass" else "partial"
        result = {
            "case_id": case["case_id"],
            **deliverables,
            "status": status,
            "audit_status": audit["status"],
            "sources": [{"source_id": key, "path": value.get("path")} for key, value in sources.items()],
            "uncertainty": spec.get("uncertainty", ["Rendering checks do not establish scientific truth or causation."]),
            "change_records": spec.get("change_records", []),
            "errors": audit["errors"],
        }
        write_json(output_dir / "render_audit.json", audit)
        write_json(output_dir / "result.json", result)
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "metadata": {
                "creator": FIXED_METADATA,
                "source_date_epoch": "0",
                "svg_hashsalt": FIXED_METADATA,
                "python": platform.python_version(),
                "matplotlib": matplotlib.__version__,
            },
            "inputs": input_manifest(input_dir, tables, case_path, spec_path),
            "artifacts": artifact_manifest(output_dir),
            "text_reproducibility": TEXT_ARTIFACTS,
        }
        write_json(output_dir / "render_manifest.json", manifest)
        missing_after = [key for key, value in deliverables.items() if value is not None and not (output_dir / value).is_file()]
        if missing_after:
            raise AuditFailure(f"Projected outputs missing after manifest write: {missing_after}")
        return 0 if audit["status"] == "pass" else 2
    except Exception as exc:
        if isinstance(exc, AuditFailure):
            errors = exc.errors
        else:
            errors = [f"{type(exc).__name__}: {exc}"]
        try:
            clean_fixed_outputs(output_dir)
            write_failure(input_dir, output_dir, case, spec, tables, errors, case_path, spec_path)
        except Exception as failure_exc:
            print(f"Failed to write partial result: {failure_exc}", file=sys.stderr)
        print(json.dumps({"status": "partial", "errors": errors}, ensure_ascii=False), file=sys.stderr)
        return 2


def verify_output(input_dir: Path, work_dir: Path, output_dir: Path, case_path: Path, spec_path: Path) -> int:
    errors: list[str] = []
    try:
        case = read_json(case_path)
        spec = read_json(spec_path)
        manifest = read_json(output_dir / "render_manifest.json")
        if not isinstance(case, dict) or not isinstance(spec, dict) or not isinstance(manifest, dict):
            raise AuditFailure("verify requires object-valued case, spec, and manifest")
        validate_contract(case, spec)
        validate_report_sections(spec)
        for entry in manifest.get("inputs", []):
            relative = safe_relative(entry.get("path"), "manifest input path")
            if relative == "case.json":
                path = case_path
            elif relative == "visual_spec.json":
                path = spec_path
            else:
                path = input_dir.joinpath(*PurePosixPath(relative).parts)
            if not path.is_file() or sha256_file(path) != entry.get("sha256"):
                errors.append(f"Input hash mismatch: {relative}")
        for entry in manifest.get("artifacts", []):
            relative = safe_relative(entry.get("path"), "manifest artifact path")
            path = output_dir.joinpath(*PurePosixPath(relative).parts)
            if not path.is_file() or sha256_file(path) != entry.get("sha256"):
                errors.append(f"Artifact hash mismatch: {relative}")
        sources = spec.get("sources", {})
        tables = {source_id: load_table(input_dir, source_id, source) for source_id, source in sources.items()}
        expected_inputs = {entry["path"] for entry in input_manifest(input_dir, tables, case_path, spec_path)}
        actual_inputs = {entry.get("path") for entry in manifest.get("inputs", [])}
        if actual_inputs != expected_inputs:
            errors.append(f"Manifest input set differs: expected {sorted(expected_inputs)}, got {sorted(actual_inputs)}")
        expected_artifacts = set(ARTIFACTS)
        actual_artifacts = {entry.get("path") for entry in manifest.get("artifacts", [])}
        if actual_artifacts != expected_artifacts:
            errors.append(f"Manifest artifact set differs: expected {sorted(expected_artifacts)}, got {sorted(actual_artifacts)}")
        records, annotations, _encodings, _counts = build_records(spec, tables)
        expected_data = figure_data_bytes(records)
        expected_map = json_bytes(source_map_object(spec, tables, records))
        if not (output_dir / "figure-data.csv").is_file() or (output_dir / "figure-data.csv").read_bytes() != expected_data:
            errors.append("Recomputed figure-data.csv mapping differs from output")
        if not (output_dir / "source-map.json").is_file() or (output_dir / "source-map.json").read_bytes() != expected_map:
            errors.append("Recomputed source-map.json differs from output")
        if errors:
            raise AuditFailure(errors)
        work_dir.mkdir(parents=True, exist_ok=True)
        rerun_root = Path(tempfile.mkdtemp(prefix="render-fidelity-verify-", dir=work_dir))
        try:
            rerun_output = rerun_root / "output"
            rerun_work = rerun_root / "work"
            code = run_render(input_dir, rerun_work, rerun_output, case_path, spec_path)
            if code != 0:
                errors.append("Clean-directory rerun failed")
            else:
                text_names = manifest.get("text_reproducibility", TEXT_ARTIFACTS)
                if text_names != TEXT_ARTIFACTS:
                    errors.append("Manifest text_reproducibility list is unsupported")
                for name in TEXT_ARTIFACTS:
                    original = (output_dir / name).read_bytes()
                    rerun = (rerun_output / name).read_bytes()
                    if original != rerun:
                        errors.append(f"Clean-rerun text artifact differs: {name}")
        finally:
            shutil.rmtree(rerun_root)
        if errors:
            raise AuditFailure(errors)
        print(json.dumps({"status": "pass", "source_mapping": "recomputed", "manifest_hashes": "verified", "clean_rerun_text": "identical"}, ensure_ascii=False))
        return 0
    except Exception as exc:
        if isinstance(exc, AuditFailure):
            errors = exc.errors
        elif not errors:
            errors = [f"{type(exc).__name__}: {exc}"]
        print(json.dumps({"status": "fail", "errors": errors}, ensure_ascii=False), file=sys.stderr)
        return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "verify"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--input", type=Path, default=Path("/input"))
        subparser.add_argument("--case", type=Path, default=None)
        subparser.add_argument("--spec", type=Path, default=None)
        subparser.add_argument("--work", type=Path, default=Path("/app/work"))
        subparser.add_argument("--output", type=Path, default=Path("/app/output"))
    args = parser.parse_args(argv)
    case_path = args.case or args.input / "case.json"
    spec_path = args.spec or args.input / "visual_spec.json"
    if args.command == "run":
        return run_render(args.input, args.work, args.output, case_path, spec_path)
    return verify_output(args.input, args.work, args.output, case_path, spec_path)


if __name__ == "__main__":
    raise SystemExit(main())
