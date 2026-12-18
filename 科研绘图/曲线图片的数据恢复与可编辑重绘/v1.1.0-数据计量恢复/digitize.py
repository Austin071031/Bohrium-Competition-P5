#!/usr/bin/env python3
"""curve-data-metrology entry point (direction A).

Usage:
    digitize.py                       # auto-discover /input, write /app/output
    digitize.py <image> <meta.json> <output_dir>   # contest-fixed CLI

The fixed three-argument call is supported; the zero-argument form exists so
that an agent following SKILL.md can run one command without substituting
placeholders.  All outputs are written under the output directory; nothing is
downloaded or hard-coded from the hidden case.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import numpy as np  # noqa: E402

from inputs import discover  # noqa: E402
from spec import normalise  # noqa: E402
from img import load_rgb, detect_box, detect_ticks, detect_gridlines  # noqa: E402
from calib import calibrate_axis  # noqa: E402
from series import (axis_exclusion, grid_exclusion, assign, detect_legend,
                    region_mask, extract, infer_missing_colors,
                    suppress_dark_edges)  # noqa: E402
from evidence import evaluate, decide_status  # noqa: E402
from render import Renderer  # noqa: E402
from contract import write_result  # noqa: E402

SKILL = "curve-data-metrology"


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
        print("usage: digitize.py [<image> <meta.json> <output_dir>]", file=sys.stderr)
        return 2

    outdir = Path(out_arg)
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"skill={SKILL}", f"argv={argv}", f"input_dir={input_dir}", f"output_dir={outdir}"]
    uncertainty = []

    try:
        disc = discover(input_dir, image=image_arg, meta=meta_arg)
        case_id = disc["case_id"]
        meta_raw = disc.get("meta") or {}
        spec = normalise(meta_raw)
        if disc.get("case") and not spec.get("series"):
            # a case may carry the axis/series object directly
            spec = normalise(disc["case"])
        image_path = disc.get("image_path")
        log.append(f"case={disc.get('case_path')} meta={disc.get('meta_path')} image={image_path}")
        log.append(f"case_id={case_id} series={[s['name'] for s in spec['series']]}")
    except Exception as e:
        log.append("discovery failed: " + repr(e))
        uncertainty.append("input discovery failed: " + str(e))
        (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        (outdir / "figure.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>\n', encoding="utf-8")
        write_result(outdir, "case", "partial", None,
                     {"status": "partial", "series_names": [], "series_count": 0,
                      "data_rows": 0, "artifacts": []},
                     uncertainty, {"script": "digitize.py", "exit_code": 0,
                                   "python": sys.version.split()[0]}, case_path=None, meta_path=None)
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

        # legend detection uses raw masks (swatches must still be present)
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
        if legend_region:
            legend_mask = region_mask(box, legend_region)
        else:
            legend_mask = np.zeros((H, W), dtype=bool)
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
        renderer = Renderer(spec, xcal, ycal, extracted, box, gridlines,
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
                          "metrology.json": "metrology.json"},
        }
        metrology = {
            "case_id": case_id, "skill": SKILL, "image": str(image_path),
            "meta": str(disc.get("meta_path")), "box": box,
            "x_calibration": xcal.evidence(), "y_calibration": ycal.evidence(),
            "series_colors": {s["name"]: s.get("color") for s in spec["series"]},
            "series_pixels": {k: int(v.sum()) for k, v in masks.items()},
            "series_info": raw_info, "legend": legend_region,
            "validation": per_series, "warnings": warnings, "reasons": reasons,
            "status": status, "data_rows": data_rows,
        }
        (outdir / "metrology.json").write_text(json.dumps(metrology, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log.append(f"rows={data_rows} status={status} reasons={reasons}")
        run_info = {"script": "digitize.py", "exit_code": 0, "python": sys.version.split()[0],
                    "numpy": np.__version__, "argv": argv}
        write_result(outdir, case_id, status, contract, summary, uncertainty, run_info,
                     case_path=disc.get("case_path"), meta_path=disc.get("meta_path"))
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: status={status} case_id={case_id} rows={data_rows} -> {outdir}")
        return 0
    except Exception as e:
        log.append("EXCEPTION:\n" + traceback.format_exc())
        uncertainty.append("runtime exception: " + str(e))
        if not (outdir / "data.csv").exists():
            (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        if not (outdir / "figure.svg").exists():
            (outdir / "figure.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>\n', encoding="utf-8")
        summary = {"status": "partial", "series_names": [], "series_count": 0,
                   "data_rows": 0, "artifacts": {"data.csv": "data.csv", "figure.svg": "figure.svg"}}
        try:
            write_result(outdir, case_id, "partial", contract, summary, uncertainty,
                         {"script": "digitize.py", "exit_code": 0, "python": sys.version.split()[0]},
                         case_path=disc.get("case_path"), meta_path=disc.get("meta_path"))
        except Exception:
            pass
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: partial due to {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
