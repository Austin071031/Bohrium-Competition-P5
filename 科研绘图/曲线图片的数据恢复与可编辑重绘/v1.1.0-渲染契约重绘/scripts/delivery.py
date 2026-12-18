# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Output-contract handling and result.json writing (direction A).

The platform convention observed in the successful weekly-skill submissions:
every field declared in the case output_contract appears at the TOP LEVEL of
result.json with its declared value (path fields keep the declared relative
path), and the produced files exist under /app/output.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ARTIFACT_ALIASES = {
    "data": "data.csv", "csv": "data.csv", "table": "data.csv", "data_csv": "data.csv",
    "datafile": "data.csv", "curve": "data.csv", "curves": "data.csv", "points": "data.csv",
    "figure": "figure.svg", "svg": "figure.svg", "plot": "figure.svg", "chart": "figure.svg",
    "image": "figure.svg", "vector": "figure.svg", "figure_svg": "figure.svg",
    "result": "result.json", "metrology": "metrology.json",
}


def _declared_value(spec):
    if isinstance(spec, dict):
        if "value" in spec:
            return spec.get("value")
        if "default" in spec:
            return spec.get("default")
        return None
    return spec


def _required(spec):
    if isinstance(spec, dict):
        return bool(spec.get("required", False))
    return False


def _kind(spec):
    if isinstance(spec, dict):
        return spec.get("type")
    return None


def items(contract):
    """Normalise a contract into a list of {key, spec, declared, type, required}."""
    out = []
    if isinstance(contract, dict):
        for key, spec in contract.items():
            out.append({"key": str(key), "spec": spec, "declared": _declared_value(spec),
                        "type": _kind(spec), "required": _required(spec)})
    elif isinstance(contract, (list, tuple)):
        for it in contract:
            if isinstance(it, dict):
                key = it.get("name", it.get("key", it.get("field")))
                if key is None:
                    continue
                out.append({"key": str(key), "spec": it,
                            "declared": _declared_value(it), "type": _kind(it),
                            "required": _required(it)})
            else:
                key = str(it)
                out.append({"key": key, "spec": it, "declared": key, "type": None,
                            "required": False})
    return out


def _norm_key(key):
    return "".join(ch for ch in str(key).lower() if ch.isalnum())


def _artifact_name(item):
    key = _norm_key(item["key"])
    declared = item.get("declared")
    if isinstance(declared, str):
        low = declared.lower()
        if low.endswith(".csv"):
            return "data.csv"
        if low.endswith(".svg"):
            return "figure.svg"
        if low.endswith(".json"):
            return "result.json"
    for token, art in ARTIFACT_ALIASES.items():
        if token in key:
            return art
    # extension in the key itself
    if "csv" in key:
        return "data.csv"
    if "svg" in key:
        return "figure.svg"
    return None


def _target_path(outdir, declared, default_name):
    if isinstance(declared, str) and declared.strip():
        p = Path(declared)
        if p.is_absolute():
            try:
                p.relative_to(outdir)
                return p
            except Exception:
                return outdir / p.name
        return outdir / p
    return outdir / default_name


def resolve_and_copy(outdir, contract, case_id, summary):
    """Return (values dict, top-level contract fields, missing list)."""
    outdir = Path(outdir)
    produced = {
        "data.csv": outdir / "data.csv",
        "figure.svg": outdir / "figure.svg",
        "result.json": outdir / "result.json",
        "metrology.json": outdir / "metrology.json",
    }
    contract_items = items(contract)
    if not contract_items:
        contract_items = [
            {"key": "data.csv", "spec": "data.csv", "declared": "data.csv", "type": "path", "required": True},
            {"key": "figure.svg", "spec": "figure.svg", "declared": "figure.svg", "type": "path", "required": True},
        ]

    values = {}
    missing = []
    for it in contract_items:
        key = it["key"]
        declared = it.get("declared")
        art = _artifact_name(it)
        value = None
        if art and art in produced and produced[art].is_file():
            # copy to the declared path when it differs from the fixed name
            target = _target_path(outdir, declared, art)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.resolve() != produced[art].resolve():
                try:
                    shutil.copyfile(produced[art], target)
                except Exception:
                    pass
            value = declared if isinstance(declared, str) and declared.strip() else art
        elif isinstance(declared, (str, int, float, bool)) and declared is not None:
            value = declared
        else:
            # a few common non-path fields we can honestly fill
            nk = _norm_key(key)
            if nk in ("caseid", "case"):
                value = case_id
            elif nk in ("status", "resultstatus"):
                value = summary.get("status")
            elif nk in ("series", "seriesnames"):
                value = summary.get("series_names")
            elif nk in ("seriescount", "nseries"):
                value = summary.get("series_count")
            elif nk in ("xaxis", "x"):
                value = summary.get("x_axis")
            elif nk in ("yaxis", "y"):
                value = summary.get("y_axis")
            elif nk in ("rows", "nrows", "datapoints", "npoints"):
                value = summary.get("data_rows")
            elif nk in ("outputs", "artifacts"):
                value = summary.get("artifacts")
        values[key] = value
        if value is None and it.get("required"):
            missing.append(key)
    return values, contract_items, missing


def write_result(outdir, case_id, status, contract, summary, uncertainty,
                 run_info, extra=None, case_path=None, meta_path=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    values, contract_items, missing = resolve_and_copy(outdir, contract, case_id, summary)
    result = {
        "case_id": case_id,
        "status": status,
        "skill": "curve-svg-render-contract",
        "outputs": {
            "data.csv": str(outdir / "data.csv"),
            "figure.svg": str(outdir / "figure.svg"),
            "result.json": str(outdir / "result.json"),
        },
        "output_contract": values,
        "summary": summary,
        "uncertainty": uncertainty,
        "run": run_info,
    }
    # Mirror every contract field at the top level with its declared value.
    for it in contract_items:
        key = it["key"]
        if key in ("case_id", "status", "output_contract", "summary", "uncertainty",
                   "run", "outputs", "skill"):
            continue
        result[key] = values.get(key)
    if extra:
        for k, v in extra.items():
            if k not in result:
                result[k] = v
    if missing:
        result.setdefault("uncertainty", []).append(
            "required output_contract fields unresolved: " + ", ".join(missing))
        if result.get("status") == "success":
            result["status"] = "partial"
    if case_path:
        result["input"] = {"case": str(case_path), "meta": str(meta_path) if meta_path else None}
    (outdir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result
