#!/usr/bin/env python3
"""Build resumable, source-located profiles without inventing scientific conclusions.

Standard-library parsing covers delimited text and XLSX cached values/formulas.
MAT summaries are produced only when an actual installed reader succeeds.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import provenance_audit as audit


def compact_number(value: float) -> float:
    return float(format(value, ".17g"))


def numeric_summary(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0}
    result: dict[str, Any] = {
        "n": len(values),
        "min": compact_number(min(values)),
        "max": compact_number(max(values)),
        "median": compact_number(float(statistics.median(values))),
        "mean": compact_number(float(statistics.fmean(values))),
    }
    if len(values) > 1:
        result["sample_sd"] = compact_number(float(statistics.stdev(values)))
    return result


def cell_parts(coordinate: str) -> tuple[str, int]:
    match = re.fullmatch(r"([A-Za-z]+)([1-9][0-9]*)", coordinate)
    if not match:
        return coordinate, 0
    return match.group(1).upper(), int(match.group(2))


def safe_name(value: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._") or "source"
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:10]
    return f"{stem[:80]}-{digest}"


def column_role(header: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", header.lower()).strip("_")
    if normalized in {"time", "time_s", "time_min", "displacement", "deflection", "extension", "strain", "distance", "position", "index", "x"}:
        return "axis"
    if any(token in normalized for token in ["sample", "specimen", "batch", "channel", "split", "seed", "estimator", "class", "label"]):
        return "identifier"
    if normalized.endswith("_id") or normalized == "id":
        return "identifier"
    return "measurement"


def delimited_profile(path: Path, relative: str, max_preview_rows: int, max_trace_y: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    headers, rows = audit.read_delimited(path)
    duplicate_headers = sorted({item for item in headers if headers.count(item) > 1})
    data_rows = rows[1:]
    preview = []
    for offset, values in enumerate(data_rows[:max_preview_rows], start=2):
        preview.append({"physical_row": offset, "values": {header: values[index] if index < len(values) else None for index, header in enumerate(headers)}})
    numeric_columns = []
    for index, header in enumerate(headers):
        raw_values = [row[index].strip() if index < len(row) and isinstance(row[index], str) else (row[index] if index < len(row) else None) for row in data_rows]
        numbers_with_rows = [(offset, number) for offset, raw in enumerate(raw_values, start=2) if (number := audit.finite_number(raw)) is not None]
        numbers = [number for _, number in numbers_with_rows]
        blank = sum(raw is None or (isinstance(raw, str) and not raw.strip()) for raw in raw_values)
        non_numeric = len(raw_values) - blank - len(numbers)
        if not numbers:
            continue
        summary = numeric_summary(numbers)
        min_row = min(numbers_with_rows, key=lambda item: item[1])[0]
        max_row = max(numbers_with_rows, key=lambda item: item[1])[0]
        numeric_columns.append({
            "column": header,
            "column_index": index + 1,
            "role": column_role(header),
            "rows_with_numeric": len(numbers),
            "blank": blank,
            "non_numeric": non_numeric,
            "min_physical_row": min_row,
            "max_physical_row": max_row,
            **summary,
        })
    profile = {
        "path": relative,
        "format": path.suffix.lower().lstrip("."),
        "parse_status": "parsed",
        "rows_including_header": len(rows),
        "data_rows": len(data_rows),
        "headers": headers,
        "duplicate_headers": duplicate_headers,
        "preview": preview,
        "numeric_columns": numeric_columns,
        "limitations": [
            "Numeric summaries describe parsed cells only; they do not establish comparability, independence, units, or causation.",
            "Physical rows include the header as row 1; blank and non-numeric states remain separate.",
        ],
    }
    features = trace_features(relative, headers, data_rows, numeric_columns, max_trace_y)
    if features:
        profile["trace_feature_y_columns"] = sorted({item["y_column"] for item in features})
        profile["trace_feature_note"] = "Raw-row features only; no smoothing, filtering, alignment, breakpoint claim, or trajectory independence is implied."
    return profile, features


def trace_features(relative: str, headers: list[str], rows: list[list[str]], numeric_columns: list[dict[str, Any]], max_trace_y: int) -> list[dict[str, Any]]:
    if len(rows) < 3 or len(numeric_columns) < 2:
        return []
    axes = [item for item in numeric_columns if item["role"] == "axis"]
    x_info = (axes or numeric_columns)[0]
    x_index = x_info["column_index"] - 1
    y_candidates = [item for item in numeric_columns if item["column_index"] != x_info["column_index"] and item["role"] == "measurement"]
    if not y_candidates:
        y_candidates = [item for item in numeric_columns if item["column_index"] != x_info["column_index"]]
    features: list[dict[str, Any]] = []
    for y_info in y_candidates[:max_trace_y]:
        y_index = y_info["column_index"] - 1
        points = []
        for physical_row, row in enumerate(rows, start=2):
            x_raw = row[x_index] if x_index < len(row) else None
            y_raw = row[y_index] if y_index < len(row) else None
            x_value = audit.finite_number(x_raw)
            y_value = audit.finite_number(y_raw)
            if x_value is not None and y_value is not None:
                points.append((physical_row, x_value, y_value))
        if len(points) < 3:
            continue
        x_values = [item[1] for item in points]
        y_values = [item[2] for item in points]
        x_mean = statistics.fmean(x_values)
        y_mean = statistics.fmean(y_values)
        sxx = sum((value - x_mean) ** 2 for value in x_values)
        sxy = sum((point[1] - x_mean) * (point[2] - y_mean) for point in points)
        slope = sxy / sxx if sxx > 0 else None
        intercept = y_mean - slope * x_mean if slope is not None else None
        sst = sum((value - y_mean) ** 2 for value in y_values)
        sse = sum((point[2] - (intercept + slope * point[1])) ** 2 for point in points) if slope is not None and intercept is not None else None
        r_squared = 1 - sse / sst if sse is not None and sst > 0 else None
        deltas = [(points[index][2] - points[index - 1][2], points[index - 1], points[index]) for index in range(1, len(points))]
        largest = max(deltas, key=lambda item: abs(item[0]))
        first, last = points[0], points[-1]
        minimum = min(points, key=lambda item: item[2])
        maximum = max(points, key=lambda item: item[2])
        features.append({
            "path": relative,
            "x_column": x_info["column"],
            "y_column": y_info["column"],
            "paired_numeric_points": len(points),
            "file_order_x_strictly_increasing": all(x_values[index] > x_values[index - 1] for index in range(1, len(x_values))),
            "first_physical_row": first[0],
            "first_x": compact_number(first[1]),
            "first_y": compact_number(first[2]),
            "last_physical_row": last[0],
            "last_x": compact_number(last[1]),
            "last_y": compact_number(last[2]),
            "endpoint_delta_y": compact_number(last[2] - first[2]),
            "min_y": compact_number(minimum[2]),
            "min_y_physical_row": minimum[0],
            "x_at_min_y": compact_number(minimum[1]),
            "max_y": compact_number(maximum[2]),
            "max_y_physical_row": maximum[0],
            "x_at_max_y": compact_number(maximum[1]),
            "largest_abs_adjacent_delta_y": compact_number(largest[0]),
            "largest_delta_from_physical_row": largest[1][0],
            "largest_delta_to_physical_row": largest[2][0],
            "largest_delta_from_x": compact_number(largest[1][1]),
            "largest_delta_to_x": compact_number(largest[2][1]),
            "ols_slope_y_per_x": compact_number(slope) if slope is not None else None,
            "ols_r_squared": compact_number(r_squared) if r_squared is not None else None,
            "first_y_anchor": json.dumps({"kind": "csv_cell", "path": relative, "row": first[0], "column": y_info["column"], "expected": first[2]}, ensure_ascii=False, sort_keys=True),
            "last_y_anchor": json.dumps({"kind": "csv_cell", "path": relative, "row": last[0], "column": y_info["column"], "expected": last[2]}, ensure_ascii=False, sort_keys=True),
            "max_delta_to_y_anchor": json.dumps({"kind": "csv_cell", "path": relative, "row": largest[2][0], "column": y_info["column"], "expected": largest[2][2]}, ensure_ascii=False, sort_keys=True),
        })
    return features


def workbook_profile(path: Path, relative: str, export_dir: Path, max_preview_rows: int) -> tuple[dict[str, Any], list[str]]:
    sheets = audit.xlsx_sheets(path)
    sheet_profiles = []
    export_paths = []
    for sheet_name, data in sheets.items():
        cells = data["cells"]
        formulas = data["formulas"]
        rows: dict[int, list[dict[str, Any]]] = {}
        for coordinate, value in cells.items():
            column, row_number = cell_parts(coordinate)
            if not row_number:
                continue
            if value is None and coordinate not in formulas:
                continue
            record: dict[str, Any] = {"cell": coordinate, "column": column, "value": value}
            if coordinate in formulas:
                record["formula"] = formulas[coordinate]
                record["cached_value"] = value
            rows.setdefault(row_number, []).append(record)
        for records in rows.values():
            records.sort(key=lambda item: cell_parts(item["cell"])[0])
        export_relative = f"exports/{safe_name(relative)}--{safe_name(sheet_name)}.jsonl"
        export_path = export_dir.parent / export_relative
        export_path.parent.mkdir(parents=True, exist_ok=True)
        with export_path.open("w", encoding="utf-8") as handle:
            for row_number in sorted(rows):
                handle.write(json.dumps({"source": relative, "sheet": sheet_name, "row": row_number, "cells": rows[row_number]}, ensure_ascii=False, sort_keys=True) + "\n")
        export_paths.append(export_relative)
        preview_rows = [{"row": number, "cells": rows[number]} for number in sorted(rows)[:max_preview_rows]]
        sheet_profiles.append({
            "sheet": sheet_name,
            "parse_status": "cached_values_and_formulas_read",
            "nonempty_rows": len(rows),
            "cached_nonempty_cells": sum(value is not None for value in cells.values()),
            "formula_cells": len(formulas),
            "formula_cells_without_cached_value": sum(coordinate in cells and cells[coordinate] is None for coordinate in formulas),
            "preview": preview_rows,
            "full_export": export_relative,
        })
    return {
        "path": relative,
        "format": "xlsx",
        "parse_status": "parsed",
        "sheet_count": len(sheet_profiles),
        "sheets": sheet_profiles,
        "limitations": [
            "Formula text and cached values are exposed, but formulas, Excel dates, macros, external links, and recalculation state are not evaluated.",
            "A cached value is not proof that the workbook was recalculated with the supplied inputs.",
        ],
    }, export_paths


def array_summary(array: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"shape": list(getattr(array, "shape", [])), "dtype": str(getattr(array, "dtype", "unknown")), "size": int(getattr(array, "size", 0))}
    try:
        import numpy as np
        if np.issubdtype(array.dtype, np.number) and array.size:
            finite = np.asarray(array)[np.isfinite(array)]
            if finite.size:
                result["numeric_summary"] = numeric_summary([float(item) for item in finite.ravel()[:100000]])
                result["summary_truncated_to_values"] = min(int(finite.size), 100000)
    except Exception as exc:
        result["summary_error"] = f"{type(exc).__name__}: {exc}"
    return result


def matlab_profile(path: Path, relative: str) -> dict[str, Any]:
    result: dict[str, Any] = {"path": relative, "format": "mat", "parse_status": "unread", "variables": [], "limitations": []}
    try:
        from scipy.io import loadmat
        document = loadmat(path, squeeze_me=False, struct_as_record=False)
        for name, value in document.items():
            if not name.startswith("__"):
                result["variables"].append({"name": name, **array_summary(value)})
        result["parse_status"] = "parsed_with_scipy"
        result["reader"] = "scipy.io.loadmat"
        result["limitations"].append("Variable structure and numeric summaries are not proof of units, sample mapping, preprocessing, or MATLAB execution semantics.")
        return result
    except ImportError:
        result["limitations"].append("scipy is unavailable; no MAT variable content was read.")
    except Exception as exc:
        result["reader_error"] = f"{type(exc).__name__}: {exc}"
        result["limitations"].append("scipy.io.loadmat failed; the file may require a MATLAB v7.3/HDF5 reader.")
    try:
        import h5py
        with h5py.File(path, "r") as handle:
            def visitor(name: str, node: Any) -> None:
                if isinstance(node, h5py.Dataset):
                    result["variables"].append({"name": name, "shape": list(node.shape), "dtype": str(node.dtype), "size": int(node.size)})
            handle.visititems(visitor)
        result["parse_status"] = "parsed_with_h5py"
        result["reader"] = "h5py"
        result["limitations"].append("HDF5 dataset structure was read; MATLAB object semantics and units require actual task/context review.")
    except ImportError:
        result["limitations"].append("h5py is unavailable; MAT content remains unread.")
    except Exception as exc:
        result["fallback_reader_error"] = f"{type(exc).__name__}: {exc}"
        result["limitations"].append("No available MAT reader succeeded; retain an explicit partial limitation.")
    return result


def build_profile(input_dir: Path, work_dir: Path, output_dir: Path, max_preview_rows: int, max_trace_y: int) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    export_dir = work_dir / "exports"
    inventory = audit.inventory_inputs(input_dir)
    tables = []
    workbooks = []
    matlab = []
    other = []
    all_features: list[dict[str, Any]] = []
    for record in inventory["files"]:
        relative = record["path"]
        path = input_dir / relative
        suffix = path.suffix.lower()
        if record["kind"] == "symlink":
            other.append({"path": relative, "parse_status": "excluded_symlink", "detail": record.get("detail")})
            continue
        try:
            if suffix in {".csv", ".tsv"}:
                profile, features = delimited_profile(path, relative, max_preview_rows, max_trace_y)
                tables.append(profile)
                all_features.extend(features)
            elif suffix == ".xlsx":
                profile, _ = workbook_profile(path, relative, export_dir, max_preview_rows)
                workbooks.append(profile)
            elif suffix == ".mat":
                matlab.append(matlab_profile(path, relative))
            elif suffix in {".md", ".txt", ".log", ".m", ".py", ".yaml", ".yml", ".xml"}:
                text = path.read_text(encoding="utf-8-sig")
                other.append({"path": relative, "parse_status": "text_readable", "lines": len(text.splitlines()), "note": "Read content separately; filename is not scientific evidence."})
            elif suffix == ".json":
                value = audit.load_json(path)
                other.append({"path": relative, "parse_status": "json_readable", "json_type": type(value).__name__, "top_level_keys": list(value) if isinstance(value, dict) else None})
            elif suffix == ".pdf":
                other.append({"path": relative, "parse_status": "requires_pdf_extraction", "note": "Use an actual PDF parser and retain page/line locators; hash-only review is insufficient."})
            else:
                other.append({"path": relative, "parse_status": "hash_only", "note": "No content parser was applied."})
        except Exception as exc:
            other.append({"path": relative, "parse_status": "failed", "error": f"{type(exc).__name__}: {exc}"})
    profile = {
        "schema_version": "source-profile/v1",
        "input_root": "/input",
        "coverage": {
            "files_inventoried": inventory["file_count"],
            "delimited_parsed": len(tables),
            "workbooks_parsed": len(workbooks),
            "worksheets_parsed": sum(item["sheet_count"] for item in workbooks),
            "mat_files": len(matlab),
            "mat_parsed": sum(item["parse_status"].startswith("parsed") for item in matlab),
            "other_records": len(other),
            "failed": sum(item.get("parse_status") == "failed" for item in other),
        },
        "delimited_tables": tables,
        "workbooks": workbooks,
        "matlab": matlab,
        "other_inputs": other,
        "trace_feature_rows": len(all_features),
        "trace_feature_columns_truncation": {"max_y_per_table": max_trace_y, "note": "All numeric columns retain summaries; only per-trace feature generation is capped. Increase --max-trace-y when the task requires more."},
        "scientific_boundary": "These are deterministic source profiles and candidate calculations, not finalized trends, anomaly labels, causes, or follow-up experiments.",
    }
    audit.dump_json(work_dir / "source_profile.json", profile)
    audit.dump_json(output_dir / "source_profile.json", profile)
    fields = [
        "path", "x_column", "y_column", "paired_numeric_points", "file_order_x_strictly_increasing",
        "first_physical_row", "first_x", "first_y", "last_physical_row", "last_x", "last_y", "endpoint_delta_y",
        "min_y", "min_y_physical_row", "x_at_min_y", "max_y", "max_y_physical_row", "x_at_max_y",
        "largest_abs_adjacent_delta_y", "largest_delta_from_physical_row", "largest_delta_to_physical_row",
        "largest_delta_from_x", "largest_delta_to_x", "ols_slope_y_per_x", "ols_r_squared",
        "first_y_anchor", "last_y_anchor", "max_delta_to_y_anchor",
    ]
    audit.write_csv(work_dir / "trace_features.csv", fields, all_features)
    audit.write_csv(output_dir / "trace_features.csv", fields, all_features)
    return profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("/input"))
    parser.add_argument("--work", type=Path, default=Path("/app/work"))
    parser.add_argument("--output", type=Path, default=Path("/app/output"))
    parser.add_argument("--max-preview-rows", type=int, default=12)
    parser.add_argument("--max-trace-y", type=int, default=8)
    args = parser.parse_args(argv)
    if args.max_preview_rows < 1 or args.max_trace_y < 1:
        print("preview and trace-y limits must be positive", file=sys.stderr)
        return 2
    try:
        profile = build_profile(args.input, args.work, args.output, args.max_preview_rows, args.max_trace_y)
        print(json.dumps({"profile": "ok", **profile["coverage"], "trace_feature_rows": profile["trace_feature_rows"]}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"profile": "fail", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
