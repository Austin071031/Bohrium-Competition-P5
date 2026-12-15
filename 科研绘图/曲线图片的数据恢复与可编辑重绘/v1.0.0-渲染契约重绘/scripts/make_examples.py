#!/usr/bin/env python3
"""Generate SYNTHETIC fixtures for direction B (independent of direction A).

Different geometry, data and colours from A's fixtures. Renders anti-aliased
PNG figures with a known box<->value geometry via Pillow, plus meta.json and
ground-truth truth.csv. Not official contest cases. No network/credentials.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SS = 2
W, H = 880, 600
L, T, R, B = 85, 45, 840, 520


def _m(v, lo, hi, a, b, log=False):
    if log:
        v, lo, hi = math.log10(max(v, 1e-12)), math.log10(lo), math.log10(hi)
    return a + (v - lo) / (hi - lo) * (b - a)


def render_case(spec, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W * SS, H * SS), "white")
    d = ImageDraw.Draw(img)
    xa, ya = spec["x"], spec["y"]
    xlog, ylog = xa["type"] == "log", ya["type"] == "log"
    sx = lambda v: _m(v, xa["range"][0], xa["range"][1], L, R, xlog) * SS
    sy = lambda v: _m(v, ya["range"][0], ya["range"][1], B, T, ylog) * SS
    d.rectangle([L * SS, T * SS, R * SS, B * SS], outline=(35, 35, 35), width=2 * SS)
    for v in xa["ticks"]:
        x = sx(v)
        d.line([x, B * SS, x, (B + 7) * SS], fill=(35, 35, 35), width=2 * SS)
        d.text((x - 8 * SS, (B + 10) * SS), str(v), fill=(15, 15, 15))
    for v in ya["ticks"]:
        y = sy(v)
        d.line([(L - 7) * SS, y, L * SS, y], fill=(35, 35, 35), width=2 * SS)
        d.text((L - 42 * SS, y - 6 * SS), str(v), fill=(15, 15, 15))
    d.text(((L + R) / 2 * SS - 40 * SS, (B + 30) * SS), xa["name"], fill=(10, 10, 10))
    d.text((8 * SS, (T + B) / 2 * SS), ya["name"], fill=(10, 10, 10))
    if spec.get("title"):
        d.text((L * SS, (T - 24) * SS), spec["title"], fill=(10, 10, 10))
    truth = []
    for s in spec["series"]:
        col = tuple(s["color"])
        if s["kind"] == "bar":
            bw = s.get("bw", 15) * SS
            y0 = sy(ya["range"][0])
            for xv, yv in s["data"]:
                cx = sx(xv)
                d.rectangle([cx - bw / 2, sy(yv), cx + bw / 2, y0], fill=col)
                truth.append((s["name"], xv, yv))
        else:
            pts = [(sx(xv), sy(yv)) for xv, yv in s["data"]]
            d.line(pts, fill=col, width=3 * SS, joint="curve")
            truth.extend((s["name"], xv, yv) for xv, yv in s["data"])
    img.resize((W, H), Image.LANCZOS).save(outdir / "curve.png")
    meta = {"case_id": spec["case_id"], "title": spec.get("title", "") + " [SYNTHETIC]",
            "x_axis": {"name": xa["name"], "type": xa["type"], "ticks": xa["ticks"], "range": xa["range"]},
            "y_axis": {"name": ya["name"], "type": ya["type"], "ticks": ya["ticks"], "range": ya["range"]},
            "series": [{"name": s["name"], "color": "#%02x%02x%02x" % tuple(s["color"]), "type": s["kind"]}
                       for s in spec["series"]],
            "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}}
    if spec.get("meta_pixels"):
        meta["x_axis"]["ticks"] = [{"value": v, "pixel": round(sx(v) / SS, 2)} for v in xa["ticks"]]
        meta["y_axis"]["ticks"] = [{"value": v, "pixel": round(sy(v) / SS, 2)} for v in ya["ticks"]]
    (outdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (outdir / "truth.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["series", "x", "y"])
        for nm, xv, yv in truth:
            w.writerow([nm, f"{xv:.6g}", f"{yv:.6g}"])
    return outdir


def _curve(fn, lo, hi, n=220):
    return [(lo + (hi - lo) * i / (n - 1), fn(lo + (hi - lo) * i / (n - 1))) for i in range(n)]


CASES = {
    "twin_line": {
        "case_id": "synB-twin", "title": "Synthetic B twin lines",
        "x": {"name": "Wavelength (nm)", "type": "linear", "range": [400, 700], "ticks": [400, 450, 500, 550, 600, 650, 700]},
        "y": {"name": "Absorbance", "type": "linear", "range": [0, 1.2], "ticks": [0, 0.3, 0.6, 0.9, 1.2]},
        "series": [
            {"name": "peakA", "color": (0, 150, 136), "kind": "line",
             "data": _curve(lambda w: 0.9 * math.exp(-((w - 520) / 45) ** 2) + 0.1, 400, 700)},
            {"name": "peakB", "color": (233, 30, 99), "kind": "line",
             "data": _curve(lambda w: 0.7 * math.exp(-((w - 610) / 55) ** 2) + 0.15, 400, 700)},
        ]},
    "log_decay": {
        "case_id": "synB-log", "title": "Synthetic B log-y",
        "x": {"name": "Time (h)", "type": "linear", "range": [0, 12], "ticks": [0, 3, 6, 9, 12]},
        "y": {"name": "CFU/mL", "type": "log", "range": [10, 100000], "ticks": [10, 100, 1000, 10000, 100000]},
        "series": [
            {"name": "culture", "color": (63, 81, 181), "kind": "line",
             "data": _curve(lambda t: 100000 * math.exp(-t / 3.5), 0, 12)},
        ]},
    "column_pair": {
        "case_id": "synB-bars", "title": "Synthetic B columns",
        "x": {"name": "Batch", "type": "linear", "range": [0.5, 4.5], "ticks": [1, 2, 3, 4]},
        "y": {"name": "Mass (g)", "type": "linear", "range": [0, 50], "ticks": [0, 10, 20, 30, 40, 50]},
        "series": [
            {"name": "before", "color": (121, 85, 72), "kind": "bar", "bw": 15,
             "data": [(0.82, 18), (1.82, 27), (2.82, 33), (3.82, 24)]},
            {"name": "after", "color": (255, 152, 0), "kind": "bar", "bw": 15,
             "data": [(1.18, 30), (2.18, 41), (3.18, 46), (4.18, 38)]},
        ]},
    "ratio_axis": {
        "case_id": "synB-ratio", "title": "Synthetic B frame-fraction",
        "x": {"name": "Scan", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "y": {"name": "Relative height", "type": "fraction", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "series": [
            {"name": "trace", "color": (103, 58, 183), "kind": "line",
             "data": _curve(lambda t: 0.15 + 0.7 * math.sin(math.pi * t) ** 2, 0, 1)},
        ]},
    "anchored": {
        "case_id": "synB-anchor", "title": "Synthetic B meta-pixel", "meta_pixels": True,
        "x": {"name": "X", "type": "linear", "range": [0, 8], "ticks": [0, 2, 4, 6, 8]},
        "y": {"name": "Y", "type": "linear", "range": [0, 4], "ticks": [0, 1, 2, 3, 4]},
        "series": [
            {"name": "ramp", "color": (0, 121, 107), "kind": "line",
             "data": _curve(lambda t: 0.4 + 0.4 * t, 0, 8)},
        ]},
}


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("examples_runB")
    for name, spec in CASES.items():
        print(f"generated {name} -> {render_case(spec, target / name)}")
    (target / "README.md").write_text(
        "# SYNTHETIC fixtures (direction B)\n\nGenerated by scripts/make_examples.py. "
        "NOT official contest cases.\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())