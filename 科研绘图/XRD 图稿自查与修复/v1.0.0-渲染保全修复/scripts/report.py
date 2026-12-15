#!/usr/bin/env python3
"""issues.json (change-order ledger) and result.json (unified contract)."""
from __future__ import annotations

import json
from pathlib import Path

ARTIFACTS = ("figure.svg", "figure.png", "issues.json")
ALIASES = {
    "figure.svg": {"figure.svg", "figure_svg", "svg", "fixed_svg", "repaired_svg"},
    "figure.png": {"figure.png", "figure_png", "png", "fixed_png", "repaired_png"},
    "issues.json": {"issues.json", "issues_json", "issues", "issue_list", "report"},
    "result.json": {"result.json", "result_json", "result"},
}


def fill_contract(model, out_dir):
    declared = model.get("output_contract")
    paths = {a: str(Path(out_dir) / a) for a in ARTIFACTS}
    paths["result.json"] = str(Path(out_dir) / "result.json")
    filled, notes = {}, []

    def val(name):
        low = str(name).lower().replace("-", "_")
        for art, al in ALIASES.items():
            if low in al or low == art:
                return paths[art]
        return None

    items = []
    if isinstance(declared, dict):
        items = list(declared.keys())
    elif isinstance(declared, list):
        items = [k if isinstance(k, str) else k.get("name") for k in declared if isinstance(k, (str, dict))]
    if items:
        for k in items:
            if not k:
                continue
            v = val(k)
            filled[k] = v
            if v is None:
                notes.append(f"output_contract field '{k}' has no measured artifact; left null")
    else:
        filled = {a: paths[a] for a in ARTIFACTS}
    return filled, notes


def build_issues(model, orders, applied, reported, metrics, preservation, gate, recon, case_id):
    rejected = [o for o in applied if not o.get("applied")]
    return {
        "case_id": case_id,
        "generated_by": "xrd-render-guard-repair/fix_figure.py",
        "method": "document-first render guard: inventory every element, verify per template "
                  "role against data.json, splice confirmed change orders at byte ranges, prove "
                  "preservation, gate the re-exported PNG against the final SVG, reconcile orders "
                  "with the real diff",
        "summary": {
            "orders_total": len(orders),
            "orders_applied": sum(1 for o in applied if o.get("applied")),
            "orders_rejected": len(rejected),
            "reported_only": len(reported),
            "categories": sorted({o["category"] for o in orders}),
        },
        "change_orders": [
            {"order_id": o["order_id"], "element": {"id": o["element_id"], "tag": o["tag"],
                                                   "role": o["role"], "span": o["span"]},
             "category": o["category"], "found": o["found"], "expected": o["expected"],
             "data_ref": o["data_ref"], "edit": o["edit"],
             "status": "applied" if o.get("applied") else "rejected",
             **({"note": o["note"]} if o.get("note") else {}),
             **({"reject_reason": o["reject_reason"]} if o.get("reject_reason") else {})}
            for o in applied
        ],
        "reported_only": reported,
        "verification_metrics": metrics,
        "preservation": preservation,
        "export_gate": gate,
        "reconciliation": recon,
    }


def build_result(model, issues_doc, status, uncertainty, out_dir, run_info):
    contract, notes = fill_contract(model, out_dir)
    gate = issues_doc.get("export_gate", {})
    return {
        "case_id": model.get("case_id"),
        "status": status,
        "skill": "xrd-render-guard-repair",
        "outputs": {a: str(Path(out_dir) / a) for a in ARTIFACTS},
        "output_contract": contract,
        "summary": issues_doc["summary"],
        "preservation_ok": not issues_doc["preservation"].get("violations")
                           and issues_doc["preservation"].get("curve_geometry_identical", False),
        "export_consistent": bool(gate.get("pass")),
        "reconciliation_ok": bool(issues_doc.get("reconciliation", {}).get("ok")),
        "uncertainty": list(uncertainty) + notes,
        "run": run_info,
    }


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
