#!/usr/bin/env python3
"""Scientific data cleaning skill.

Classify the case input, apply bounded mechanical repairs driven by a data
dictionary and an explicit cleaning workorder, verify the delivery, prefill the
case output_contract, and write /app/output/result.json plus the cleaned table,
a field-level quality report and a change log.

Hard rules (from the challenge content):
  * Never impute missing values and never infer population statistics.
  * Distinguish "not detected" / "below detection limit" / "entry missing"
    from a true measured zero; a real zero is never turned into missing.
  * Every applied change carries a file:line locator.
  * A partial result states its limits instead of filling the gap with invented
    numbers.

Compared with the parent version this skill additionally:
  * reads every data table named by the case and deduplicates across tables;
  * applies unit-conversion factors read from the dictionary (not a hardcoded
    table only);
  * applies machine-readable cleaning directives from the workorder
    (drop rows, exclude columns, extra missing sentinels, primary-key override);
  * writes duplicate groups and per-action impact scope into the quality report.

Standard library only; makes no model requests and no network calls.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
EXAMPLE_INPUT = SKILL_DIR / "examples" / "minimal"

UNIT_ALIASES = {
    "ug/l": "μg/L",
    "ug/L": "μg/L",
    "µg/l": "μg/L",
    "µg/L": "μg/L",
    "Î¼g/l": "μg/L",  # latin-1 mojibake of µg/L
    "Î¼g/L": "μg/L",
    "μg/l": "μg/L",
    "mg/l": "mg/L",
    "ng/l": "ng/L",
    "ng/L": "ng/L",
    "g/l": "g/L",
    "g/L": "g/L",
    "ug/ml": "μg/mL",
    "ug/mL": "μg/mL",
    "µg/ml": "μg/mL",
    "µg/mL": "μg/mL",
    "Î¼g/ml": "μg/mL",
    "Î¼g/mL": "μg/mL",
    "%": "%",
}

# Base canonical-unit conversion factor: (from unit, to unit) -> multiplier.
# factor(value_in_from_unit) * factor = value_in_to_unit. The dictionary and the
# workorder can extend or override this table.
UNIT_FACTORS = {
    ("mg/L", "μg/L"): Decimal("1000"),
    ("μg/L", "mg/L"): Decimal("0.001"),
    ("mg/L", "mg/L"): Decimal("1"),
    ("μg/L", "μg/L"): Decimal("1"),
    ("g/L", "mg/L"): Decimal("1000"),
    ("mg/L", "g/L"): Decimal("0.001"),
    ("ng/L", "μg/L"): Decimal("0.001"),
    ("μg/L", "ng/L"): Decimal("1000"),
    ("μg/mL", "μg/L"): Decimal("1000"),
    ("μg/L", "μg/mL"): Decimal("0.001"),
    ("mg/mL", "μg/L"): Decimal("1000000"),
    ("μg/L", "mg/mL"): Decimal("0.000001"),
}

MISSING_SENTINELS = {
    "", " ", "  ", "-999", "-9999", "NA", "N/A", "na", "n/a", "null",
    "NULL", "None", "none", "未检测", "<LOD", "<lod", "ND", "nd", "N.D.",
    "nan", "NaN",
}

# Missing subtypes are kept separate so "not detected" is never merged with a
# true zero and never silently dropped.
MISSING_SUBTYPE = {
    "未检测": "not_detected",
    "<LOD": "below_detection_limit",
    "<lod": "below_detection_limit",
    "ND": "not_detected",
    "nd": "not_detected",
    "N.D.": "not_detected",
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
    "nan": "entry_missing",
    "NaN": "entry_missing",
}

DATA_ROLE_KEYS = ("data", "table", "raw", "dataset", "transcription", "tables", "records")
DICT_ROLE_KEYS = ("dictionary", "dict", "codebook", "字段字典", "data_dictionary")
WORKORDER_ROLE_KEYS = ("workorder", "work_order", "cleaning_plan", "清洗要求", "清洗工作单")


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


def parse_tabular(path: Path) -> list[dict[str, Any]]:
    """Parse a CSV/TSV file into rows with source file + line locators."""
    text, _ = read_text_any(path)
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines:
        return []
    delim = detect_delimiter(lines[0])
    reader = csv.reader(lines, delimiter=delim)
    all_rows = list(reader)
    if not all_rows:
        return []
    headers = [h.strip() for h in all_rows[0]]
    rows: list[dict[str, Any]] = []
    for i, cells in enumerate(all_rows[1:], start=2):
        record = {headers[j]: cells[j] for j in range(min(len(headers), len(cells)))}
        record["_source_file"] = str(path)
        record["_source_line"] = i
        rows.append(record)
    return rows


# --------------------------------------------------------------------------- #
# Dictionary parsing
# --------------------------------------------------------------------------- #

def load_dictionary(path: Path) -> dict[str, Any]:
    data = load_json_any(path)
    if isinstance(data, list):
        return {"fields": data, "primary_key": [], "physical_bounds": {}, "rules": {}}
    if not isinstance(data, dict):
        return {"fields": [], "primary_key": [], "physical_bounds": {}, "rules": {}}
    return data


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


def build_conversion_factors(dictionary: dict[str, Any]) -> dict[tuple[str, str], Decimal]:
    """Conversion factors: base table merged with the dictionary's own rules.

    The dictionary wins over the base table, and every rule is made reversible
    so a converted value can be mapped back with an explicit factor.
    """
    factors: dict[tuple[str, str], Decimal] = dict(UNIT_FACTORS)

    def add(frm: str, to: str, factor: Any) -> None:
        try:
            f = Decimal(str(factor))
            if f <= 0:
                return
            factors[(frm, to)] = f
            factors.setdefault((to, frm), Decimal(1) / f)
        except (InvalidOperation, ZeroDivisionError):
            return

    for src in (
        dictionary.get("conversion"),
        dictionary.get("unit_conversion"),
        dictionary.get("unit_rules"),
    ):
        if isinstance(src, dict):
            for frm, v in src.items():
                if isinstance(v, dict):
                    for to, factor in v.items():
                        add(str(frm), str(to), factor)
    for f in field_list(dictionary):
        if f.get("type") == "unit":
            conv = f.get("conversion")
            if isinstance(conv, dict):
                for frm, v in conv.items():
                    if isinstance(v, dict):
                        for to, factor in v.items():
                            add(str(frm), str(to), factor)
    return factors


def canonical_unit_for(dictionary: dict[str, Any], analyte: str) -> str | None:
    b = (dictionary.get("physical_bounds") or {}).get(analyte) or {}
    if isinstance(b, dict) and b.get("unit"):
        return b["unit"]
    for f in field_list(dictionary):
        if f.get("type") == "unit":
            cba = f.get("canonical_by_analyte")
            if isinstance(cba, dict) and cba.get(analyte):
                return cba[analyte]
    cba = dictionary.get("canonical_by_analyte")
    if isinstance(cba, dict) and cba.get(analyte):
        return cba[analyte]
    return None


# --------------------------------------------------------------------------- #
# Workorder parsing
# --------------------------------------------------------------------------- #

def extract_workorder_directives(text: str) -> dict[str, Any]:
    """Parse machine-readable directives from a workorder.

    Accepts a pure JSON workorder, or a Markdown workorder that contains one
    fenced ```json block holding the directives. Prose workorders yield an empty
    directive set (safe no-op). Recognized keys:

      drop_rows: [{"field": str, "value": str}]  -- drop rows whose trimmed cell equals value
      exclude_columns: [str]                    -- remove columns before output
      missing_sentinels: [str]                  -- extra missing sentinels (entry_missing)
      conversions: [{"analyte": str, "from": str, "to": str, "factor": num}]
      primary_key: [str]                        -- override the dictionary primary key
    """
    if not text or not text.strip():
        return {}
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            pass
    # Markdown: look for the first fenced json block.
    for m in re.finditer(r"```(?:json)?\s*\n(.*?)```", text, flags=re.S | re.I):
        try:
            data = json.loads(m.group(1))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    return {}


# --------------------------------------------------------------------------- #
# Value handling
# --------------------------------------------------------------------------- #

def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return re.sub(r"[ \t]+", " ", text)


def is_missing(value: Any, sentinels: set[str] | None = None) -> bool:
    s = sentinels if sentinels is not None else MISSING_SENTINELS
    return clean_text(value) in s


def missing_subtype(value: Any, subtypes: dict[str, str] | None = None) -> str:
    m = subtypes if subtypes is not None else MISSING_SUBTYPE
    return m.get(clean_text(value), "entry_missing")


def parse_number(value: Any) -> tuple[Decimal | None, str]:
    """Parse a numeric value, keeping a decimal string for precision.

    Handles scientific notation, thousands separators and trailing unit text.
    Returns (Decimal | None, normalized decimal string). A non-numeric value
    returns (None, original string).
    """
    if value is None:
        return None, ""
    text = clean_text(value)
    if not text:
        return None, text
    unit_match = re.search(
        r"(?i)^(.*?)\s*(mg/l|ug/l|µg/l|μg/l|Î¼g/l|ng/l|g/l|mg/ml|ug/ml|µg/ml|μg/ml|Î¼g/ml|%)\s*$", text
    )
    if unit_match:
        text = unit_match.group(1).strip()
    if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        return None, clean_text(value)
    norm = format(dec, "f")
    return dec, norm


def normalize_unit(value: Any) -> str:
    text = clean_text(value)
    if not text:
        return ""
    return UNIT_ALIASES.get(text, text)


def convert_value(value: Decimal, from_unit: str, to_unit: str, factors: dict[tuple[str, str], Decimal]) -> tuple[Decimal, Decimal | None]:
    if from_unit == to_unit:
        return value, None
    factor = factors.get((from_unit, to_unit))
    if factor is None:
        return value, None
    return value * factor, factor


# --------------------------------------------------------------------------- #
# Cleaning
# --------------------------------------------------------------------------- #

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


def apply_workorder_pre(
    rows: list[dict[str, Any]], directives: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Drop rows / exclude columns named by the workorder, with evidence."""
    changes: list[dict[str, Any]] = []
    drop_specs = directives.get("drop_rows") or []
    if isinstance(drop_specs, dict):
        drop_specs = [drop_specs]
    kept: list[dict[str, Any]] = []
    if drop_specs:
        for rec in rows:
            drop = False
            for spec in drop_specs:
                if not isinstance(spec, dict):
                    continue
                field = spec.get("field")
                value = spec.get("value")
                if field and value is not None and clean_text(rec.get(field)) == clean_text(value):
                    drop = True
                    changes.append({
                        "action": "workorder_drop_row",
                        "field": str(field),
                        "source": locator(rec.get("_source_file"), rec.get("_source_line")),
                        "note": f"workorder directive: drop rows where {field} == {clean_text(value)!r}",
                        "value": clean_text(rec.get(field)),
                    })
                    break
            if not drop:
                kept.append(rec)
    else:
        kept = list(rows)

    excluded = directives.get("exclude_columns") or []
    if isinstance(excluded, str):
        excluded = [excluded]
    excluded = [str(c) for c in excluded]
    if excluded:
        for rec in kept:
            for col in excluded:
                if col in rec:
                    del rec[col]
        changes.append({
            "action": "workorder_exclude_columns",
            "field": ",".join(excluded),
            "source": "workorder",
            "note": f"workorder directive: excluded columns {excluded}",
        })
    return kept, changes


def clean_rows(
    rows: list[dict[str, Any]],
    dictionary: dict[str, Any],
    directives: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply bounded, dictionary- and workorder-driven mechanical repairs.

    Every action is recorded with a file:line locator. Nothing is imputed and
    nothing is silently deleted; duplicates are logged with the kept and dropped
    locators. Returns (cleaned_rows, changes, duplicate_groups).
    """
    fields = field_list(dictionary)
    pk = directives.get("primary_key") or dictionary.get("primary_key") or []
    bounds = dictionary.get("physical_bounds") or {}
    factors = build_conversion_factors(dictionary)
    for spec in directives.get("conversions") or []:
        if isinstance(spec, dict) and spec.get("from") and spec.get("to") and spec.get("factor") is not None:
            try:
                f = Decimal(str(spec["factor"]))
                if f > 0:
                    factors[(str(spec["from"]), str(spec["to"]))] = f
                    factors.setdefault((str(spec["to"]), str(spec["from"])), Decimal(1) / f)
            except (InvalidOperation, ZeroDivisionError):
                pass
    extra_sentinels = set(directives.get("missing_sentinels") or [])
    sentinels = MISSING_SENTINELS | extra_sentinels

    changes: list[dict[str, Any]] = []
    cleaned: list[dict[str, Any]] = []
    seen_keys: dict[str, dict[str, Any]] = {}
    dup_groups: list[dict[str, Any]] = []

    def pk_key(rec: dict[str, Any]) -> str:
        parts = []
        for col in pk or [f.get("name") for f in fields[:2]]:
            raw = rec.get(col, "")
            norm = clean_text(raw)
            if col in ("sampled_on", "date", "date_time"):
                norm, _ = normalize_date(norm)
            parts.append(norm.casefold())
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

    for rec in rows:
        out: dict[str, Any] = {}
        for f in fields:
            name = f.get("name")
            if name is None:
                continue
            raw = rec.get(name, "")
            ftype = f.get("type", "string")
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

        value_field = next((f for f in fields if f.get("name") in ("value", "measure", "result", "concentration")), None)
        if value_field:
            name = value_field["name"]
            raw = rec.get(name, "")
            if is_missing(raw, sentinels):
                subtype = missing_subtype(raw)
                out[name] = None
                out[name + "_missing"] = subtype
                out[name + "_raw"] = clean_text(raw)
                log("mark_missing", rec, name, f"kept missing as {subtype}; raw sentinel {raw!r}; not imputed, not merged with zero",
                    {"missing_type": subtype, "raw": clean_text(raw)})
            else:
                dec, norm = parse_number(raw)
                if dec is None:
                    out[name] = clean_text(raw)
                    out[name + "_parse_error"] = "non_numeric"
                    log("unparseable_value", rec, name, f"value {raw!r} is not numeric; left as text, not imputed",
                        {"raw": clean_text(raw)})
                else:
                    out[name + "_raw_value"] = clean_text(raw)
                    out[name] = norm
                    unit_raw = rec.get("unit", "")
                    unit_norm = normalize_unit(unit_raw)
                    out["unit"] = unit_norm
                    if unit_norm != clean_text(unit_raw):
                        log("unit_normalize", rec, "unit", f"unit alias {unit_raw!r} -> {unit_norm!r}",
                            {"before": clean_text(unit_raw), "after": unit_norm})
                    analyte = normalize_analyte(out.get("analyte", ""))
                    canonical = canonical_unit_for(dictionary, analyte)
                    if canonical and unit_norm and canonical != unit_norm:
                        converted, factor = convert_value(dec, unit_norm, canonical, factors)
                        if factor is not None:
                            out[name] = format(converted, "f").rstrip("0").rstrip(".") if converted == converted.to_integral() else format(converted, "f")
                            out["unit"] = canonical
                            log("unit_convert", rec, name, f"converted {norm} {unit_norm} -> {out[name]} {canonical} (factor {factor})",
                                {"before_value": norm, "before_unit": unit_norm, "after_value": out[name], "after_unit": canonical, "factor": str(factor)})
                        else:
                            log("unit_conversion_missing", rec, "unit",
                                f"no conversion rule {unit_norm!r} -> {canonical!r}; value left in original unit",
                                {"analyte": analyte, "from": unit_norm, "to": canonical})
                    elif canonical and unit_norm and canonical == unit_norm:
                        out["unit"] = canonical
                    if isinstance(bounds, dict):
                        b = bounds.get(analyte) or {}
                        lo, hi = b.get("min"), b.get("max")
                        final_unit = out.get("unit")
                        if (lo is not None or hi is not None) and (final_unit == canonical or canonical is None):
                            try:
                                v = Decimal(str(out[name]))
                                if lo is not None and v < Decimal(str(lo)):
                                    out[name + "_outlier"] = "below_min"
                                    log("flag_outlier", rec, name, f"value {out[name]} below physical min {lo}; kept and flagged",
                                        {"value": str(out[name]), "bound": str(lo), "decision": "keep_and_flag"})
                                elif hi is not None and v > Decimal(str(hi)):
                                    out[name + "_outlier"] = "above_max"
                                    log("flag_outlier", rec, name, f"value {out[name]} above physical max {hi}; kept and flagged",
                                        {"value": str(out[name]), "bound": str(hi), "decision": "keep_and_flag"})
                            except (InvalidOperation, ValueError):
                                pass
        else:
            out["unit"] = normalize_unit(rec.get("unit", ""))

        key = pk_key(out)
        if key in seen_keys:
            kept_loc = locator(seen_keys[key].get("_source_file"), seen_keys[key].get("_source_line"))
            dropped_loc = locator(rec.get("_source_file"), rec.get("_source_line"))
            log("dedupe_drop", rec, pk[0] if pk else "row", f"duplicate primary key {pk_key(out)!r}; kept the earlier row, dropped this one",
                {"key": pk_key(out), "kept": "first_occurrence", "kept_locator": kept_loc, "dropped_locator": dropped_loc})
            group = next((g for g in dup_groups if g["key"] == pk_key(out)), None)
            if group is None:
                group = {"key": pk_key(out), "kept_locator": kept_loc, "dropped_locators": []}
                dup_groups.append(group)
            group["dropped_locators"].append(dropped_loc)
            continue
        seen_keys[key] = rec
        out["_source_file"] = rec.get("_source_file")
        out["_source_line"] = rec.get("_source_line")
        cleaned.append(out)

    return cleaned, changes, dup_groups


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


def quality_report(
    cleaned: list[dict[str, Any]],
    dictionary: dict[str, Any],
    changes: list[dict[str, Any]],
    dup_groups: list[dict[str, Any]],
    data_paths: list[str],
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
    conversions = [c for c in changes if c["action"] == "unit_convert"]
    unparsed = [c for c in changes if c["action"] == "unparseable_value"]
    # Impact scope: rows/columns affected per action type.
    impact_scope: dict[str, Any] = {}
    for c in changes:
        action = c["action"]
        slot = impact_scope.setdefault(action, {"count": 0})
        slot["count"] += 1
    for c in changes:
        if c["action"] == "workorder_exclude_columns":
            impact_scope.setdefault("exclude_columns", {})["columns"] = c["field"].split(",")
    report = {
        "tables": data_paths,
        "row_count": total,
        "field_issues": field_issues,
        "missing_subtypes": subtypes,
        "outliers": outliers,
        "outlier_count": len(outliers),
        "duplicate_rows_dropped": dup_dropped,
        "duplicate_groups": dup_groups,
        "unit_conversions": conversions,
        "unparseable_values": [c.get("source") for c in unparsed],
        "impact_scope": impact_scope,
        "change_count": len(changes),
    }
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


def resolve_one(input_dir: Path, case: dict[str, Any], role_names: tuple[str, ...]) -> Path | None:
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
                        for base in (input_dir, input_dir / "materials"):
                            p = base / val[k]
                            if p.exists():
                                return p
    for p in sorted(input_dir.rglob("*")):
        if not p.is_file():
            continue
        name = p.name.lower()
        if any(k in name for k in role_names):
            return p
    return None


def resolve_many(input_dir: Path, case: dict[str, Any], role_names: tuple[str, ...]) -> list[Path]:
    """Resolve every data table named by the case (supports list-valued and
    multi-key materials), and fall back to discovering data files."""
    out: list[Path] = []
    seen: set[str] = set()
    materials = case.get("materials")

    def add(path: Path) -> None:
        try:
            rp = path.resolve()
        except OSError:
            return
        if rp not in seen and path.is_file():
            seen.add(rp)
            out.append(path)

    def add_value(val: Any) -> None:
        if isinstance(val, str):
            for base in (input_dir, input_dir / "materials", SKILL_DIR):
                p = base / val
                if p.exists():
                    add(p)
        elif isinstance(val, list):
            for item in val:
                add_value(item)
        elif isinstance(val, dict):
            for k in ("path", "file", "source", "files"):
                if isinstance(val.get(k), str):
                    add_value(val[k])
                elif isinstance(val.get(k), list):
                    for item in val[k]:
                        add_value(item)

    if isinstance(materials, dict):
        for role in role_names:
            if role in materials:
                add_value(materials[role])
    # Fallback: discover tabular files by filename keyword.
    if not out:
        for p in sorted(input_dir.rglob("*")):
            if not p.is_file():
                continue
            name = p.name.lower()
            if any(k in name for k in role_names) and p.suffix.lower() in (".csv", ".tsv", ".txt", ".tab"):
                add(p)
    return out


def load_workorder(input_dir: Path, case: dict[str, Any]) -> dict[str, Any]:
    path = resolve_one(input_dir, case, WORKORDER_ROLE_KEYS)
    if path is None:
        return {}
    text, _ = read_text_any(path)
    return extract_workorder_directives(text)


def build_result(
    case: dict[str, Any],
    case_path: Path,
    task_text: str,
    data_paths: list[Path],
    cleaned: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    report: dict[str, Any],
    output_dir: Path,
    artifact_paths: dict[str, str],
    notes: list[str],
) -> dict[str, Any]:
    case_id = case_id_of(case, task_text)
    limits: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []

    if not data_paths:
        limits.append({"code": "no_data_table", "detail": "no data table was found in the case materials"})
    if not case:
        limits.append({"code": "no_case", "detail": "case.json is missing or empty"})

    exceptions = []
    for c in changes:
        if c["action"] in ("mark_missing", "flag_outlier", "dedupe_drop", "unparseable_value", "date_normalize",
                           "workorder_drop_row", "unit_conversion_missing"):
            exceptions.append(c)

    missing_total = sum(v.get("missing", 0) for v in report["field_issues"].values())
    outliers = report["outlier_count"]
    dups = report["duplicate_rows_dropped"]
    if missing_total or outliers or dups or report["unparseable_values"]:
        status = "partial"
        status_reason = (
            f"cleaning completed with explicit exceptions: "
            f"{missing_total} missing value(s), {outliers} outlier(s), "
            f"{dups} duplicate row(s), {len(report['unparseable_values'])} unparseable value(s)"
        )
    elif not data_paths:
        status = "refused"
        status_reason = "no data table to clean"
    else:
        status = "success"
        status_reason = "cleaning completed; no missing, outlier, duplicate or unparseable items remained"

    if status == "partial":
        uncertainty.append({
            "item": "cleaning_result",
            "code": "partial",
            "reason": status_reason,
            "needs_human": True,
        })

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": status_reason,
        "output_contract": {},
        "summary": {
            "row_count": report["row_count"],
            "missing_values": missing_total,
            "missing_subtypes": report["missing_subtypes"],
            "outliers": outliers,
            "duplicate_rows_dropped": dups,
            "duplicate_groups": len(report["duplicate_groups"]),
            "unit_conversions": len(report["unit_conversions"]),
            "input_tables": len(report["tables"]),
        },
        "artifacts": artifact_paths,
        "exceptions": exceptions,
        "uncertainty": uncertainty,
        "sources": [
            {"path": str(case_path), "role": "case"},
            *[{"path": str(p), "role": "data_table"} for p in data_paths],
        ],
        "change_records": changes,
        "limits": limits,
        "verification": [],
        "example_fixture": "EXAMPLE" in str(case.get("label") or "") or str(case_id).startswith("example"),
    }

    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    prefill = {
        "cleaned_table": artifact_paths.get("cleaned_table"),
        "quality_report": artifact_paths.get("quality_report"),
        "change_log": artifact_paths.get("change_log"),
        "exceptions": exceptions,
        "uncertainty": uncertainty,
        "status": status,
    }
    for field in contract_fields(case):
        if field in prefill:
            result["output_contract"][field] = prefill[field]
        else:
            result["output_contract"][field] = None
            uncertainty.append({
                "item": field,
                "code": "draft",
                "reason": "the case output_contract named this field; the skill has no measured value for it on this case",
                "needs_human": True,
            })
    if not contract:
        result["output_contract"]["note"] = "no output_contract was present on the case; fields above follow the challenge runtime contract"

    for check in verify_numbers(cleaned, report):
        result["verification"].append(check)
    for note in notes:
        uncertainty.append({"item": "classify", "code": "note", "reason": note})

    if status == "partial" and not limits:
        limits.append({"code": "partial", "detail": status_reason})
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
    # duplicate groups in the report must match the dropped-row count in changes.
    dup_group_dropped = sum(len(g.get("dropped_locators") or []) for g in report["duplicate_groups"])
    checks.append({
        "name": "duplicate_groups_match_dropped_count",
        "ok": dup_group_dropped == report["duplicate_rows_dropped"],
        "detail": f"group_dropped={dup_group_dropped} report={report['duplicate_rows_dropped']}",
    })
    return checks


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


def main() -> int:
    input_dir, work_dir, output_dir = resolve_paths()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = output_dir / "result.json"
    try:
        case, case_path = find_case(input_dir)
        task_text, _ = load_task(input_dir)
        data_paths = resolve_many(input_dir, case, DATA_ROLE_KEYS)
        dictionary_path = resolve_one(input_dir, case, DICT_ROLE_KEYS)
        directives = load_workorder(input_dir, case)
        notes: list[str] = []
        if not case:
            notes.append("case.json missing or empty")
        if not task_text:
            notes.append("task.md missing")
        if len(data_paths) > 1:
            notes.append(f"{len(data_paths)} data tables were read and merged; cross-table duplicates are deduplicated on the primary key")

        cleaned: list[dict[str, Any]] = []
        changes: list[dict[str, Any]] = []
        dup_groups: list[dict[str, Any]] = []
        dictionary: dict[str, Any] = {}
        if data_paths:
            rows: list[dict[str, Any]] = []
            for p in data_paths:
                rows.extend(parse_tabular(p))
            rows, pre_changes = apply_workorder_pre(rows, directives)
            changes.extend(pre_changes)
            if dictionary_path:
                dictionary = load_dictionary(dictionary_path)
                cleaned, clean_changes, dup_groups = clean_rows(rows, dictionary, directives)
                changes.extend(clean_changes)
            else:
                cleaned = [{k: clean_text(v) for k, v in r.items()} for r in rows]
                for r in cleaned:
                    if "unit" in r:
                        before = r["unit"]
                        r["unit"] = normalize_unit(r["unit"])
                        if r["unit"] != before:
                            changes.append({
                                "action": "unit_normalize", "field": "unit",
                                "source": locator(r.get("_source_file"), r.get("_source_line")),
                                "note": f"unit alias {before!r} -> {r['unit']!r}",
                            })
                notes.append("no dictionary found; applied mechanical text/unit normalization only")

        artifact_paths: dict[str, str] = {}
        if data_paths and cleaned:
            cleaned_csv = output_dir / "cleaned_table.csv"
            with cleaned_csv.open("w", encoding="utf-8", newline="") as fh:
                if cleaned:
                    headers = [k for k in cleaned[0].keys() if not k.startswith("_")]
                    writer = csv.DictWriter(fh, fieldnames=headers, extrasaction="ignore")
                    writer.writeheader()
                    for r in cleaned:
                        writer.writerow({k: r.get(k, "") for k in headers})
            artifact_paths["cleaned_table"] = cleaned_csv.name

        report = quality_report(cleaned, dictionary, changes, dup_groups, [str(p) for p in data_paths])
        report_path = output_dir / "quality_report.json"
        write_json(report_path, report)
        artifact_paths["quality_report"] = report_path.name

        md_lines = ["# Data quality report", "",
                    f"- Input tables: {len(data_paths)}",
                    f"- Rows in cleaned table: {report['row_count']}",
                    f"- Missing values (kept, not imputed): {sum(v.get('missing',0) for v in report['field_issues'].values())}",
                    f"- Missing subtypes: {json.dumps(report['missing_subtypes'], ensure_ascii=False)}",
                    f"- Outliers (flagged, kept): {report['outlier_count']}",
                    f"- Duplicate rows dropped: {report['duplicate_rows_dropped']}",
                    f"- Duplicate groups: {len(report['duplicate_groups'])}",
                    f"- Unit conversions: {len(report['unit_conversions'])}",
                    "", "Field-level issue list:", ""]
        for name, fi in report["field_issues"].items():
            if "missing" in fi:
                md_lines.append(f"- {name}: missing {fi['missing']}/{fi['missing'] + fi['non_missing']} ({fi['missing_rate']})")
            else:
                md_lines.append(f"- {name}: blank {fi['blank']}/{fi['blank'] + fi['non_blank']}")
        if report["duplicate_groups"]:
            md_lines += ["", "Duplicate groups:", ""]
            for g in report["duplicate_groups"]:
                md_lines.append(f"- key {g['key']!r}: kept {g['kept_locator']}, dropped {', '.join(g['dropped_locators'])}")
        md_lines += ["", "Numbers above are recomputed from the cleaned table by `scripts/run.py`."]
        write_text(output_dir / "quality_report.md", "\n".join(md_lines) + "\n")

        change_log_path = output_dir / "change_log.json"
        write_json(change_log_path, changes)
        artifact_paths["change_log"] = change_log_path.name

        rules_path = output_dir / "rules_applied.json"
        write_json(rules_path, {
            "policy": "bounded mechanical repair driven by the dictionary and workorder; missing values are never imputed; outliers are flagged, not deleted; duplicates dropped only on the declared primary key and logged with kept/dropped locators",
            "input_tables": [str(p) for p in data_paths],
            "workorder_directives_applied": list(directives.keys()),
            "changes": changes,
        })
        artifact_paths["rules_applied"] = rules_path.name

        result = build_result(case, case_path, task_text, data_paths, cleaned, changes, report, output_dir, artifact_paths, notes)
        write_json(result_path, result)

        write_json(work_dir / "run_summary.json", {
            "case_id": result["case_id"],
            "status": result["status"],
            "status_reason": result["status_reason"],
            "result": str(result_path),
        })
        print(f"wrote {result_path} status={result['status']} case_id={result['case_id']}", file=sys.stderr)
        return 0
    except Exception as exc:  # noqa: BLE001 — always land an honest result.json
        failed = {
            "case_id": "unknown",
            "status": "undetermined",
            "status_reason": f"skill run failed: {type(exc).__name__}: {exc}",
            "output_contract": {},
            "summary": {},
            "artifacts": {},
            "exceptions": [],
            "uncertainty": [{"item": "result", "code": "draft", "reason": "run ended in an exception; values are empty rather than invented"}],
            "sources": [],
            "change_records": [],
            "limits": [{"code": "exception", "detail": str(exc)}],
            "verification": [],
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
