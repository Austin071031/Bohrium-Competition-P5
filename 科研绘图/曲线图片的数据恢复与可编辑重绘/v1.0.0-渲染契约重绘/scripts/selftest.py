#!/usr/bin/env python3
"""End-to-end selftest for curve-svg-render-contract (SYNTHETIC fixtures).

Runs the real digitize.py CLI on each fixture and checks: contract compile,
series separation, data fidelity vs ground truth, ALL audit gates (editability,
style, round-trip), contract completeness, honest degradation, determinism,
and audit-gate sensitivity (a tampered SVG must fail). Exit 0 iff all pass.

Usage: selftest.py [workdir] [--preview-dir DIR]
"""
from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from make_examples import CASES, render_case  # noqa: E402
from spec import compile_contract  # noqa: E402
from audit import audit  # noqa: E402

PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name} {detail}")


def run(image, meta, out):
    return subprocess.run([sys.executable, str(SKILL / "digitize.py"),
                           str(image), str(meta), str(out)], capture_output=True, text=True)


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        rows = [(a, float(b), float(c)) for a, b, c in r]
    return header, rows


def truth_by(p):
    _, rows = read_csv(p)
    d = {}
    for nm, x, y in rows:
        d.setdefault(nm, []).append((x, y))
    for nm in d:
        d[nm].sort()
    return d


def fidelity(rows, truth, ytype, yspan):
    errs = []
    for nm, x, y in rows:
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
            pred = ty[int(np.argmin(np.abs(tx - x)))]
        errs.append(abs(yv - pred))
    if not errs:
        return 1.0
    span = (math.log10(yspan[1]) - math.log10(yspan[0])) if ytype == "log" else (yspan[1] - yspan[0])
    return float(math.sqrt(np.mean(np.square(errs)))) / max(span, 1e-9)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    preview = None
    if "--preview-dir" in sys.argv:
        preview = Path(sys.argv[sys.argv.index("--preview-dir") + 1])
        preview.mkdir(parents=True, exist_ok=True)
    work = Path(args[0]) if args else Path(tempfile.mkdtemp(prefix="csvrc-selftest-"))
    work.mkdir(parents=True, exist_ok=True)
    print(f"workdir={work}")

    for name, spec in CASES.items():
        print(f"[case {name}]")
        cdir = work / name
        render_case(spec, cdir)
        out = cdir / "out"
        r = run(cdir / "curve.png", cdir / "meta.json", out)
        check(f"{name}:exit0", r.returncode == 0, r.stderr[-300:])
        res = json.loads((out / "result.json").read_text())
        check(f"{name}:status_success", res["status"] == "success", res.get("uncertainty"))
        check(f"{name}:case_id", res["case_id"] == spec["case_id"])
        header, rows = read_csv(out / "data.csv")
        check(f"{name}:csv_header", header == ["series", "x", "y"])
        names = {s["name"] for s in spec["series"]}
        check(f"{name}:series_separated", {r0[0] for r0 in rows} == names)
        aud = json.loads((out / "audit.json").read_text())
        check(f"{name}:audit_passed", aud["passed"], aud["gates"])
        for g, v in aud["gates"].items():
            check(f"{name}:gate:{g}", v)
        truth = truth_by(cdir / "truth.csv")
        if spec["series"][0]["kind"] == "bar":
            errs = []
            for nm, x, y in rows:
                tt = truth[nm]
                j = min(range(len(tt)), key=lambda k: abs(tt[k][0] - x))
                errs.append(abs(y - tt[j][1]) / (spec["y"]["range"][1] - spec["y"]["range"][0]))
            nrmse = float(np.sqrt(np.mean(np.square(errs)))) if errs else 1.0
        else:
            nrmse = fidelity(rows, truth, spec["y"]["type"], spec["y"]["range"])
        check(f"{name}:data_fidelity<0.04", nrmse < 0.04, f"nrmse={nrmse:.4f}")
        check(f"{name}:contract_complete",
              set(res["output_contract"]) >= {"data.csv", "figure.svg"}
              and all(res["output_contract"].values()))
        if preview:
            from svg_preview import render as pv
            pv(out / "figure.svg", preview / f"{name}.png")
            from PIL import Image
            Image.open(cdir / "curve.png").save(preview / f"{name}_input.png")

    print("[degradation]")
    d = work / "deg"
    d.mkdir(exist_ok=True)
    render_case(CASES["twin_line"], d)
    r = run(d / "curve.png", d / "nope.json", d / "o1")
    res = json.loads((d / "o1" / "result.json").read_text())
    check("missing_meta:partial_exit0", r.returncode == 0 and res["status"] == "partial")
    (d / "bad.png").write_text("nope", encoding="utf-8")
    r = run(d / "bad.png", d / "meta.json", d / "o2")
    res = json.loads((d / "o2" / "result.json").read_text())
    check("bad_image:partial_exit0", r.returncode == 0 and res["status"] == "partial")

    print("[determinism]")
    o3, o4 = d / "o3", d / "o4"
    run(d / "curve.png", d / "meta.json", o3)
    run(d / "curve.png", d / "meta.json", o4)
    check("csv_deterministic", (o3 / "data.csv").read_bytes() == (o4 / "data.csv").read_bytes())
    check("svg_deterministic", (o3 / "figure.svg").read_bytes() == (o4 / "figure.svg").read_bytes())

    print("[gate sensitivity]")
    contract = compile_contract(d / "meta.json")
    _, rows = read_csv(o3 / "data.csv")
    svg = (o3 / "figure.svg").read_text()
    tampered = re.sub(r'<text class="tick-label"[^>]*>[^<]*</text>', "", svg, count=1)
    tp = d / "tampered.svg"
    tp.write_text(tampered, encoding="utf-8")
    aud = audit(tp, contract, rows)
    check("tamper_removes_tick_text_fails", not aud["gates"]["E_tick_text"])
    tampered2 = svg.replace('stroke="#009688"', 'stroke="#000000"', 1)
    tp2 = d / "tampered2.svg"
    tp2.write_text(tampered2, encoding="utf-8")
    aud2 = audit(tp2, contract, rows)
    check("tamper_wrong_color_fails", not aud2["gates"]["S_colors"])

    print(f"\nRESULT: PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())