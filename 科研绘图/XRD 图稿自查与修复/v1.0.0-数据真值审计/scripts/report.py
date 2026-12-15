#!/usr/bin/env python3
"""issues.json (evidence ledger) and result.json (unified contract) builder."""
from __future__ import annotations

import json
from pathlib import Path

ARTIFACTS = ("figure.svg", "figure.png", "issues.json")
ARTIFACT_ALIASES = {
    "figure.svg": {"figure.svg", "figure_svg", "svg", "fixed_svg", "repaired_svg", "figure_svg_path"},
    "figure.png": {"figure.png", "figure_png", "png", "fixed_png", "repaired_png", "figure_png_path"},
    "issues.json": {"issues.json", "issues_json", "issues", "issue_list", "issues_path", "report"},
    "result.json": {"result.json", "result_json", "result"},
}


def fill_contract(model, out_dir, status):
    """Fill every declared output_contract field; unknown -> null + reason."""
    declared = model.get("output_contract")
    filled, notes = {}, []
    paths = {a: str(Path(out_dir) / a) for a in ARTIFACTS}
    paths["result.json"] = str(Path(out_dir) / "result.json")

    def value_for(name):
        low = str(name).lower().replace("-", "_")
        for artifact, aliases in ARTIFACT_ALIASES.items():
            if low in aliases or low == artifact:
                return paths[artifact]
        return None

    if isinstance(declared, dict):
        for k in declared:
            v = value_for(k)
            filled[k] = v
            if v is None:
                notes.append(f"output_contract field '{k}' has no measured artifact; left null")
    elif isinstance(declared, list):
        for k in declared:
            if isinstance(k, str):
                v = value_for(k)
                filled[k] = v
                if v is None:
                    notes.append(f"output_contract field '{k}' has no measured artifact; left null")
            elif isinstance(k, dict) and "name" in k:
                v = value_for(k["name"])
                filled[k["name"]] = v
                if v is None:
                    notes.append(f"output_contract field '{k['name']}' has no measured artifact; left null")
    else:
        filled = {a: paths[a] for a in ARTIFACTS}
    return filled, notes


def build_issues(model, verdicts, applied, preservation, coverage, export_info, case_id):
    issues = []
    for i, v in enumerate(verdicts):
        if v["verdict"] == "ok":
            continue
        fix = v.get("fix")
        action = "fixed" if (fix and any(a.get("applied") and a.get("span") == fix.get("span")
                                         and a.get("category") == fix.get("category") for a in applied)) else "reported_only"
        el = v.get("element") or {}
        issues.append({
            "id": f"I{i + 1:03d}",
            "element": {"id": el.get("id"), "tag": el.get("tag"),
                        "x": el.get("x"), "y": el.get("y")},
            "category": v["kind"],
            "issue": f"{v['kind']}: figure shows {v['found']!r}, data.json requires {v['expected']!r}"
                     if v["verdict"] == "mismatch" else
                     f"{v['kind']}: expected {v['expected']!r} is {v['verdict']} in the figure",
            "found": v["found"],
            "expected": v["expected"],
            "verdict": v["verdict"],
            "evidence": v["evidence"],
            "action": action,
        })
    ok_count = sum(1 for v in verdicts if v["verdict"] == "ok")
    return {
        "case_id": case_id,
        "generated_by": "xrd-data-truth-audit/fix_figure.py",
        "method": "expectation-first audit: data.json compiled to expectation slots, "
                  "each slot bound to a figure element with geometry+content evidence, "
                  "only adjudicated mismatches repaired by minimal text/attribute splices",
        "summary": {
            "slots_ok": ok_count,
            "issues_total": len(issues),
            "issues_fixed": sum(1 for x in issues if x["action"] == "fixed"),
            "issues_reported_only": sum(1 for x in issues if x["action"] == "reported_only"),
            "categories": sorted({x["category"] for x in issues}),
        },
        "issues": issues,
        "coverage": coverage,
        "preservation": preservation,
        "export": {k: export_info.get(k) for k in ("exporter", "png_size", "fallback_reason", "error")},
    }


def build_result(model, issues_doc, status, uncertainty, out_dir, run_info):
    contract, notes = fill_contract(model, out_dir, status)
    uncertainty = list(uncertainty) + notes
    return {
        "case_id": model.get("case_id"),
        "status": status,
        "skill": "xrd-data-truth-audit",
        "outputs": {a: str(Path(out_dir) / a) for a in ARTIFACTS},
        "output_contract": contract,
        "summary": issues_doc["summary"],
        "preservation_ok": bool(issues_doc["preservation"].get("curve_geometry_identical"))
                           and not issues_doc["preservation"].get("violations"),
        "export_consistent": issues_doc["export"].get("exporter") == "provided_tool"
                             and bool(issues_doc["export"].get("png_size")),
        "uncertainty": uncertainty,
        "run": run_info,
    }


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
