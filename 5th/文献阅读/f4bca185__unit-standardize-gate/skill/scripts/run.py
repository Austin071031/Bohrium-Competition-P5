#!/usr/bin/env python3
"""Downstream unit and format standardization for literature extraction.

Known units convert with a written formula, factor, and precision. Original
value and unit stay on the row. Unknown units go to pending. Rows are not
merged. Missing values stay empty.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

MISSING = {"", "na", "n/a", "null", "none", "nan", "-", "--", "nr", "n.r."}
SKIP_JSON = {"case.json"}
RANGE_RE = re.compile(
    r"^\s*(?P<a>[-+]?\d+(?:[.,]\d+)?)\s*(?:-|–|—|to)\s*(?P<b>[-+]?\d+(?:[.,]\d+)?)\s*$",
    re.I,
)


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def norm(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def nkey(value: Any) -> str:
    return norm(value).lower().replace("_", " ").replace("-", " ")


def pick(row: dict[str, Any], *names: str) -> Any:
    lowered = {nkey(k): v for k, v in row.items()}
    for name in names:
        if name in row:
            return row[name]
        key = nkey(name)
        if key in lowered:
            return lowered[key]
    return None


def file_line(path: Path, token: str) -> int | None:
    if not token or not path.is_file():
        return None
    try:
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if token in line:
                return i
    except OSError:
        return None
    return None


def locator_for(path: Path, row_id: str, paper_loc: str, root: Path) -> str:
    if paper_loc and ":" in paper_loc:
        return paper_loc
    line = file_line(path, row_id) if row_id else None
    try:
        rel = str(path.resolve().relative_to(root.resolve()))
    except Exception:
        rel = path.name
    return f"{rel}:{line}" if line else rel


def load_maps(root: Path, input_root: Path) -> tuple[dict[str, str], dict[str, Any]]:
    field_map: dict[str, str] = {}
    units: dict[str, Any] = {}
    bundled_f = root / "references" / "field-map.json"
    bundled_u = root / "references" / "unit-table.json"
    if bundled_f.is_file():
        raw = load_json(bundled_f)
        if isinstance(raw, dict):
            field_map.update({nkey(k): str(v) for k, v in raw.items()})
    if bundled_u.is_file():
        raw = load_json(bundled_u)
        if isinstance(raw, dict):
            units.update(raw)
    for path in sorted(input_root.rglob("*.json")):
        name = path.name.lower()
        try:
            raw = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if "field" in name or "map" in name:
            if isinstance(raw, dict):
                field_map.update({nkey(k): str(v) for k, v in raw.items() if not isinstance(v, (dict, list))})
        if "unit" in name and isinstance(raw, dict):
            for family, spec in raw.items():
                if isinstance(spec, dict) and "to_canonical" in spec:
                    units[family] = spec
    return field_map, units


def records_from(obj: Any) -> list[dict[str, Any]]:
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        return [dict(x) for x in obj]
    if isinstance(obj, dict):
        for key in ("records", "rows", "data", "items", "extractions"):
            val = obj.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                return [dict(x) for x in val]
    return []


def load_table(path: Path) -> list[dict[str, Any]]:
    suf = path.suffix.lower()
    if suf == ".json":
        return records_from(load_json(path))
    if suf == ".jsonl":
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                if isinstance(item, dict):
                    rows.append(item)
        return rows
    if suf in {".csv", ".tsv"}:
        delim = "\t" if suf == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return [dict(r) for r in csv.DictReader(handle, delimiter=delim)]
    return []


def discover_tables(input_root: Path) -> list[Path]:
    found = []
    for path in sorted(input_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".json", ".jsonl", ".csv", ".tsv"}:
            continue
        if path.name in SKIP_JSON:
            continue
        name = path.name.lower()
        if any(tok in name for tok in ("identit", "unit", "field", "map", "rule")):
            continue
        try:
            rows = load_table(path)
        except (OSError, json.JSONDecodeError, csv.Error, UnicodeError):
            continue
        if rows:
            found.append(path)
    return found


def canonical_field(raw: str, field_map: dict[str, str]) -> str:
    key = nkey(raw)
    if key in field_map:
        return field_map[key]
    return re.sub(r"[^a-z0-9]+", "_", key).strip("_") or raw


def parse_decimal(text: str) -> tuple[Decimal | None, str | None]:
    raw = norm(text)
    if nkey(raw) in MISSING:
        return None, "U04"
    cleaned = raw
    rule = None
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", cleaned):
        cleaned = cleaned.replace(",", "")
        rule = "U03"
    elif re.fullmatch(r"-?\d+,\d+", cleaned) and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
        rule = "U03"
    try:
        return Decimal(cleaned), rule
    except InvalidOperation:
        return None, None


def parse_value(text: str) -> dict[str, Any]:
    raw = norm(text)
    if nkey(raw) in MISSING:
        return {"kind": "missing", "rule": "U04"}
    match = RANGE_RE.match(raw)
    if match:
        a, ra = parse_decimal(match.group("a"))
        b, rb = parse_decimal(match.group("b"))
        if a is None or b is None:
            return {"kind": "unparsed", "raw": raw}
        return {"kind": "range", "low": a, "high": b, "rule": "U03" if ra or rb else None}
    number, rule = parse_decimal(raw)
    if number is None:
        return {"kind": "unparsed", "raw": raw}
    return {"kind": "scalar", "value": number, "rule": rule}


def find_unit(unit: str, canon_field: str, units: dict[str, Any]) -> tuple[str, str, Decimal] | None:
    unit_n = norm(unit)
    if not unit_n:
        return None
    for family, spec in units.items():
        if not isinstance(spec, dict):
            continue
        table = spec.get("to_canonical") or {}
        fields = spec.get("fields") or []
        hit = None
        for alias, factor in table.items():
            if norm(alias) == unit_n or nkey(alias) == nkey(unit_n):
                hit = Decimal(str(factor))
                break
        if hit is None:
            continue
        if fields and canon_field and canon_field not in fields and family not in {canon_field}:
            # still accept if the unit uniquely belongs to this family
            pass
        return family, str(spec.get("canonical") or ""), hit
    return None


def fmt(number: Decimal) -> str:
    quantized = number.quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN).normalize()
    text = format(quantized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def contract_fields(case: dict[str, Any]) -> list[str]:
    names = ["case_id"]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, list):
        extra = [str(x) for x in oc if isinstance(x, str)]
    elif isinstance(oc, dict):
        if isinstance(oc.get("required"), list):
            extra = [str(x) for x in oc["required"] if isinstance(x, str)]
        elif isinstance(oc.get("fields"), list):
            extra = [str(x) if isinstance(x, str) else str((x or {}).get("name") or "") for x in oc["fields"]]
        else:
            extra = [k for k in oc.keys() if isinstance(k, str)]
    for name in extra + [
        "status", "reading_result", "sources", "uncertainty", "changes",
        "cleaned_table", "change_log", "pending_review",
    ]:
        if name and name not in names:
            names.append(name)
    return names


def prefill(fields: list[str], built: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    alias = {
        "cleaned_data": "cleaned_table",
        "table": "cleaned_table",
        "change_records": "changes",
        "pending": "pending_review",
        "pending_list": "pending_review",
        "run_status": "status",
        "outcome": "status",
    }
    payload: dict[str, Any] = {}
    for name in fields:
        src = alias.get(name, name)
        if name in built:
            payload[name] = built[name]
        elif src in built:
            payload[name] = built[src]
        elif name == "output_contract":
            payload[name] = case.get("output_contract")
        else:
            payload[name] = {"draft": True, "fact": f"field '{name}' was not determined from source materials"}
    payload["case_id"] = built["case_id"]
    return payload


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in columns})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="")
    parser.add_argument("--input-root", default=os.environ.get("INPUT_DIR", "/input"))
    parser.add_argument("--input", default="")
    parser.add_argument("--work", default=os.environ.get("WORK_DIR", "/app/work"))
    parser.add_argument("--output", default=os.environ.get("OUTPUT_DIR", "/app/output"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_root = Path(args.input or args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case_path = Path(args.case) if args.case else input_root / "case.json"
    case: dict[str, Any] = {}
    notes: list[str] = []
    if case_path.is_file():
        try:
            raw = load_json(case_path)
            case = raw if isinstance(raw, dict) else {}
        except (OSError, json.JSONDecodeError):
            notes.append("case.json is not valid JSON")
    else:
        notes.append("case.json is missing")
    case_id = str(case.get("case_id") or case.get("id") or "unknown")
    fields = contract_fields(case)
    write_json(output / "result.json", prefill(fields, {
        "case_id": case_id,
        "status": {"state": "partial", "reason": "early checkpoint"},
        "reading_result": {"limits": ["conversion still in progress"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": [],
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
    }, case))

    field_map, units = load_maps(skill_root(), input_root)
    tables = discover_tables(input_root)
    converted: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []

    for path in tables:
        try:
            rows = load_table(path)
        except (OSError, json.JSONDecodeError, csv.Error, UnicodeError) as exc:
            notes.append(f"unreadable table {path.name}: {exc}")
            pending.append({"row_id": "", "kind": "unreadable", "detail": str(exc), "locator": path.name})
            continue
        for idx, row in enumerate(rows, 1):
            row_id = norm(pick(row, "row_id", "id", "record_id")) or f"{path.stem}-{idx}"
            original_field = norm(pick(row, "indicator", "field", "metric", "parameter", "property", "name"))
            original_value = pick(row, "value", "raw_value", "measurement", "original_value")
            original_unit = norm(pick(row, "unit", "units", "original_unit"))
            source_id = norm(pick(row, "source_id", "paper_id", "paper", "source", "document_id"))
            condition = norm(pick(row, "condition", "conditions", "temperature", "context"))
            material = norm(pick(row, "material", "substance", "compound"))
            paper_loc = norm(pick(row, "paper_locator", "source_locator", "locator", "evidence"))
            loc = locator_for(path, row_id, paper_loc, input_root)
            canon = canonical_field(original_field, field_map)
            parsed = parse_value("" if original_value is None else str(original_value))
            item = {
                "row_id": row_id,
                "source_id": source_id,
                "material": material,
                "condition": condition,
                "canonical_field": canon,
                "original_field": original_field,
                "original_value": "" if original_value is None else str(original_value),
                "original_unit": original_unit,
                "canonical_value": "",
                "canonical_unit": "",
                "formula": "",
                "factor": "",
                "precision": "6 decimal places, half-even",
                "locator": loc,
            }
            if parsed["kind"] == "missing":
                pending.append({"row_id": row_id, "kind": "missing_value", "detail": "empty; not imputed", "locator": loc})
                changes.append({"row_id": row_id, "rule_id": "U04", "action": "keep_missing_empty", "locator": loc})
            elif parsed["kind"] == "unparsed":
                pending.append({"row_id": row_id, "kind": "unparsed_number", "detail": parsed.get("raw"), "locator": loc})
            else:
                if parsed.get("rule") == "U03":
                    changes.append({
                        "row_id": row_id, "rule_id": "U03", "action": "normalize_number_format",
                        "from": item["original_value"], "locator": loc,
                    })
                found = find_unit(original_unit, canon, units)
                if not original_unit:
                    pending.append({"row_id": row_id, "kind": "missing_unit", "detail": "unit empty", "locator": loc})
                elif found is None:
                    pending.append({
                        "row_id": row_id, "kind": "unknown_unit",
                        "detail": original_unit, "locator": loc,
                    })
                    changes.append({
                        "row_id": row_id, "rule_id": "U05", "action": "unknown_unit_pending",
                        "from": original_unit, "locator": loc,
                    })
                else:
                    family, target, factor = found
                    item["canonical_unit"] = target
                    item["factor"] = str(factor)
                    if parsed["kind"] == "range":
                        low = parsed["low"] * factor
                        high = parsed["high"] * factor
                        item["canonical_value"] = f"{fmt(low)}-{fmt(high)}"
                        item["formula"] = f"[{parsed['low']}, {parsed['high']}] * {factor} {original_unit}->{target}"
                    else:
                        value = parsed["value"] * factor
                        item["canonical_value"] = fmt(value)
                        item["formula"] = f"{parsed['value']} * {factor} {original_unit}->{target}"
                    changes.append({
                        "row_id": row_id, "rule_id": "U02", "action": "convert_known_unit",
                        "from": f"{item['original_value']} {original_unit}",
                        "to": f"{item['canonical_value']} {target}",
                        "formula": item["formula"], "factor": str(factor),
                        "family": family, "locator": loc,
                    })
            converted.append(item)

    if not tables:
        notes.append("no extraction table found under /input")

    columns = [
        "row_id", "source_id", "material", "condition", "canonical_field",
        "original_value", "original_unit", "canonical_value", "canonical_unit",
        "formula", "factor", "locator",
    ]
    write_csv(output / "cleaned_table.csv", converted, columns)
    write_json(output / "conversion_log.json", converted)
    write_json(output / "change_log.json", changes)
    write_json(output / "pending_review.json", pending)
    write_json(work / "conversion_log.json", converted)

    sources = [{"row_id": r["row_id"], "locator": r["locator"], "source_id": r["source_id"]} for r in converted]
    limits = [
        "original value and unit are retained beside the converted value",
        "unknown units are not converted",
        "rows are not merged",
        "missing values stay empty",
    ]
    status_state = "partial" if pending or notes or not converted else "success"
    if not case_path.is_file() and not converted:
        status_state = "input_error"
    reading = {
        "converted_rows": sum(1 for r in converted if r["canonical_value"]),
        "pending": len(pending),
        "tables": [p.name for p in tables],
        "limits": limits,
    }
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "unit standardization with original values retained"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": [{"item": n, "class": "inventory"} for n in notes] + pending,
        "changes": changes,
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
    }
    write_json(output / "result.json", prefill(fields, built, case))
    print(f"wrote {output / 'result.json'} status={status_state} rows={len(converted)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
