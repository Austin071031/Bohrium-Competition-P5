#!/usr/bin/env python3
"""literature-data-clean: classify, bounded repair, verify, prefill, one command."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

RULES = {
    "R01": "Map known synonym field names to a canonical name.",
    "R02": "Convert a known unit; keep original value and write the formula.",
    "R03": "Normalize superficial number format only.",
    "R04": "Keep missing values empty; never impute.",
    "R05": "Unknown units are pending; do not invent a conversion.",
    "R06": "Flag equivalent rows that share an identity key as duplicate extractions.",
    "R07": "Flag conflicting values under the same identity; do not adjudicate.",
}

TEXT_TABLE_SUFFIXES = {".json", ".jsonl", ".csv", ".tsv", ".md", ".txt"}


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm_space(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def norm_key(value: Any) -> str:
    return norm_space(value).lower().replace("_", " ").replace("-", " ")


def parse_number(raw: Any) -> tuple[Decimal | None, str | None, str]:
    """Return (number, rule_or_none, normalized_text). Missing stays missing."""
    text = norm_space(raw)
    if text == "" or text.lower() in {"na", "n/a", "null", "none", "nan", "-"}:
        return None, "R04", ""
    cleaned = text.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text) else text
    if re.fullmatch(r"-?\d+,\d+", cleaned) and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
        rule = "R03"
    else:
        rule = "R03" if cleaned != text else None
    try:
        return Decimal(cleaned), rule, cleaned
    except InvalidOperation:
        return None, None, text


def file_line_for_token(path: Path, token: str) -> int | None:
    if not path or not path.is_file() or not token:
        return None
    try:
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if token in line:
                return i
    except OSError:
        return None
    return None


def locator(path: Path | None, line: int | None, row_id: str = "") -> str:
    if path and line:
        return f"{path.name}:{line}"
    if path and row_id:
        found = file_line_for_token(path, row_id)
        if found:
            return f"{path.name}:{found}"
        return f"{path.name}"
    return row_id or "unknown"


# ---- input discovery -------------------------------------------------------

def read_case(input_dir: Path) -> tuple[dict[str, Any], Path | None]:
    case_path = input_dir / "case.json"
    if case_path.is_file():
        data = load_json(case_path)
        if isinstance(data, dict):
            return data, case_path
        return {"_wrapped": data}, case_path
    return {}, None


def iter_named_paths(case: dict[str, Any], input_dir: Path) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()

    def add(raw: Any) -> None:
        if isinstance(raw, list):
            for item in raw:
                add(item)
            return
        if isinstance(raw, dict):
            for key in ("path", "file", "uri", "location"):
                if key in raw:
                    add(raw[key])
            return
        text = norm_space(raw)
        if not text:
            return
        text = text.replace("file://", "")
        candidates = []
        p = Path(text)
        candidates.append(p if p.is_absolute() else input_dir / text)
        if text.startswith("/input/"):
            candidates.append(input_dir / text[len("/input/"):])
        for cand in candidates:
            try:
                resolved = cand.resolve()
            except OSError:
                continue
            if resolved in seen or not resolved.is_file():
                continue
            seen.add(resolved)
            found.append(resolved)

    for key in (
        "materials",
        "artifacts",
        "files",
        "records",
        "extraction_records",
        "data",
        "tables",
        "unit_rules",
        "row_identities",
        "identities",
        "inputs",
        "resources",
    ):
        if key in case:
            add(case[key])
    return found


def looks_like_records(obj: Any) -> bool:
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        return True
    if isinstance(obj, dict):
        for key in ("records", "rows", "data", "items", "extractions"):
            val = obj.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                return True
    return False


def records_from_obj(obj: Any) -> list[dict[str, Any]]:
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        return [dict(row) for row in obj]
    if isinstance(obj, dict):
        for key in ("records", "rows", "data", "items", "extractions"):
            val = obj.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                return [dict(row) for row in val]
    return []


def load_table(path: Path) -> tuple[list[dict[str, Any]], str]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        obj = load_json(path)
        return records_from_obj(obj), "json"
    if suffix == ".jsonl":
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                rows.append(item)
        return rows, "jsonl"
    if suffix in {".csv", ".tsv"}:
        delim = "\t" if suffix == ".tsv" else ","
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delim)
            return [dict(row) for row in reader], "csv"
    return [], "other"


def discover_record_files(input_dir: Path, case: dict[str, Any], named: list[Path]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved in seen or not resolved.is_file():
            return
        if resolved.name in {"case.json"}:
            # only if it itself contains records
            try:
                obj = load_json(resolved)
            except (OSError, json.JSONDecodeError):
                return
            if records_from_obj(obj if not (isinstance(obj, dict) and "_wrapped" in obj) else obj.get("_wrapped")):
                seen.add(resolved)
                files.append(resolved)
            return
        seen.add(resolved)
        files.append(resolved)

    for path in named:
        if path.suffix.lower() in {".json", ".jsonl", ".csv", ".tsv"}:
            add(path)
    for key in ("records", "extraction_records", "data", "rows"):
        if looks_like_records(case.get(key)):
            add(input_dir / "case.json")
            break
    # scan /input for tables that look like extraction rows
    if input_dir.is_dir():
        for path in sorted(input_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".json", ".jsonl", ".csv", ".tsv"}:
                continue
            if path.name == "case.json":
                continue
            # skip obvious rule/identity files later if they don't look like records
            try:
                rows, _ = load_table(path)
            except (OSError, json.JSONDecodeError, csv.Error):
                continue
            if rows:
                add(path)
    return files


def load_identities(paths: list[Path], case: dict[str, Any]) -> dict[str, str]:
    """Map a row_id -> organizer identity string."""
    mapping: dict[str, str] = {}

    def ingest(obj: Any) -> None:
        if isinstance(obj, dict):
            if all(isinstance(v, str) for v in obj.values()) and obj and "row_id" not in {k.lower() for k in list(obj)[:3]}:
                # maybe {row_id: identity}
                if "identities" in obj:
                    ingest(obj["identities"])
                    return
                if "row_identities" in obj:
                    ingest(obj["row_identities"])
                    return
                for key, val in obj.items():
                    if key in {"canonical", "rules"}:
                        continue
                    mapping[str(key)] = str(val)
                return
            rows = records_from_obj(obj)
            if rows:
                for row in rows:
                    rid = norm_space(row.get("row_id") or row.get("id") or row.get("rowId"))
                    ident = norm_space(
                        row.get("identity")
                        or row.get("row_identity")
                        or row.get("identity_id")
                        or row.get("identity_key")
                    )
                    if rid and ident:
                        mapping[rid] = ident
                return
        if isinstance(obj, list):
            for item in obj:
                ingest(item)

    if "row_identities" in case:
        ingest(case["row_identities"])
    if "identities" in case:
        ingest(case["identities"])
    for path in paths:
        name = path.name.lower()
        if "identit" not in name and "row_id" not in name:
            continue
        try:
            if path.suffix.lower() in {".json", ".jsonl"}:
                if path.suffix.lower() == ".jsonl":
                    ingest([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])
                else:
                    ingest(load_json(path))
            elif path.suffix.lower() in {".csv", ".tsv"}:
                rows, _ = load_table(path)
                ingest({"records": rows})
        except (OSError, json.JSONDecodeError, csv.Error):
            continue
    return mapping


def load_extra_unit_aliases(paths: list[Path], case: dict[str, Any], units: dict[str, Any]) -> None:
    """Organizer unit rules may add aliases; they do not replace scientific judgement."""

    def add_alias(unit: str, family: str, factor: Any) -> None:
        if family not in units or not isinstance(units[family], dict):
            return
        table = units[family].setdefault("to_canonical", {})
        try:
            table[unit] = float(factor)
        except (TypeError, ValueError):
            return

    objs: list[Any] = []
    if isinstance(case.get("unit_rules"), (dict, list)):
        objs.append(case["unit_rules"])
    for path in paths:
        if "unit" not in path.name.lower():
            continue
        try:
            if path.suffix.lower() == ".json":
                objs.append(load_json(path))
        except (OSError, json.JSONDecodeError):
            continue
    for obj in objs:
        if isinstance(obj, dict):
            # {unit: {family, to_canonical}} or {aliases: [...]}
            if "to_canonical" in obj and "canonical" in obj:
                continue
            for key, val in obj.items():
                if isinstance(val, dict) and "family" in val and "to_canonical" in val:
                    add_alias(key, str(val["family"]), val["to_canonical"])
                elif isinstance(val, dict):
                    for unit, factor in val.items():
                        if isinstance(factor, (int, float, str)):
                            add_alias(str(unit), str(key), factor)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict) and "unit" in item:
                    add_alias(str(item["unit"]), str(item.get("family", "")), item.get("to_canonical", item.get("factor")))


# ---- cleaning --------------------------------------------------------------

def pick(row: dict[str, Any], *names: str) -> Any:
    lowered = {norm_key(k): v for k, v in row.items()}
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
        key = norm_key(name)
        if key in lowered and lowered[key] not in (None, ""):
            return lowered[key]
    # last pass including empty
    for name in names:
        if name in row:
            return row[name]
        key = norm_key(name)
        if key in lowered:
            return lowered[key]
    return None


def canonical_indicator(raw: str, field_map: dict[str, str]) -> tuple[str, str | None, bool]:
    key = norm_key(raw)
    if not key:
        return "", None, False
    if key in field_map:
        canon = field_map[key]
        rule = "R01" if norm_space(raw) != canon else None
        return canon, rule, True
    # already canonical (underscore form listed as value)
    values = set(field_map.values())
    underscored = key.replace(" ", "_")
    if underscored in values:
        return underscored, None, True
    return underscored, None, False


def unit_lookup(unit: str, units: dict[str, Any]) -> tuple[str | None, str | None, float | None]:
    text = norm_space(unit)
    if not text:
        return None, None, None
    for family, spec in units.items():
        table = spec.get("to_canonical") or {}
        for alias, factor in table.items():
            if norm_space(alias) == text or norm_key(alias) == norm_key(text):
                return family, spec.get("canonical"), float(factor)
    return None, None, None


def apply_conversion(number: Decimal, factor: float, canonical_unit: str, original_unit: str) -> tuple[str, str]:
    converted = (number * Decimal(str(factor))).normalize()
    text = format(converted, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    formula = f"value_canonical = value_original * {factor}  ({original_unit} -> {canonical_unit})"
    return text, formula


def identity_key(row: dict[str, Any], ident_map: dict[str, str], indicator: str) -> str:
    rid = norm_space(pick(row, "row_id", "id", "rowId") or "")
    if rid and rid in ident_map:
        return ident_map[rid]
    provided = norm_space(
        pick(row, "identity", "row_identity", "identity_id", "identity_key") or ""
    )
    if provided:
        return provided
    source = norm_space(pick(row, "source_id", "source", "paper_id", "doc_id") or "")
    condition = norm_space(pick(row, "condition", "conditions", "context", "experiment") or "")
    material = norm_space(pick(row, "material", "substance", "sample") or "")
    return " | ".join([source, condition, material, indicator])


def clean_rows(
    raw_rows: list[tuple[dict[str, Any], Path]],
    field_map: dict[str, str],
    units: dict[str, Any],
    ident_map: dict[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    cleaned: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    classifications: list[dict[str, Any]] = []

    def add_change(row_id: str, loc: str, rule: str, field: str, before: Any, after: Any, note: str) -> None:
        changes.append({
            "row_id": row_id,
            "locator": loc,
            "rule_id": rule,
            "rule": RULES[rule],
            "field": field,
            "before": before,
            "after": after,
            "note": note,
        })

    def add_pending(row_id: str, loc: str, kind: str, rule: str, detail: str) -> None:
        pending.append({
            "row_id": row_id,
            "locator": loc,
            "kind": kind,
            "rule_id": rule,
            "detail": detail,
        })

    for row, path in raw_rows:
        row_id = norm_space(pick(row, "row_id", "id", "rowId") or "") or f"anon-{len(cleaned)+1}"
        line = file_line_for_token(path, row_id) if path else None
        loc = locator(path, line, row_id)
        indicator_raw = pick(row, "indicator", "indicator_raw", "metric", "field", "name", "variable")
        value_raw = pick(row, "value", "value_raw", "val", "measurement")
        unit_raw = pick(row, "unit", "unit_raw", "units")
        source_id = norm_space(pick(row, "source_id", "source", "paper_id", "doc_id") or "")
        condition = norm_space(pick(row, "condition", "conditions", "context", "experiment") or "")
        material = norm_space(pick(row, "material", "substance", "sample") or "")
        page = pick(row, "page", "page_no", "page_number")
        excerpt = pick(row, "locator", "location", "span", "evidence", "quote")

        indicator, ind_rule, mapped = canonical_indicator(norm_space(indicator_raw), field_map)
        if not indicator:
            add_pending(row_id, loc, "missing_indicator", "R04", "Indicator name is empty.")
            classifications.append({"row_id": row_id, "class": "missing_indicator", "locator": loc})
        elif ind_rule == "R01":
            add_change(row_id, loc, "R01", "indicator", indicator_raw, indicator, "synonym mapped")
            classifications.append({"row_id": row_id, "class": "field_variant", "locator": loc})
        elif not mapped:
            add_pending(row_id, loc, "unmapped_field", "R01", f"Unmapped indicator left as '{indicator}'.")
            classifications.append({"row_id": row_id, "class": "unmapped_field", "locator": loc})

        number, num_rule, value_text = parse_number(value_raw)
        if value_text == "" and number is None:
            add_pending(row_id, loc, "missing_value", "R04", "Value is empty; left blank.")
            classifications.append({"row_id": row_id, "class": "missing_value", "locator": loc})
            if num_rule:
                add_change(row_id, loc, "R04", "value", value_raw, "", "missing kept empty")
        elif number is None:
            add_pending(row_id, loc, "unparsed_value", "R04", f"Value '{value_raw}' is not a number; left as text.")
            classifications.append({"row_id": row_id, "class": "unparsed_value", "locator": loc})
        elif num_rule == "R03":
            add_change(row_id, loc, "R03", "value", value_raw, value_text, "format normalized")
            classifications.append({"row_id": row_id, "class": "format_variant", "locator": loc})

        unit_text = norm_space(unit_raw)
        family, canonical_unit, factor = unit_lookup(unit_text, units) if unit_text else (None, None, None)
        value_canonical = ""
        unit_canonical = ""
        formula = ""
        if number is None:
            pass
        elif not unit_text:
            add_pending(row_id, loc, "missing_unit", "R05", "Unit is empty; value kept, no conversion.")
            classifications.append({"row_id": row_id, "class": "missing_unit", "locator": loc})
        elif factor is None:
            add_pending(row_id, loc, "unknown_unit", "R05", f"Unit '{unit_text}' is not in the conversion table.")
            classifications.append({"row_id": row_id, "class": "unknown_unit", "locator": loc})
        else:
            value_canonical, formula = apply_conversion(number, factor, canonical_unit or "", unit_text)
            unit_canonical = canonical_unit or ""
            if factor == 1 and unit_canonical == unit_text:
                value_canonical = value_text
                unit_canonical = unit_text
                formula = ""
            else:
                add_change(
                    row_id, loc, "R02", "unit",
                    f"{value_text} {unit_text}",
                    f"{value_canonical} {unit_canonical}",
                    formula,
                )
                classifications.append({"row_id": row_id, "class": "unit_converted", "locator": loc})

        ident = identity_key(row, ident_map, indicator)
        cleaned.append({
            "row_id": row_id,
            "identity_key": ident,
            "source_id": source_id,
            "condition": condition,
            "material": material,
            "indicator_raw": norm_space(indicator_raw),
            "indicator": indicator,
            "value_raw": "" if value_raw is None else str(value_raw),
            "value_normalized": value_text,
            "unit_raw": unit_text,
            "value_canonical": value_canonical,
            "unit_canonical": unit_canonical,
            "conversion_formula": formula,
            "page": "" if page is None else str(page),
            "locator": loc,
            "source_locator": "" if excerpt is None else str(excerpt),
            "source_file": path.name if path else "",
        })

    # R06 / R07 by identity key, only among rows that have a comparable canonical or raw value
    by_key: dict[str, list[dict[str, Any]]] = {}
    for item in cleaned:
        by_key.setdefault(item["identity_key"], []).append(item)

    def comparable(item: dict[str, Any]) -> str:
        unit = item["unit_canonical"] or item["unit_raw"]
        raw = item["value_canonical"] or item["value_normalized"]
        if not raw or not unit:
            return ""
        try:
            num = Decimal(str(raw))
            rendered = format(num.normalize(), "f")
            if "." in rendered:
                rendered = rendered.rstrip("0").rstrip(".")
            return f"{rendered}|{unit}"
        except (InvalidOperation, ValueError):
            return f"{raw}|{unit}"

    for key, group in by_key.items():
        if len(group) < 2:
            continue
        values = [comparable(item) for item in group]
        present = [v for v in values if v]
        if len(present) < 2:
            continue
        unique = set(present)
        ids = [item["row_id"] for item in group]
        loc = group[0]["locator"]
        if len(unique) == 1:
            for item in group:
                add_pending(
                    item["row_id"], item["locator"], "duplicate_extraction", "R06",
                    f"Same identity_key as {ids}; values are equivalent. Not a merge of different conditions.",
                )
                classifications.append({"row_id": item["row_id"], "class": "duplicate_extraction", "locator": item["locator"]})
        else:
            for item in group:
                add_pending(
                    item["row_id"], item["locator"], "value_conflict", "R07",
                    f"Same identity_key {key!r} has disagreeing values {sorted(unique)}; left unmerged.",
                )
                classifications.append({"row_id": item["row_id"], "class": "value_conflict", "locator": item["locator"]})
    return cleaned, changes, pending, classifications


# ---- delivery + contract ---------------------------------------------------

def write_table(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "row_id", "identity_key", "source_id", "condition", "material",
        "indicator", "indicator_raw", "value_canonical", "unit_canonical",
        "value_raw", "value_normalized", "unit_raw", "conversion_formula",
        "page", "locator", "source_locator", "source_file",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def draft(reason: str, observed: Any = None) -> dict[str, Any]:
    return {"draft": True, "observed": observed, "reason": reason}


def prefill_result(
    case: dict[str, Any],
    case_path: Path | None,
    cleaned: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    pending: list[dict[str, Any]],
    limits: list[str],
    outcome: str,
    status_reason: str,
) -> dict[str, Any]:
    case_id = ""
    if isinstance(case, dict):
        for key in ("case_id", "caseId", "id"):
            val = case.get(key)
            if isinstance(val, str) and val.strip() and val not in {"case.json"}:
                case_id = val.strip()
                break
        oc_probe = case.get("output_contract")
        if not case_id and isinstance(oc_probe, dict):
            val = oc_probe.get("case_id") or oc_probe.get("caseId")
            if isinstance(val, str) and val.strip():
                case_id = val.strip()
    if not case_id:
        case_id_obj = draft("case.json has no case_id; not invented", None)
    else:
        case_id_obj = case_id

    sources = []
    for row in cleaned:
        sources.append({
            "row_id": row["row_id"],
            "locator": row["locator"],
            "source_id": row["source_id"],
            "page": row["page"],
            "source_locator": row["source_locator"],
            "evidence": row["locator"],
        })
    uncertainty = [
        {"row_id": p["row_id"], "locator": p["locator"], "kind": p["kind"], "detail": p["detail"]}
        for p in pending
    ]
    filled: dict[str, Any] = {
        "case_id": case_id_obj if isinstance(case_id_obj, str) else "",
        "outcome": outcome,
        "status": outcome,
        "status_reason": status_reason,
        "summary": status_reason,
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": limits,
        "notes": status_reason,
    }
    # aliases often seen in reading-task contracts
    alias = {
        "cleaned_data": "cleaned_table.csv",
        "cleaned_data_table": "cleaned_table.csv",
        "table": "cleaned_table.csv",
        "change_records": changes,
        "changes": changes,
        "pending": "pending_review.json",
        "pending_list": "pending_review.json",
        "to_confirm": "pending_review.json",
        "run_status": outcome,
        "result_file": "result.json",
    }
    for key, val in alias.items():
        filled.setdefault(key, val)

    result: dict[str, Any] = {
        "case_id": case_id_obj if isinstance(case_id_obj, str) else case_id_obj,
        "outcome": outcome,
        "status": outcome,
        "status_reason": status_reason,
        "summary": status_reason,
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": limits,
        "notes": status_reason,
    }
    if isinstance(case_id_obj, dict):
        result["case_id"] = case_id_obj  # draft object, honest

    oc = case.get("output_contract") if isinstance(case, dict) else None
    if isinstance(oc, dict):
        filled_oc: dict[str, Any] = {}
        for key, original in oc.items():
            if key in filled and filled[key] not in (None, ""):
                filled_oc[key] = filled[key]
            elif original not in (None, ""):
                filled_oc[key] = original
            else:
                filled_oc[key] = draft(
                    f"output_contract field '{key}' could not be determined from the inputs",
                    observed=original if original not in (None, "") else None,
                )
        result["output_contract"] = filled_oc
        # hoist contract fields onto the top level without wiping case_id or known outputs
        for key, val in filled_oc.items():
            if key == "case_id" and result.get("case_id") not in (None, "", {}):
                continue
            if key not in result or result[key] in (None, ""):
                result[key] = val
    else:
        result["output_contract"] = {
            "case_id": result["case_id"],
            "outcome": outcome,
            "status": outcome,
            "cleaned_table": "cleaned_table.csv",
            "change_log": "change_log.json",
            "pending_review": "pending_review.json",
            "sources": sources,
            "uncertainty": uncertainty,
            "change_records": changes,
        }
        if oc is not None:
            result["output_contract_note"] = draft(
                "case output_contract was not an object; recorded observed type and wrote the skeleton fields",
                observed=type(oc).__name__,
            )
    if case_path:
        result["case_source"] = case_path.name
    return result


def verify(output_dir: Path, result: dict[str, Any]) -> list[str]:
    problems = []
    for name in ("result.json", "cleaned_table.csv", "change_log.json", "pending_review.json"):
        path = output_dir / name
        if not path.is_file():
            problems.append(f"missing {name}")
            continue
        if name.endswith(".json"):
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                problems.append(f"{name} is not valid JSON: {exc}")
        if name.endswith(".csv"):
            text = path.read_text(encoding="utf-8")
            if "row_id" not in text.splitlines()[0] if text.strip() else True:
                problems.append(f"{name} header missing row_id")
    if "output_contract" not in result:
        problems.append("result.json missing output_contract")
    if "case_id" not in result:
        problems.append("result.json missing case_id")
    for rec in result.get("change_records") or []:
        loc = str(rec.get("locator") or "")
        if ":" not in loc:
            problems.append(f"change record {rec.get('row_id')} missing file:line locator")
            break
    return problems


def run(input_dir: Path, work_dir: Path, output_dir: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    limits = [
        "Skeleton probe: only numbered mechanical rules; no scientific conflict adjudication.",
        "Different sources or conditions are never merged.",
        "Missing values are left empty.",
        "Unknown units are not converted.",
    ]
    case, case_path = read_case(input_dir)
    task_path = input_dir / "task.md"
    task_text = task_path.read_text(encoding="utf-8") if task_path.is_file() else ""
    (work_dir / "task_preview.txt").write_text(task_text[:4000], encoding="utf-8")

    root = skill_root()
    field_map = {norm_key(k): v for k, v in load_json(root / "resources/field_map.json").items()}
    units = load_json(root / "resources/unit_conversions.json")
    named = iter_named_paths(case, input_dir)
    load_extra_unit_aliases(named, case, units)
    ident_map = load_identities(named + (list(input_dir.rglob("*")) if input_dir.is_dir() else []), case)

    record_files = discover_record_files(input_dir, case, named)
    # avoid treating identity/unit files as primary records if they have no indicator/value
    raw_rows: list[tuple[dict[str, Any], Path]] = []
    skipped_files: list[str] = []
    loaded_files: list[str] = []
    if looks_like_records(case.get("records") or case.get("extraction_records") or case.get("data") or case.get("rows")):
        blob = case.get("records") or case.get("extraction_records") or case.get("data") or case.get("rows")
        for row in records_from_obj(blob if not isinstance(blob, dict) else blob):
            raw_rows.append((row, case_path or input_dir / "case.json"))
        loaded_files.append("case.json")

    for path in record_files:
        if path.name == "case.json" and loaded_files:
            continue
        try:
            rows, kind = load_table(path)
        except (OSError, json.JSONDecodeError, csv.Error) as exc:
            skipped_files.append(f"{path.name}: {exc}")
            continue
        useful = []
        for row in rows:
            keys = {norm_key(k) for k in row}
            if keys & {"indicator", "indicator raw", "metric", "value", "value raw", "unit", "unit raw", "field", "variable"}:
                useful.append(row)
        name_l = path.name.lower()
        if not useful and ("identit" in name_l or "unit" in name_l and "record" not in name_l):
            skipped_files.append(f"{path.name}: treated as auxiliary (identity/unit rules), not a record table")
            continue
        use = useful or rows
        for row in use:
            raw_rows.append((row, path))
        loaded_files.append(path.name)

    write_json(work_dir / "discovery.json", {
        "case_path": str(case_path) if case_path else None,
        "loaded_files": loaded_files,
        "skipped_files": skipped_files,
        "n_raw_rows": len(raw_rows),
    })

    if not input_dir.exists():
        outcome, reason = "failed", f"Input directory not found: {input_dir}"
    elif not raw_rows:
        outcome, reason = "failed", (
            "No extraction records found under the input directory or case.json. "
            f"skipped={skipped_files or 'none'}"
        )
    else:
        outcome, reason = "partial", (
            f"Wrote a cleaned table from {len(raw_rows)} input row(s) in {loaded_files}. "
            "This is a mechanical skeleton: conflicts are listed, not adjudicated; "
            "coverage of official case formats may be incomplete."
        )

    cleaned, changes, pending, classifications = clean_rows(raw_rows, field_map, units, ident_map)
    write_json(work_dir / "classifications.json", classifications)
    write_table(output_dir / "cleaned_table.csv", cleaned)
    write_json(output_dir / "change_log.json", changes)
    write_json(output_dir / "pending_review.json", pending)

    result = prefill_result(case, case_path, cleaned, changes, pending, limits, outcome, reason)
    write_json(output_dir / "result.json", result)
    problems = verify(output_dir, result)
    if problems:
        result.setdefault("delivery_check", [])
        result["delivery_check"] = problems
        # keep outcome honest but still leave the file on disk
        if result.get("outcome") != "failed":
            result["outcome"] = "partial"
            result["status"] = "partial"
            result["status_reason"] = (result.get("status_reason") or "") + " Delivery issues: " + "; ".join(problems)
        write_json(output_dir / "result.json", result)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clean literature extraction records.")
    parser.add_argument("--input", default="/input", type=Path)
    parser.add_argument("--work", default="/app/work", type=Path)
    parser.add_argument("--output", default="/app/output", type=Path)
    args = parser.parse_args(argv)
    try:
        return run(args.input, args.work, args.output)
    except Exception as exc:  # last-resort honest result
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        result = {
            "case_id": draft("run failed before case_id could be read", None),
            "output_contract": {"case_id": draft("run failed before contract prefill", None)},
            "outcome": "failed",
            "status": "failed",
            "status_reason": f"{type(exc).__name__}: {exc}",
            "sources": [],
            "uncertainty": [{"kind": "run_failure", "detail": str(exc)}],
            "change_records": [],
            "limits": ["Skeleton aborted on an unexpected exception; see status_reason."],
        }
        write_json(output_dir / "result.json", result)
        # still exit 0 if the main file landed, so the harness can read the honest failure
        return 0


if __name__ == "__main__":
    sys.exit(main())
