#!/usr/bin/env python3
"""Upstream source-value ledger for literature extraction cleaning.

Every extracted cell keeps original field, original value, original unit,
source id, and a file:line locator. Field mapping is recorded as an alias.
Original cells are never overwritten. Missing values stay empty.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

MISSING = {"", "na", "n/a", "null", "none", "nan", "-", "--", "nr", "n.r."}
SKIP_JSON = {"case.json"}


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


def load_field_map(root: Path, input_root: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    bundled = root / "references" / "field-map.json"
    if bundled.is_file():
        raw = load_json(bundled)
        if isinstance(raw, dict):
            mapping.update({nkey(k): str(v) for k, v in raw.items()})
    for path in sorted(input_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() != ".json":
            continue
        if "field" not in path.name.lower() and "map" not in path.name.lower():
            continue
        try:
            raw = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(raw, dict):
            mapping.update({nkey(k): str(v) for k, v in raw.items() if not isinstance(v, (dict, list))})
    return mapping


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


def load_identities(input_root: Path, case: dict[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}

    def ingest(obj: Any) -> None:
        if isinstance(obj, dict):
            if "identities" in obj:
                ingest(obj["identities"])
                return
            if "row_identities" in obj:
                ingest(obj["row_identities"])
                return
            rows = records_from(obj)
            if rows:
                for row in rows:
                    rid = norm(pick(row, "row_id", "id"))
                    ident = norm(pick(row, "identity", "row_identity", "identity_key"))
                    if rid and ident:
                        mapping[rid] = ident
                return
            for key, val in obj.items():
                if isinstance(val, str):
                    mapping[str(key)] = val
        elif isinstance(obj, list):
            for item in obj:
                ingest(item)

    if "row_identities" in case:
        ingest(case["row_identities"])
    if "identities" in case:
        ingest(case["identities"])
    for path in sorted(input_root.rglob("*")):
        if path.is_file() and "identit" in path.name.lower() and path.suffix.lower() in {".json", ".csv"}:
            try:
                ingest(load_json(path) if path.suffix.lower() == ".json" else {"records": load_table(path)})
            except (OSError, json.JSONDecodeError, csv.Error):
                continue
    return mapping


def canonical_field(raw: str, field_map: dict[str, str]) -> tuple[str, bool]:
    key = nkey(raw)
    if key in field_map:
        return field_map[key], True
    if raw:
        return re.sub(r"[^a-z0-9]+", "_", key).strip("_") or raw, False
    return "", False


def is_missing(value: Any) -> bool:
    return nkey(value) in MISSING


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
        "reading_result": {"limits": ["ledger still in progress"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": [],
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
    }, case))

    field_map = load_field_map(skill_root(), input_root)
    identities = load_identities(input_root, case)
    tables = discover_tables(input_root)
    ledger: list[dict[str, Any]] = []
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
            page = norm(pick(row, "page", "page_no"))
            material = norm(pick(row, "material", "substance", "compound"))
            condition = norm(pick(row, "condition", "conditions", "temperature", "context"))
            paper_loc = norm(pick(row, "paper_locator", "source_locator", "locator", "evidence"))
            loc = locator_for(path, row_id, paper_loc, input_root)
            canon, mapped = canonical_field(original_field, field_map)
            identity = identities.get(row_id) or "|".join([source_id, condition, material, canon])
            missing = is_missing(original_value)
            item = {
                "row_id": row_id,
                "identity": identity,
                "source_id": source_id,
                "page": page,
                "material": material,
                "condition": condition,
                "original_field": original_field,
                "canonical_field": canon,
                "original_value": "" if original_value is None else str(original_value),
                "original_unit": original_unit,
                "missing": missing,
                "locator": loc,
                "table": path.name,
            }
            ledger.append(item)
            if mapped and original_field and nkey(original_field) != nkey(canon):
                changes.append({
                    "row_id": row_id,
                    "rule_id": "L01",
                    "action": "record_field_alias",
                    "from": original_field,
                    "to": canon,
                    "kept_original": original_field,
                    "locator": loc,
                })
            elif original_field and not mapped:
                pending.append({
                    "row_id": row_id,
                    "kind": "unmapped_field",
                    "detail": original_field,
                    "locator": loc,
                })
            if missing:
                pending.append({
                    "row_id": row_id,
                    "kind": "missing_value",
                    "detail": "original value is empty; not imputed",
                    "locator": loc,
                })
                changes.append({
                    "row_id": row_id,
                    "rule_id": "L04",
                    "action": "keep_missing_empty",
                    "from": original_value,
                    "to": "",
                    "locator": loc,
                })

    if not tables:
        notes.append("no extraction table found under /input")

    columns = [
        "row_id", "identity", "source_id", "page", "material", "condition",
        "canonical_field", "original_field", "original_value", "original_unit", "locator",
    ]
    write_csv(output / "cleaned_table.csv", ledger, columns)
    write_json(output / "source_ledger.json", {"rows": ledger, "n": len(ledger)})
    write_json(output / "change_log.json", changes)
    write_json(output / "pending_review.json", pending)
    write_json(work / "source_ledger.json", {"rows": ledger})

    sources = [{"row_id": r["row_id"], "locator": r["locator"], "source_id": r["source_id"]} for r in ledger]
    limits = [
        "original values and units are never overwritten",
        "this skill records field aliases; it does not convert units",
        "missing values stay empty",
    ]
    status_state = "partial" if pending or notes or not ledger else "success"
    if not case_path.is_file() and not ledger:
        status_state = "input_error"
    reading = {
        "ledger_rows": len(ledger),
        "tables": [p.name for p in tables],
        "unmapped_fields": [p["detail"] for p in pending if p["kind"] == "unmapped_field"],
        "missing_rows": [p["row_id"] for p in pending if p["kind"] == "missing_value"],
        "limits": limits,
    }
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "source-value ledger with original cells retained"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": [{"item": n, "class": "inventory"} for n in notes] + pending,
        "changes": changes,
        "cleaned_table": "cleaned_table.csv",
        "change_log": "change_log.json",
        "pending_review": "pending_review.json",
    }
    write_json(output / "result.json", prefill(fields, built, case))
    print(f"wrote {output / 'result.json'} status={status_state} rows={len(ledger)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
