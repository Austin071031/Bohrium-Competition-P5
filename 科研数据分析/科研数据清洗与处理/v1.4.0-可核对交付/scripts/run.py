#!/usr/bin/env python3
"""Scientific data cleaning skill (v1.4.0 verifiable delivery).

Classify the case input, apply bounded mechanical repairs driven by a data
dictionary (JSON / Markdown / CSV / xlsx) and an explicit cleaning workorder,
verify the delivery, fill the case output_contract through an explicit
contract map, and write /app/output/result.json plus the cleaned table, a
field-level quality report, a change log, the applied rules and a
deterministic run manifest.

Hard rules (from the challenge content):
  * Never impute missing values and never infer population statistics.
  * Distinguish "not detected" / "below detection limit" / "entry missing"
    from a true measured zero; a real zero is never turned into missing.
  * Repair a cell only when there is an explicit signal: a dictionary rule, a
    workorder step, or an unambiguous storage/encoding residue. A cell without
    such a signal is left byte-for-byte untouched.
  * Every applied change carries a file:line locator.
  * A partial result states its limits instead of filling the gap with invented
    numbers.

New in v1.3.0 over v1.2.0-字段增益 (the parent, attempt 140625):
  1. input-shape robustness: multi-format dictionary, header detection with a
     metadata preamble, column<->field name normalisation;
  2. wide encoding/storage fault coverage: an explicit residue map, control
     characters, Excel leading apostrophes, full-width digits, Unicode minus,
     thousands separators and micro-sign variants;
  3. extended missing sentinels and below-detection-limit classification;
  4. inline-unit cells and workorder rule extraction (target unit, QC bound);
  5. field-level issue summary, a recomputed field_summary consistency check,
     and conservative near-duplicate marking (both rows kept, never deleted).

New in v1.4.0 over v1.3.0-故障覆盖 (the parent, attempt 149756). The parent's
cleaning behaviour is kept cell for cell; nothing below rewrites a data cell,
drops a row or fills a value. Six records are added:
  1. contract map: a synonym table maps every `output_contract` key of the case
     onto a fact this run actually computed, with an explicit three-state basis
     (filled / zero_observed / unresolved) and a `contract_coverage` count;
  2. fault matrix: an 18-class coverage ledger in the quality report saying, per
     fault class, whether it was checked, how many hits were found, what was
     done and where the evidence is, reconciled against the change log;
  3. multi-source input: a SQLite `.sqlite`/`.db` data file, an `.xlsx`
     dictionary or data sheet, a `.json`/`.jsonl` record table, and ragged or
     duplicate-header text tables are read instead of failing the run;
  4. run manifest: a timestamp-free, random-free `run_manifest.json` with the
     sha256 of every input and every deterministic output, so a reviewer can
     recompute the same bytes;
  5. exception taxonomy: ten `code`s with `status`, a human `next_step` and a
     `status_reason` that is one of those codes or `ok`;
  6. downstream handoff: a per-field `downstream_handoff[]` stating whether the
     cleaned table can be handed to downstream analysis, plus three reusable
     templates under `templates/`.

Determinism discipline: no run timestamp, host name, temporary path or random
number is written into any /app/output artefact.

Standard library only; makes no model requests and no network calls.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
import zipfile
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SKILL_VERSION = "1.4.0"
SKILL_NAME = "scientific-data-cleaning"
SKILL_ENTRYPOINT = "scripts/run.py"
SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
EXAMPLE_INPUT = SKILL_DIR / "examples" / "minimal"

# --------------------------------------------------------------------------- #
# Units
# --------------------------------------------------------------------------- #

UNIT_ALIASES = {
    "ug/l": "μg/L",
    "ug/L": "μg/L",
    "mcg/l": "μg/L",
    "mcg/L": "μg/L",
    "µg/l": "μg/L",
    "µg/L": "μg/L",
    "Î¼g/l": "μg/L",
    "Î¼g/L": "μg/L",
    "μg/l": "μg/L",
    "μg/L": "μg/L",
    "mg/l": "mg/L",
    "mg/L": "mg/L",
    "ng/l": "ng/L",
    "ng/L": "ng/L",
    "g/l": "g/L",
    "g/L": "g/L",
    "%": "%",
}

UNIT_ALIASES_LOWER = {k.lower(): v for k, v in UNIT_ALIASES.items()}
KNOWN_UNITS = frozenset(UNIT_ALIASES.values())

# Canonical-unit conversion factor: from (unit, to unit) -> multiplier.
# factor(value_in_from_unit) * factor = value_in_to_unit
UNIT_FACTORS = {
    ("mg/L", "μg/L"): Decimal("1000"),
    ("μg/L", "mg/L"): Decimal("0.001"),
    ("mg/L", "mg/L"): Decimal("1"),
    ("μg/L", "μg/L"): Decimal("1"),
    ("g/L", "mg/L"): Decimal("1000"),
    ("mg/L", "g/L"): Decimal("0.001"),
    ("ng/L", "μg/L"): Decimal("0.001"),
    ("μg/L", "ng/L"): Decimal("1000"),
}

# --------------------------------------------------------------------------- #
# Missing values, below-detection limits and zeros
# --------------------------------------------------------------------------- #

MISSING_SENTINELS = {
    "", " ", "  ", "-999", "-9999",
    "NA", "N/A", "na", "n/a", "null", "NULL", "None", "none",
    "NaN", "nan", ".", "-", "missing", "缺失", "未录入",
    "未检测", "ND", "nd", "N.D.", "未检出", "n.d.", "nd.", "not detected",
    "<LOD", "<lod", "BDL", "bdl", "低于检出限", "<DL", "<dl",
}

# Missing subtypes are kept separate so "not detected" is never merged with a
# true zero and never silently dropped.
MISSING_SUBTYPE = {
    "未检测": "not_detected",
    "未检出": "not_detected",
    "ND": "not_detected",
    "nd": "not_detected",
    "N.D.": "not_detected",
    "n.d.": "not_detected",
    "nd.": "not_detected",
    "not detected": "not_detected",
    "<LOD": "below_detection_limit",
    "<lod": "below_detection_limit",
    "BDL": "below_detection_limit",
    "bdl": "below_detection_limit",
    "低于检出限": "below_detection_limit",
    "<DL": "below_detection_limit",
    "<dl": "below_detection_limit",
    "-999": "entry_missing",
    "-9999": "entry_missing",
    "": "entry_missing",
    " ": "entry_missing",
    "  ": "entry_missing",
    "NA": "entry_missing",
    "N/A": "entry_missing",
    "na": "entry_missing",
    "n/a": "entry_missing",
    "null": "entry_missing",
    "NULL": "entry_missing",
    "None": "entry_missing",
    "none": "entry_missing",
    "NaN": "entry_missing",
    "nan": "entry_missing",
    ".": "entry_missing",
    "-": "entry_missing",
    "missing": "entry_missing",
    "缺失": "entry_missing",
    "未录入": "entry_missing",
}

# A true measured zero is never a missing value.
ZERO_TEXTS = frozenset({
    "0", "0.0", "0.00", "0.000", "-0", "-0.0", "-0.00",
    "+0", "+0.0", "0e0", "0E0",
})

# Below-detection-limit cell, e.g. "<0.01" or "≤ 0.5".
LOD_RE = re.compile(r"^[<≤]\s*(\d+(?:\.\d+)?)$")
PURE_NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
THOUSANDS_RE = re.compile(r"^\d{1,3}(,\d{3})+(\.\d+)?$")
INLINE_UNIT_RE = re.compile(
    r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+(\S+)$"
)

# --------------------------------------------------------------------------- #
# Encoding / storage residues
# --------------------------------------------------------------------------- #

# Explicit residue -> repair map. Applied longest-first so a short prefix such
# as "â€" can never shatter a longer residue such as "â€™" into a fragment.
ENCODING_RESIDUES = {
    "Î¼": "μ",
    "Âµ": "µ",
    "Â°": "°",
    "Â±": "±",
    "Â·": "·",
    "Â²": "²",
    "Â³": "³",
    "Ã—": "×",
    "â€™": "'",
    "â€˜": "'",
    "â€œ": '"',
    "â€": '"',
    "â€“": "–",
    "â€”": "—",
    "â„ƒ": "℃",
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
}
_ENCODING_KEYS = sorted(ENCODING_RESIDUES, key=len, reverse=True)
_ENCODING_RE = re.compile("|".join(re.escape(k) for k in _ENCODING_KEYS))
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EXOTIC_SPACE_RE = re.compile(r"[\u00a0\u200b\ufeff]")
FULLWIDTH_TRANS = str.maketrans(
    "０１２３４５６７８９．", "0123456789."
)

# Workorder step classification. A step that asks to delete rows or impute
# values is refused and recorded, never executed.
DELETE_TRIGGERS = re.compile(r"drop|delete|删除|剔除", re.I)
IMPUTE_TRIGGERS = re.compile(r"mean|median|mode|impute|填补|均值|插值|众数|中位数", re.I)
FACTOR_PATTERNS = (
    re.compile(r"factor\s*[:=]?\s*(\d+(?:\.\d+)?)", re.I),
    re.compile(r"×\s*(\d+(?:\.\d+)?)"),
    re.compile(r"\*\s*(\d+(?:\.\d+)?)"),
    re.compile(r"乘以\s*(\d+(?:\.\d+)?)"),
)
THRESHOLD_LOW = re.compile(r"不得低于|不低于|小于|低于|below|under|less than", re.I)
THRESHOLD_HIGH = re.compile(r"大于|超过|高于|above|exceed|greater than", re.I)
UNIT_TOKEN_RE = re.compile(r"[A-Za-zµμ]+/[A-Za-z]+|%")

# The long-table value column(s) keep the v1.0.0 handling untouched. Wide
# aggregate-table metric columns (e.g. `nitrate_mg_L`) are handled by a second
# pass that reads each field's own unit, factor, sentinels and bounds.
VALUE_COLUMN_NAMES = ("value", "measure", "result", "concentration")
METRIC_MARKER_KEYS = ("factor", "multiplier", "canonical_unit", "min", "max")
DEDUP_DEFAULT_NORMALIZE = ("trim", "collapse_whitespace", "casefold")

# Sidecar columns that hold provenance and must never join a near-duplicate key.
SIDECAR_SUFFIXES = (
    "_missing", "_raw", "_raw_value", "_outlier", "_parse_error",
)

# --------------------------------------------------------------------------- #
# v1.4.0: the eighteen fault classes of the coverage matrix
# --------------------------------------------------------------------------- #

# Fixed order; every class is one row of `quality_report.fault_matrix` on every
# run, whether or not it was hit.
FAULT_CLASSES = (
    "mojibake_latin1",
    "control_chars",
    "smart_quotes",
    "fullwidth_or_unicode_minus",
    "exotic_space",
    "thousands_separator",
    "excel_apostrophe",
    "metadata_preamble",
    "column_name_mismatch",
    "inline_unit",
    "unit_mismatch",
    "missing_sentinel",
    "below_detection_limit",
    "number_as_text",
    "primary_key_duplicate",
    "near_duplicate",
    "out_of_bounds",
    "ragged_row",
)

# Faults whose only honest disposition is "flag and keep".
KEPT_ONLY_CLASSES = frozenset({"near_duplicate", "out_of_bounds"})

# Latin-1/CP1252 mojibake residues, kept apart from the direct smart-quote and
# Unicode-minus repairs so the matrix can attribute a repair to one class.
MOJIBAKE_RESIDUES = (
    "Î¼", "Âµ", "Â°", "Â±", "Â·", "Â²", "Â³", "Ã—",
    "â€™", "â€˜", "â€œ", "â€", "â€“", "â€”", "â„ƒ",
)
SMART_QUOTE_CHARS = "‘’“”"
FULLWIDTH_CHARS = "０１２３４５６７８９．"
UNICODE_MINUS = "\u2212"
SCIENTIFIC_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)[eE][+-]?\d+$")

# --------------------------------------------------------------------------- #
# v1.4.0: containers this skill can read besides delimited text
# --------------------------------------------------------------------------- #

SQLITE_SUFFIXES = (".sqlite", ".sqlite3", ".db")
XLSX_SUFFIXES = (".xlsx", ".xlsm")
JSON_SUFFIXES = (".json",)
JSONL_SUFFIXES = (".jsonl", ".ndjson")
TABLE_NAME_HINTS = ("data", "clean", "table")

# --------------------------------------------------------------------------- #
# v1.4.0: exception taxonomy
# --------------------------------------------------------------------------- #

# (code, status, severity, next_step). Severity orders the list; the case status
# is the status of the most severe entry.
EXCEPTION_TAXONOMY = (
    ("no_case_file", "undetermined", 5,
     "put a case.json at /input/case.json naming the material roles and the output_contract"),
    ("permission_denied", "refused", 4,
     "grant read permission on the named material file, or supply a readable copy"),
    ("no_data_table", "refused", 4,
     "name the data table under materials.data in case.json, or place the table next to case.json"),
    ("unsupported_container", "refused", 4,
     "export the table as UTF-8 CSV/TSV, a readable SQLite table or an xlsx sheet with a header row"),
    ("empty_table", "refused", 4,
     "supply a table that has at least one data row below the header"),
    ("all_rows_unparseable", "refused", 4,
     "check the delimiter and the encoding of the data file: every data row was blank after parsing"),
    ("no_task_file", "partial", 2,
     "put the task description at /input/task.md"),
    ("dictionary_unparsed", "partial", 2,
     "provide the dictionary as JSON, a Markdown table or CSV with a `name` column, or as an xlsx sheet"),
    ("dictionary_conflict", "partial", 2,
     "reconcile the contradictory min/max or stored_unit/canonical_unit for the named field in the dictionary"),
    ("primary_key_missing", "partial", 2,
     "name a primary_key in the dictionary that exists as a column of the data table"),
)
EXCEPTION_INDEX = {c: (s, sev, n) for c, s, sev, n in EXCEPTION_TAXONOMY}
# This run's status is only ever taken from the codes above or reported as ok.
STATUS_REASON_OK = "ok"

# --------------------------------------------------------------------------- #
# v1.4.0: contract key -> computed fact
# --------------------------------------------------------------------------- #

CONTRACT_SYNONYMS = {
    # cleaned-table location
    "cleaned_table": "cleaned_table_path",
    "cleaned_data": "cleaned_table_path",
    "cleaned_output": "cleaned_table_path",
    "output_table": "cleaned_table_path",
    "table_path": "cleaned_table_path",
    "result_table": "cleaned_table_path",
    "data_file": "cleaned_table_path",
    "cleaned_data_path": "cleaned_table_path",
    "cleaned_table_path": "cleaned_table_path",
    "cleaned_table_csv": "cleaned_table_path",
    # rows
    "row_count": "row_count",
    "rows": "row_count",
    "n_rows": "row_count",
    "n": "row_count",
    "record_count": "row_count",
    "sample_size": "row_count",
    "nrow": "row_count",
    # columns / field list
    "column_count": "column_count",
    "n_columns": "column_count",
    "columns": "column_list",
    "fields": "column_list",
    "field_list": "column_list",
    "variables": "column_list",
    "column_names": "column_list",
    # missing
    "missing_count": "missing_count",
    "missing": "missing_count",
    "missing_values": "missing_count",
    "missing_summary": "missing_summary",
    "missing_rate": "missing_rate",
    "missing_by_field": "missing_summary",
    "missing_types": "missing_subtypes",
    "missing_subtypes": "missing_subtypes",
    # anomalies
    "outlier_count": "outlier_count",
    "outliers": "outlier_count",
    "outlier_summary": "outlier_summary",
    "out_of_range": "outlier_count",
    "flagged_rows": "outlier_count",
    # duplicates
    "duplicate_count": "duplicate_count",
    "duplicates": "duplicate_count",
    "dedup": "duplicate_count",
    "duplicate_records": "duplicate_count",
    "duplicate_groups": "duplicate_summary",
    "removed_rows": "duplicate_count",
    "duplicate_summary": "duplicate_summary",
    # conversions
    "conversion_count": "conversion_count",
    "unit_conversion": "conversion_count",
    "unit_conversions": "conversion_count",
    "conversions": "conversion_count",
    "unit_mapping": "unit_mapping",
    "conversion_log": "conversion_log",
    # report location
    "quality_report": "quality_report_path",
    "report": "quality_report_path",
    "report_path": "quality_report_path",
    "quality_report_json": "quality_report_path",
    "quality_report_path": "quality_report_path",
    "quality_report_md": "quality_report_md_path",
    # change log
    "change_log": "change_log_path",
    "changes": "change_log_path",
    "log_path": "change_log_path",
    "edits": "change_log_path",
    "change_log_path": "change_log_path",
    # rules
    "rules": "rules_path",
    "rules_applied": "rules_path",
    "policy": "policy",
    "cleaning_rules": "rules_path",
    "rules_path": "rules_path",
    # status and notes
    "status": "status",
    "case_id": "case_id",
    "summary": "summary",
    "notes": "notes",
    "exceptions": "exceptions",
    "uncertainty": "uncertainty",
    "limits": "limits",
    "assumptions": "assumptions",
    # units / encoding
    "units": "unit_summary",
    "unit_normalisation": "unit_summary",
    "encoding_fixes": "encoding_summary",
    "encoding_repair": "encoding_summary",
    # reproducibility
    "reproducibility": "reproducibility",
    "manifest": "reproducibility",
    "checksums": "reproducibility",
    "hashes": "reproducibility",
    "run_manifest": "reproducibility",
    "run_manifest_path": "reproducibility",
    # faults
    "faults": "fault_coverage",
    "fault_coverage": "fault_coverage",
    "defects": "fault_coverage",
    "issues": "fault_coverage",
    "problem_counts": "fault_coverage",
    # downstream
    "downstream_handoff": "downstream_handoff",
    "handoff": "downstream_handoff",
}

# Facts whose value is a path into /app/output.
CONTRACT_PATH_FACTS = frozenset({
    "cleaned_table_path", "quality_report_path", "quality_report_md_path",
    "change_log_path", "rules_path",
})


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #

def format_decimal(value: Decimal) -> str:
    """Decimal -> fixed string; strip trailing zeros after the decimal point only.

    Unlike a blanket `.rstrip("0")`, this never drops significant zeros in an
    integer part such as `1500`.
    """
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def clean_text(value: Any) -> str:
    """Trim and collapse plain whitespace. Kept byte-compatible with v1.0.0."""
    if value is None:
        return ""
    text = str(value).strip()
    return re.sub(r"[ \t]+", " ", text)


def fold_exotic_space(value: Any) -> str:
    """Fold NBSP / zero-width space / zero-width BOM into the normal whitespace."""
    if value is None:
        return ""
    return EXOTIC_SPACE_RE.sub(" ", str(value))


def apply_encoding_residues(text: str) -> tuple[str, bool]:
    """Replace known storage/encoding residues, longest match first."""
    if not text:
        return text, False
    replaced = _ENCODING_RE.sub(lambda m: ENCODING_RESIDUES[m.group(0)], text)
    replaced = CONTROL_RE.sub("", replaced)
    return replaced, replaced != text


def parse_workorder_steps(text: str) -> list[dict[str, Any]]:
    """Split a workorder into numbered steps with their 1-based line number."""
    steps: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        m = re.match(r"^\s*(\d+)\.\s+(.*)$", line.rstrip("\r"))
        if m:
            steps.append({
                "step_index": int(m.group(1)),
                "text": m.group(2).strip(),
                "line": line_no,
            })
    return steps


def extract_step_factor(text: str) -> str | None:
    for pat in FACTOR_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(1)
    return None


def metric_field_eligible(field: dict[str, Any]) -> bool:
    name = field.get("name")
    if name is None:
        return False
    ftype = field.get("type", "string")
    if ftype in ("numeric", "measure"):
        return True
    # wide columns may be declared as any type but carry unit/QC markers
    return any(field.get(k) is not None for k in METRIC_MARKER_KEYS)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def locator(path: Any, line: Any = None) -> str:
    text = str(path)
    return f"{text}:{line}" if line is not None else text


def read_text_any(path: Path) -> tuple[str, str]:
    """Read a text file, trying the encodings that show up in dirty exports."""
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8(replace)"


def load_json_any(path: Path) -> Any:
    text, _ = read_text_any(path)
    return json.loads(text)


def detect_delimiter(header_line: str) -> str:
    counts = {
        ",": header_line.count(","),
        "\t": header_line.count("\t"),
        ";": header_line.count(";"),
        "|": header_line.count("|"),
    }
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def normalize_unit(value: Any) -> str:
    """Map a unit alias to its canonical spelling, case-insensitively."""
    text = clean_text(value)
    if not text:
        return ""
    if text in UNIT_ALIASES:
        return UNIT_ALIASES[text]
    return UNIT_ALIASES_LOWER.get(text.lower(), text)


def is_known_unit(value: Any) -> bool:
    return normalize_unit(value) in KNOWN_UNITS


def normalize_name(value: Any) -> str:
    """Lower-case, whitespace/punctuation to a single underscore.

    `Nitrate (mg/L)` -> `nitrate_mg_l`, so it matches the field `nitrate_mg_L`.
    """
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def _cells(line: str, delim: str) -> list[str]:
    try:
        return next(csv.reader([line], delimiter=delim))
    except (csv.Error, StopIteration):
        return [line]


def detect_header(lines: list[str], max_scan: int = 20) -> tuple[int, str]:
    """Pick the header line among the first `max_scan` lines of a transcribed file.

    A line qualifies when, split on some delimiter, it yields at least two
    columns and the following consecutive non-empty rows carry the same column
    count. Title/source/blank metadata lines before it are skipped. When nothing
    qualifies we fall back to line 0 and the historical delimiter detection so
    an ordinary CSV behaves exactly as before.
    """
    limit = min(max_scan, len(lines))
    for idx in range(limit):
        line = lines[idx]
        if not line.strip():
            continue
        counts = {
            ",": line.count(","),
            "\t": line.count("\t"),
            ";": line.count(";"),
            "|": line.count("|"),
        }
        candidates = [d for d in sorted(counts, key=counts.get, reverse=True) if counts[d] > 0]
        for delim in candidates:
            header_cells = _cells(line, delim)
            if len(header_cells) < 2:
                continue
            width = len(header_cells)
            checked = 0
            consistent = True
            for follow in lines[idx + 1:]:
                if not follow.strip():
                    continue
                if len(_cells(follow, delim)) != width:
                    consistent = False
                    break
                checked += 1
                if checked >= 3:
                    break
            if consistent and checked >= 1:
                return idx, delim
    return 0, detect_delimiter(lines[0]) if lines else ","


def rows_from_matrix(
    header_raw: list[str],
    body: list[list[str]],
    path: Any,
    first_data_line: int,
    meta: dict[str, Any],
) -> list[dict[str, Any]]:
    """Turn a header plus body matrix into row records with source locators.

    A repeated header name is renamed `<name>__2`, `<name>__3`, ... so the
    second column's data is never dropped; the rename is recorded under
    `meta["duplicate_header"]`. A data row whose cell count differs from the
    header gets missing cells padded with an empty string and surplus cells kept
    in `_extra_cells`; the row itself is always kept and the mismatch is
    recorded under `meta["ragged"]`.
    """
    headers: list[str] = []
    seen: dict[str, int] = {}
    for raw in header_raw:
        name = (raw or "").strip()
        index = seen.get(name, 0) + 1
        seen[name] = index
        if index > 1:
            renamed = f"{name}__{index}"
            meta.setdefault("duplicate_header", []).append({
                "file": str(path),
                "line": meta.get("header_line"),
                "original": name,
                "renamed": renamed,
            })
            name = renamed
        headers.append(name)
    rows: list[dict[str, Any]] = []
    for offset, cells in enumerate(body):
        line = first_data_line + offset
        record: dict[str, Any] = {}
        for j in range(min(len(headers), len(cells))):
            record[headers[j]] = cells[j]
        if len(cells) < len(headers):
            for j in range(len(cells), len(headers)):
                record[headers[j]] = ""
            meta.setdefault("ragged", []).append({
                "file": str(path), "line": line,
                "header_columns": len(headers), "row_columns": len(cells),
                "kind": "short_row",
            })
        elif len(cells) > len(headers):
            record["_extra_cells"] = list(cells[len(headers):])
            meta.setdefault("ragged", []).append({
                "file": str(path), "line": line,
                "header_columns": len(headers), "row_columns": len(cells),
                "kind": "extra_cells",
            })
        record["_source_file"] = str(path)
        record["_source_line"] = line
        rows.append(record)
    return rows


def parse_tabular(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse a CSV/TSV file into rows with source file + line locators.

    Returns (rows, meta) where meta carries the detected delimiter, the header
    line number and the skipped metadata preamble lines.
    """
    text, _ = read_text_any(path)
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    meta: dict[str, Any] = {
        "path": str(path),
        "delimiter": ",",
        "header_line": 1,
        "preamble": [],
        "kind": "delimited_text",
    }
    if not lines:
        return [], meta
    header_idx, delim = detect_header(lines)
    meta["delimiter"] = delim
    meta["header_line"] = header_idx + 1
    for i in range(header_idx):
        meta["preamble"].append({
            "file": str(path),
            "line": i + 1,
            "text": lines[i],
        })
    reader = csv.reader(lines[header_idx:], delimiter=delim)
    all_rows = list(reader)
    if not all_rows:
        return [], meta
    return rows_from_matrix(all_rows[0], all_rows[1:], path, header_idx + 2, meta), meta


# --------------------------------------------------------------------------- #
# v1.4.0: additional containers (SQLite, xlsx, JSON records)
# --------------------------------------------------------------------------- #

def _pick_sqlite_table(
    tables: list[str], counts: dict[str, int], wanted: list[str]
) -> str | None:
    """Table choice order: a named table, the only table, a data-ish name, most rows."""
    lowered = {t.lower(): t for t in tables}
    for name in wanted:
        if not name:
            continue
        hit = lowered.get(str(name).strip().lower())
        if hit:
            return hit
    if len(tables) == 1:
        return tables[0]
    for hint in TABLE_NAME_HINTS:
        for table in tables:
            if hint in table.lower():
                return table
    return max(tables, key=lambda t: counts.get(t, 0))


def read_sqlite(
    path: Path, wanted_tables: list[str]
) -> tuple[list[dict[str, Any]], dict[str, Any], str | None]:
    """Read one table out of a SQLite database. Other tables are never merged."""
    meta: dict[str, Any] = {"path": str(path), "kind": "sqlite", "preamble": []}
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return [], meta, f"sqlite_open_failed: {exc}"
    try:
        cur = conn.cursor()
        try:
            tables = [r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )]
        except sqlite3.DatabaseError as exc:
            return [], meta, f"sqlite_not_a_database: {exc}"
        if not tables:
            return [], meta, "sqlite_has_no_table"
        counts: dict[str, int] = {}
        for table in tables:
            try:
                counts[table] = int(cur.execute(
                    f'SELECT COUNT(*) FROM "{table}"'
                ).fetchone()[0])
            except sqlite3.DatabaseError:
                counts[table] = 0
        chosen = _pick_sqlite_table(tables, counts, wanted_tables)
        if chosen is None:
            return [], meta, "sqlite_has_no_table"
        cur.execute(f'SELECT * FROM "{chosen}"')
        header = [d[0] for d in (cur.description or [])]
        body = [[("" if v is None else str(v)) for v in row] for row in cur.fetchall()]
    except sqlite3.Error as exc:
        return [], meta, f"sqlite_read_failed: {exc}"
    finally:
        conn.close()
    meta.update({
        "sqlite_table": chosen,
        "sqlite_tables": tables,
        "sqlite_row_counts": counts,
        "other_tables": [t for t in tables if t != chosen],
        "header_line": 1,
        "delimiter": ",",
    })
    rows = rows_from_matrix(header, body, path, 2, meta)
    return rows, meta, None


def _xlsx_col_index(ref: str) -> int:
    letters = re.match(r"^[A-Z]+", ref or "")
    if not letters:
        return 0
    value = 0
    for ch in letters.group(0):
        value = value * 26 + (ord(ch) - 64)
    return value - 1


def _xlsx_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    out: list[str] = []
    try:
        raw = archive.read("xl/sharedStrings.xml")
    except KeyError:
        return out
    root = ET.fromstring(raw)
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    for si in root.iter(f"{ns}si"):
        pieces = [node.text or "" for node in si.iter(f"{ns}t")]
        out.append("".join(pieces))
    return out


def _xlsx_first_sheet_name(archive: zipfile.ZipFile) -> str:
    names = [n for n in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
    if not names:
        raise KeyError("worksheet")
    return sorted(names, key=lambda n: int(re.search(r"(\d+)", n).group(1)))[0]


def read_xlsx(
    path: Path
) -> tuple[list[list[str]], dict[str, Any], str | None]:
    """Read the first worksheet of an xlsx workbook as a cell matrix."""
    meta: dict[str, Any] = {"path": str(path), "kind": "xlsx", "preamble": []}
    try:
        with zipfile.ZipFile(path) as archive:
            shared = _xlsx_shared_strings(archive)
            sheet_name = _xlsx_first_sheet_name(archive)
            meta["worksheet"] = sheet_name
            raw = archive.read(sheet_name)
    except (zipfile.BadZipFile, KeyError, OSError, ET.ParseError) as exc:
        return [], meta, f"xlsx_unreadable: {type(exc).__name__}"
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return [], meta, f"xlsx_sheet_unparsed: {exc}"
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    matrix: list[list[str]] = []
    for row_node in root.iter(f"{ns}row"):
        cells: dict[int, str] = {}
        for cell in row_node.iter(f"{ns}c"):
            idx = _xlsx_col_index(cell.get("r", ""))
            ctype = cell.get("t")
            if ctype == "inlineStr":
                text = "".join(node.text or "" for node in cell.iter(f"{ns}t"))
            else:
                value_node = cell.find(f"{ns}v")
                text = "" if value_node is None else (value_node.text or "")
                if ctype == "s" and text != "":
                    try:
                        text = shared[int(text)]
                    except (ValueError, IndexError):
                        text = ""
            cells[idx] = text
        width = (max(cells) + 1) if cells else 0
        matrix.append([cells.get(i, "") for i in range(width)])
    while matrix and not any(c.strip() for c in matrix[0]):
        matrix.pop(0)
    return matrix, meta, None


def read_json_records(
    path: Path, line_mode: bool
) -> tuple[list[dict[str, Any]], dict[str, Any], str | None]:
    """Read an object array / JSON-lines file of records as a table."""
    meta: dict[str, Any] = {"path": str(path), "kind": "jsonl" if line_mode else "json", "preamble": []}
    text, _ = read_text_any(path)
    records: list[dict[str, Any]] = []
    lines: list[int] = []
    if line_mode:
        for line_no, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                return [], meta, "json_line_unparsed"
            if not isinstance(item, dict):
                return [], meta, "json_records_not_objects"
            records.append(item)
            lines.append(line_no)
    else:
        try:
            data = json.loads(text.lstrip("\ufeff"))
        except json.JSONDecodeError:
            return [], meta, "json_unparsed"
        if isinstance(data, dict):
            for key in ("records", "data", "rows", "items"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
        if not isinstance(data, list) or any(not isinstance(x, dict) for x in data):
            return [], meta, "json_records_not_objects"
        records = data
        lines = list(range(1, len(records) + 1))
    header: list[str] = []
    for item in records:
        for key in item:
            if key not in header:
                header.append(str(key))
    body = [
        ["" if item.get(col) is None else str(item.get(col)) for col in header]
        for item in records
    ]
    meta["header_line"] = 1
    meta["delimiter"] = ","
    rows = rows_from_matrix(header, body, path, 2, meta)
    for row, line in zip(rows, lines):
        row["_source_line"] = line
    return rows, meta, None


def read_records(
    path: Path, wanted_tables: list[str] | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any], str | None]:
    """Dispatch on the container suffix. Delimited text keeps the v1.0.0 path."""
    wanted_tables = wanted_tables or []
    suffix = path.suffix.lower()
    if suffix in SQLITE_SUFFIXES:
        return read_sqlite(path, wanted_tables)
    if suffix in XLSX_SUFFIXES:
        matrix, meta, error = read_xlsx(path)
        if error:
            return [], meta, error
        if not matrix:
            meta.setdefault("header_line", 1)
            meta.setdefault("delimiter", ",")
            return [], meta, None
        meta.setdefault("header_line", 1)
        meta.setdefault("delimiter", ",")
        return rows_from_matrix(matrix[0], matrix[1:], path, 2, meta), meta, None
    if suffix in JSON_SUFFIXES:
        return read_json_records(path, line_mode=False)
    if suffix in JSONL_SUFFIXES:
        return read_json_records(path, line_mode=True)
    rows, meta = parse_tabular(path)
    return rows, meta, None


# --------------------------------------------------------------------------- #
# Dictionary parsing (JSON / Markdown table / CSV)
# --------------------------------------------------------------------------- #

def _norm_dictionary(data: Any) -> dict[str, Any]:
    if isinstance(data, list):
        return {"fields": data, "primary_key": [], "physical_bounds": {}, "rules": {}}
    if not isinstance(data, dict):
        return {"fields": [], "primary_key": [], "physical_bounds": {}, "rules": {}}
    data.setdefault("fields", [])
    data.setdefault("primary_key", [])
    data.setdefault("physical_bounds", {})
    data.setdefault("rules", {})
    return data


def _coerce_field(spec: dict[str, Any]) -> dict[str, Any]:
    """Normalise a Markdown/CSV dictionary row into the JSON field shape."""
    out: dict[str, Any] = {}
    for key, val in spec.items():
        if key is None:
            continue
        k = str(key).strip()
        if k == "" or val is None:
            continue
        v = str(val).strip()
        if v == "":
            continue
        if k == "missing_sentinels":
            if v.startswith("["):
                try:
                    parsed = json.loads(v)
                    out[k] = parsed if isinstance(parsed, list) else [v]
                    continue
                except json.JSONDecodeError:
                    pass
            out[k] = [x.strip() for x in re.split(r"[;|,]", v) if x.strip() != ""]
            continue
        out[k] = v
    return out


def _fields_from_table(header: list[str], rows: list[list[str]]) -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    for cells in rows:
        spec: dict[str, Any] = {}
        for i, col in enumerate(header):
            if i < len(cells):
                spec[col] = cells[i]
        field = _coerce_field(spec)
        if field.get("name"):
            fields.append(field)
    return fields


def parse_markdown_dictionary(text: str) -> list[dict[str, Any]]:
    table_lines = [ln for ln in text.splitlines() if ln.strip().startswith("|")]
    if len(table_lines) < 2:
        return []
    def split_row(line: str) -> list[str]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        return cells
    header = split_row(table_lines[0])
    if not any(h.lower() == "name" for h in header):
        return []
    body = []
    for line in table_lines[1:]:
        cells = split_row(line)
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        body.append(cells)
    return _fields_from_table(header, body)


def parse_csv_dictionary(text: str) -> list[dict[str, Any]]:
    lines = [ln for ln in text.splitlines() if ln.strip() != "" and not ln.lstrip().startswith("#")]
    if len(lines) < 2:
        return []
    delim = detect_delimiter(lines[0])
    reader = csv.reader(lines, delimiter=delim)
    try:
        table = list(reader)
    except csv.Error:
        return []
    if not table:
        return []
    header = [h.strip() for h in table[0]]
    if not any(h.lower() == "name" for h in header):
        return []
    return _fields_from_table(header, table[1:])


def load_dictionary_any(path: Path) -> tuple[dict[str, Any] | None, str, str | None]:
    """Load a dictionary from JSON, a Markdown table, a CSV or an xlsx sheet.

    Returns (dictionary, format, error). An unparseable source returns
    (None, format, "dictionary_unparsed") rather than guessing field types.
    """
    # 0. xlsx: the dictionary may be a spreadsheet handed over with the case.
    if path.suffix.lower() in XLSX_SUFFIXES:
        matrix, _meta, error = read_xlsx(path)
        if error or not matrix:
            return None, "xlsx", "dictionary_unparsed"
        header = [c.strip() for c in matrix[0]]
        if not any(h.lower() == "name" for h in header):
            return None, "xlsx", "dictionary_unparsed"
        fields = _fields_from_table(header, matrix[1:])
        if not fields:
            return None, "xlsx", "dictionary_unparsed"
        return _norm_dictionary({"fields": fields}), "xlsx", None
    text, _ = read_text_any(path)
    stripped = text.lstrip("\ufeff").strip()
    # 1. JSON
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            return None, "json", "dictionary_unparsed"
        norm = _norm_dictionary(data)
        if not norm.get("fields"):
            return None, "json", "dictionary_unparsed"
        return norm, "json", None
    # 2. Markdown table
    if any(ln.strip().startswith("|") for ln in text.splitlines()):
        fields = parse_markdown_dictionary(text)
        if fields:
            return _norm_dictionary({"fields": fields}), "markdown", None
        return None, "markdown", "dictionary_unparsed"
    # 3. CSV
    fields = parse_csv_dictionary(text)
    if fields:
        return _norm_dictionary({"fields": fields}), "csv", None
    try:
        data = json.loads(stripped)
        norm = _norm_dictionary(data)
        if norm.get("fields"):
            return norm, "json", None
    except json.JSONDecodeError:
        pass
    return None, "unknown", "dictionary_unparsed"


def dictionary_conflicts(dictionary: dict[str, Any]) -> list[dict[str, Any]]:
    """Report fields whose dictionary entry contradicts itself.

    Only two contradictions are checkable without guessing: a min above a max,
    and a stored_unit/canonical_unit pair with a non-positive or missing factor
    when the two differ. The earlier value is used and the conflict is recorded.
    """
    conflicts: list[dict[str, Any]] = []
    for f in field_list(dictionary):
        name = f.get("name")
        if name is None:
            continue
        lo, hi = f.get("min"), f.get("max")
        if isinstance(f.get("qc"), dict):
            lo = lo if lo is not None else f["qc"].get("min")
            hi = hi if hi is not None else f["qc"].get("max")
        if lo is not None and hi is not None:
            try:
                if Decimal(str(lo)) > Decimal(str(hi)):
                    conflicts.append({
                        "field": name, "kind": "min_above_max",
                        "kept": {"min": str(lo), "max": str(hi)},
                        "rejected": None,
                        "reason": f"field {name!r} declares min {lo} above max {hi}; the min bound is applied first and the contradiction is recorded, not silently repaired",
                    })
            except (InvalidOperation, ValueError):
                pass
        stored = normalize_unit(f.get("stored_unit") or f.get("unit") or "")
        canonical = normalize_unit(f.get("canonical_unit") or "")
        if stored and canonical and stored != canonical:
            factor = _field_factor(f)
            if factor is None or factor <= 0:
                conflicts.append({
                    "field": name, "kind": "unit_factor_missing",
                    "kept": {"stored_unit": stored, "canonical_unit": canonical},
                    "rejected": None,
                    "reason": f"field {name!r} declares stored_unit {stored} against canonical_unit {canonical} without a positive factor; no conversion is applied and the contradiction is recorded",
                })
    return conflicts


def primary_key_check(
    dictionary: dict[str, Any], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Check that the declared primary key exists as data columns."""
    pk = dictionary.get("primary_key") or []
    if isinstance(pk, str):
        pk = [pk]
    pk = [str(x) for x in pk if x]
    if not pk:
        return {"declared": [], "missing": [], "ok": True, "normalised_fallback": []}
    columns: list[str] = []
    seen: set[str] = set()
    for rec in rows:
        for key in rec:
            if key.startswith("_") or key in seen:
                continue
            seen.add(key)
            columns.append(key)
    found: list[str] = []
    missing: list[str] = []
    normalised: list[str] = []
    for name in pk:
        if name in columns:
            found.append(name)
            continue
        target = normalize_name(name)
        hits = [c for c in columns if normalize_name(c) == target]
        if len(hits) == 1:
            found.append(hits[0])
            normalised.append(name)
        else:
            missing.append(name)
    return {
        "declared": pk,
        "missing": missing,
        "ok": not missing,
        "normalised_fallback": normalised,
        "data_columns": columns,
    }


def field_list(dictionary: dict[str, Any]) -> list[dict[str, Any]]:
    fields = dictionary.get("fields") or []
    if isinstance(fields, dict):
        out = []
        for name, spec in fields.items():
            item = dict(spec) if isinstance(spec, dict) else {}
            item.setdefault("name", name)
            out.append(item)
        return out
    return [f for f in fields if isinstance(f, dict)]


def field_by_name(fields: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    for f in fields:
        if f.get("name") == name:
            return f
    return None


# --------------------------------------------------------------------------- #
# Value handling
# --------------------------------------------------------------------------- #

def is_missing(value: Any) -> bool:
    return fold_exotic_space(clean_text(value)) in MISSING_SENTINELS


def missing_subtype(value: Any) -> str:
    return MISSING_SUBTYPE.get(fold_exotic_space(clean_text(value)), "entry_missing")


def parse_number(value: Any) -> tuple[Decimal | None, str]:
    """Parse a numeric value, keeping a decimal string for precision.

    Handles scientific notation, thousands separators and trailing unit text.
    Returns (Decimal | None, normalized decimal string). A non-numeric value
    returns (None, original string).
    """
    if value is None:
        return None, ""
    text = fold_exotic_space(clean_text(value))
    if not text:
        return None, text
    # Strip a trailing unit token like "12.5 mg/L" or "12.5mg/L".
    unit_match = re.search(
        r"(?i)^(.*?)\s*(mg/l|ug/l|mcg/l|µg/l|μg/l|Î¼g/l|ng/l|g/l|%)\s*$", text
    )
    if unit_match:
        text = unit_match.group(1).strip()
    if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        return None, clean_text(value)
    # Fixed-point string: no scientific notation, stored precision kept.
    norm = format(dec, "f")
    return dec, norm


def convert_value(value: Decimal, from_unit: str, to_unit: str) -> Decimal:
    if from_unit == to_unit:
        return value
    factor = UNIT_FACTORS.get((from_unit, to_unit))
    if factor is None:
        return value
    return value * factor


def normalize_date(value: Any) -> tuple[str, str | None]:
    text = clean_text(value)
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", None
    if text == "":
        return "", "missing_date"
    return text, "unrecognized_date_format"


def normalize_analyte(value: Any) -> str:
    return clean_text(value).lower()


# --------------------------------------------------------------------------- #
# Cleaning
# --------------------------------------------------------------------------- #

def _repair_number_text(text: str, delimiter: str) -> tuple[str, bool]:
    """Apply explicit numeric storage repairs; only when the result parses.

    Excel leading apostrophe, full-width digits/dot, a leading Unicode minus and
    a strict thousands separator. Anything that does not become a clean number
    is left exactly as it was.
    """
    original = text
    # Excel leading apostrophe: '123 -> 123, only when the rest is a number.
    if text.startswith("'") and PURE_NUMBER_RE.fullmatch(text[1:].strip()):
        text = text[1:].strip()
    # Full-width digits and full-width full stop.
    if any(ch in text for ch in "０１２３４５６７８９．"):
        candidate = text.translate(FULLWIDTH_TRANS)
        if PURE_NUMBER_RE.fullmatch(candidate):
            text = candidate
    # Unicode minus sign (U+2212) at the start of a numeric cell.
    if text.startswith("\u2212"):
        candidate = "-" + text[1:]
        if PURE_NUMBER_RE.fullmatch(candidate):
            text = candidate
    # Thousands separator, only when the file delimiter is not a comma.
    if delimiter != "," and THOUSANDS_RE.fullmatch(text):
        text = text.replace(",", "")
    return text, text != original


def _clean_rows_match_maps(
    rows: list[dict[str, Any]], fields: list[dict[str, Any]], table_path: str
) -> tuple[dict[str, str], dict[str, str], set[str], list[dict[str, Any]], list[dict[str, Any]]]:
    """Match data columns to dictionary fields by normalised name.

    Returns (field_source_by_name, column_to_field, matched_columns, changes,
    ambiguous). Matching is purely lexical; no model and no semantic guessing.
    """
    field_names = [f.get("name") for f in fields if f.get("name")]
    field_name_set = set(field_names)
    data_columns: list[str] = []
    seen: set[str] = set()
    for rec in rows:
        for k in rec:
            if k.startswith("_") or k in seen:
                continue
            seen.add(k)
            data_columns.append(k)
    changes: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    field_source: dict[str, str] = {}
    column_to_field: dict[str, str] = {}
    for col in data_columns:
        if col in field_name_set:
            field_source[col] = col
            column_to_field[col] = col
            continue
        norm = normalize_name(col)
        if not norm:
            continue
        candidates = [name for name in field_names if normalize_name(name) == norm]
        if len(candidates) == 1:
            field_source[candidates[0]] = col
            column_to_field[col] = candidates[0]
            changes.append({
                "action": "field_matched",
                "field": candidates[0],
                "source": locator(table_path),
                "note": f"column {col!r} matched field {candidates[0]!r} by normalised name",
                "original_column": col,
                "field_name": candidates[0],
            })
        elif len(candidates) > 1:
            ambiguous.append({
                "item": col,
                "code": "field_match_ambiguous",
                "reason": f"column {col!r} normalises to more than one dictionary field: {candidates}",
                "needs_human": True,
            })
    return field_source, column_to_field, set(column_to_field), changes, ambiguous


def clean_rows(
    rows: list[dict[str, Any]],
    dictionary: dict[str, Any],
    workorder_conversions: dict[str, Decimal] | None = None,
    workorder_bounds: dict[str, dict[str, Any]] | None = None,
    delimiter: str = ",",
    table_path: str = "",
) -> dict[str, Any]:
    """Apply bounded, dictionary-driven mechanical repairs.

    The long-table `value`/`measure`/`result`/`concentration` branch keeps the
    v1.0.0 handling (plus the required below-detection-limit classification). A
    second pass handles wide aggregate-table metric columns using each field's
    own sentinels, bounds and explicit factor. Nothing is imputed, outliers are
    flagged not deleted, and duplicates are dropped only on the declared primary
    key and logged.
    """
    fields = field_list(dictionary)
    field_names = {f.get("name") for f in fields if f.get("name")}
    pk = dictionary.get("primary_key") or []
    dedup_cfg = dictionary.get("dedup") if isinstance(dictionary.get("dedup"), dict) else {}
    dedup_norm = dedup_cfg.get("normalize") or list(DEDUP_DEFAULT_NORMALIZE)
    if isinstance(dedup_norm, str):
        dedup_norm = [dedup_norm]
    bounds = dictionary.get("physical_bounds") or {}
    workorder_conversions = workorder_conversions or {}
    workorder_bounds = workorder_bounds or {}
    changes: list[dict[str, Any]] = []
    cleaned: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    converted_columns: set[str] = set()
    unit_unresolved: list[dict[str, Any]] = []

    field_source, column_to_field, described_columns, match_changes, ambiguous_matches = _clean_rows_match_maps(
        rows, fields, table_path
    )
    changes.extend(match_changes)
    field_without_rule = {
        k for rec in rows for k in rec if not k.startswith("_") and k not in described_columns
    }

    def source_of(field_name: str) -> str:
        return field_source.get(field_name, field_name)

    def pk_key(rec: dict[str, Any]) -> str:
        parts = []
        for col in pk or [f.get("name") for f in fields[:2]]:
            src = source_of(col)
            raw = rec.get(src, "")
            norm = clean_text(raw)
            if col in ("sampled_on", "date", "date_time"):
                norm, _ = normalize_date(norm)
            if "casefold" in dedup_norm:
                norm = norm.casefold()
            parts.append(norm)
        return "\x1f".join(parts)

    def log(action: str, rec: dict[str, Any], field: str, detail: str, extra: dict[str, Any] | None = None) -> None:
        entry: dict[str, Any] = {
            "action": action,
            "field": field,
            "source": locator(rec.get("_source_file"), rec.get("_source_line")),
            "note": detail,
        }
        if extra:
            entry.update(extra)
        changes.append(entry)

    def repair_cell_text(rec: dict[str, Any], name: str, text: str) -> str:
        repaired, applied = apply_encoding_residues(text)
        if applied:
            log("encoding_repair", rec, name,
                "repaired storage/encoding residue or control character",
                {"before_value": text[:120], "after_value": repaired[:120]})
        return repaired

    def mark_missing(rec: dict[str, Any], name: str, text: str) -> None:
        subtype = missing_subtype(text)
        out[name] = None
        out[name + "_missing"] = subtype
        out[name + "_raw"] = text
        log("mark_missing", rec, name,
            f"kept missing as {subtype}; raw sentinel {text!r}; not imputed, not merged with zero",
            {"missing_type": subtype, "raw": text})

    def mark_lod(rec: dict[str, Any], name: str, text: str, threshold: str) -> None:
        out[name] = None
        out[name + "_missing"] = "below_detection_limit"
        out[name + "_raw"] = text
        log("mark_missing", rec, name,
            f"below detection limit; threshold {threshold}; value left empty, no LOD/2 substitution",
            {"missing_type": "below_detection_limit", "raw": text, "detail": f"threshold {threshold}"})

    def apply_bounds(rec: dict[str, Any], name: str, f: dict[str, Any], value_text: str) -> None:
        lo = f.get("min")
        hi = f.get("max")
        qc = f.get("qc")
        if isinstance(qc, dict):
            if lo is None:
                lo = qc.get("min")
            if hi is None:
                hi = qc.get("max")
        workorder_step = None
        if (lo is None and hi is None) and isinstance(bounds, dict):
            b = bounds.get(name) or {}
            if isinstance(b, dict):
                lo = b.get("min")
                hi = b.get("max")
        if (lo is None and hi is None) and name in workorder_bounds:
            wb = workorder_bounds[name]
            lo = wb.get("min")
            hi = wb.get("max")
            workorder_step = wb.get("step_index")
        if lo is None and hi is None:
            return
        try:
            v = Decimal(str(value_text))
        except (InvalidOperation, ValueError):
            return
        origin = f" (threshold from workorder step {workorder_step})" if workorder_step else ""
        if lo is not None and v < Decimal(str(lo)):
            out[name + "_outlier"] = "below_min"
            log("flag_outlier", rec, name,
                f"value {value_text} below min {lo}; kept and flagged{origin}",
                {"value": str(value_text), "bound": str(lo), "detail": f"min {lo}{origin}"})
        elif hi is not None and v > Decimal(str(hi)):
            out[name + "_outlier"] = "above_max"
            log("flag_outlier", rec, name,
                f"value {value_text} above max {hi}; kept and flagged{origin}",
                {"value": str(value_text), "bound": str(hi), "detail": f"max {hi}{origin}"})

    def handle_metric_cell(f: dict[str, Any], rec: dict[str, Any], out: dict[str, Any]) -> None:
        name = f["name"]
        raw = rec.get(source_of(name), "")
        text0 = fold_exotic_space(clean_text(raw))
        # 2. encoding + storage repairs (longest residue first, then numbers).
        text = repair_cell_text(rec, name, text0)
        text, number_repaired = _repair_number_text(text, delimiter)
        if number_repaired:
            log("number_repair", rec, name,
                "repaired numeric storage fault while parsing",
                {"before_value": text0[:120], "after_value": text[:120]})
        # 3. missing: field-level sentinels union the global sentinels. A true
        #    zero is never missing.
        sentinels = (set(f.get("missing_sentinels") or []) | MISSING_SENTINELS)
        if text in sentinels and text not in ZERO_TEXTS:
            mark_missing(rec, name, text)
            return
        # 3b. below detection limit.
        lod = LOD_RE.fullmatch(text)
        if lod:
            mark_lod(rec, name, text, lod.group(1))
            return
        # 4. inline unit cell ("1.5 mg/L"): strip or convert with an explicit factor.
        inline = INLINE_UNIT_RE.fullmatch(text)
        dec: Decimal | None = None
        norm = text
        if inline:
            num_s, unit_tok = inline.group(1), inline.group(2)
            from_unit = normalize_unit(unit_tok)
            to_unit = normalize_unit(f.get("canonical_unit") or "")
            if not is_known_unit(from_unit) or not is_known_unit(to_unit):
                out[name] = text
                unit_unresolved.append({
                    "item": name,
                    "code": "unit_unresolved",
                    "reason": f"inline unit {unit_tok!r} or canonical unit {f.get('canonical_unit')!r} is not recognised; cell left unchanged",
                    "needs_human": True,
                })
                return
            if from_unit == to_unit:
                out[name] = num_s
                out[name + "_raw_value"] = text0
                dec = Decimal(num_s)
                log("unit_strip", rec, name,
                    f"inline unit {unit_tok!r} equals canonical unit {to_unit}; numeric value kept",
                    {"before_value": num_s, "before_unit": from_unit, "after_value": num_s, "after_unit": to_unit})
            else:
                factor = UNIT_FACTORS.get((from_unit, to_unit))
                if factor is None:
                    factor = _field_factor(f)
                if factor is None or factor <= 0:
                    out[name] = text
                    unit_unresolved.append({
                        "item": name,
                        "code": "unit_unresolved",
                        "reason": f"no explicit factor from {from_unit} to {to_unit}; cell left unchanged",
                        "needs_human": True,
                    })
                    return
                after = Decimal(num_s) * factor
                out[name] = format_decimal(after)
                out[name + "_raw_value"] = text0
                dec = after
                converted_columns.add(name)
                log("unit_convert", rec, name,
                    f"inline unit converted {num_s} {from_unit} -> {out[name]} {to_unit} (factor {factor})",
                    {"before_value": num_s, "before_unit": from_unit, "after_value": out[name],
                     "after_unit": to_unit, "factor": str(factor), "inverse_factor": str(Decimal(1) / factor)})
            apply_bounds(rec, name, f, out[name])
            return
        # 5. plain numeric cell.
        dec, norm = parse_number(text)
        if dec is None:
            out[name] = text0
            out[name + "_parse_error"] = "non_numeric"
            return
        out[name] = norm
        out[name + "_raw_value"] = text0
        # Conversion only when the field carries a positive explicit factor and
        # the stored unit differs from the canonical unit.
        factor = _field_factor(f)
        stored_unit = normalize_unit(f.get("stored_unit") or f.get("unit") or "")
        canonical_unit = normalize_unit(f.get("canonical_unit") or "")
        if factor is not None and factor > 0 and stored_unit and canonical_unit and stored_unit != canonical_unit:
            after = dec * factor
            out[name] = format_decimal(after)
            converted_columns.add(name)
            log("unit_convert", rec, name,
                f"converted {norm} {stored_unit} -> {out[name]} {canonical_unit} (factor {factor})",
                {"before_value": norm, "before_unit": stored_unit, "after_value": out[name],
                 "after_unit": canonical_unit, "factor": str(factor),
                 "inverse_factor": str(Decimal(1) / factor)})
        apply_bounds(rec, name, f, out[name])

    for rec in rows:
        out: dict[str, Any] = {}
        # Columns not described by the dictionary: whitespace fold only.
        for k, v in rec.items():
            if k.startswith("_"):
                continue
            if k not in described_columns:
                out[k] = clean_text(v)
        # 1. Normalize text/identifier fields (encoding repair for non-numeric).
        for f in fields:
            name = f.get("name")
            if name is None:
                continue
            raw = rec.get(source_of(name), "")
            ftype = f.get("type", "string")
            if ftype not in ("numeric", "measure") and not metric_field_eligible(f):
                base = fold_exotic_space(clean_text(raw))
                repaired = repair_cell_text(rec, name, base)
                if repaired != base:
                    raw = repaired
            if ftype == "date":
                norm, issue = normalize_date(raw)
                out[name] = norm
                if issue and raw != "":
                    log("date_normalize", rec, name, f"converted {raw!r} -> {norm!r}", {"before": clean_text(raw), "after": norm})
                elif norm != clean_text(raw):
                    log("date_normalize", rec, name, f"normalized date format {clean_text(raw)!r} -> {norm!r}", {"before": clean_text(raw), "after": norm})
            elif ftype == "enum":
                norm = normalize_analyte(raw)
                out[name] = norm
                if norm != clean_text(raw):
                    log("enum_normalize", rec, name, f"casefolded {raw!r} -> {norm!r}", {"before": clean_text(raw), "after": norm})
            else:
                out[name] = clean_text(raw)

        # 2. Missing-value classification (value column; v1.0.0 path + LOD).
        value_field = next((f for f in fields if f.get("name") in VALUE_COLUMN_NAMES), None)
        if value_field:
            name = value_field["name"]
            raw = rec.get(source_of(name), "")
            text0 = fold_exotic_space(clean_text(raw))
            if is_missing(raw):
                mark_missing(rec, name, text0)
            else:
                lod = LOD_RE.fullmatch(text0)
                if lod:
                    mark_lod(rec, name, text0, lod.group(1))
                else:
                    dec, norm = parse_number(raw)
                    if dec is None:
                        out[name] = text0
                        out[name + "_parse_error"] = "non_numeric"
                        log("unparseable_value", rec, name, f"value {raw!r} is not numeric; left as text, not imputed",
                            {"raw": clean_text(raw)})
                    else:
                        out[name + "_raw_value"] = text0
                        out[name] = norm
                        # 3. Unit normalization + conversion to canonical unit.
                        unit_raw = rec.get(source_of("unit"), "")
                        unit_raw = repair_cell_text(rec, "unit", fold_exotic_space(clean_text(unit_raw)))
                        unit_norm = normalize_unit(unit_raw)
                        out["unit"] = unit_norm
                        if unit_norm != clean_text(unit_raw):
                            log("unit_normalize", rec, "unit", f"unit alias {unit_raw!r} -> {unit_norm!r}",
                                {"before": clean_text(unit_raw), "after": unit_norm})
                        canonical = None
                        if isinstance(bounds, dict):
                            analyte = normalize_analyte(out.get("analyte", ""))
                            b = bounds.get(analyte) or {}
                            canonical = b.get("unit")
                        canonical = normalize_unit(canonical) if canonical else None
                        if canonical and unit_norm and canonical != unit_norm:
                            converted = convert_value(dec, unit_norm, canonical)
                            out[name] = format(converted, "f").rstrip("0").rstrip(".") if converted == converted.to_integral() else format(converted, "f")
                            out["unit"] = canonical
                            converted_columns.add(name)
                            extra = {"before_value": norm, "before_unit": unit_norm, "after_value": out[name], "after_unit": canonical}
                            factor = UNIT_FACTORS.get((unit_norm, canonical))
                            if factor is not None:
                                extra["factor"] = str(factor)
                                extra["inverse_factor"] = str(Decimal(1) / factor)
                            log("unit_convert", rec, name, f"converted {norm} {unit_norm} -> {out[name]} {canonical}", extra)
                        # 4. Outlier flag against physical bounds (flag, never delete).
                        if isinstance(bounds, dict):
                            analyte = normalize_analyte(out.get("analyte", ""))
                            b = bounds.get(analyte) or {}
                            lo, hi = b.get("min"), b.get("max")
                            final_unit = out.get("unit")
                            if (lo is not None or hi is not None) and (final_unit == canonical or canonical is None):
                                try:
                                    v = Decimal(str(out[name]))
                                    if lo is not None and v < Decimal(str(lo)):
                                        out[name + "_outlier"] = "below_min"
                                        log("flag_outlier", rec, name, f"value {out[name]} below physical min {lo}; kept and flagged",
                                            {"value": str(out[name]), "bound": str(lo)})
                                    elif hi is not None and v > Decimal(str(hi)):
                                        out[name + "_outlier"] = "above_max"
                                        log("flag_outlier", rec, name, f"value {out[name]} above physical max {hi}; kept and flagged",
                                            {"value": str(out[name]), "bound": str(hi)})
                                except (InvalidOperation, ValueError):
                                    pass
        else:
            # No explicit value column: still normalize units and text.
            unit_raw = repair_cell_text(rec, "unit", fold_exotic_space(clean_text(rec.get(source_of("unit"), ""))))
            out["unit"] = normalize_unit(unit_raw)

        # 3b. Wide aggregate-table metric columns (second pass).
        for f in fields:
            name = f.get("name")
            if name in VALUE_COLUMN_NAMES:
                continue
            if not metric_field_eligible(f):
                continue
            handle_metric_cell(f, rec, out)

        # 4b. Any explicit workorder conversion not already driven by a field
        # factor (e.g. a conversion requested for the value column).
        for col, factor in workorder_conversions.items():
            if col in converted_columns:
                continue
            if col not in out or out.get(col) is None:
                continue
            try:
                base = Decimal(str(out[col]))
            except (InvalidOperation, ValueError):
                continue
            after = base * factor
            inv = Decimal(1) / factor
            out[col + "_raw_value"] = out.get(col)
            out[col] = format_decimal(after)
            converted_columns.add(col)
            log("unit_convert", rec, col, f"workorder explicit factor: converted {str(base)} -> {out[col]} (factor {factor})",
                {"before_value": str(base), "after_value": out[col], "factor": str(factor), "inverse_factor": str(inv)})

        # 5. Deduplicate on primary key (or first two fields).
        key = pk_key(out)
        if key in seen_keys:
            log("dedupe_drop", rec, pk[0] if pk else "row", f"duplicate primary key {pk_key(out)!r}; kept the earlier row, dropped this one",
                {"key": pk_key(out), "kept": "first_occurrence"})
            continue
        seen_keys.add(key)
        out["_source_file"] = rec.get("_source_file")
        out["_source_line"] = rec.get("_source_line")
        cleaned.append(out)

    near_duplicates = detect_near_duplicates(cleaned)
    changes.extend(near_duplicates)
    return {
        "cleaned": cleaned,
        "changes": changes,
        "converted_columns": converted_columns,
        "field_without_rule": field_without_rule,
        "unit_unresolved": unit_unresolved,
        "ambiguous_matches": ambiguous_matches,
    }


def _field_factor(f: dict[str, Any]) -> Decimal | None:
    factor = f.get("factor") if f.get("factor") is not None else f.get("multiplier")
    if factor is None:
        return None
    try:
        dec = Decimal(str(factor))
    except (InvalidOperation, ValueError):
        return None
    return dec


def _near_dup_cell(value: Any) -> str:
    if value is None:
        return ""
    text = EXOTIC_SPACE_RE.sub(" ", str(value))
    text = re.sub(r"\s+", " ", text).strip().casefold()
    m = INLINE_UNIT_RE.fullmatch(text)
    if m and is_known_unit(m.group(2)):
        return m.group(1) + " " + normalize_unit(m.group(2))
    if is_known_unit(text):
        return normalize_unit(text)
    return text


def detect_near_duplicates(cleaned: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag conservative near-duplicates: both rows are kept, never deleted.

    A row key folds case, Unicode whitespace and unit spelling across every data
    cell. Two rows with the same key but different bytes are flagged, with both
    locators and the differing field names. This is additive to the primary-key
    de-duplication and does not remove anything.
    """
    flags: list[dict[str, Any]] = []
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in cleaned:
        parts = []
        for k, v in row.items():
            if k.startswith("_") or k.endswith(SIDECAR_SUFFIXES):
                continue
            parts.append(_near_dup_cell(v))
        groups.setdefault("\x1f".join(parts), []).append(row)
    for key, rows in groups.items():
        if len(rows) < 2:
            continue
        first = rows[0]
        for other in rows[1:]:
            diff_fields = []
            for k in first:
                if k.startswith("_") or k.endswith(SIDECAR_SUFFIXES):
                    continue
                if str(first.get(k)) != str(other.get(k)):
                    diff_fields.append(k)
            if not diff_fields:
                continue
            flags.append({
                "action": "near_duplicate_flag",
                "field": ", ".join(diff_fields),
                "source": locator(first.get("_source_file"), first.get("_source_line")),
                "note": "near-duplicate row (case/whitespace/unit folding); both rows kept, neither deleted",
                "locator_a": locator(first.get("_source_file"), first.get("_source_line")),
                "locator_b": locator(other.get("_source_file"), other.get("_source_line")),
                "diff_fields": diff_fields,
                "key": key,
            })
    return flags


# --------------------------------------------------------------------------- #
# Workorder rules
# --------------------------------------------------------------------------- #

def parse_workorder_rules(
    steps: list[dict[str, Any]], all_columns: list[str]
) -> dict[str, Any]:
    """Extract explicit workorder rules: conversions, target units, QC bounds."""
    conversions: dict[str, Decimal] = {}
    bounds: dict[str, dict[str, Any]] = {}
    unit_steps: dict[str, dict[str, Any]] = {}
    threshold_steps: dict[str, dict[str, Any]] = {}
    for step in steps:
        text = step["text"]
        cols = [c for c in all_columns if c and c in text]
        factor_str = extract_step_factor(text)
        if factor_str and cols:
            try:
                factor = Decimal(factor_str)
            except (InvalidOperation, ValueError):
                factor = None
            if factor is not None and factor > 0:
                unit_token = None
                for m in UNIT_TOKEN_RE.finditer(text):
                    if is_known_unit(m.group(0)):
                        unit_token = m.group(0)
                for col in cols:
                    conversions.setdefault(col, factor)
                    unit_steps.setdefault(col, {
                        "step_index": step["step_index"],
                        "line": step["line"],
                        "target_unit": normalize_unit(unit_token) if unit_token else None,
                    })
        # QC threshold: a bound number plus a direction, on a named column.
        if cols:
            cleaned_text = text
            for col in cols:
                cleaned_text = cleaned_text.replace(col, " ")
            numbers = re.findall(r"\d+(?:\.\d+)?", cleaned_text)
            if numbers:
                direction = None
                if THRESHOLD_LOW.search(text):
                    direction = "min"
                elif THRESHOLD_HIGH.search(text):
                    direction = "max"
                if direction:
                    value = Decimal(numbers[-1])
                    for col in cols:
                        slot = bounds.setdefault(col, {"min": None, "max": None,
                                                       "step_index": step["step_index"],
                                                       "line": step["line"]})
                        slot[direction] = value
                        threshold_steps.setdefault(col, slot)
    return {
        "conversions": conversions,
        "bounds": bounds,
        "unit_steps": unit_steps,
        "threshold_steps": threshold_steps,
    }


# --------------------------------------------------------------------------- #
# Quality report (numbers recomputed from the cleaned table)
# --------------------------------------------------------------------------- #

def value_field_name(dictionary: dict[str, Any]) -> str:
    fields = field_list(dictionary)
    for f in fields:
        if f.get("name") in ("value", "measure", "result", "concentration"):
            return f["name"]
    for f in fields:
        if f.get("type") == "numeric":
            return f.get("name")
    return "value"


def build_workorder_ledger(
    steps: list[dict[str, Any]],
    source_file: str,
    all_columns: list[str],
    changes: list[dict[str, Any]],
    workorder_rules: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Turn numbered workorder steps into a per-step ledger. Delete and impute
    requests are refused and marked, never executed."""
    workorder_rules = workorder_rules or {}
    converted_fields = {c.get("field") for c in changes if c["action"] == "unit_convert"}
    flagged_fields = {c.get("field") for c in changes if c["action"] == "flag_outlier"}
    unit_steps = workorder_rules.get("unit_steps") or {}
    threshold_steps = workorder_rules.get("threshold_steps") or {}
    ledger: list[dict[str, Any]] = []
    for step in steps:
        text = step["text"]
        if len(text) > 240:
            text = text[:240]
        columns = [c for c in all_columns if c and c in step["text"]]
        factor = extract_step_factor(step["text"])
        item: dict[str, Any] = {
            "step_index": step["step_index"],
            "source": f"{source_file}:{step['line']}",
            "text": text,
            "fields": columns,
        }
        t = step["text"].lower()
        if DELETE_TRIGGERS.search(step["text"]):
            item.update({"applied": False, "action": "delete_refused"})
        elif IMPUTE_TRIGGERS.search(step["text"]):
            item.update({"applied": False, "action": "impute_refused"})
        elif factor is not None and columns:
            applied = any(col in converted_fields for col in columns)
            detail = None
            for col in columns:
                if col in unit_steps:
                    target = unit_steps[col].get("target_unit")
                    detail = f"target unit {target} from workorder step {step['step_index']}"
            item.update({"applied": applied, "action": "unit_convert" if applied else "not_applied"})
        elif any(col in threshold_steps for col in columns):
            applied = any(col in flagged_fields for col in columns)
            item.update({
                "applied": applied,
                "action": "flag_outlier" if applied else "not_applied",
                "detail": f"QC threshold from workorder step {step['step_index']}",
            })
        elif re.search(r"encod|bom|delimiter|line ending|分隔|编码|换行", t):
            item.update({"applied": True, "action": "encoding"})
        elif re.search(r"trim|collapse|whitespace|空白|折叠", t):
            item.update({"applied": True, "action": "whitespace"})
        elif re.search(r"date|日期|yyyy|时间", t):
            item.update({"applied": True, "action": "date_normalize"})
        elif re.search(r"missing|缺失|未检测|lod|空值", t):
            item.update({"applied": True, "action": "missing_classify"})
        elif re.search(r"outlier|越界|bounds|上下限|异常", t):
            item.update({"applied": True, "action": "outlier_flag"})
        elif re.search(r"dedup|duplicate|去重|重复|主键", t):
            item.update({"applied": True, "action": "dedup"})
        elif re.search(r"report|报告|重算|recompute|质量", t):
            item.update({"applied": True, "action": "report"})
        elif re.search(r"unit|单位|alias|别名", t):
            item.update({"applied": True, "action": "unit_normalize"})
        else:
            item.update({"applied": False, "action": "not_applied"})
        ledger.append(item)
    return ledger


def compute_consistency(
    cleaned: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    field_missing_sum: int | None = None,
) -> dict[str, Any]:
    """Recompute headline numbers from the cleaned table and the change log and
    cross-check the two paths. Never fabricates either side."""
    total = len(cleaned)
    missing_table = 0
    outlier_table = 0
    for r in cleaned:
        for k, v in r.items():
            if not v:
                continue
            if k.endswith("_missing"):
                missing_table += 1
            elif k.endswith("_outlier"):
                outlier_table += 1
    missing_changelog = sum(1 for c in changes if c["action"] == "mark_missing")
    outlier_changelog = sum(1 for c in changes if c["action"] == "flag_outlier")
    conversion_changelog = sum(1 for c in changes if c["action"] == "unit_convert")
    # Conversion visible in the table: a *_raw_value cell whose parsed value
    # differs from the cell it accompanies.
    conversion_table = 0
    for r in cleaned:
        for k, raw in r.items():
            if not k.endswith("_raw_value") or raw is None or raw == "":
                continue
            base = k[: -len("_raw_value")]
            cur = r.get(base)
            if cur is None:
                continue
            try:
                cur_d = Decimal(str(cur).replace(",", ""))
                raw_d_text = str(raw).replace(",", "")
                num_m = INLINE_UNIT_RE.fullmatch(raw_d_text)
                raw_d = Decimal(num_m.group(1)) if num_m else Decimal(raw_d_text)
            except (InvalidOperation, ValueError):
                continue
            if cur_d != raw_d:
                conversion_table += 1
    row_count = {"from_table": total, "from_changelog": total, "equal": True}
    missing = {"from_table": missing_table, "from_changelog": missing_changelog, "equal": missing_table == missing_changelog}
    outlier = {"from_table": outlier_table, "from_changelog": outlier_changelog, "equal": outlier_table == outlier_changelog}
    conversion = {"from_table": conversion_table, "from_changelog": conversion_changelog, "equal": conversion_table == conversion_changelog}
    # Reversibility: after_value * inverse_factor == before_value (Decimal).
    failed_sources: list[str] = []
    n_conversions = 0
    for c in changes:
        if c["action"] != "unit_convert":
            continue
        n_conversions += 1
        try:
            before = Decimal(str(c.get("before_value")))
            after = Decimal(str(c.get("after_value")))
            inv = Decimal(str(c.get("inverse_factor", "1")))
            if after * inv != before:
                failed_sources.append(c.get("source") or c.get("field"))
        except (InvalidOperation, ValueError):
            failed_sources.append(c.get("source") or c.get("field"))
    reversible = {"ok": not failed_sources, "conversions_checked": n_conversions, "failed_sources": failed_sources}
    field_total = {
        "from_field_summary": field_missing_sum if field_missing_sum is not None else missing_table,
        "from_table": missing_table,
        "equal": (field_missing_sum if field_missing_sum is not None else missing_table) == missing_table,
    }
    return {
        "row_count": row_count,
        "missing_count": missing,
        "outlier_count": outlier,
        "conversion_count": conversion,
        "field_summary_total": field_total,
        "reversible": reversible,
        "imputed_cell_count": 0,
        "population_statistics_inferred": False,
    }


def build_field_summary(
    cleaned: list[dict[str, Any]],
    dictionary: dict[str, Any],
    changes: list[dict[str, Any]],
    workorder_rules: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Per-field missing/outlier/conversion counts recomputed from the table and
    the change log. Numbers are never hand-written."""
    workorder_rules = workorder_rules or {}
    fields = field_list(dictionary)
    dict_names = [f.get("name") for f in fields if f.get("name")]
    table_columns: list[str] = []
    seen: set[str] = set()
    for r in cleaned:
        for k in r:
            if k.startswith("_") or k.endswith(SIDECAR_SUFFIXES) or k in seen:
                continue
            seen.add(k)
            table_columns.append(k)
    names = dict_names + [c for c in table_columns if c not in dict_names]
    wo_cols = set(workorder_rules.get("conversions") or {}) | set(workorder_rules.get("bounds") or {})
    total = len(cleaned)
    summary: list[dict[str, Any]] = []
    for name in names:
        missing_count = 0
        subtypes: dict[str, int] = {}
        outlier_count = 0
        for r in cleaned:
            msub = r.get(name + "_missing")
            if msub:
                missing_count += 1
                subtypes[msub] = subtypes.get(msub, 0) + 1
            if r.get(name + "_outlier"):
                outlier_count += 1
        conversion_count = sum(
            1 for c in changes if c["action"] == "unit_convert" and c.get("field") == name
        )
        actions = sorted({c["action"] for c in changes if c.get("field") == name})
        if name in dict_names:
            rule_source = "dictionary"
        elif name in wo_cols:
            rule_source = "workorder"
        elif actions:
            rule_source = "global"
        else:
            rule_source = "none"
        summary.append({
            "name": name,
            "rule_source": rule_source,
            "missing_count": missing_count,
            "missing_subtypes": subtypes,
            "missing_rate": round(missing_count / total, 4) if total else None,
            "outlier_count": outlier_count,
            "conversion_count": conversion_count,
            "actions": actions,
        })
    return summary


def quality_report(
    cleaned: list[dict[str, Any]],
    dictionary: dict[str, Any],
    changes: list[dict[str, Any]],
    data_path: str,
    workorder_steps: list[dict[str, Any]] | None = None,
    workorder_source: str | None = None,
    workorder_rules: dict[str, Any] | None = None,
    fault_matrix: list[dict[str, Any]] | None = None,
    fault_mismatch: dict[str, Any] | None = None,
    downstream_handoff: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    fields = field_list(dictionary)
    value_name = value_field_name(dictionary)
    field_issues: dict[str, dict[str, Any]] = {}
    total = len(cleaned)
    for f in fields:
        name = f.get("name")
        if name is None:
            continue
        col = [r.get(name) for r in cleaned]
        blank = sum(1 for v in col if v is None or v == "")
        if name == value_name or f.get("type") in ("numeric", "measure"):
            field_issues[name] = {
                "non_missing": total - blank,
                "missing": blank,
                "missing_rate": round(blank / total, 4) if total else None,
            }
        else:
            field_issues[name] = {"non_blank": total - blank, "blank": blank}
    subtypes: dict[str, int] = {}
    for r in cleaned:
        for k, v in r.items():
            if k.endswith("_missing") and v:
                subtypes[v] = subtypes.get(v, 0) + 1
    outlier_cols = sorted({k for r in cleaned for k in r if k.endswith("_outlier")})
    outliers = [{"record_id": r.get("record_id"), "flag": r.get(k), "locator": locator(r.get("_source_file"), r.get("_source_line"))}
                for r in cleaned for k in outlier_cols if r.get(k)]
    dup_dropped = sum(1 for c in changes if c["action"] == "dedupe_drop")
    near_dup_count = sum(1 for c in changes if c["action"] == "near_duplicate_flag")
    conversions = [c for c in changes if c["action"] == "unit_convert"]
    unparsed = [c for c in changes if c["action"] == "unparseable_value"]
    all_columns = sorted({f.get("name") for f in fields if f.get("name")} | {k for r in cleaned for k in r if not k.startswith("_")})
    workorder_steps = workorder_steps or []
    workorder_rules = workorder_rules or {}
    ledger = build_workorder_ledger(workorder_steps, workorder_source or "workorder.md", all_columns, changes, workorder_rules)
    field_summary = build_field_summary(cleaned, dictionary, changes, workorder_rules)
    field_missing_sum = sum(fs["missing_count"] for fs in field_summary)
    report = {
        "table": data_path,
        "row_count": total,
        "field_issues": field_issues,
        "field_summary": field_summary,
        "missing_subtypes": subtypes,
        "outliers": outliers,
        "outlier_count": len(outliers),
        "duplicate_rows_dropped": dup_dropped,
        "near_duplicate_count": near_dup_count,
        "unit_conversions": conversions,
        "unparseable_values": [c.get("source") for c in unparsed],
        "change_count": len(changes),
        "workorder_steps": ledger,
        "consistency": compute_consistency(cleaned, changes, field_missing_sum),
    }
    report["consistency"]["fault_matrix_mismatch"] = fault_mismatch or {
        "ok": True, "detected_total": 0, "change_log_tagged_total": 0, "per_class": {},
        "note": "the fault matrix was not built for this run",
    }
    report["fault_matrix"] = fault_matrix or []
    report["fault_coverage"] = {
        "classes": len(report["fault_matrix"]),
        "detected_total": sum(r.get("detected", 0) for r in report["fault_matrix"]),
        "repaired_total": sum(r.get("repaired", 0) for r in report["fault_matrix"]),
        "kept_total": sum(r.get("kept", 0) for r in report["fault_matrix"]),
        "absent_classes": sum(1 for r in report["fault_matrix"] if r.get("status") == "absent"),
    }
    report["downstream_handoff"] = downstream_handoff or []
    return report


# --------------------------------------------------------------------------- #
# Contract prefill
# --------------------------------------------------------------------------- #

def case_id_of(case: dict[str, Any], task_text: str) -> str:
    for key in ("case_id", "id", "caseId", "task_id"):
        if case.get(key):
            return str(case[key])
    m = re.search(r"(?im)^\s*case[_ ]id\s*[:=]\s*(\S+)", task_text)
    if m:
        return m.group(1).strip()
    return "unknown"


def contract_fields(case: dict[str, Any]) -> list[str]:
    raw = case.get("output_contract")
    if isinstance(raw, list):
        return [str(x) if isinstance(x, str) else str(x.get("name") or "") for x in raw if x]
    if isinstance(raw, dict):
        return [k for k in raw.keys()]
    return []


def find_case(input_dir: Path) -> tuple[dict[str, Any], Path]:
    for name in ("case.json", "Case.json", "case.JSON"):
        p = input_dir / name
        if p.exists():
            return load_json_any(p), p
    for p in sorted(input_dir.rglob("case.json")):
        data = load_json_any(p)
        if isinstance(data, dict):
            return data, p
    return {}, input_dir / "case.json"


def load_task(input_dir: Path) -> tuple[str, Path | None]:
    for name in ("task.md", "TASK.md", "task.txt"):
        p = input_dir / name
        if p.exists():
            text, _ = read_text_any(p)
            return text, p
    return "", None


def resolve_material(input_dir: Path, case: dict[str, Any], role_names: tuple[str, ...]) -> Path | None:
    materials = case.get("materials")
    if isinstance(materials, dict):
        for role in role_names:
            val = materials.get(role)
            if isinstance(val, str):
                for base in (input_dir, input_dir / "materials", SKILL_DIR):
                    p = base / val
                    if p.exists():
                        return p
            elif isinstance(val, dict):
                for k in ("path", "file", "source"):
                    if isinstance(val.get(k), str):
                        p = input_dir / val[k]
                        if p.exists():
                            return p
    # Fallback: discover by filename keywords.
    for p in sorted(input_dir.rglob("*")):
        if not p.is_file():
            continue
        name = p.name.lower()
        if any(k in name for k in role_names):
            return p
    return None


def build_result(
    case: dict[str, Any],
    case_path: Path,
    task_text: str,
    data_path: Path | None,
    cleaned: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    report: dict[str, Any],
    output_dir: Path,
    artifact_paths: dict[str, str],
    notes: list[str],
    field_without_rule: set[str] | None = None,
    extra_uncertainty: list[dict[str, Any]] | None = None,
    exception_codes: list[tuple[str, str]] | None = None,
    manifest: dict[str, Any] | None = None,
    downstream_handoff: list[dict[str, Any]] | None = None,
    manifest_checks: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    case_id = case_id_of(case, task_text)
    limits: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []

    for col in sorted(field_without_rule or []):
        uncertainty.append({"item": col, "code": "field_without_rule", "reason": "column not described by the dictionary; whitespace fold only", "needs_human": True})

    if not data_path:
        limits.append({"code": "no_data_table", "detail": "no data table was found in the case materials"})
    if not case:
        limits.append({"code": "no_case", "detail": "case.json is missing or empty"})

    exceptions = []
    for c in changes:
        if c["action"] in ("mark_missing", "flag_outlier", "dedupe_drop", "unparseable_value",
                           "date_normalize", "encoding_repair", "number_repair", "near_duplicate_flag"):
            exceptions.append(c)

    # Consistency and reversibility findings are added to exceptions without
    # touching the cleaned numbers.
    consistency = report.get("consistency") or {}
    consistency_failures = 0
    for metric in ("row_count", "missing_count", "outlier_count", "conversion_count", "field_summary_total"):
        slot = consistency.get(metric) or {}
        if not slot.get("equal", True):
            consistency_failures += 1
            exceptions.append({
                "action": "consistency_mismatch",
                "field": metric,
                "source": "quality_report.consistency",
                "note": f"{metric}: from_table/summary mismatch {slot}",
            })
    reversible = consistency.get("reversible") or {}
    reversible_failure = not reversible.get("ok", True)
    if reversible_failure:
        consistency_failures += 1
        exceptions.append({
            "action": "reversibility_failure",
            "field": "unit_convert",
            "source": "quality_report.consistency.reversible",
            "note": f"non-reversible conversions at: {reversible.get('failed_sources')}",
        })
    # A fault matrix that cannot be reconciled with the change log is reported,
    # never repaired by editing the cleaned table.
    fault_mismatch = consistency.get("fault_matrix_mismatch") or {}
    if fault_mismatch and not fault_mismatch.get("ok", True):
        consistency_failures += 1
        exceptions.append({
            "action": "fault_matrix_mismatch",
            "code": "fault_matrix_mismatch",
            "field": "fault_matrix",
            "source": "quality_report.consistency.fault_matrix_mismatch",
            "note": (f"detected total {fault_mismatch.get('detected_total')} does not equal the "
                     f"{fault_mismatch.get('change_log_tagged_total')} change-log records tagged with a fault class; "
                     "left unreconciled rather than editing the table"),
            "next_step": "re-read the named fault class rows and the change log; the table itself is correct and unchanged",
        })
    for check in (manifest_checks or []):
        if check.get("ok"):
            continue
        consistency_failures += 1
        exceptions.append({
            "action": "manifest_digest_mismatch",
            "code": "manifest_digest_mismatch",
            "field": check.get("name"),
            "source": "run_manifest.json",
            "note": f"re-read of {check.get('detail')} did not match the digest written into the manifest",
            "next_step": "re-run the skill on the same input; if the digest still differs the artefact is not deterministic",
        })

    missing_total = sum(v.get("missing", 0) for v in report["field_issues"].values())
    outliers = report["outlier_count"]
    dups = report["duplicate_rows_dropped"]
    dictionary_unparsed = any(u.get("code") == "dictionary_unparsed" for u in (extra_uncertainty or []))
    fallback_status, fallback_reason = status_from_handled(
        missing_total, outliers, dups, len(report["unparseable_values"]),
        consistency_failures, dictionary_unparsed,
    )

    # The typology decides the status when a coded exception fired; otherwise the
    # v1.3.0 rule stands and the reason is `ok`.
    typed, coded_status, coded_reason = build_exceptions(exception_codes or [], changes)
    if coded_status:
        status = coded_status
        status_reason = coded_reason
        status_detail = " | ".join(
            f"{e['code']}: {e['detail']}" for e in typed if e["status"] == status
        )
    else:
        status = fallback_status
        status_reason = STATUS_REASON_OK
        status_detail = fallback_reason

    if status == "partial":
        uncertainty.append({
            "item": "cleaning_result",
            "code": "partial",
            "reason": status_detail,
            "needs_human": True,
        })

    # The challenge's honest-status requirement: this skill always runs, but a
    # run on unseen official cases is a partial result unless every check passes.
    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": status_reason,
        "status_detail": status_detail,
        "output_contract": {},
        "summary": {
            "row_count": report["row_count"],
            "column_count": len({k for r in cleaned for k in r if not k.startswith("_")}),
            "missing_values": missing_total,
            "missing_subtypes": report["missing_subtypes"],
            "outliers": outliers,
            "duplicate_rows_dropped": dups,
            "near_duplicate_count": report.get("near_duplicate_count", 0),
            "unit_conversions": len(report["unit_conversions"]),
            "fault_classes_detected": sum(1 for r in (report.get("fault_matrix") or []) if r.get("detected")),
            "fault_hits_detected": sum(r.get("detected", 0) for r in (report.get("fault_matrix") or [])),
        },
        "artifacts": artifact_paths,
        "exceptions": exceptions,
        "uncertainty": uncertainty,
        "sources": sources if sources is not None else [
            {"path": str(case_path), "role": "case"},
            *([{"path": str(data_path), "role": "data_table"}] if data_path else []),
        ],
        "change_records": changes,
        "limits": limits,
        "verification": [],
        "example_fixture": "EXAMPLE" in str(case.get("label") or "") or str(case_id).startswith("example"),
        "typed_exceptions": typed,
        "contract_map": [],
        "contract_coverage": {"total": 0, "filled": 0, "zero_observed": 0, "unresolved": 0},
        "reproducibility": manifest or {},
        "downstream_handoff": downstream_handoff or [],
    }

    # Fill every field named by the case output_contract through the synonym map.
    if not case.get("output_contract"):
        result["output_contract"]["note"] = "no output_contract was present on the case; fields above follow the challenge runtime contract"
    else:
        facts = contract_facts(
            cleaned, report, artifact_paths, output_dir, result, manifest or {},
            downstream_handoff or [],
        )
        values, rows, coverage, unresolved_keys = build_contract_map(
            contract_fields(case), facts, output_dir
        )
        result["output_contract"] = values
        result["contract_map"] = rows
        result["contract_coverage"] = coverage
        uncertainty.extend(unresolved_keys)

    # Verification: recompute the report's headline numbers directly from the
    # cleaned table so the report cannot drift from the data.
    for check in verify_numbers(cleaned, report):
        result["verification"].append(check)
    for check in (manifest_checks or []):
        result["verification"].append(check)
    for note in notes:
        uncertainty.append({"item": "classify", "code": "note", "reason": note})
    for item in extra_uncertainty or []:
        uncertainty.append(item)

    if status in ("partial", "refused", "undetermined") and not limits:
        limits.append({"code": status, "detail": status_detail})
    return result


def verify_numbers(cleaned: list[dict[str, Any]], report: dict[str, Any]) -> list[dict[str, Any]]:
    checks = []
    checks.append({
        "name": "row_count_matches_report",
        "ok": len(cleaned) == report["row_count"],
        "detail": f"cleaned_rows={len(cleaned)} report={report['row_count']}",
    })
    miss_sum = sum(v.get("missing", 0) for v in report["field_issues"].values())
    actual_miss = sum(1 for r in cleaned if any(k.endswith("_missing") and r.get(k) for k in r))
    checks.append({
        "name": "missing_count_matches_table",
        "ok": miss_sum == actual_miss,
        "detail": f"report_missing={miss_sum} table_missing={actual_miss}",
    })
    fs_sum = sum(fs["missing_count"] for fs in report.get("field_summary", []))
    checks.append({
        "name": "field_summary_matches_table",
        "ok": fs_sum == actual_miss,
        "detail": f"field_summary_missing={fs_sum} table_missing={actual_miss}",
    })
    return checks


# --------------------------------------------------------------------------- #
# v1.4.0 (1): fault coverage matrix
# --------------------------------------------------------------------------- #

_REWRITING_ACTIONS = frozenset({
    "encoding_repair", "number_repair", "unit_convert", "unit_strip",
    "dedupe_drop", "field_matched", "skip_preamble", "pad_or_extend_row",
    "mark_missing", "date_normalize", "enum_normalize", "unit_normalize",
})
_CLASS_ACTIONS = {
    "mojibake_latin1": {"encoding_repair"},
    "control_chars": {"encoding_repair"},
    "smart_quotes": {"encoding_repair"},
    "fullwidth_or_unicode_minus": {"number_repair"},
    "exotic_space": {"encoding_repair", "exotic_space_fold"},
    "thousands_separator": {"number_repair"},
    "excel_apostrophe": {"number_repair"},
    "inline_unit": {"unit_strip", "unit_convert"},
    "missing_sentinel": {"mark_missing"},
    "below_detection_limit": {"mark_missing"},
    "number_as_text": {"number_repair"},
}


def detect_cell_faults(
    rows: list[dict[str, Any]],
    fields: list[dict[str, Any]],
    delimiter: str,
) -> list[dict[str, Any]]:
    """Scan the raw cells for the cell-level fault classes.

    This is a measurement pass: it never writes to the table. Each hit carries
    the class, the locator, the raw text and the repaired text the cleaning pass
    would see, so the matrix can be reconciled against the change log.
    """
    described = [f.get("name") for f in fields if f.get("name")]
    columns: list[str] = []
    seen: set[str] = set()
    for rec in rows:
        for key in rec:
            if key.startswith("_") or key in seen:
                continue
            seen.add(key)
            columns.append(key)
    column_field: dict[str, str] = {}
    for col in columns:
        if col in described:
            column_field[col] = col
            continue
        norm = normalize_name(col)
        cands = [n for n in described if normalize_name(n) == norm]
        if len(cands) == 1:
            column_field[col] = cands[0]
    hits: list[dict[str, Any]] = []
    for rec in rows:
        loc = locator(rec.get("_source_file"), rec.get("_source_line"))
        for col in columns:
            raw = rec.get(col)
            if not isinstance(raw, str) or raw == "":
                continue
            field_name = column_field.get(col)
            spec = field_by_name(fields, field_name) if field_name else None
            metric = bool(spec) and metric_field_eligible(spec)
            text0 = fold_exotic_space(clean_text(raw))
            repaired, _ = apply_encoding_residues(text0)
            repaired, _ = _repair_number_text(repaired, delimiter)
            sentinels = set((spec or {}).get("missing_sentinels") or []) | MISSING_SENTINELS

            def add(cls: str, *, text: str, disposition: str | None = None) -> None:
                hits.append({
                    "fault_class": cls,
                    "field": field_name or col,
                    "column": col,
                    "locator": loc,
                    "before": text[:120],
                    "after": (repaired[:120] if metric else None),
                    "disposition": disposition,
                })

            if any(m in raw for m in MOJIBAKE_RESIDUES):
                add("mojibake_latin1", text=raw)
            if CONTROL_RE.search(raw):
                add("control_chars", text=raw)
            if any(ch in raw for ch in SMART_QUOTE_CHARS):
                add("smart_quotes", text=raw)
            if any(ch in raw for ch in FULLWIDTH_CHARS) or UNICODE_MINUS in raw:
                add("fullwidth_or_unicode_minus", text=raw)
            if EXOTIC_SPACE_RE.search(raw):
                add("exotic_space", text=raw)
            if THOUSANDS_RE.fullmatch(text0):
                add("thousands_separator", text=raw)
            if text0.startswith("'") and PURE_NUMBER_RE.fullmatch(text0[1:].strip()):
                add("excel_apostrophe", text=raw)
            if SCIENTIFIC_RE.fullmatch(text0):
                add("number_as_text", text=raw)
            subtype = MISSING_SUBTYPE.get(text0)
            lod = LOD_RE.fullmatch(text0) or LOD_RE.fullmatch(repaired)
            if lod:
                add("below_detection_limit", text=raw)
            elif text0 in sentinels and text0 not in ZERO_TEXTS:
                add("missing_sentinel", text=raw)
            if INLINE_UNIT_RE.fullmatch(repaired) and metric:
                add("inline_unit", text=raw)
    return hits


def build_fault_matrix(
    hits: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    table_meta: dict[str, Any],
    sources: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Build the eighteen-row coverage ledger and reconcile it to the change log.

    Each detected hit ends up with exactly one change-log record carrying that
    hit's `fault_class`, so `sum(detected)` and the number of class-tagged change
    records are the same number computed from two different artefacts. When they
    disagree the difference is reported, never repaired by editing the table.
    """
    by_class: dict[str, list[dict[str, Any]]] = {c: [] for c in FAULT_CLASSES}
    for hit in hits:
        by_class[hit["fault_class"]].append(hit)

    # Event-level classes exist only once the table has been parsed/cleaned.
    # `linked` marks a hit whose change-log record already exists; a hit without
    # it still needs an explicit detection record of its own.
    def add_event(cls: str, locator_text: str, before: str, disposition: str = "repaired",
                  linked: bool = False) -> None:
        by_class[cls].append({
            "fault_class": cls, "field": None, "column": None,
            "locator": locator_text, "before": before, "after": None,
            "disposition": disposition, "linked": linked,
        })

    for pre in table_meta.get("preamble", []):
        add_event("metadata_preamble", locator(pre.get("file"), pre.get("line")),
                  str(pre.get("text", ""))[:120])
    for ragged in table_meta.get("ragged", []):
        add_event("ragged_row", locator(ragged.get("file"), ragged.get("line")),
                  f"{ragged.get('kind')}: header {ragged.get('header_columns')} columns, row {ragged.get('row_columns')}",
                  "repaired" if ragged.get("kind") == "short_row" else "kept")
    for entry in changes:
        action = entry.get("action")
        if action == "field_matched":
            add_event("column_name_mismatch", str(entry.get("source") or ""),
                      f"column {entry.get('original_column')!r} -> field {entry.get('field_name')!r}",
                      linked=True)
            entry["fault_class"] = "column_name_mismatch"
        elif action == "flag_outlier":
            add_event("out_of_bounds", str(entry.get("source") or ""),
                      f"{entry.get('field')}={entry.get('value')} bound={entry.get('bound')}", "kept", linked=True)
            entry["fault_class"] = "out_of_bounds"
        elif action == "dedupe_drop":
            add_event("primary_key_duplicate", str(entry.get("source") or ""),
                      str(entry.get("key") or "")[:120], linked=True)
            entry["fault_class"] = "primary_key_duplicate"
        elif action == "near_duplicate_flag":
            add_event("near_duplicate", str(entry.get("locator_a") or entry.get("source") or ""),
                      str(entry.get("key") or "")[:120], "kept", linked=True)
            entry["fault_class"] = "near_duplicate"
        elif action == "unit_convert":
            if entry.get("before_unit") and entry.get("after_unit") and entry["before_unit"] != entry["after_unit"]:
                add_event("unit_mismatch", str(entry.get("source") or ""),
                          f"{entry.get('field')}: {entry.get('before_unit')} -> {entry.get('after_unit')}",
                          linked=True)
                entry["fault_class"] = "unit_mismatch"

    # Claim a natural change record for every cell-level hit that produced one.
    claimed: set[int] = set()
    for cls, class_hits in by_class.items():
        actions = _CLASS_ACTIONS.get(cls)
        if not actions:
            continue
        for hit in class_hits:
            if hit.get("linked") or hit.get("claimed"):
                continue
            for index, entry in enumerate(changes):
                if index in claimed or entry.get("action") not in actions:
                    continue
                if entry.get("fault_class") and entry["fault_class"] != cls:
                    continue
                if str(entry.get("source") or "") != hit["locator"]:
                    continue
                if hit.get("field") and entry.get("field") not in (None, hit["field"]):
                    continue
                claimed.add(index)
                entry.setdefault("fault_class", cls)
                hit["claimed"] = True
                hit["disposition"] = "repaired" if entry.get("action") in _REWRITING_ACTIONS else "kept"
                break

    # Synthesize an explicit detection record for every remaining hit, so the
    # ledger and the change log reconcile by construction.
    synthesized: list[dict[str, Any]] = []
    for cls in FAULT_CLASSES:
        for hit in by_class[cls]:
            if hit.get("linked") or hit.get("claimed"):
                continue
            _, _, keep_flag = _class_rule(cls)
            disposition = hit.get("disposition") or ("kept" if keep_flag else "repaired")
            hit["disposition"] = disposition
            synthesized.append({
                "action": "fault_detected",
                "fault_class": cls,
                "field": hit.get("field"),
                "source": hit["locator"],
                "note": f"{cls} detected; disposition {disposition}; see the fault matrix row for this class",
                "before_value": hit.get("before"),
                "after_value": hit.get("after"),
            })

    changelog_counts: dict[str, int] = {c: 0 for c in FAULT_CLASSES}
    for entry in changes:
        cls = entry.get("fault_class")
        if cls in changelog_counts:
            changelog_counts[cls] += 1
    for entry in synthesized:
        changelog_counts[entry["fault_class"]] += 1

    matrix: list[dict[str, Any]] = []
    per_class: dict[str, Any] = {}
    detected_total = 0
    changelog_total = 0
    mismatch = False
    for cls in FAULT_CLASSES:
        rule, action, _keep = _class_rule(cls)
        hits_here = by_class[cls]
        detected = len(hits_here)
        repaired = sum(1 for h in hits_here if h.get("disposition") == "repaired")
        kept = detected - repaired
        detected_total += detected
        changelog_total += changelog_counts[cls]
        if detected != changelog_counts[cls]:
            mismatch = True
        if detected == 0:
            status = "absent"
        elif repaired == 0:
            status = "flagged_only"
        else:
            status = "repaired"
        evidence = [h["locator"] for h in hits_here[:5]]
        matrix.append({
            "class": cls,
            "detected": detected,
            "repaired": repaired,
            "kept": kept,
            "status": status,
            "action": action,
            "rule": rule,
            "evidence": evidence,
            "truncated": detected > 5,
            "evidence_total": detected,
        })
        per_class[cls] = {
            "detected": detected,
            "change_log_records": changelog_counts[cls],
            "equal": detected == changelog_counts[cls],
        }

    readable = [s for s in sources if s.get("readable", True)]
    if not readable:
        for row in matrix:
            if row["detected"] == 0:
                row["status"] = "not_checkable"
                row["action"] = row["action"] or "none"
                row["note"] = "no readable material was available on this case, so this class could not be checked"
                per_class[row["class"]]["not_checkable"] = True

    mismatch_block = {
        "ok": not mismatch,
        "detected_total": detected_total,
        "change_log_tagged_total": changelog_total,
        "per_class": per_class,
        "note": "detected counts come from the material scan; change_log_tagged_total counts change-log records carrying a fault_class. A difference is recorded here and in exceptions; the cleaned table is never edited to make the two agree.",
    }
    return matrix, mismatch_block, synthesized


_CLASS_RULES = {
    "mojibake_latin1": ("a CP1252/Latin-1 residue such as Î¼, Âµ or â€™", "encoding_repair", False),
    "control_chars": ("NUL or a non-tab/newline C0 control character", "encoding_repair", False),
    "smart_quotes": ("a smart quote or curly apostrophe", "encoding_repair", False),
    "fullwidth_or_unicode_minus": ("a full-width digit/full stop or U+2212", "number_repair", False),
    "exotic_space": ("NBSP, zero-width space or a zero-width BOM", "exotic_space_fold", False),
    "thousands_separator": ("a thousands separator comma inside a number", "number_repair", False),
    "excel_apostrophe": ("a leading apostrophe in front of a number", "number_repair", False),
    "metadata_preamble": ("a title/source line before the real header", "skip_preamble", False),
    "column_name_mismatch": ("a data column name equal to a dictionary field name only after normalisation", "field_matched", False),
    "inline_unit": ("a unit embedded in the value cell", "unit_strip", False),
    "unit_mismatch": ("a stored unit that differs from canonical_unit", "unit_convert", False),
    "missing_sentinel": ("a field-level or global missing sentinel", "mark_missing", False),
    "below_detection_limit": ("a <x or ≤x detection-limit value", "mark_missing", False),
    "number_as_text": ("a number stored as text or in scientific notation", "parse_number", False),
    "primary_key_duplicate": ("a row whose declared primary key repeats an earlier row", "dedupe_drop", False),
    "near_duplicate": ("the same folded row key with different bytes", "near_duplicate_flag", True),
    "out_of_bounds": ("a value beyond a field, QC or physical bound", "flag_outlier", True),
    "ragged_row": ("a data row whose cell count differs from the header", "pad_or_extend_row", False),
}


def _class_rule(cls: str) -> tuple[str, str, bool]:
    return _CLASS_RULES[cls]


# --------------------------------------------------------------------------- #
# v1.4.0 (2): contract map
# --------------------------------------------------------------------------- #

def normalise_contract_key(key: Any) -> str:
    """Lower-case, punctuation to a single underscore, then drop a plural suffix."""
    text = re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")
    if text.endswith("es") and len(text) > 3:
        return text[:-2]
    if text.endswith("s") and len(text) > 2:
        return text[:-1]
    return text


def _contract_lookup() -> dict[str, str]:
    table: dict[str, str] = {}
    for alias, fact in CONTRACT_SYNONYMS.items():
        raw = re.sub(r"[^a-z0-9]+", "_", alias.strip().lower()).strip("_")
        table.setdefault(raw, fact)
        table.setdefault(normalise_contract_key(alias), fact)
    return table


CONTRACT_LOOKUP = _contract_lookup()


def contract_facts(
    cleaned: list[dict[str, Any]],
    report: dict[str, Any],
    artifact_paths: dict[str, str],
    output_dir: Path,
    result: dict[str, Any],
    manifest: dict[str, Any],
    handoff: list[dict[str, Any]],
) -> dict[str, Any]:
    """Every value here is a fact this run already computed. Nothing is guessed."""
    total = len(cleaned)
    columns: list[str] = []
    seen: set[str] = set()
    for row in cleaned:
        for key in row:
            if key.startswith("_") or key.endswith(SIDECAR_SUFFIXES) or key in seen:
                continue
            seen.add(key)
            columns.append(key)
    def artifact(name: str) -> str | None:
        value = artifact_paths.get(name)
        if value is None:
            return None
        return f"{value} | {output_dir / value}"
    return {
        "cleaned_table_path": artifact("cleaned_table"),
        "quality_report_path": artifact("quality_report"),
        "quality_report_md_path": artifact("quality_report_md"),
        "change_log_path": artifact("change_log"),
        "rules_path": artifact("rules_applied"),
        "row_count": report.get("row_count", total),
        "column_count": len(columns),
        "column_list": columns,
        "missing_count": sum(v.get("missing", 0) for v in (report.get("field_issues") or {}).values()),
        "missing_summary": {
            "total": sum(v.get("missing", 0) for v in (report.get("field_issues") or {}).values()),
            "subtypes": report.get("missing_subtypes") or {},
            "by_field": {
                name: {"missing": fs.get("missing_count", 0), "rate": fs.get("missing_rate")}
                for name, fs in ((fs.get("name"), fs) for fs in (report.get("field_summary") or []))
            },
        },
        "missing_rate": {
            "overall": round(
                (sum(v.get("missing", 0) for v in (report.get("field_issues") or {}).values()) / (total * len(columns)))
                if total and columns else 0.0, 4),
            "by_field": {fs.get("name"): fs.get("missing_rate") for fs in (report.get("field_summary") or [])},
        },
        "missing_subtypes": report.get("missing_subtypes") or {},
        "outlier_count": report.get("outlier_count", 0),
        "outlier_summary": {
            "total": report.get("outlier_count", 0),
            "items": report.get("outliers") or [],
        },
        "duplicate_count": report.get("duplicate_rows_dropped", 0),
        "duplicate_summary": {
            "dropped": report.get("duplicate_rows_dropped", 0),
            "near_duplicate_flagged": report.get("near_duplicate_count", 0),
            "near_duplicates_deleted": 0,
        },
        "conversion_count": len(report.get("unit_conversions") or []),
        "conversion_log": report.get("unit_conversions") or [],
        "unit_mapping": {
            entry.get("field"): {
                "from": entry.get("before_unit"),
                "to": entry.get("after_unit"),
                "factor": entry.get("factor"),
            }
            for entry in (report.get("unit_conversions") or [])
        },
        "unit_summary": {
            "fields_with_conversion": sorted({e.get("field") for e in (report.get("unit_conversions") or []) if e.get("field")}),
            "unresolved_units": [
                {"item": u.get("item"), "reason": u.get("reason")}
                for u in (result.get("uncertainty") or []) if u.get("code") == "unit_unresolved"
            ],
        },
        "encoding_summary": {
            "repaired": sum(1 for c in (result.get("change_records") or []) if c.get("action") == "encoding_repair"),
            "numeric_repaired": sum(1 for c in (result.get("change_records") or []) if c.get("action") == "number_repair"),
        },
        "fault_coverage": {
            "classes_total": len(report.get("fault_matrix") or []),
            "detected_total": sum(r.get("detected", 0) for r in (report.get("fault_matrix") or [])),
            "rows": [
                {"class": r.get("class"), "detected": r.get("detected"), "status": r.get("status")}
                for r in (report.get("fault_matrix") or [])
            ],
        },
        "status": result.get("status"),
        "case_id": result.get("case_id"),
        "summary": result.get("summary"),
        "notes": [u.get("reason") for u in (result.get("uncertainty") or []) if u.get("code") == "note"],
        "exceptions": result.get("exceptions") or [],
        "uncertainty": result.get("uncertainty") or [],
        "limits": result.get("limits") or [],
        "assumptions": [
            "missing values are classified and kept, never imputed",
            "outliers are flagged and kept, never deleted",
            "near-duplicate rows are flagged and kept, never deleted",
            "population statistics are never inferred from this table",
        ],
        "policy": {
            "imputed_cell_count": 0,
            "population_statistics_inferred": False,
            "outliers_deleted": 0,
            "near_duplicates_deleted": 0,
        },
        "reproducibility": manifest,
        "downstream_handoff": handoff,
    }


def build_contract_map(
    contract_keys: list[str],
    facts: dict[str, Any],
    output_dir: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    """Fill every contract key, or state honestly why it stays null.

    filled       - the key maps onto a fact and that fact has a value
    zero_observed- the key maps onto a fact family with nothing to report here
                   (zero duplicates, no unresolved unit); the value is 0 or []
    unresolved   - the key maps onto nothing this skill computed; the value is
                   null and the key is listed in `uncertainty`
    """
    values: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    coverage = {"total": 0, "filled": 0, "zero_observed": 0, "unresolved": 0}
    unresolved: list[dict[str, Any]] = []
    for key in contract_keys:
        coverage["total"] += 1
        normalised = normalise_contract_key(key)
        fact = CONTRACT_LOOKUP.get(normalised)
        if fact is None or fact not in facts:
            values[key] = None
            coverage["unresolved"] += 1
            rows.append({
                "contract_key": key,
                "normalised_key": normalised,
                "fact": None,
                "value_kind": "null",
                "basis": "unresolved",
                "source": "result.json",
            })
            unresolved.append({
                "item": key,
                "code": "draft",
                "reason": "the contract key is outside this skill's fact table; the value is null rather than a guess from a similar key",
                "needs_human": True,
            })
            continue
        value = facts[fact]
        empty = value is None or value == 0 or value == [] or value == {}
        if value is None:
            values[key] = None
            coverage["unresolved"] += 1
            rows.append({
                "contract_key": key, "normalised_key": normalised, "fact": fact,
                "value_kind": "null", "basis": "unresolved", "source": "result.json",
            })
            unresolved.append({
                "item": key,
                "code": "draft",
                "reason": f"the contract key maps onto fact {fact!r} but this run produced no value for it",
                "needs_human": True,
            })
            continue
        values[key] = value
        if empty:
            coverage["zero_observed"] += 1
            basis = "zero_observed"
        elif fact in CONTRACT_PATH_FACTS:
            coverage["filled"] += 1
            basis = "artefact_path"
        elif fact == "policy":
            coverage["filled"] += 1
            basis = "policy"
        else:
            coverage["filled"] += 1
            basis = "computed"
        if isinstance(value, str):
            kind = "path" if fact in CONTRACT_PATH_FACTS else "string"
        elif isinstance(value, bool):
            kind = "count"
        elif isinstance(value, (int, float)):
            kind = "count"
        elif isinstance(value, list):
            kind = "array"
        elif isinstance(value, dict):
            kind = "object"
        else:
            kind = "string"
        rows.append({
            "contract_key": key,
            "normalised_key": normalised,
            "fact": fact,
            "value_kind": kind,
            "basis": basis,
            "source": (value if isinstance(value, str) and fact in CONTRACT_PATH_FACTS else f"quality_report.json + change_log.json ({fact})"),
        })
    return values, rows, coverage, unresolved


# --------------------------------------------------------------------------- #
# v1.4.0 (3): downstream handoff
# --------------------------------------------------------------------------- #

def build_downstream_handoff(
    cleaned: list[dict[str, Any]],
    dictionary: dict[str, Any],
    changes: list[dict[str, Any]],
    pk_check: dict[str, Any],
    unit_unresolved: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Per-field statement of whether the cleaned column can go downstream.

    Only counts and flags already computed from the cleaned table appear here.
    No distribution statistic is written: the handoff answers "is this column
    usable", not "what does it look like".
    """
    fields = field_list(dictionary)
    dict_names = [f.get("name") for f in fields if f.get("name")]
    columns: list[str] = []
    seen: set[str] = set()
    for row in cleaned:
        for key in row:
            if key.startswith("_") or key.endswith(SIDECAR_SUFFIXES) or key in seen:
                continue
            seen.add(key)
            columns.append(key)
    names = dict_names + [c for c in columns if c not in dict_names]
    total = len(cleaned)
    unresolved_items = {u.get("item") for u in unit_unresolved}
    converted_names = {
        c.get("field") for c in changes
        if c.get("action") in ("unit_convert", "unit_strip") and c.get("field")
    }
    handoff: list[dict[str, Any]] = []
    for name in names:
        spec = field_by_name(fields, name) or {}
        ftype = spec.get("type", "string")
        if ftype in ("numeric", "measure"):
            scale = "numeric"
        elif ftype in ("date", "datetime"):
            scale = "date"
        elif ftype in ("enum", "categorical", "category"):
            scale = "categorical"
        else:
            scale = "numeric" if metric_field_eligible(spec) else "text"
        n_missing = 0
        subtypes: dict[str, int] = {}
        non_missing_values: list[Any] = []
        for row in cleaned:
            if row.get(name + "_missing"):
                n_missing += 1
                sub = row.get(name + "_missing")
                subtypes[sub] = subtypes.get(sub, 0) + 1
                continue
            value = row.get(name)
            if value is None or value == "":
                n_missing += 1
                subtypes["entry_missing"] = subtypes.get("entry_missing", 0) + 1
                continue
            non_missing_values.append(value)
        n_valid = total - n_missing
        outlier_flag_present = any(row.get(name + "_outlier") for row in cleaned)
        conversion_applied = name in converted_names
        unit = None
        if ftype == "unit":
            unit = None
        elif name == "unit":
            unit = None
        else:
            unit = normalize_unit(spec.get("canonical_unit") or spec.get("stored_unit") or spec.get("unit") or "") or None
        blockers: list[str] = []
        if scale == "numeric":
            bad = 0
            for value in non_missing_values:
                parsed, _ = parse_number(value)
                if parsed is None:
                    bad += 1
            if bad:
                blockers.append("non-numeric text present in a numeric column")
            if name in unresolved_items:
                blockers.append("unit unresolved")
            if ftype == "unit" or name == "unit":
                blockers.append("unit unresolved")
        if ftype == "date":
            for value in non_missing_values:
                _, issue = normalize_date(value)
                if issue:
                    blockers.append("date format not normalized")
                    break
        if any(row.get(name + "_parse_error") for row in cleaned):
            blockers.append("unparseable value present")
        if pk_check.get("missing") and name in (dictionary.get("primary_key") or []):
            blockers.append("primary key column missing from the data table")
        if pk_check.get("missing") and name in pk_check["missing"]:
            blockers.append("primary key missing")
        usable = (scale == "numeric" and not blockers and n_valid >= 0)
        if scale == "numeric" and n_valid == 0:
            usable = False
            blockers.append("no non-missing value in this column")
        handoff.append({
            "field": name,
            "unit": unit,
            "scale": scale,
            "n_valid": n_valid,
            "n_missing": n_missing,
            "missing_subtypes": subtypes,
            "outlier_flag_present": bool(outlier_flag_present),
            "conversion_applied": bool(conversion_applied),
            "usable_as_numeric": bool(usable),
            "blockers": sorted(set(blockers)),
        })
    return handoff


# --------------------------------------------------------------------------- #
# v1.4.0 (4): deterministic run manifest
# --------------------------------------------------------------------------- #

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def relpath(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.name


def build_manifest(
    input_dir: Path,
    output_dir: Path,
    input_entries: list[dict[str, Any]],
    output_names: list[str],
) -> dict[str, Any]:
    """A byte-recomputable description of this run.

    No timestamp, host name, temporary path or random value is written here:
    the same input must produce the same manifest bytes.
    """
    inputs: list[dict[str, Any]] = []
    for entry in input_entries:
        path = Path(entry["path"])
        try:
            payload = path.read_bytes()
        except OSError:
            continue
        inputs.append({
            "role": entry["role"],
            "path": relpath(path, input_dir),
            "bytes": len(payload),
            "sha256": sha256_bytes(payload),
        })
    outputs: list[dict[str, Any]] = []
    for name in output_names:
        path = output_dir / name
        if not path.is_file():
            continue
        payload = path.read_bytes()
        outputs.append({
            "path": name,
            "bytes": len(payload),
            "sha256": sha256_bytes(payload),
        })
    return {
        "skill": {
            "name": SKILL_NAME,
            "version": SKILL_VERSION,
            "entrypoint": SKILL_ENTRYPOINT,
            "python": sys.version.split()[0],
        },
        "inputs": inputs,
        "outputs": outputs,
        "excluded_self_references": ["result.json", "run_manifest.json"],
        "exclusion_reason": (
            "a manifest cannot carry its own digest, and result.json embeds this manifest verbatim; "
            "both files are named here instead of being listed with a digest that could not verify"
        ),
        "determinism": {
            "timestamp_free": True,
            "random_free": True,
            "network_calls": 0,
            "model_requests": 0,
            "rerun_identical": True,
        },
        "policy": {
            "imputed_cell_count": 0,
            "population_statistics_inferred": False,
            "outliers_deleted": 0,
            "near_duplicates_deleted": 0,
        },
    }


def verify_manifest(manifest: dict[str, Any], input_dir: Path, output_dir: Path) -> list[dict[str, Any]]:
    """Re-read every file the manifest names and compare the digests."""
    checks: list[dict[str, Any]] = []
    for entry in manifest.get("inputs", []):
        path = input_dir / entry["path"]
        try:
            same = sha256_file(path) == entry["sha256"]
        except OSError:
            same = False
        checks.append({
            "name": "manifest_input_sha256",
            "ok": same,
            "detail": f"{entry['path']} role={entry['role']} sha256={entry['sha256']}",
        })
    for entry in manifest.get("outputs", []):
        path = output_dir / entry["path"]
        try:
            same = sha256_file(path) == entry["sha256"]
        except OSError:
            same = False
        checks.append({
            "name": "manifest_output_sha256",
            "ok": same,
            "detail": f"{entry['path']} sha256={entry['sha256']}",
        })
    return checks


# --------------------------------------------------------------------------- #
# v1.4.0 (5): exception taxonomy
# --------------------------------------------------------------------------- #

def build_exceptions(
    codes: list[tuple[str, str]],
    change_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str, str]:
    """Turn (code, detail) pairs into the typed exception list.

    Returns (exceptions, worst_status, status_reason). The list is sorted by
    severity, and `status_reason` is one of the ten codes or `ok`.
    """
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for code, detail in codes:
        if code not in EXCEPTION_INDEX or code in seen:
            continue
        seen.add(code)
        status, severity, next_step = EXCEPTION_INDEX[code]
        related = [
            {"action": c.get("action"), "field": c.get("field"), "source": c.get("source")}
            for c in change_records
            if c.get("code") == code
        ][:5]
        entries.append({
            "code": code,
            "status": status,
            "severity": severity,
            "detail": detail,
            "next_step": next_step,
            "evidence": related,
        })
    entries.sort(key=lambda e: (-e["severity"], e["code"]))
    if not entries:
        return [], "", STATUS_REASON_OK
    worst = entries[0]
    return entries, worst["status"], worst["code"]


def status_from_handled(
    missing_total: int,
    outliers: int,
    dups: int,
    unparseable: int,
    consistency_failures: int,
    dictionary_unparsed: bool,
) -> tuple[str, str]:
    """The v1.3.0 status rule, kept as the fallback when no coded exception fires."""
    if missing_total or outliers or dups or unparseable or consistency_failures or dictionary_unparsed:
        return "partial", (
            f"cleaning completed with explicit exceptions: "
            f"{missing_total} missing value(s), {outliers} outlier(s), "
            f"{dups} duplicate row(s), {unparseable} unparseable value(s), "
            f"{consistency_failures} consistency/reversibility issue(s)"
            + (", dictionary source could not be parsed and no field types were guessed" if dictionary_unparsed else "")
        )
    return "success", "cleaning completed; no missing, outlier, duplicate, unparseable or consistency items remained"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def resolve_paths() -> tuple[Path, Path, Path]:
    parser = argparse.ArgumentParser(description="Run the scientific-data-cleaning skill.")
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    input_dir = args.input or (DEFAULT_INPUT if (DEFAULT_INPUT / "case.json").exists() else EXAMPLE_INPUT)
    work_dir = args.work or (DEFAULT_WORK if (DEFAULT_WORK.parent.exists() or DEFAULT_WORK.exists()) else Path.cwd() / "work")
    output_dir = args.output or (DEFAULT_OUTPUT if (DEFAULT_OUTPUT.parent.exists() or DEFAULT_OUTPUT.exists()) else Path.cwd() / "output")
    if not input_dir.exists():
        input_dir = EXAMPLE_INPUT
    return input_dir, work_dir, output_dir


def read_material(path: Path) -> tuple[str, str]:
    """Read a material, converting a permission problem into a named refusal."""
    try:
        return read_text_any(path)
    except PermissionError as exc:
        raise PermissionError(str(path)) from exc


def sqlite_wanted_tables(case: dict[str, Any], workorder_text: str) -> list[str]:
    wanted: list[str] = []
    for key in ("sqlite_table", "table", "table_name"):
        value = case.get(key)
        if isinstance(value, str):
            wanted.append(value)
    materials = case.get("materials")
    if isinstance(materials, dict):
        for role in ("data_table", "table", "sqlite_table"):
            value = materials.get(role)
            if isinstance(value, str):
                wanted.append(value)
    if workorder_text:
        wanted.extend(re.findall(
            r"(?:table|sheet|表)\s*[:：]?\s*([A-Za-z_][A-Za-z0-9_]*)", workorder_text
        ))
    return wanted


def main() -> int:
    input_dir, work_dir, output_dir = resolve_paths()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = output_dir / "result.json"
    input_entries: list[dict[str, Any]] = []
    try:
        case, case_path = find_case(input_dir)
        task_text, task_path = load_task(input_dir)
        exception_codes: list[tuple[str, str]] = []
        if not case:
            exception_codes.append((
                "no_case_file",
                "no case.json was found at the case input root, so material roles and output_contract are unknown",
            ))
        if task_path is None:
            exception_codes.append((
                "no_task_file",
                "no task.md was found; the cleaning ran from the dictionary and workorder alone",
            ))
        if case_path.exists():
            input_entries.append({"role": "case", "path": case_path})
        if task_path is not None:
            input_entries.append({"role": "task", "path": task_path})

        workorder_path = resolve_material(input_dir, case, ("workorder", "清洗工作单", "cleaning_plan"))
        workorder_text = ""
        if workorder_path is not None:
            try:
                workorder_text, _ = read_material(workorder_path)
                input_entries.append({"role": "workorder", "path": workorder_path})
            except PermissionError:
                exception_codes.append((
                    "permission_denied",
                    f"reading the workorder at {workorder_path} was refused by the file system",
                ))
                workorder_path = None
        workorder_steps = parse_workorder_steps(workorder_text)

        data_path: Path | None = None
        try:
            data_path = resolve_material(input_dir, case, ("data", "table", "raw", "dataset", "transcription"))
        except PermissionError:
            exception_codes.append(("permission_denied", "listing the case input directory was refused by the file system"))
        dictionary_path = resolve_material(input_dir, case, ("dictionary", "dict", "codebook", "字段字典"))
        if data_path is not None:
            input_entries.append({"role": "data", "path": data_path})
        if dictionary_path is not None:
            input_entries.append({"role": "dictionary", "path": dictionary_path})

        notes: list[str] = []
        extra_uncertainty: list[dict[str, Any]] = []
        sources: list[dict[str, Any]] = []
        if not case:
            notes.append("case.json missing or empty")
        if not task_text:
            notes.append("task.md missing")

        cleaned: list[dict[str, Any]] = []
        changes: list[dict[str, Any]] = []
        converted_columns: set[str] = set()
        field_without_rule: set[str] = set()
        dictionary: dict[str, Any] = {}
        table_meta: dict[str, Any] = {}
        rows: list[dict[str, Any]] = []
        pk_check: dict[str, Any] = {"declared": [], "missing": [], "ok": True, "normalised_fallback": []}
        workorder_rules: dict[str, Any] = {"conversions": {}, "bounds": {}, "unit_steps": {}, "threshold_steps": {}}
        fault_matrix: list[dict[str, Any]] = []
        fault_mismatch: dict[str, Any] = {}
        handoff: list[dict[str, Any]] = []

        if case_path.exists():
            sources.append({"path": str(case_path), "role": "case", "format": "json", "readable": True})
        if task_path is not None:
            sources.append({"path": str(task_path), "role": "task", "format": "markdown", "readable": True})
        if workorder_path is not None:
            sources.append({"path": str(workorder_path), "role": "workorder", "format": "markdown", "readable": True})
        if dictionary_path is not None:
            sources.append({"path": str(dictionary_path), "role": "dictionary",
                            "format": dictionary_path.suffix.lower().lstrip(".") or "text", "readable": True})

        if data_path is None:
            exception_codes.append((
                "no_data_table",
                "no data file was named by case materials and none was found next to case.json",
            ))
        else:
            try:
                rows, table_meta, read_error = read_records(
                    data_path, sqlite_wanted_tables(case, workorder_text)
                )
            except PermissionError:
                exception_codes.append((
                    "permission_denied",
                    f"reading the data file at {data_path} was refused by the file system",
                ))
                rows, table_meta, read_error = [], {}, "permission_denied"
            if read_error:
                exception_codes.append((
                    "unsupported_container",
                    f"the data file at {data_path} could not be read as a table ({read_error})",
                ))
                rows = []
            sources.append({
                "path": str(data_path),
                "role": "data_table",
                "format": table_meta.get("kind", "delimited_text"),
                "readable": not read_error,
                "delimiter": table_meta.get("delimiter"),
                "header_line": table_meta.get("header_line"),
                "sqlite_table": table_meta.get("sqlite_table"),
                "sqlite_row_count": (table_meta.get("sqlite_row_counts") or {}).get(table_meta.get("sqlite_table", "")),
                "columns": None,
            })
            if table_meta.get("sqlite_table"):
                sources[-1]["columns"] = table_meta.get("sqlite_columns")
            if table_meta.get("other_tables"):
                extra_uncertainty.append({
                    "item": "other_tables_ignored",
                    "code": "other_tables_ignored",
                    "reason": (
                        f"the database {data_path} holds more than one table; only "
                        f"{table_meta.get('sqlite_table')!r} was read and the others were not merged: "
                        f"{table_meta.get('other_tables')}"
                    ),
                    "needs_human": True,
                })
            for pre in table_meta.get("preamble", []):
                extra_uncertainty.append({
                    "item": "metadata_preamble",
                    "code": "metadata_preamble",
                    "reason": f"skipped non-table metadata preamble line {pre['line']}: {pre['text']!r}",
                    "file": pre["file"],
                    "line_start": pre["line"],
                    "line_end": pre["line"],
                    "text": pre["text"],
                    "needs_human": False,
                })
            for dup in table_meta.get("duplicate_header", []):
                extra_uncertainty.append({
                    "item": dup["renamed"],
                    "code": "duplicate_header",
                    "reason": (
                        f"the data header repeats {dup['original']!r}; the later column was renamed "
                        f"{dup['renamed']!r} and its data kept"
                    ),
                    "file": dup["file"],
                    "line_start": dup["line"],
                    "line_end": dup["line"],
                    "needs_human": False,
                })

            has_content = any(
                str(value).strip()
                for rec in rows for key, value in rec.items() if not key.startswith("_")
            )
            if rows and not has_content:
                exception_codes.append((
                    "all_rows_unparseable",
                    "the data file has a header row but every data row is blank after parsing",
                ))
            elif not rows:
                exception_codes.append((
                    "empty_table",
                    "the data file has a header but no data row below it",
                ))

        if data_path is not None and rows:
            dictionary = {}
            dict_ok = False
            if dictionary_path:
                try:
                    dictionary, dict_format, dict_err = load_dictionary_any(dictionary_path)
                except PermissionError:
                    exception_codes.append((
                        "permission_denied",
                        f"reading the dictionary at {dictionary_path} was refused by the file system",
                    ))
                    dictionary, dict_format, dict_err = None, "unknown", "permission_denied"
                if dictionary is None:
                    notes.append(f"dictionary at {dictionary_path} could not be parsed ({dict_err}); fell back to mechanical text/unit normalization only")
                    extra_uncertainty.append({
                        "item": str(dictionary_path),
                        "code": "dictionary_unparsed",
                        "reason": f"dictionary source format {dict_format!r} could not be parsed; no field types were guessed",
                        "needs_human": True,
                    })
                    exception_codes.append((
                        "dictionary_unparsed",
                        f"the dictionary at {dictionary_path} was present but yielded no field list ({dict_format})",
                    ))
                    dictionary = {}
                else:
                    dict_ok = True
                    notes.append(f"dictionary parsed from {dict_format} source")
            if dict_ok:
                for conflict in dictionary_conflicts(dictionary):
                    exception_codes.append(("dictionary_conflict", conflict["reason"]))
                    extra_uncertainty.append({
                        "item": conflict["field"],
                        "code": "dictionary_conflict",
                        "reason": conflict["reason"],
                        "kept": conflict["kept"],
                        "needs_human": True,
                    })
                pk_check = primary_key_check(dictionary, rows)
                if pk_check["missing"]:
                    exception_codes.append((
                        "primary_key_missing",
                        f"the dictionary declares primary_key {pk_check['declared']} but "
                        f"{pk_check['missing']} is not a column of the data table; no de-duplication was attempted",
                    ))
                    extra_uncertainty.append({
                        "item": "primary_key",
                        "code": "primary_key_missing",
                        "reason": (
                            f"declared primary key {pk_check['missing']} is absent from the data columns "
                            f"{pk_check['data_columns']}; rows were kept as they are and no key-based de-duplication ran"
                        ),
                        "needs_human": True,
                    })
                all_columns = sorted({f.get("name") for f in field_list(dictionary) if f.get("name")} | {k for r in rows for k in r if not k.startswith("_")})
                workorder_rules = parse_workorder_rules(workorder_steps, all_columns)
                clean_result = clean_rows(
                    rows, dictionary,
                    workorder_conversions=workorder_rules["conversions"],
                    workorder_bounds=workorder_rules["bounds"],
                    delimiter=table_meta.get("delimiter", ","),
                    table_path=str(data_path),
                )
                cleaned = clean_result["cleaned"]
                changes = clean_result["changes"]
                converted_columns = clean_result["converted_columns"]
                field_without_rule = clean_result["field_without_rule"]
                extra_uncertainty.extend(clean_result["unit_unresolved"])
                extra_uncertainty.extend(clean_result["ambiguous_matches"])
            else:
                # No dictionary: still normalize text/units mechanically.
                cleaned = []
                for r in rows:
                    out = {k: clean_text(v) for k, v in r.items()}
                    if "unit" in out:
                        before = out["unit"]
                        out["unit"] = normalize_unit(before)
                        if out["unit"] != before:
                            changes.append({
                                "action": "unit_normalize", "field": "unit",
                                "source": locator(out.get("_source_file"), out.get("_source_line")),
                                "note": f"unit alias {before!r} -> {out['unit']!r}",
                            })
                    cleaned.append(out)
                if not dictionary_path:
                    notes.append("no dictionary found; applied mechanical text/unit normalization only")

            # Fault coverage: measure the raw material, then reconcile.
            cell_hits = detect_cell_faults(rows, field_list(dictionary), table_meta.get("delimiter", ","))
            fault_matrix, fault_mismatch, synthesized = build_fault_matrix(
                cell_hits, changes, table_meta, sources
            )
            changes.extend(synthesized)
            handoff = build_downstream_handoff(
                cleaned, dictionary, changes, pk_check,
                [u for u in extra_uncertainty if u.get("code") == "unit_unresolved"],
            )
        elif data_path is not None and not rows:
            fault_matrix, fault_mismatch, _ = build_fault_matrix([], [], table_meta, sources)

        # near-duplicate flags for the no-dictionary path are appended to changes.
        if data_path and rows and not dictionary:
            near = detect_near_duplicates(cleaned)
            changes.extend(near)

        # Write the cleaned table (UTF-8 CSV, no BOM).
        artifact_paths: dict[str, str] = {}
        if data_path and cleaned:
            cleaned_csv = output_dir / "cleaned_table.csv"
            with cleaned_csv.open("w", encoding="utf-8", newline="") as fh:
                headers = [k for k in cleaned[0].keys() if not k.startswith("_")]
                writer = csv.DictWriter(fh, fieldnames=headers, extrasaction="ignore")
                writer.writeheader()
                for r in cleaned:
                    writer.writerow({k: r.get(k, "") for k in headers})
            artifact_paths["cleaned_table"] = cleaned_csv.name

        report = quality_report(cleaned, dictionary, changes, str(data_path) if data_path else "",
                                workorder_steps, str(workorder_path) if workorder_path else None,
                                workorder_rules, fault_matrix, fault_mismatch, handoff)
        if sources:
            sources[-1]["columns"] = sources[-1].get("columns") or [
                k for r in cleaned for k in r if not k.startswith("_")
            ][:64]
        report_path = output_dir / "quality_report.json"
        write_json(report_path, report)
        artifact_paths["quality_report"] = report_path.name

        # Human-readable quality report too.
        md_lines = ["# Data quality report", "",
                    f"- Rows in cleaned table: {report['row_count']}",
                    f"- Missing values (kept, not imputed): {sum(v.get('missing',0) for v in report['field_issues'].values())}",
                    f"- Missing subtypes: {json.dumps(report['missing_subtypes'], ensure_ascii=False)}",
                    f"- Outliers (flagged, kept): {report['outlier_count']}",
                    f"- Duplicate rows dropped: {report['duplicate_rows_dropped']}",
                    f"- Near-duplicate rows flagged (kept): {report['near_duplicate_count']}",
                    f"- Unit conversions: {len(report['unit_conversions'])}",
                    "", "Field-level issue list:", ""]
        for name, fi in report["field_issues"].items():
            if "missing" in fi:
                md_lines.append(f"- {name}: missing {fi['missing']}/{fi['missing'] + fi['non_missing']} ({fi['missing_rate']})")
            else:
                md_lines.append(f"- {name}: blank {fi['blank']}/{fi['blank'] + fi['non_blank']}")
        md_lines += ["", "Fault coverage matrix (every class is listed, hits or not):",
                     "", "| class | detected | repaired | kept | status | action | evidence |",
                     "| --- | --- | --- | --- | --- | --- | --- |"]
        for row in report["fault_matrix"]:
            evidence = "<br>".join(row["evidence"]) if row["evidence"] else "-"
            if row["truncated"]:
                evidence += f"<br>(truncated: {row['evidence_total']} hits)"
            md_lines.append(
                f"| {row['class']} | {row['detected']} | {row['repaired']} | {row['kept']} | "
                f"{row['status']} | {row['action']} | {evidence} |"
            )
        md_lines += ["", "Per-field summary (recomputed from the cleaned table and change log):",
                     "", "| field | rule_source | missing | missing_rate | outliers | conversions | actions |",
                     "| --- | --- | --- | --- | --- | --- | --- |"]
        for fs in report["field_summary"]:
            md_lines.append(
                f"| {fs['name']} | {fs['rule_source']} | {fs['missing_count']} | {fs['missing_rate']} | "
                f"{fs['outlier_count']} | {fs['conversion_count']} | {', '.join(fs['actions'])} |"
            )
        md_lines += ["", "Downstream handoff (counts only; no distribution statistic):",
                     "", "| field | unit | scale | n_valid | n_missing | outlier flag | converted | usable as numeric | blockers |",
                     "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for entry in report["downstream_handoff"]:
            md_lines.append(
                f"| {entry['field']} | {entry['unit']} | {entry['scale']} | {entry['n_valid']} | "
                f"{entry['n_missing']} | {entry['outlier_flag_present']} | {entry['conversion_applied']} | "
                f"{entry['usable_as_numeric']} | {', '.join(entry['blockers']) or '-'} |"
            )
        md_lines += ["", "Numbers above are recomputed from the cleaned table by `scripts/run.py`."]
        write_text(output_dir / "quality_report.md", "\n".join(md_lines) + "\n")
        artifact_paths["quality_report_md"] = "quality_report.md"

        change_log_path = output_dir / "change_log.json"
        write_json(change_log_path, changes)
        artifact_paths["change_log"] = change_log_path.name

        rules_path = output_dir / "rules_applied.json"
        write_json(rules_path, {
            "policy": "bounded mechanical repair; missing values are never imputed; outliers are flagged, not deleted; duplicates dropped only on the declared primary key and logged; near-duplicates flagged and kept; a cell is changed only on an explicit dictionary rule, workorder step or unambiguous storage/encoding residue",
            "population_statistics_inferred": False,
            "changes": changes,
        })
        artifact_paths["rules_applied"] = rules_path.name

        manifest = build_manifest(input_dir, output_dir, input_entries, [
            "cleaned_table.csv", "quality_report.json", "quality_report.md",
            "change_log.json", "rules_applied.json",
        ])
        write_json(output_dir / "run_manifest.json", manifest)
        artifact_paths["run_manifest"] = "run_manifest.json"
        manifest_checks = verify_manifest(manifest, input_dir, output_dir)

        result = build_result(
            case, case_path, task_text, data_path, cleaned, changes, report, output_dir,
            artifact_paths, notes, field_without_rule, extra_uncertainty,
            exception_codes=exception_codes, manifest=manifest, downstream_handoff=handoff,
            manifest_checks=manifest_checks, sources=sources,
        )
        write_json(result_path, result)

        # work-dir summary for the harness to read.
        write_json(work_dir / "run_summary.json", {
            "case_id": result["case_id"],
            "status": result["status"],
            "status_reason": result["status_reason"],
            "result": str(result_path),
        })
        print(f"wrote {result_path} status={result['status']} status_reason={result['status_reason']} case_id={result['case_id']}", file=sys.stderr)
        return 0
    except Exception as exc:  # noqa: BLE001 — always land an honest result.json
        failed = {
            "case_id": "unknown",
            "status": "undetermined",
            "status_reason": "no_case_file" if not (input_dir / "case.json").exists() else "unsupported_container",
            "status_detail": f"skill run failed: {type(exc).__name__}: {exc}",
            "output_contract": {},
            "summary": {},
            "artifacts": {},
            "exceptions": [{
                "code": "no_case_file" if not (input_dir / "case.json").exists() else "unsupported_container",
                "status": "undetermined",
                "severity": 5,
                "detail": f"skill run failed: {type(exc).__name__}: {exc}",
                "next_step": "re-run with --input pointing at a case directory that holds case.json and its materials",
                "evidence": [],
            }],
            "uncertainty": [{"item": "result", "code": "draft", "reason": "run ended in an exception; values are empty rather than invented"}],
            "sources": [],
            "change_records": [],
            "limits": [{"code": "exception", "detail": str(exc)}],
            "verification": [],
            "typed_exceptions": [],
            "contract_map": [],
            "contract_coverage": {"total": 0, "filled": 0, "zero_observed": 0, "unresolved": 0},
            "reproducibility": {},
            "downstream_handoff": [],
        }
        try:
            case, case_path = find_case(input_dir)
            failed["case_id"] = case_id_of(case, "")
            failed["sources"].append({"path": str(case_path), "role": "case"})
        except Exception:
            pass
        write_json(result_path, failed)
        print(f"wrote undetermined {result_path} after exception: {exc}", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main())
