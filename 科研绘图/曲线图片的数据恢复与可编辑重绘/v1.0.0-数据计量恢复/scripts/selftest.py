#!/usr/bin/env python3
"""End-to-end selftest for curve-data-metrology (SYNTHETIC fixtures only).

Generates fixtures, runs the real digitize.py CLI on each, and checks
calibration, series separation, data fidelity vs ground truth, reprojection
coverage, SVG editability, contract completeness, honest degradation and
determinism. Prints PASS/FAIL per check. Exit 0 iff all pass.

Usage: selftest.py [workdir] [--preview-dir DIR]
"""
from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from make_examples import CASES, render_case  # noqa: E402

PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name} {detail}")


def run_digitize(image, meta, out):
    return subprocess.run([sys.executable, str(SKILL / "digitize.py"),
                           str(image), str(meta), str(out)],
                          capture_output=True, text=True)


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        rows = [(a, float(b), float(c)) for a, b, c in r]
    return header, rows


def truth_by_series(p):
    _, rows = read_csv(p)
    d = {}
    for nm, x, y in rows:
        d.setdefault(nm, []).append((x, y))
    for nm in d:
        d[nm].sort()
    return d


def fidelity(recovered, truth, ytype, yspan):
    errs = []
    for nm, x, y in recovered:
        if nm not in truth:
            continue
        tt = truth[nm]
        tx = np.array([t[0] for t in tt])
        ty = np.array([t[1] for t in tt])
        if ytype == "log":
            ty = np.log10(np.maximum(ty, 1e-12))
            yv = math.log10(max(y, 1e-12))
        else:
            yv = y
        if len(tx) >= 2 and tx[0] <= x <= tx[-1]:
            pred = float(np.interp(x, tx, ty))
        else:
            j = int(np.argmin(np.abs(tx - x)))
            pred = ty[j]
        errs.append(abs(yv - pred))
    if not errs:
        return 1.0
    span = (math.log10(yspan[1]) - math.log10(yspan[0])) if ytype == "log" else (yspan[1] - yspan[0])
    return float(math.sqrt(np.mean(np.square(errs)))) / max(span, 1e-9)


def svg_audit(svg_path, meta):
    txt = svg_path.read_text(encoding="utf-8")
    root = ET.parse(svg_path).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    texts = root.iter(ns + "text")
    ntext = sum(1 for _ in texts)
    has_image = (ns + "image") in txt or "<image" in txt or "base64" in txt
    nline = sum(1 for _ in root.iter(ns + "polyline"))
    nrect = sum(1 for _ in root.iter(ns + "rect"))
    colors = set()
    for el in root.iter():
        for a in ("stroke", "fill"):
            v = el.get(a)
            if v and v.startswith("#"):
                colors.add(v.lower())
    want = {"#%02x%02x%02x" % tuple(s["color"]) for s in meta["series"] if s.get("color")}
    return {"ntext": ntext, "has_image": has_image, "nline": nline,
            "nrect": nrect, "colors_ok": want.issubset(colors)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    preview = None
    if "--preview-dir" in sys.argv:
        preview = Path(sys.argv[sys.argv.index("--preview-dir") + 1])
        preview.mkdir(parents=True, exist_ok=True)
    work = Path(args[0]) if args else Path(tempfile.mkdtemp(prefix="cdm-selftest-"))
    work.mkdir(parents=True, exist_ok=True)
    print(f"workdir={work}")

    for name, spec in CASES.items():
        print(f"[case {name}]")
        cdir = work / name
        render_case(spec, cdir)
        out = cdir / "out"
        r = run_digitize(cdir / "curve.png", cdir / "meta.json", out)
        check(f"{name}:exit0", r.returncode == 0, r.stderr[-300:])
        res = json.loads((out / "result.json").read_text())
        check(f"{name}:status_success", res["status"] == "success", res.get("uncertainty"))
        check(f"{name}:case_id", res["case_id"] == spec["case_id"])
        header, rows = read_csv(out / "data.csv")
        check(f"{name}:csv_header", header == ["series", "x", "y"])
        names = {s["name"] for s in spec["series"]}
        check(f"{name}:series_separated", {r0[0] for r0 in rows} == names)
        truth = truth_by_series(cdir / "truth.csv")
        ytype = spec["y"]["type"]
        yspan = spec["y"]["range"]
        if spec["series"][0]["kind"] == "bar":
            # bar fidelity: nearest-x match
            errs = []
            for nm, x, y in rows:
                tt = truth[nm]
                j = min(range(len(tt)), key=lambda k: abs(tt[k][0] - x))
                errs.append(abs(y - tt[j][1]) / (yspan[1] - yspan[0]))
            nrmse = float(np.sqrt(np.mean(np.square(errs)))) if errs else 1.0
        else:
            nrmse = fidelity(rows, truth, ytype, yspan)
        check(f"{name}:data_fidelity<0.04", nrmse < 0.04, f"nrmse={nrmse:.4f}")
        metro = json.loads((out / "metrology.json").read_text())
        check(f"{name}:xcal_conf", metro["x_calibration"]["confidence"] in ("high", "medium"))
        check(f"{name}:ycal_conf", metro["y_calibration"]["confidence"] in ("high", "medium"))
        cov = res["summary"]["mean_reprojection_coverage"]
        check(f"{name}:reproj_cov>=0.6", cov >= 0.6, f"cov={cov:.2f}")
        aud = svg_audit(out / "figure.svg", spec)
        check(f"{name}:svg_no_raster", not aud["has_image"])
        check(f"{name}:svg_text>=8", aud["ntext"] >= 8, f"ntext={aud['ntext']}")
        check(f"{name}:svg_vectors", (aud["nline"] + aud["nrect"]) >= len(names))
        check(f"{name}:svg_colors", aud["colors_ok"])
        check(f"{name}:contract_complete",
              set(res["output_contract"]) >= {"data.csv", "figure.svg"}
              and all(v for v in res["output_contract"].values()))
        if preview:
            from svg_preview import render as preview_render
            preview_render(out / "figure.svg", preview / f"{name}.png")
            from PIL import Image
            Image.open(cdir / "curve.png").save(preview / f"{name}_input.png")

    print("[degradation]")
    d = work / "deg"
    d.mkdir(exist_ok=True)
    render_case(CASES["linear2"], d)
    r = run_digitize(d / "curve.png", d / "missing.json", d / "o1")
    res = json.loads((d / "o1" / "result.json").read_text())
    check("missing_meta:partial_exit0", r.returncode == 0 and res["status"] == "partial")
    (d / "bad.png").write_text("not an image", encoding="utf-8")
    r = run_digitize(d / "bad.png", d / "meta.json", d / "o2")
    res = json.loads((d / "o2" / "result.json").read_text())
    check("bad_image:partial_exit0", r.returncode == 0 and res["status"] == "partial")

    print("[determinism]")
    o3, o4 = d / "o3", d / "o4"
    run_digitize(d / "curve.png", d / "meta.json", o3)
    run_digitize(d / "curve.png", d / "meta.json", o4)
    check("csv_deterministic", (o3 / "data.csv").read_bytes() == (o4 / "data.csv").read_bytes())
    check("svg_deterministic", (o3 / "figure.svg").read_bytes() == (o4 / "figure.svg").read_bytes())

    print(f"\nRESULT: PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())