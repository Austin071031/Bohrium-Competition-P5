#!/usr/bin/env python3
"""fix_figure.py — render-guarded self-check and repair of XRD figure packages.

Usage (contest contract):
    python3 fix_figure.py <figure_package_dir> <output_dir>

Document-first pipeline: inventory the SVG and classify every element by
template role; verify each role against data.json; apply confirmed change
orders as byte-range splices; prove preservation (non-targeted bytes and
ALL curve geometry identical); re-export the PNG with the package's own
tools/svg2png.py and gate it against the final SVG (decode, aspect,
determinism, curve-trace coverage, swatch colours); reconcile change orders
with the real diff. Outputs: figure.svg, figure.png, issues.json,
result.json. Honest degradation: structured partial + exit 0. Stdlib only
on the main path (the example tool may use matplotlib/Pillow).
"""
from __future__ import annotations

import shutil
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))

import inventory       # noqa: E402
import verify          # noqa: E402
import surgeon         # noqa: E402
import export_gate     # noqa: E402
import reconcile       # noqa: E402
import report          # noqa: E402


def degrade(out_dir, case_id, reason, svg_src=None, pkg_dir=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    gate = {"pass": False, "error": reason}
    exported = False
    if svg_src and Path(svg_src).is_file():
        shutil.copyfile(svg_src, out / "figure.svg")
        ok, info = export_gate.export(pkg_dir or str(Path(svg_src).parent),
                                      out / "figure.svg", out / "figure.png")
        exported = ok
        gate = {"pass": False, "exporter": info.get("exporter"), "error": reason}
    issues_doc = {
        "case_id": case_id, "generated_by": "xrd-render-guard-repair/fix_figure.py",
        "method": "degraded run: no grounded repair was possible",
        "summary": {"orders_total": 0, "orders_applied": 0, "orders_rejected": 0,
                    "reported_only": 0, "categories": []},
        "change_orders": [], "reported_only": [],
        "verification_metrics": {},
        "preservation": {"violations": [], "curve_geometry_identical": True,
                         "elements_checked": 0, "targeted": []},
        "export_gate": gate,
        "reconciliation": {"ok": True, "hunks": 0, "orders_applied": 0,
                           "unmatched_hunks": [], "unmatched_orders": [],
                           "rule": "no change, no diff"},
    }
    model = {"case_id": case_id, "output_contract": None}
    result = report.build_result(model, issues_doc, "partial", [reason], str(out),
                                 {"script": "fix_figure.py", "exit_code": 0,
                                  "png_written": exported})
    report.write_json(out / "issues.json", issues_doc)
    report.write_json(out / "result.json", result)
    return 0


def main(argv):
    if len(argv) != 3:
        print("usage: fix_figure.py <figure_package_dir> <output_dir>", file=sys.stderr)
        return 2
    pkg_dir, out_dir = Path(argv[1]), Path(argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    log = []

    def note(m):
        log.append(m)
        print(m)

    if not pkg_dir.is_dir():
        return degrade(str(out_dir), "unknown-case", f"package directory not found: {pkg_dir}")
    model, err = verify.read_data(pkg_dir)
    if err:
        return degrade(str(out_dir), pkg_dir.name, err, pkg_dir / "figure.svg", str(pkg_dir))
    svg_path = pkg_dir / "figure.svg"
    if not svg_path.is_file():
        return degrade(str(out_dir), model["case_id"], "figure.svg missing from package")

    case_id = model["case_id"]
    original = svg_path.read_text(encoding="utf-8")
    inv = inventory.Inventory(original)
    panels_ok = inv.calibrate()
    note(f"case_id={case_id} elements={len(inv.elements)} panels={len(inv.panels)} "
         f"calibrated={len(panels_ok)} samples={len(model['samples'])} cards={len(model['cards'])}")

    orders, reported, metrics = verify.verify(inv, model)
    note(f"change_orders={len(orders)} reported_only={len(reported)}")

    repaired, applied = surgeon.apply_orders(original, orders)
    preservation = surgeon.preservation_proof(inv, repaired, applied)
    hunks = surgeon.diff_hunks(original, repaired)
    recon = reconcile.reconcile(inv, repaired, applied, hunks)
    note(f"preservation violations={len(preservation['violations'])} "
         f"curve_geom_identical={preservation['curve_geometry_identical']} "
         f"hunks={len(hunks)} reconciliation_ok={recon['ok']}")

    (out_dir / "figure.svg").write_text(repaired, encoding="utf-8")
    ok, export_info = export_gate.export(str(pkg_dir), out_dir / "figure.svg", out_dir / "figure.png")
    inv_final = inventory.Inventory(repaired)
    gate = export_gate.gates(inv_final, out_dir / "figure.png", str(pkg_dir),
                             out_dir / "figure.svg", export_info)
    note(f"export exporter={export_info.get('exporter')} gate_pass={gate.get('pass')}")

    uncertainty = list(model["warnings"])
    if not ok:
        uncertainty.append("PNG export failed")
    if export_info.get("exporter") == "internal_fallback":
        uncertainty.append("provided tools/svg2png.py unavailable/failed; stdlib fallback raster "
                           f"({export_info.get('fallback_reason')}); text not rasterised by fallback")
    if preservation["violations"]:
        uncertainty.append("preservation violations; see issues.json")
    if not recon["ok"]:
        uncertainty.append("change orders and real diff do not reconcile; see issues.json")
    if not gate.get("pass"):
        uncertainty.append("export consistency gate failed; see issues.json.export_gate")
    for r in reported:
        uncertainty.append(f"{r['category']} ({r['element_key']}): {r['status']}")

    all_applied = all(o.get("applied") for o in applied)
    status = "success" if (ok and all_applied and not preservation["violations"]
                           and preservation["curve_geometry_identical"]
                           and recon["ok"] and gate.get("pass") and not reported
                           and export_info.get("exporter") == "provided_tool") else "partial"
    if ok and export_info.get("exporter") != "provided_tool":
        uncertainty.append("PNG not produced by the package's own converter; consistency is approximate")
    issues_doc = report.build_issues(model, orders, applied, reported, metrics,
                                     preservation, gate, recon, case_id)
    result = report.build_result(model, issues_doc, status, uncertainty, str(out_dir),
                                 {"script": "fix_figure.py", "exit_code": 0,
                                  "exporter": export_info.get("exporter"),
                                  "png_written": ok, "panels_calibrated": len(panels_ok),
                                  "gate_pass": bool(gate.get("pass")),
                                  "python": sys.version.split()[0]})
    report.write_json(out_dir / "issues.json", issues_doc)
    report.write_json(out_dir / "result.json", result)
    (out_dir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    note(f"status={status} orders_applied={issues_doc['summary']['orders_applied']} "
         f"reported_only={len(reported)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except Exception:
        tb = traceback.format_exc()
        try:
            out = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path(".")
            degrade(str(out), "unknown-case", f"unexpected error: {tb.splitlines()[-1]}")
            (out / "run.log").write_text(tb, encoding="utf-8")
        except Exception:
            pass
        print(tb, file=sys.stderr)
        sys.exit(0)
