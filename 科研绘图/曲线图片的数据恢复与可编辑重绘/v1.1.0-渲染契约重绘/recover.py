#!/usr/bin/env python3
"""curve-svg-render-contract entry point (direction B).

Usage:
    recover.py                       # auto-discover /input, write /app/output
    recover.py IMAGE META OUTDIR     # contest-fixed three-argument CLI

Besides data.csv/figure.svg/result.json it writes render_contract.json and
audit.json.  The audit re-parses the SVG and checks editability, style and a
geometry -> data round-trip; a failed audit downgrades success to partial.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import numpy as np  # noqa: E402

from case_io import discover  # noqa: E402
from schema import normalise  # noqa: E402
from raster_ops import load_rgb, detect_box, detect_ticks, detect_gridlines  # noqa: E402
from axis_fit import calibrate_axis  # noqa: E402
from ink_trace import (axis_exclusion, grid_exclusion, assign, detect_legend,
                       region_mask, extract, infer_missing_colors,
                       suppress_dark_edges)  # noqa: E402
from quality import evaluate, decide_status  # noqa: E402
from svg_render import SvgRenderer  # noqa: E402
from delivery import write_result, resolve_and_copy  # noqa: E402
from svg_audit import audit_svg  # noqa: E402

SKILL = "curve-svg-render-contract"


def _fmt(v):
    return f"{v:.6g}"


def _write_csv(outdir, series, extracted):
    rows = ["series,x,y"]
    for s in series:
        nm = s["name"]
        d = extracted.get(nm, {})
        items = d.get("bars") if s.get("kind") == "bar" else d.get("points")
        for p in items or []:
            rows.append(f"{nm},{_fmt(p['x'])},{_fmt(p['y'])}")
    (outdir / "data.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(rows) - 1


def _empty_outputs(outdir, case_id, contract, reason):
    """Write a contract-valid partial result if discovery/measurement failed."""
    (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
    (outdir / "figure.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="680"></svg>\n',
        encoding="utf-8")
    rc = {"schema": "curve-svg-render-contract/v1", "case_id": case_id,
          "status": "partial", "error": reason, "canvas": {"width": 1000, "height": 680},
          "plot_area": None, "x_axis": None, "y_axis": None, "series": [],
          "legend": {"entries": [], "rendered": False},
          "spines": {"left": False, "bottom": False, "top": False, "right": False},
          "grid": {"x": False, "y": False}, "title": "",
          "editability": {"raster_free": True, "editable_text": False, "vector_series": False}}
    (outdir / "render_contract.json").write_text(json.dumps(rc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    au = {"schema": "curve-svg-audit/v1", "verdict": "fail",
          "editability": {}, "style": {}, "roundtrip": {"per_series": [], "pass": False},
          "issues": [reason]}
    (outdir / "audit.json").write_text(json.dumps(au, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {"status": "partial", "series_names": [], "series_count": 0, "data_rows": 0,
               "artifacts": {"data.csv": "data.csv", "figure.svg": "figure.svg",
                             "render_contract.json": "render_contract.json",
                             "audit.json": "audit.json"}}
    write_result(outdir, case_id, "partial", contract, summary, [reason],
                 {"script": "digitize.py", "exit_code": 0, "python": sys.version.split()[0]},
                 extra={"render_contract": "render_contract.json", "audit": "audit.json"})
    rr = json.loads((outdir / "result.json").read_text(encoding="utf-8"))
    rr.setdefault("outputs", {})["render_contract.json"] = str(outdir / "render_contract.json")
    rr["outputs"]["audit.json"] = str(outdir / "audit.json")
    (outdir / "result.json").write_text(json.dumps(rr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv):
    if len(argv) == 1:
        image_arg, meta_arg = None, None
        out_arg = os.environ.get("CURVE_OUTPUT_DIR", "/app/output")
        input_dir = Path(os.environ.get("CURVE_INPUT_DIR", "/input"))
        if not input_dir.exists():
            input_dir = Path.cwd()
    elif len(argv) == 4:
        image_arg, meta_arg, out_arg = argv[1], argv[2], argv[3]
        input_dir = Path(meta_arg).resolve().parent
    else:
        print("usage: recover.py [IMAGE META OUTDIR]", file=sys.stderr)
        return 2

    outdir = Path(out_arg)
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"skill={SKILL}", f"argv={argv}", f"input_dir={input_dir}", f"output_dir={outdir}"]
    uncertainty = []
    case_id = "case"
    contract = None
    try:
        disc = discover(input_dir, image=image_arg, meta=meta_arg)
        case_id = disc["case_id"]
        meta_raw = disc.get("meta") or {}
        spec = normalise(meta_raw)
        if disc.get("case") and not spec.get("series"):
            spec = normalise(disc["case"])
        image_path = disc.get("image_path")
        log.append(f"case={disc.get('case_path')} meta={disc.get('meta_path')} image={image_path}")
        log.append(f"case_id={case_id} series={[s['name'] for s in spec['series']]}")
    except Exception as e:
        log.append("discovery failed: " + repr(e))
        uncertainty.append("input discovery failed: " + str(e))
        _empty_outputs(outdir, case_id, contract, "input discovery failed: " + str(e))
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        return 0

    contract = disc.get("contract")
    try:
        if image_path is None or not Path(image_path).is_file():
            raise FileNotFoundError("no image file found under the input directory")
        rgb = load_rgb(image_path)
        box = detect_box(rgb)
        ticks = detect_ticks(rgb, box)
        gridlines = detect_gridlines(rgb, box)
        log.append(f"image={rgb.shape[1]}x{rgb.shape[0]} box={box['x0']},{box['y0']},{box['x1']},{box['y1']} conf={box['confidence']}")
        xcal = calibrate_axis(spec["x"], box, ticks, gridlines, "x")
        ycal = calibrate_axis(spec["y"], box, ticks, gridlines, "y")
        log.append(f"xcal={xcal.source}/{xcal.confidence} ycal={ycal.source}/{ycal.confidence}")

        H, W = rgb.shape[:2]
        axis_ex = axis_exclusion(box, (H, W), ticks)
        interior = np.zeros((H, W), dtype=bool)
        interior[box["y0"] + 1:box["y1"], box["x0"] + 1:box["x1"]] = True
        raw_valid = interior & ~axis_ex
        if any(s.get("color") is None for s in spec["series"]):
            spec["series"] = infer_missing_colors(rgb, raw_valid, spec["series"])
        raw_masks, raw_weights, raw_info = assign(rgb, raw_valid, spec["series"])
        suppress_dark_edges(rgb, raw_masks, spec["series"])
        legend_region, legend_candidates = detect_legend(rgb, box, spec["series"], raw_masks)
        log.append(f"legend_region={legend_region} candidates={len(legend_candidates)}")
        legend_mask = region_mask(box, legend_region) if legend_region else np.zeros((H, W), dtype=bool)
        grid_ex = grid_exclusion(rgb, box, gridlines)
        valid = interior & ~axis_ex & ~legend_mask & ~grid_ex
        masks, weights, info = assign(rgb, valid, spec["series"])
        suppress_dark_edges(rgb, masks, spec["series"])
        log.append("series pixels=" + str({k: int(v.sum()) for k, v in masks.items()}))

        extracted = extract(spec["series"], masks, weights, box, xcal, ycal)
        per_series, warnings = evaluate(spec["series"], extracted, masks, box, xcal, ycal)
        status, reasons = decide_status(xcal, ycal, per_series, required_ok=True)
        uncertainty.extend(warnings)
        uncertainty.extend(reasons)

        data_rows = _write_csv(outdir, spec["series"], extracted)
        renderer = SvgRenderer(spec, xcal, ycal, extracted, box, gridlines,
                               legend_region, title=disc.get("title", "") or spec.get("title", ""))
        (outdir / "figure.svg").write_text(renderer.render(), encoding="utf-8")

        summary = {
            "status": status,
            "series_names": [s["name"] for s in spec["series"]],
            "series_count": len(spec["series"]),
            "data_rows": data_rows,
            "x_axis": {"label": spec["x"].get("label"), "type": xcal.type,
                       "range": list(xcal.range), "ticks": xcal.render_ticks},
            "y_axis": {"label": spec["y"].get("label"), "type": ycal.type,
                       "range": list(ycal.range), "ticks": ycal.render_ticks},
            "calibration": {"x": xcal.evidence(), "y": ycal.evidence()},
            "series": per_series,
            "legend": legend_region,
            "artifacts": {"data.csv": "data.csv", "figure.svg": "figure.svg",
                          "metrology.json": "metrology.json",
                          "render_contract.json": "render_contract.json",
                          "audit.json": "audit.json"},
        }
        # Resolve the output contract before writing the render contract, so the
        # contract can carry the declared values.  This also copies artifacts to
        # non-default declared paths (idempotent with write_result later).
        values, contract_items, missing = resolve_and_copy(outdir, contract, case_id, summary)
        render_contract = renderer.contract(case_id, values)
        (outdir / "render_contract.json").write_text(
            json.dumps(render_contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        audit = audit_svg(outdir / "figure.svg", outdir / "data.csv", render_contract)
        (outdir / "audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        final_status = status
        if audit.get("verdict") != "pass":
            final_status = "partial"
            uncertainty.append("render-contract audit failed: " + "; ".join(audit.get("issues", [])[:6]))
        if missing:
            final_status = "partial"
            uncertainty.append("required output_contract fields unresolved: " + ", ".join(missing))
        summary["status"] = final_status
        summary["audit"] = {"verdict": audit.get("verdict"),
                            "roundtrip_pass": audit.get("roundtrip", {}).get("pass"),
                            "issues": audit.get("issues", [])[:8],
                            "roundtrip": audit.get("roundtrip", {})}

        metrology = {
            "case_id": case_id, "skill": SKILL, "image": str(image_path),
            "meta": str(disc.get("meta_path")), "box": box,
            "x_calibration": xcal.evidence(), "y_calibration": ycal.evidence(),
            "series_colors": {s["name"]: s.get("color") for s in spec["series"]},
            "series_pixels": {k: int(v.sum()) for k, v in masks.items()},
            "series_info": raw_info, "legend": legend_region,
            "validation": per_series, "warnings": warnings, "reasons": reasons,
            "status": final_status, "data_rows": data_rows,
            "audit": audit,
        }
        (outdir / "metrology.json").write_text(json.dumps(metrology, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log.append(f"rows={data_rows} status={final_status} audit={audit.get('verdict')} reasons={reasons}")
        run_info = {"script": "digitize.py", "exit_code": 0, "python": sys.version.split()[0],
                    "numpy": np.__version__, "argv": argv}
        write_result(outdir, case_id, final_status, contract, summary, uncertainty, run_info,
                     extra={"render_contract": "render_contract.json", "audit": "audit.json"},
                     case_path=disc.get("case_path"), meta_path=disc.get("meta_path"))
        # Add the two extra artifacts to the result's outputs map.
        rr = json.loads((outdir / "result.json").read_text(encoding="utf-8"))
        rr.setdefault("outputs", {})["render_contract.json"] = str(outdir / "render_contract.json")
        rr["outputs"]["audit.json"] = str(outdir / "audit.json")
        (outdir / "result.json").write_text(json.dumps(rr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: status={final_status} case_id={case_id} rows={data_rows} audit={audit.get('verdict')} -> {outdir}")
        return 0
    except Exception as e:
        log.append("EXCEPTION:\n" + traceback.format_exc())
        uncertainty.append("runtime exception: " + str(e))
        _empty_outputs(outdir, case_id, contract, "runtime exception: " + str(e))
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: partial due to {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
