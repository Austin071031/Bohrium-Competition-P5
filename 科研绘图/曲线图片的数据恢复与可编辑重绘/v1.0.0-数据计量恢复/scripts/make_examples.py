#!/usr/bin/env python3
"""Generate SYNTHETIC curve-image fixtures (not official contest cases).

Renders PNG figures with a known pixel<->value geometry using Pillow at 2x
supersampling (anti-aliased edges, like real plots), and writes the matching
meta.json + ground-truth truth.csv. Used by selftest.py and for local demos.
No network, no credentials.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SS = 2  # supersample factor


def _map(v, lo, hi, a, b, log=False):
    if log:
        v, lo, hi = math.log10(max(v, 1e-12)), math.log10(lo), math.log10(hi)
    return a + (v - lo) / (hi - lo) * (b - a)


def render_case(spec, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    W, H = spec.get("W", 900), spec.get("H", 620)
    L, T, R, B = spec["L"], spec["T"], spec["R"], spec["B"]
    img = Image.new("RGB", (W * SS, H * SS), "white")
    d = ImageDraw.Draw(img)
    xa, ya = spec["x"], spec["y"]
    xlog = xa["type"] == "log"
    ylog = ya["type"] == "log"

    def sx(v):
        return _map(v, xa["range"][0], xa["range"][1], L, R, xlog) * SS

    def sy(v):
        return _map(v, ya["range"][0], ya["range"][1], B, T, ylog) * SS

    # frame
    d.rectangle([L * SS, T * SS, R * SS, B * SS], outline=(40, 40, 40), width=2 * SS)
    # ticks + labels (outward)
    for v in xa["ticks"]:
        x = sx(v)
        d.line([x, B * SS, x, (B + 7) * SS], fill=(40, 40, 40), width=2 * SS)
        d.text((x - 8 * SS, (B + 10) * SS), str(v), fill=(20, 20, 20))
    for v in ya["ticks"]:
        y = sy(v)
        d.line([(L - 7) * SS, y, L * SS, y], fill=(40, 40, 40), width=2 * SS)
        d.text((L - 40 * SS, y - 6 * SS), str(v), fill=(20, 20, 20))
    d.text(((L + R) / 2 * SS - 40 * SS, (B + 30) * SS), xa["name"], fill=(10, 10, 10))
    d.text((10 * SS, (T + B) / 2 * SS), ya["name"], fill=(10, 10, 10))
    if spec.get("title"):
        d.text((L * SS, (T - 24) * SS), spec["title"], fill=(10, 10, 10))

    truth = []
    for s in spec["series"]:
        col = tuple(s["color"])
        if s["kind"] == "bar":
            for (xv, yv) in s["data"]:
                cx = sx(xv)
                bw = s.get("bw", 16) * SS
                y0 = sy(ya["range"][0])
                y1 = sy(yv)
                d.rectangle([cx - bw / 2, y1, cx + bw / 2, y0], fill=col)
                truth.append((s["name"], xv, yv))
        else:
            pts = [(sx(xv), sy(yv)) for xv, yv in s["data"]]
            d.line(pts, fill=col, width=3 * SS, joint="curve")
            for xv, yv in s["data"]:
                truth.append((s["name"], xv, yv))
    img = img.resize((W, H), Image.LANCZOS)
    img.save(outdir / "curve.png")

    meta = {"case_id": spec["case_id"], "title": spec.get("title", "") + " [SYNTHETIC]",
            "x_axis": {"name": xa["name"], "type": xa["type"],
                       "ticks": xa["ticks"], "range": xa["range"]},
            "y_axis": {"name": ya["name"], "type": ya["type"],
                       "ticks": ya["ticks"], "range": ya["range"]},
            "series": [{"name": s["name"], "color": "#%02x%02x%02x" % tuple(s["color"]),
                        "type": s["kind"]} for s in spec["series"]],
            "output_contract": {"data.csv": "data.csv", "figure.svg": "figure.svg"}}
    if spec.get("meta_pixels"):
        meta["x_axis"]["ticks"] = [{"value": v, "pixel": round(sx(v) / SS, 2)} for v in xa["ticks"]]
        meta["y_axis"]["ticks"] = [{"value": v, "pixel": round(sy(v) / SS, 2)} for v in ya["ticks"]]
    (outdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    with (outdir / "truth.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["series", "x", "y"])
        for nm, xv, yv in truth:
            w.writerow([nm, f"{xv:.6g}", f"{yv:.6g}"])
    return outdir


def _line(fn, lo, hi, n=240):
    return [(lo + (hi - lo) * i / (n - 1), fn(lo + (hi - lo) * i / (n - 1))) for i in range(n)]


CASES = {
    "linear2": {
        "case_id": "syn-linear2", "title": "Synthetic two-line linear axes",
        "L": 90, "T": 50, "R": 860, "B": 540,
        "x": {"name": "Time (s)", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Signal (a.u.)", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "series": [
            {"name": "rise", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.15 + 0.7 * (1 - math.exp(-t / 3)), 0, 10)},
            {"name": "osc", "color": (255, 127, 14), "kind": "line",
             "data": _line(lambda t: 0.5 + 0.35 * math.sin(t) * math.exp(-t / 8), 0, 10)},
        ]},
    "logy": {
        "case_id": "syn-logy", "title": "Synthetic log-y decay",
        "L": 90, "T": 50, "R": 860, "B": 540,
        "x": {"name": "Dose", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Count", "type": "log", "range": [1, 1000], "ticks": [1, 10, 100, 1000]},
        "series": [
            {"name": "fast", "color": (44, 160, 44), "kind": "line",
             "data": _line(lambda t: 1000 * math.exp(-t / 2.2), 0, 10)},
            {"name": "slow", "color": (214, 39, 40), "kind": "line",
             "data": _line(lambda t: 800 * math.exp(-t / 6.0), 0, 10)},
        ]},
    "bars": {
        "case_id": "syn-bars", "title": "Synthetic grouped bars",
        "L": 90, "T": 50, "R": 860, "B": 540,
        "x": {"name": "Group", "type": "linear", "range": [0.5, 5.5], "ticks": [1, 2, 3, 4, 5]},
        "y": {"name": "Yield (%)", "type": "linear", "range": [0, 100], "ticks": [0, 20, 40, 60, 80, 100]},
        "series": [
            {"name": "ctrl", "color": (148, 103, 189), "kind": "bar", "bw": 16,
             "data": [(0.82, 42), (1.82, 55), (2.82, 61), (3.82, 48), (4.82, 70)]},
            {"name": "treat", "color": (23, 190, 207), "kind": "bar", "bw": 16,
             "data": [(1.18, 63), (2.18, 72), (3.18, 80), (4.18, 66), (5.18, 88)]},
        ]},
    "fraction": {
        "case_id": "syn-fraction", "title": "Synthetic frame-fraction y",
        "L": 90, "T": 50, "R": 860, "B": 540,
        "x": {"name": "Position", "type": "linear", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "y": {"name": "Fraction of frame", "type": "fraction", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "series": [
            {"name": "profile", "color": (140, 86, 75), "kind": "line",
             "data": _line(lambda t: 0.2 + 0.6 * t * (1 - t) * 4 * 0.5 + 0.1 * math.sin(6 * t), 0, 1)},
        ]},
    "meta_pixels": {
        "case_id": "syn-metapixels", "title": "Synthetic meta-pixel ticks", "meta_pixels": True,
        "L": 90, "T": 50, "R": 860, "B": 540,
        "x": {"name": "X", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Y", "type": "linear", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "series": [
            {"name": "s1", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.1 + 0.08 * t, 0, 10)},
        ]},
}


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("examples_run")
    for name, spec in CASES.items():
        p = render_case(spec, target / name)
        print(f"generated {name} -> {p}")
    (target / "README.md").write_text(
        "# SYNTHETIC fixtures\n\nThese images are generated by scripts/make_examples.py "
        "for local self-testing. They are NOT official contest cases.\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())