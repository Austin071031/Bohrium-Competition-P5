#!/usr/bin/env python3
"""curve-data-metrology entry point (contest-fixed CLI).

    digitize.py <image> <meta.json> <output_dir>

Recovers visually-recognisable curve/bar data from a PNG/JPG using the
coordinate description in meta.json, and re-renders an editable SVG.
Every number is a measurement with traceable calibration evidence and an
uncertainty budget; gaps stay gaps. Honest partial on any degradation.
Exit 0 for handled cases (including partial); exit 2 for a bad command line.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import numpy as np  # noqa: E402

from meta import load_meta  # noqa: E402
from imread import load_rgb  # noqa: E402
from calibrate import detect_frame, calibrate_axis  # noqa: E402
from extract import assign_series, extract_series  # noqa: E402
from reproject import line_fidelity, bar_fidelity  # noqa: E402
from svgwrite import Svg  # noqa: E402

SKILL = "curve-data-metrology"


def _fmt(v):
    return f"{v:.6g}"


def main(argv):
    if len(argv) != 4:
        print("usage: digitize.py <image> <meta.json> <output_dir>", file=sys.stderr)
        return 2
    image, metap, outdir = Path(argv[1]), Path(argv[2]), Path(argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"skill={SKILL}", f"image={image}", f"meta={metap}", f"outdir={outdir}"]
    uncertainty = []
    case_id = metap.stem if metap.name != "meta.json" else image.stem

    def finish(status, data_written=False, svg_written=False, extra=None):
        outputs = {}
        if data_written:
            outputs["data.csv"] = str(outdir / "data.csv")
        if svg_written:
            outputs["figure.svg"] = str(outdir / "figure.svg")
        outputs["result.json"] = str(outdir / "result.json")
        contract = {}
        declared = (extra or {}).get("declared_contract", {})
        if declared:
            for k in declared:
                base = k.split("/")[-1]
                contract[k] = outputs.get(base)
                if base not in outputs:
                    uncertainty.append(f"output_contract field '{k}' not produced")
        else:
            contract = dict(outputs)
        res = {"case_id": case_id, "status": status, "skill": SKILL,
               "outputs": outputs, "output_contract": contract,
               "summary": (extra or {}).get("summary", {}),
               "uncertainty": uncertainty,
               "run": {"script": "digitize.py", "exit_code": 0,
                       "python": sys.version.split()[0],
                       "numpy": np.__version__}}
        (outdir / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: status={status} case_id={case_id} -> {outdir}")
        return 0

    try:
        meta = load_meta(metap)
        if meta["case_id"]:
            case_id = meta["case_id"]
        log.append(f"meta loaded: x={meta['x']['type']} y={meta['y']['type']} "
                   f"series={[s['name'] for s in meta['series']]}")
    except Exception as e:
        log.append(f"meta load failed: {e}")
        uncertainty.append(f"meta.json unreadable: {e}")
        (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        return finish("partial", data_written=True, extra={"declared_contract": {}})

    try:
        rgb, loader = load_rgb(image)
        log.append(f"image loaded via {loader}: {rgb.shape}")
    except Exception as e:
        log.append(f"image load failed: {e}")
        uncertainty.append(f"image unreadable: {e}")
        (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        return finish("partial", data_written=True,
                      extra={"declared_contract": meta["output_contract"]})

    try:
        frame = detect_frame(rgb)
        log.append(f"frame={frame}")
        xcal = calibrate_axis(rgb, frame, meta["x"], "x")
        ycal = calibrate_axis(rgb, frame, meta["y"], "y")
        log.append(f"xcal source={xcal.source} conf={xcal.confidence}")
        log.append(f"ycal source={ycal.source} conf={ycal.confidence}")
        if xcal.confidence == "none" or ycal.confidence == "none":
            uncertainty.append("axis calibration failed (no usable ticks/frame)")
            (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
            return finish("partial", data_written=True,
                          extra={"declared_contract": meta["output_contract"],
                                 "summary": {"xcal": xcal.evidence(), "ycal": ycal.evidence()}})
        if xcal.confidence == "low":
            uncertainty.append("x calibration low confidence (range-on-frame assumption)")
        if ycal.confidence == "low":
            uncertainty.append("y calibration low confidence")

        masks, weights, ainfo = assign_series(rgb, frame, meta["series"])
        data = extract_series(rgb, frame, meta["series"], masks, weights, xcal, ycal)

        # data.csv
        rows = ["series,x,y"]
        per_series = {}
        fid = {}
        for s in meta["series"]:
            nm = s["name"]
            d = data[nm]
            items = d["bars"] if d["kind"] == "bar" else d["points"]
            per_series[nm] = {"kind": d["kind"], "n": len(items),
                              "pixels": ainfo.get(nm, {}).get("pixels", 0)}
            for p in items:
                rows.append(f"{nm},{_fmt(p['x'])},{_fmt(p['y'])}")
            if d["kind"] == "bar":
                fid[nm] = bar_fidelity(d["bars"], masks.get(nm, np.zeros(rgb.shape[:2], bool)), xcal, ycal)
            else:
                fid[nm] = line_fidelity(d["points"], masks.get(nm, np.zeros(rgb.shape[:2], bool)), xcal, ycal)
            if not items:
                uncertainty.append(f"series '{nm}' yielded no recoverable points")
        (outdir / "data.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

        # figure.svg
        svg = Svg(meta, data).render()
        (outdir / "figure.svg").write_text(svg, encoding="utf-8")

        # metrology evidence ledger
        sig = {}
        for nm, d in data.items():
            items = d["bars"] if d["kind"] == "bar" else d["points"]
            if items:
                sig[nm] = {"mean_sigma_y": float(np.mean([p["sigma_y"] for p in items])),
                           "max_sigma_y": float(np.max([p["sigma_y"] for p in items])),
                           "mean_sigma_px": float(np.mean([p["sigma_px"] for p in items]))}
        metrology = {"case_id": case_id, "loader": loader, "frame": frame,
                     "x_calibration": xcal.evidence(), "y_calibration": ycal.evidence(),
                     "series_assignment": ainfo, "per_series": per_series,
                     "reprojection_fidelity": fid, "uncertainty_budget": sig}
        (outdir / "metrology.json").write_text(json.dumps(metrology, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")

        covs = [f["coverage"] for f in fid.values() if f["n"]]
        mean_cov = float(np.mean(covs)) if covs else 0.0
        ok = (xcal.confidence in ("high", "medium") and ycal.confidence in ("high", "medium")
              and all(v["n"] > 0 for v in per_series.values()) and mean_cov >= 0.6)
        status = "success" if ok else "partial"
        if not ok and mean_cov < 0.6:
            uncertainty.append(f"mean reprojection coverage {mean_cov:.2f} < 0.60")
        summary = {"series": per_series, "mean_reprojection_coverage": mean_cov,
                   "fidelity": fid, "xcal_confidence": xcal.confidence,
                   "ycal_confidence": ycal.confidence}
        log.append(f"per_series={per_series}")
        log.append(f"fidelity={fid}")
        log.append(f"status={status}")
        return finish(status, data_written=True, svg_written=True,
                      extra={"declared_contract": meta["output_contract"], "summary": summary})
    except Exception as e:
        log.append("EXCEPTION:\n" + traceback.format_exc())
        uncertainty.append(f"runtime exception: {e}")
        if not (outdir / "data.csv").exists():
            (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        return finish("partial", data_written=True,
                      extra={"declared_contract": meta["output_contract"]})


if __name__ == "__main__":
    sys.exit(main(sys.argv))