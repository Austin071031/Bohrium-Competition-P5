#!/usr/bin/env python3
"""curve-svg-render-contract entry point (contest-fixed CLI).

    digitize.py <image> <meta.json> <output_dir>

Compiles meta.json into a render contract, recovers the visually-recognisable
data, builds a structured editable SVG, then AUDITS it (editability / style
fidelity / data<->vector round-trip). The audit gates decide success vs honest
partial. Exit 0 for handled cases; exit 2 for a bad command line.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import numpy as np  # noqa: E402

from spec import compile_contract  # noqa: E402
from raster import load, find_box, Mapper  # noqa: E402
from recover import recover  # noqa: E402
from svgdoc import render as render_svg  # noqa: E402
from audit import audit  # noqa: E402

SKILL = "curve-svg-render-contract"


def main(argv):
    if len(argv) != 4:
        print("usage: digitize.py <image> <meta.json> <output_dir>", file=sys.stderr)
        return 2
    image, metap, outdir = Path(argv[1]), Path(argv[2]), Path(argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"skill={SKILL}", f"image={image}", f"meta={metap}", f"outdir={outdir}"]
    uncertainty = []
    case_id = metap.stem if metap.name != "meta.json" else image.stem

    def finish(status, contract=None, csv_written=False, svg_written=False, summary=None):
        outputs = {}
        if csv_written:
            outputs["data.csv"] = str(outdir / "data.csv")
        if svg_written:
            outputs["figure.svg"] = str(outdir / "figure.svg")
        outputs["result.json"] = str(outdir / "result.json")
        declared = (contract or {}).get("output_contract", {})
        if declared:
            oc = {}
            for k in declared:
                base = k.split("/")[-1]
                oc[k] = outputs.get(base)
                if base not in outputs:
                    uncertainty.append(f"output_contract field '{k}' not produced")
        else:
            oc = dict(outputs)
        res = {"case_id": case_id, "status": status, "skill": SKILL,
               "outputs": outputs, "output_contract": oc,
               "summary": summary or {}, "uncertainty": uncertainty,
               "run": {"script": "digitize.py", "exit_code": 0,
                       "python": sys.version.split()[0], "numpy": np.__version__}}
        (outdir / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        (outdir / "run.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{SKILL}: status={status} case_id={case_id} -> {outdir}")
        return 0

    try:
        contract = compile_contract(metap)
        if contract["case_id"]:
            case_id = contract["case_id"]
        (outdir / "render_contract.json").write_text(
            json.dumps(contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log.append(f"contract: x={contract['x']['type']} y={contract['y']['type']} "
                   f"series={[s['name'] for s in contract['series']]}")
    except Exception as e:
        log.append(f"contract compile failed: {e}")
        uncertainty.append(f"meta.json unreadable: {e}")
        (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        return finish("partial", csv_written=True)

    try:
        rgb, loader = load(image)
        box = find_box(rgb)
        log.append(f"image via {loader} {rgb.shape}; box={box}")
        xm = Mapper(contract["x"], box, "x")
        ym = Mapper(contract["y"], box, "y")
        if not xm.ok or not ym.ok:
            uncertainty.append("plot box not detected; cannot calibrate")
            (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
            return finish("partial", contract, csv_written=True,
                          summary={"box": box})
        rows, perseries, masks = recover(rgb, box, contract["series"], xm, ym)
        (outdir / "data.csv").write_text(
            "series,x,y\n" + "".join(f"{nm},{x:.6g},{y:.6g}\n" for nm, x, y in rows),
            encoding="utf-8")
        svg = render_svg(contract, rows)
        (outdir / "figure.svg").write_text(svg, encoding="utf-8")
        aud = audit(outdir / "figure.svg", contract, rows)
        (outdir / "audit.json").write_text(json.dumps(aud, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
        for nm, info in perseries.items():
            if info["n"] == 0:
                uncertainty.append(f"series '{nm}' yielded no recoverable data")
        if not aud["passed"]:
            failed = [k for k, v in aud["gates"].items() if not v]
            uncertainty.append("audit gates failed: " + ", ".join(failed))
        ok = aud["passed"] and all(v["n"] > 0 for v in perseries.values())
        status = "success" if ok else "partial"
        summary = {"series": perseries, "audit_passed": aud["passed"],
                   "gates": aud["gates"], "roundtrip": aud["metrics"]}
        log.append(f"perseries={perseries}")
        log.append(f"audit passed={aud['passed']} gates={aud['gates']}")
        log.append(f"status={status}")
        return finish(status, contract, csv_written=True, svg_written=True, summary=summary)
    except Exception as e:
        log.append("EXCEPTION:\n" + traceback.format_exc())
        uncertainty.append(f"runtime exception: {e}")
        if not (outdir / "data.csv").exists():
            (outdir / "data.csv").write_text("series,x,y\n", encoding="utf-8")
        return finish("partial", contract, csv_written=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))