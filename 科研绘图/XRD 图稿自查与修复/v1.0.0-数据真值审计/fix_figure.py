#!/usr/bin/env python3
"""fix_figure.py — XRD figure-package self-audit and minimal repair.

Usage (contest contract):
    python3 fix_figure.py <figure_package_dir> <output_dir>

Ground truth is the package's data.json. The pipeline compiles it into an
expectation ledger, binds every expectation to a figure element, adjudicates
with evidence, and repairs ONLY adjudicated mismatches via minimal byte-range
splices. Curve point data is never modified. Outputs: figure.svg, figure.png
(re-exported with the package's tools/svg2png.py), issues.json, result.json.

Degrades honestly: missing/unparseable inputs still produce a structured
result.json with status='partial' and exit code 0. Stdlib only on the main
path; Pillow is used only by the fallback rasteriser and the example tool.
"""
from __future__ import annotations

import json
import shutil
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))

import expect          # noqa: E402
import svgread         # noqa: E402
import bind            # noqa: E402
import repair          # noqa: E402
import export          # noqa: E402
import report          # noqa: E402


def degrade(out_dir, case_id, reason, svg_src=None, pkg_dir=None):
    """Honest partial: copy the untouched figure if present, export, report."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    uncertainty = [reason]
    exported = False
    export_info = {"exporter": None, "error": reason}
    if svg_src and Path(svg_src).is_file():
        shutil.copyfile(svg_src, out / "figure.svg")
        ok, export_info = export.export(pkg_dir or str(Path(svg_src).parent),
                                        out / "figure.svg", out / "figure.png")
        exported = ok
    issues_doc = {
        "case_id": case_id, "generated_by": "xrd-data-truth-audit/fix_figure.py",
        "method": "degraded run: no grounded repair was possible",
        "summary": {"slots_ok": 0, "issues_total": 0, "issues_fixed": 0,
                    "issues_reported_only": 0, "categories": []},
        "issues": [], "coverage": {},
        "preservation": {"elements_checked": 0, "violations": [],
                         "curve_geometry_identical": True, "targeted_elements": []},
        "export": {k: export_info.get(k) for k in ("exporter", "png_size", "fallback_reason", "error")},
    }
    model = {"case_id": case_id, "output_contract": None}
    result = report.build_result(model, issues_doc, "partial", uncertainty, str(out),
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

    def note(msg):
        log.append(msg)
        print(msg)

    if not pkg_dir.is_dir():
        return degrade(str(out_dir), "unknown-case", f"package directory not found: {pkg_dir}")

    data = expect.load(pkg_dir)
    if data is None:
        return degrade(str(out_dir), pkg_dir.name, "data.json missing: no ground truth, figure left untouched",
                       pkg_dir / "figure.svg", str(pkg_dir))
    if isinstance(data, dict) and "__parse_error__" in data:
        return degrade(str(out_dir), pkg_dir.name, f"data.json unparseable: {data['__parse_error__']}",
                       pkg_dir / "figure.svg", str(pkg_dir))

    svg_path = pkg_dir / "figure.svg"
    if not svg_path.is_file():
        return degrade(str(out_dir), str(data.get("case_id") or pkg_dir.name),
                       "figure.svg missing from package")

    model = expect.compile_expectations(data, str(pkg_dir))
    case_id = model["case_id"]
    note(f"case_id={case_id} samples={len(model['samples'])} cards={len(model['cards'])}")

    original = svg_path.read_text(encoding="utf-8")
    doc = svgread.SvgDoc(original)
    panels = doc.calibrate_panels()
    note(f"svg texts={len(doc.texts)} curves={len(doc.curves)} panels_calibrated={len(panels)}")
    if not panels:
        note("WARNING: axis calibration failed; geometry-bound checks degrade to report-only")

    verdicts, plan, coverage, bindings = bind.adjudicate(doc, model, panels)
    note(f"verdicts={coverage['verdicts']} repair_plan={len(plan)}")

    before = repair.manifest(doc)
    repaired, applied = repair.apply_plan(original, plan)
    after_doc = svgread.SvgDoc(repaired)
    after = repair.manifest(after_doc)
    preservation = repair.verify_preservation(before, after, applied, doc_before=doc)
    note(f"preservation: checked={preservation['elements_checked']} "
         f"violations={len(preservation['violations'])} curve_geom_identical={preservation['curve_geometry_identical']}")

    (out_dir / "figure.svg").write_text(repaired, encoding="utf-8")
    ok, export_info = export.export(str(pkg_dir), out_dir / "figure.svg", out_dir / "figure.png")
    note(f"export: exporter={export_info.get('exporter')} png_size={export_info.get('png_size')} ok={ok}")

    uncertainty = list(model["warnings"])
    if not ok:
        uncertainty.append("PNG export failed; figure.png may be missing or stale")
    if export_info.get("exporter") == "internal_fallback":
        uncertainty.append("provided tools/svg2png.py unavailable/failed; PNG produced by internal "
                           f"fallback renderer ({export_info.get('fallback_reason')})")
    if not preservation["curve_geometry_identical"] or preservation["violations"]:
        uncertainty.append("preservation violations detected; see issues.json preservation.violations")
    for v in verdicts:
        if v["verdict"] in ("missing", "ambiguous"):
            uncertainty.append(f"{v['kind']} slot {v['slot']}: {v['verdict']} (reported, not guessed)")

    issues_doc = report.build_issues(model, verdicts, applied, preservation, coverage, export_info, case_id)
    all_fixed = all(any(a.get("applied") and a.get("span") == v["fix"]["span"] for a in applied)
                    for v in verdicts if v["verdict"] == "mismatch" and v.get("fix"))
    unverifiable = sum(1 for v in verdicts if v["verdict"] == "ambiguous")
    status = "success" if (ok and all_fixed and not preservation["violations"]
                           and preservation["curve_geometry_identical"]
                           and unverifiable == 0
                           and export_info.get("exporter") == "provided_tool") else "partial"
    if ok and export_info.get("exporter") != "provided_tool":
        uncertainty.append("PNG not produced by the package's own converter; consistency is approximate")
    if unverifiable:
        uncertainty.append(f"{unverifiable} expectation slots could not be verified (ambiguous binding); "
                           "reported only, no guessed repairs")
    result = report.build_result(model, issues_doc, status, uncertainty, str(out_dir),
                                 {"script": "fix_figure.py", "exit_code": 0,
                                  "exporter": export_info.get("exporter"),
                                  "png_written": ok,
                                  "panels_calibrated": len(panels),
                                  "python": sys.version.split()[0]})
    report.write_json(out_dir / "issues.json", issues_doc)
    report.write_json(out_dir / "result.json", result)
    (out_dir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    note(f"status={status} issues_fixed={issues_doc['summary']['issues_fixed']} "
         f"reported_only={issues_doc['summary']['issues_reported_only']}")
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
