"""Assemble the platform-convention result.json.

A declared output_contract is echoed field-for-field.  Fields with a real
artifact get its path; unknown fields get null and an honest reason instead of
a placeholder.  status is success only when every gating preflight check
passed and the figure exists.
"""
from __future__ import annotations

import json
import math
import os
import platform
import re
import sys
from pathlib import Path

from spec import requirement_summary, FORMAT_EXT

SKILL_NAME = "export-spec-ledger"
SKILL_VERSION = "1.0.0"

_FIG_EXT = (".tif", ".tiff", ".pdf", ".eps", ".ps")
_PRE_EXT = (".json",)


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _looks_like_path(v) -> bool:
    if not isinstance(v, str):
        return False
    s = v.strip()
    if not s or "\n" in s:
        return False
    low = s.lower()
    if low.endswith(_FIG_EXT) or low.endswith(_PRE_EXT):
        return True
    return ("/" in s or "\\" in s) and " " not in s


def _value_path(v):
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, dict):
        for k in ("path", "file", "filename", "file_name", "target", "value", "artifact"):
            if k in v:
                return _value_path(v[k])
    return None


def _kind(field: str, value) -> str | None:
    fn = _norm(field)
    v = value
    vp = _value_path(v)
    vn = _norm(vp) if vp else ""
    if fn == "result" or fn.endswith("result") or "resultjson" in fn:
        return "result"
    if "preflight" in fn or "report" in fn or "check" in fn or "audit" in fn or "verification" in fn:
        return "preflight"
    if "preflight" in vn or (vn.endswith("json") and "case" not in vn):
        return "preflight"
    if any(w in fn for w in ("figure", "image", "artwork", "graph", "plot", "tiff",
                             "tif", "pdf", "eps", "export", "output", "file", "artifact")):
        return "figure"
    if vp and vp.lower().endswith(_FIG_EXT):
        return "figure"
    return None


def resolve_contract(req, plan: dict, artifacts: dict) -> tuple[dict, list[str]]:
    """Return (contract, issues).  artifacts: relative paths by kind."""
    issues: list[str] = []
    figure_rel = artifacts.get("figure")
    preflight_rel = artifacts.get("preflight")
    declared = req.output_contract
    if not declared:
        return ({"figure": figure_rel, "preflight": preflight_rel}, issues)
    out: dict = {}
    for field, value in declared.items():
        kind = _kind(field, value)
        vp = _value_path(value)
        if kind == "figure":
            if vp and vp in artifacts.get("figures", {}):
                out[field] = artifacts["figures"][vp]
            elif vp and Path(vp).as_posix().lstrip("./") == (figure_rel or ""):
                out[field] = figure_rel
            elif vp and _looks_like_path(vp):
                # an explicit contract path was requested and (if safe) copied
                if vp in artifacts.get("figures", {}):
                    out[field] = artifacts["figures"][vp]
                else:
                    out[field] = None
                    issues.append(f"output_contract field {field!r} requests {vp!r}, which was not produced")
            elif kind == "figure" and not vp:
                out[field] = figure_rel
            else:
                out[field] = figure_rel
        elif kind == "preflight":
            if vp and vp in artifacts.get("preflights", {}):
                out[field] = artifacts["preflights"][vp]
            else:
                out[field] = preflight_rel
        elif kind == "result":
            if vp and vp in artifacts.get("results", {}):
                out[field] = artifacts["results"][vp]
            elif vp and _looks_like_path(vp) and not vp.lower().endswith(".json"):
                out[field] = None
                issues.append(f"output_contract field {field!r} requests {vp!r}, which is not a JSON result path")
            else:
                out[field] = artifacts.get("result") or "result.json"
        else:
            out[field] = None
            issues.append(f"output_contract field {field!r} cannot be mapped to a produced artifact")
    return out, issues


def contract_paths(req, plan: dict) -> list[tuple[str, str]]:
    """Declared contract paths that must be produced in addition to the defaults."""
    out = []
    if not req.output_contract:
        return out
    fig_rel = plan.get("file_name")
    pre_rel = "preflight.json"
    for field, value in req.output_contract.items():
        kind = _kind(field, value)
        vp = _value_path(value)
        if kind == "figure" and vp and _looks_like_path(vp):
            v = vp.replace("\\", "/").lstrip("./")
            if v and v != fig_rel and not v.startswith("/") and ".." not in Path(v).parts:
                out.append((field, v, "figure"))
        if kind == "preflight" and vp and _looks_like_path(vp):
            v = vp.replace("\\", "/").lstrip("./")
            if v and v != pre_rel and v.lower().endswith(".json") and not v.startswith("/") and ".." not in Path(v).parts:
                out.append((field, v, "preflight"))
        if kind == "result" and vp and _looks_like_path(vp):
            v = vp.replace("\\", "/").lstrip("./")
            if v and v != "result.json" and v.lower().endswith(".json") and not v.startswith("/") and ".." not in Path(v).parts:
                out.append((field, v, "result"))
    # de-duplicate, keep order
    seen = set()
    uniq = []
    for item in out:
        key = (item[1], item[2])
        if key not in seen:
            seen.add(key)
            uniq.append(item)
    return uniq


def build_result(req, plan: dict, preflight: dict, export_info: dict, artifacts: dict,
                 exit_code: int = 0) -> dict:
    contract, contract_issues = resolve_contract(req, plan, artifacts)
    all_pass = bool(preflight.get("all_pass"))
    fig_exists = bool(artifacts.get("figure_abs") and Path(artifacts["figure_abs"]).is_file())
    status = "success" if (all_pass and fig_exists and not contract_issues) else "partial"
    uncertainty = list(preflight.get("uncertainty") or []) + contract_issues
    if not fig_exists:
        uncertainty.append("no figure artifact was produced")
    if preflight.get("unverified"):
        uncertainty.extend("unverified: " + str(x) for x in preflight["unverified"])
    save = export_info.get("save") or {}
    run = {
        "script": "export_artwork.py",
        "skill": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "exit_code": int(exit_code),
        "format": plan.get("format"),
        "file_name": plan.get("file_name"),
        "python": platform.python_version(),
        "matplotlib": export_info.get("matplotlib_version"),
    }
    result = {
        "schema": "contest-result/v1",
        "case_id": req.case_id,
        "status": status,
        "skill": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "outputs": {
            "figure": artifacts.get("figure_abs"),
            "preflight": artifacts.get("preflight_abs"),
            "result": artifacts.get("result_abs"),
        },
        "output_contract": contract,
        "summary": {
            "all_pass": all_pass,
            "check_count": preflight.get("check_count"),
            "passed_count": preflight.get("passed_count"),
            "failed_checks": preflight.get("failed_checks"),
            "figure_written": fig_exists,
            "figure_bytes": save.get("bytes"),
            "fit_method": save.get("fit"),
            "warning_count": len(export_info.get("glyph_warnings") or []),
        },
        "uncertainty": uncertainty,
        "limitations": preflight.get("limitations") or [],
        "unverified": preflight.get("unverified") or [],
        "spec": requirement_summary(req),
        "preflight": preflight,
        "run": run,
        "environment": {
            "network_used": False,
            "model_requests": 0,
            "needs_credentials": False,
            "note": "local deterministic export/preflight only; no external compatibility is claimed",
        },
    }
    return result


def _jsonable(o):
    if o is None or isinstance(o, (str, int, bool)):
        return o
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            return None
        return o
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_jsonable(v) for v in o]
    try:
        import numpy as np
        if isinstance(o, np.generic):
            return _jsonable(o.item())
        if isinstance(o, np.ndarray):
            return _jsonable(o.tolist())
    except Exception:
        pass
    try:
        # PIL IFDRational and similar number-like objects
        if hasattr(o, "numerator") and hasattr(o, "denominator"):
            return float(o.numerator) / float(o.denominator) if o.denominator else None
        return float(o)
    except Exception:
        return str(o)


def write_json(path: str | Path, obj: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(_jsonable(obj), ensure_ascii=False, indent=2, sort_keys=False) + "\n",
                   encoding="utf-8")
    os.replace(tmp, p)
