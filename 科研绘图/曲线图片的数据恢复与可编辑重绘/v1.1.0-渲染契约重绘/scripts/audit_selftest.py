# B direction selftest.
#!/usr/bin/env python3
"""B direction end-to-end selftest (SYNTHETIC fixtures only).

Generates the fixtures, runs the real digitize.py CLI on each, and checks
contract fields, series separation, data fidelity against an independent
truth.csv, SVG editability/style, and the zero-argument entry point and render audit.
Exit 0 iff all checks pass.
"""
from __future__ import annotations

import csv
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))

from make_fixtures import FIXTURES, render_fixture  # noqa: E402

PASS = 0
FAIL = 0
NS = "{http://www.w3.org/2000/svg}"


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name} {detail}")


def load_csv(path):
    rows = list(csv.reader(open(path, encoding="utf-8")))
    return rows[0], [(r[0], float(r[1]), float(r[2])) for r in rows[1:]]


def interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i]) if xs[i + 1] != xs[i] else 0.0
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def main():
    work = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="cdm-selftest-"))
    work.mkdir(parents=True, exist_ok=True)
    print(f"workdir={work}")
    for name, spec in FIXTURES.items():
        print(f"[case {name}]")
        d = work / name
        render_fixture(spec, d)
        image = d / "figure.jpg" if (d / "figure.jpg").exists() else d / "figure.png"
        out = d / "out"
        r = subprocess.run([sys.executable, str(SKILL / "digitize.py"), str(image), str(d / "meta.json"), str(out)],
                           capture_output=True, text=True)
        check(f"{name}:exit0", r.returncode == 0, r.stderr[-300:])
        res = json.loads((out / "result.json").read_text(encoding="utf-8"))
        check(f"{name}:status", res.get("status") == "success", res.get("uncertainty"))
        check(f"{name}:case_id", res.get("case_id") == spec["case_id"])
        # contract
        if spec.get("case_contract"):
            check(f"{name}:contract_data", res.get("data") == "data.csv")
            check(f"{name}:contract_figure", res.get("figure") == "figure.svg")
        elif spec.get("meta_contract", True):
            check(f"{name}:contract_data_csv", res.get("data.csv") == "data.csv")
            check(f"{name}:contract_figure_svg", res.get("figure.svg") == "figure.svg")
        hdr, rows = load_csv(out / "data.csv")
        check(f"{name}:csv_header", hdr == ["series", "x", "y"])
        expected = [s["name"] for s in spec["series"]]
        check(f"{name}:series", set(x[0] for x in rows) == set(expected))
        truth = load_csv(d / "truth.csv")[1]
        ytype = spec["y"]["type"]
        for s in spec["series"]:
            nm = s["name"]
            got = [(x, y) for n, x, y in rows if n == nm]
            tt = [(x, y) for n, x, y in truth if n == nm]
            if not got or not tt:
                check(f"{name}:{nm}:data", False)
                continue
            tx = [a for a, b in tt]
            ty = [b for a, b in tt]
            errs = []
            if s["kind"] == "bar":
                for x, y in got:
                    j = min(range(len(tx)), key=lambda k: abs(tx[k] - x))
                    errs.append(abs(y - ty[j]))
                span = (max(ty) - min(ty)) or 1.0
            else:
                for x, y in got:
                    if x < min(tx) - 1e-6 or x > max(tx) + 1e-6:
                        continue
                    pred = interp(x, tx, ty)
                    if ytype == "log":
                        errs.append(abs(math.log10(max(y, 1e-12)) - math.log10(max(pred, 1e-12))))
                    else:
                        errs.append(abs(y - pred))
                if ytype == "log":
                    span = max(math.log10(max(v, 1e-12)) for v in ty) - min(math.log10(max(v, 1e-12)) for v in ty)
                else:
                    span = (max(ty) - min(ty)) or 1.0
            nrmse = (math.sqrt(sum(e * e for e in errs) / len(errs)) / span) if errs else 1.0
            check(f"{name}:{nm}:fidelity", nrmse < 0.03, f"nrmse={nrmse:.4f}")
        # SVG
        svg = out / "figure.svg"
        txt = svg.read_text(encoding="utf-8")
        root = ET.parse(svg).getroot()
        check(f"{name}:svg_no_raster", "<image" not in txt and "base64" not in txt)
        texts = [e for e in root.iter(NS + "text")]
        check(f"{name}:svg_text", len(texts) >= 8, f"n={len(texts)}")
        ids = {e.get("id"): "".join(e.itertext()) for e in texts}
        check(f"{name}:axis_labels", ids.get("x-label") == spec["x"]["name"] and ids.get("y-label") == spec["y"]["name"])
        legend = ["".join(e.itertext()) for e in texts if e.get("class") == "legend-label"]
        check(f"{name}:legend_names", legend == expected, f"{legend}")
        tick_texts = [e for e in texts if e.get("class") == "tick-label"]
        want = len(res["summary"]["x_axis"]["ticks"]) + len(res["summary"]["y_axis"]["ticks"])
        check(f"{name}:tick_text", len(tick_texts) == want, f"{len(tick_texts)}!={want}")
        groups = {g.get("data-series"): g for g in root.iter(NS + "g") if g.get("data-series")}
        for s in spec["series"]:
            g = groups.get(s["name"])
            check(f"{name}:{s['name']}:vector", g is not None and any(
                ch.tag in (NS + "polyline", NS + "rect", NS + "path") for ch in g.iter()))
        # B-specific render-contract and audit outputs
        rc_path = out / "render_contract.json"
        au_path = out / "audit.json"
        check(f"{name}:render_contract_exists", rc_path.is_file())
        check(f"{name}:audit_exists", au_path.is_file())
        if rc_path.is_file():
            rc = json.loads(rc_path.read_text(encoding="utf-8"))
            check(f"{name}:render_contract_case_id", rc.get("case_id") == spec["case_id"])
            check(f"{name}:render_contract_ticks",
                  len(rc.get("x_axis", {}).get("ticks", [])) == len(res["summary"]["x_axis"]["ticks"]))
        if au_path.is_file():
            au = json.loads(au_path.read_text(encoding="utf-8"))
            check(f"{name}:audit_pass", au.get("verdict") == "pass", au.get("issues"))
            check(f"{name}:audit_editability",
                  bool(au.get("editability", {}).get("raster_free"))
                  and bool(au.get("editability", {}).get("all_series_vectors")))
            check(f"{name}:audit_roundtrip", bool(au.get("roundtrip", {}).get("pass")), au.get("issues"))
        # zero-argument entry point and render audit on the first case
        if name == "linear_black_legend":
            zout = d / "zero_out"
            env = dict(os.environ, CURVE_INPUT_DIR=str(d), CURVE_OUTPUT_DIR=str(zout),
                       PYTHONDONTWRITEBYTECODE="1")
            zr = subprocess.run([sys.executable, str(SKILL / "digitize.py")], capture_output=True, text=True, env=env)
            check(f"{name}:zero_arg_exit0", zr.returncode == 0, zr.stderr[-300:])
            check(f"{name}:zero_arg_outputs", (zout / "result.json").is_file() and (zout / "data.csv").is_file())
    print(f"\nRESULT: PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
