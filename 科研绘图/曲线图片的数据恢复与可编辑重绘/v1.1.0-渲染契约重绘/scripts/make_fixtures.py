# B direction (render-contract) synthetic fixture generator.
#!/usr/bin/env python3
"""B direction: generate SYNTHETIC fixtures for the render-contract skill.

These are not official contest cases.  They are rendered with Pillow at 2x
supersampling and cover the same failure modes as real plots: black/gray
series, an in-plot legend, open axes, no axis range in meta.json, log and
fraction y axes, grouped bars, JPG compression, and a case.json output
contract.  No network, no credentials.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SS = 2
W, H = 900, 600
L, T, R, B = 90, 50, 860, 540


def _m(v, lo, hi, a, b, log=False):
    if log:
        v, lo, hi = math.log10(max(v, 1e-12)), math.log10(lo), math.log10(hi)
    return a + (v - lo) / (hi - lo) * (b - a)


def _font(size):
    try:
        return ImageFont.load_default(size=max(8, int(size)))
    except Exception:
        return ImageFont.load_default()


def _rotated_text(img, text, center, font, fill):
    tmp = Image.new("RGBA", (1, 1))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=font)
    w, h = bb[2] - bb[0] + 4, bb[3] - bb[1] + 4
    tile = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    ImageDraw.Draw(tile).text((2 - bb[0], 2 - bb[1]), text, font=font, fill=fill)
    tile = tile.rotate(90, expand=True)
    img.paste(tile, (int(center[0] - tile.width / 2), int(center[1] - tile.height / 2)), tile)


def _curve(fn, lo, hi, n=240):
    return [(lo + (hi - lo) * i / (n - 1), fn(lo + (hi - lo) * i / (n - 1))) for i in range(n)]


def render_fixture(spec, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W * SS, H * SS), "white")
    d = ImageDraw.Draw(img)
    xa, ya = spec["x"], spec["y"]
    xlog = xa["type"] == "log"
    ylog = ya["type"] == "log"

    def sx(v):
        return _m(v, xa["range"][0], xa["range"][1], L, R, xlog) * SS

    def sy(v):
        return _m(v, ya["range"][0], ya["range"][1], B, T, ylog) * SS

    open_axes = spec.get("open_axes", False)
    if open_axes:
        d.line([L * SS, T * SS, L * SS, B * SS], fill=(35, 35, 35), width=2 * SS)
        d.line([L * SS, B * SS, R * SS, B * SS], fill=(35, 35, 35), width=2 * SS)
    else:
        d.rectangle([L * SS, T * SS, R * SS, B * SS], outline=(35, 35, 35), width=2 * SS)
    if spec.get("grid"):
        for v in xa["ticks"]:
            x = sx(v)
            d.line([x, T * SS, x, B * SS], fill=(225, 225, 225), width=1 * SS)
        for v in ya["ticks"]:
            y = sy(v)
            d.line([L * SS, y, R * SS, y], fill=(225, 225, 225), width=1 * SS)
    for v in xa["ticks"]:
        x = sx(v)
        d.line([x, B * SS, x, (B + 7) * SS], fill=(35, 35, 35), width=2 * SS)
        d.text((x - 8 * SS, (B + 11) * SS), str(v), fill=(20, 20, 20), font=_font(12 * SS))
    for v in ya["ticks"]:
        y = sy(v)
        d.line([(L - 7) * SS, y, L * SS, y], fill=(35, 35, 35), width=2 * SS)
        d.text((L - 40 * SS, y - 6 * SS), str(v), fill=(20, 20, 20), font=_font(12 * SS))
    d.text(((L + R) / 2 * SS - 50 * SS, (B + 34) * SS), xa["name"], fill=(10, 10, 10), font=_font(14 * SS))
    _rotated_text(img, ya["name"], (20 * SS, (T + B) / 2 * SS), _font(14 * SS), (10, 10, 10))
    if spec.get("title"):
        d.text((L * SS, (T - 26) * SS), spec["title"], fill=(10, 10, 10), font=_font(15 * SS))

    truth = []
    for s in spec["series"]:
        col = tuple(s["color"])
        if s["kind"] == "bar":
            for xv, yv in s["data"]:
                cx = sx(xv)
                bw = s.get("bw", 15) * SS
                y0 = sy(ya["range"][0])
                d.rectangle([cx - bw / 2, sy(yv), cx + bw / 2, y0], fill=col)
                truth.append((s["name"], xv, yv))
        else:
            pts = [(sx(xv), sy(yv)) for xv, yv in s["data"]]
            d.line(pts, fill=col, width=3 * SS, joint="curve")
            truth.extend((s["name"], xv, yv) for xv, yv in s["data"])

    # Draw an in-plot legend with real text (the detector must remove it).
    if spec.get("legend", True):
        entries = [s for s in spec["series"]]
        lw = 130 * SS
        lh = (18 * len(entries) + 14) * SS
        pos = spec.get("legend_pos", "upper right")
        if pos == "lower left":
            lx0, ly0 = (L + 12) * SS, (B - lh - 12 * SS)
        elif pos == "upper left":
            lx0, ly0 = (L + 12) * SS, (T + 12) * SS
        else:
            lx0, ly0 = (R - lw - 12) * SS, (T + 12) * SS
        d.rectangle([lx0, ly0, lx0 + lw, ly0 + lh], fill=(255, 255, 255), outline=(205, 205, 205), width=1 * SS)
        for i, s in enumerate(entries):
            yy = ly0 + (14 + i * 18) * SS
            col = tuple(s["color"])
            if s["kind"] == "bar":
                d.rectangle([lx0 + 8 * SS, yy - 8 * SS, lx0 + 24 * SS, yy + 2 * SS], fill=col)
            else:
                d.line([lx0 + 8 * SS, yy - 3 * SS, lx0 + 24 * SS, yy - 3 * SS], fill=col, width=3 * SS)
            d.text((lx0 + 32 * SS, yy - 10 * SS), s["name"], fill=(20, 20, 20), font=_font(12 * SS))

    img = img.resize((W, H), Image.LANCZOS)
    if spec.get("jpg"):
        img.save(outdir / "figure.jpg", quality=85)
    else:
        img.save(outdir / "figure.png")

    meta = {
        "title": spec.get("title", "") + " [SYNTHETIC]",
        "x_axis": {"name": xa["name"], "type": xa["type"],
                   "ticks": xa["ticks"]},
        "y_axis": {"name": ya["name"], "type": ya["type"],
                   "ticks": ya["ticks"]},
        "series": [{"name": s["name"], "color": "#%02x%02x%02x" % tuple(s["color"]),
                    "type": s["kind"]} for s in spec["series"]],
    }
    if spec.get("meta_range", False):
        meta["x_axis"]["range"] = [xa["range"][0], xa["range"][1]]
        meta["y_axis"]["range"] = [ya["range"][0], ya["range"][1]]
    if spec.get("meta_contract", True):
        meta["output_contract"] = {"data.csv": "data.csv", "figure.svg": "figure.svg"}
    if spec.get("meta_case_id", True):
        meta["case_id"] = spec["case_id"]
    (outdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if spec.get("case_contract"):
        case = {"case_id": spec["case_id"], "title": spec.get("title", ""),
                "output_contract": {"data": {"type": "path", "required": True, "value": "data.csv"},
                                    "figure": {"type": "path", "required": True, "value": "figure.svg"}}}
        (outdir / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with (outdir / "truth.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["series", "x", "y"])
        for nm, xv, yv in truth:
            w.writerow([nm, f"{xv:.8g}", f"{yv:.8g}"])
    return outdir


def _line(fn, lo, hi, n=200):
    return _curve(fn, lo, hi, n)


FIXTURES = {
    "linear_black_legend": {
        "case_id": "syn-B-linear-legend", "title": "Synthetic black + colour lines with legend",
        "x": {"name": "Time (s)", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Signal (a.u.)", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "series": [
            {"name": "control", "color": (0, 0, 0), "kind": "line",
             "data": _line(lambda t: 0.15 + 0.7 * (1 - math.exp(-t / 3)), 0, 10)},
            {"name": "treated", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.5 + 0.35 * math.sin(t) * math.exp(-t / 8), 0, 10)},
        ]},
    "log_y": {
        "case_id": "syn-B-log", "title": "Synthetic log-y decay",
        "x": {"name": "Dose", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Count", "type": "log", "range": [1, 1000], "ticks": [1, 10, 100, 1000]},
        "series": [
            {"name": "fast", "color": (44, 160, 44), "kind": "line",
             "data": _line(lambda t: 1000 * math.exp(-t / 2.2), 0, 10)},
            {"name": "slow", "color": (214, 39, 40), "kind": "line",
             "data": _line(lambda t: 800 * math.exp(-t / 6.0), 0, 10)},
        ]},
    "fraction_open": {
        "case_id": "syn-B-fraction", "title": "Synthetic frame-fraction open axes",
        "x": {"name": "Position", "type": "linear", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "y": {"name": "Fraction of frame", "type": "fraction", "range": [0, 1], "ticks": [0, 0.25, 0.5, 0.75, 1.0]},
        "series": [
            {"name": "profile", "color": (140, 86, 75), "kind": "line",
             "data": _line(lambda t: 0.2 + 0.6 * math.sin(math.pi * t) ** 2, 0, 1)},
        ],
        "legend": False, "open_axes": True,
    },
    "bars": {
        "case_id": "syn-B-bars", "title": "Synthetic grouped bars",
        "x": {"name": "Group", "type": "linear", "range": [0.5, 4.5], "ticks": [1, 2, 3, 4]},
        "y": {"name": "Mass (g)", "type": "linear", "range": [0, 50], "ticks": [0, 10, 20, 30, 40, 50]},
        "legend_pos": "upper left",
        "series": [
            {"name": "low", "color": (121, 85, 72), "kind": "bar", "bw": 15,
             "data": [(0.82, 18), (1.82, 27), (2.82, 33), (3.82, 24)]},
            {"name": "high", "color": (255, 152, 0), "kind": "bar", "bw": 15,
             "data": [(1.18, 30), (2.18, 41), (3.18, 46), (4.18, 38)]},
        ]},
    "gray_black": {
        "case_id": "syn-B-gray", "title": "Synthetic black + gray + colour lines",
        "x": {"name": "Time (s)", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Signal", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "series": [
            {"name": "black", "color": (0, 0, 0), "kind": "line",
             "data": _line(lambda t: 0.15 + 0.7 * (1 - math.exp(-t / 3)), 0, 10)},
            {"name": "gray", "color": (127, 127, 127), "kind": "line",
             "data": _line(lambda t: 0.8 - 0.5 * (1 - math.exp(-t / 4)), 0, 10)},
            {"name": "blue", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.5 + 0.35 * math.sin(t) * math.exp(-t / 8), 0, 10)},
        ],
        "grid": True, "legend": False,
    },
    "jpg_case": {
        "case_id": "syn-B-jpg", "title": "Synthetic JPG lines",
        "x": {"name": "Time (s)", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Signal", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "series": [
            {"name": "control", "color": (0, 0, 0), "kind": "line",
             "data": _line(lambda t: 0.15 + 0.7 * (1 - math.exp(-t / 3)), 0, 10)},
            {"name": "treated", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.5 + 0.35 * math.sin(t) * math.exp(-t / 8), 0, 10)},
        ],
        "jpg": True,
    },
    "contract_case": {
        "case_id": "syn-B-contract", "title": "Synthetic case.json contract",
        "x": {"name": "Time (s)", "type": "linear", "range": [0, 10], "ticks": [0, 2, 4, 6, 8, 10]},
        "y": {"name": "Signal", "type": "linear", "range": [0, 1], "ticks": [0, 0.2, 0.4, 0.6, 0.8, 1.0]},
        "series": [
            {"name": "a", "color": (31, 119, 180), "kind": "line",
             "data": _line(lambda t: 0.15 + 0.7 * (1 - math.exp(-t / 3)), 0, 10)},
            {"name": "b", "color": (214, 39, 40), "kind": "line",
             "data": _line(lambda t: 0.5 + 0.35 * math.sin(t) * math.exp(-t / 8), 0, 10)},
        ],
        "meta_contract": False, "meta_case_id": False, "case_contract": True,
    },
}


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("examples_run")
    for name, spec in FIXTURES.items():
        print(f"generated {name} -> {render_fixture(spec, target / name)}")
    (target / "README.md").write_text(
        "# SYNTHETIC fixtures\n\nGenerated by scripts/make_examples.py for local "
        "self-testing. They are NOT official contest cases.\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
