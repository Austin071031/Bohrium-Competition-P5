#!/usr/bin/env python3
"""SYNTHETIC stand-in for the contest-provided tools/svg2png.py.

Rasterises the restricted SVG subset used by the synthetic fixture with
matplotlib (a different backend from the companion direction's fixture).
CLI: python3 svg2png.py <input.svg> <output.png> [--dpi N]
Locally written example tool, clearly marked synthetic; the real contest
package ships its own converter.
"""
import argparse
import re
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def render(svg_path, png_path, dpi=150):
    root = ET.parse(svg_path).getroot()
    w = float(root.get("width", "500"))
    h = float(root.get("height", "720"))
    fig = plt.figure(figsize=(w / 100.0, h / 100.0), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    k = 0.72  # svg px -> matplotlib points

    def walk(node):
        tag = node.tag.split("}")[-1]
        a = node.attrib
        if tag == "rect":
            ax.add_patch(Rectangle((float(a["x"]), float(a["y"])), float(a["width"]),
                                   float(a["height"]), facecolor=a.get("fill", "white"),
                                   edgecolor="none"))
        elif tag == "line":
            ax.plot([float(a["x1"]), float(a["x2"])], [float(a["y1"]), float(a["y2"])],
                    color=a.get("stroke", "black"), linewidth=float(a.get("stroke-width", "1")) * k,
                    solid_capstyle="butt")
        elif tag == "polyline":
            xs, ys = [], []
            for p in a.get("points", "").split():
                xx, yy = p.split(",")
                xs.append(float(xx)); ys.append(float(yy))
            if len(xs) > 1:
                ax.plot(xs, ys, color=a.get("stroke", "black"),
                        linewidth=float(a.get("stroke-width", "1")) * k, solid_capstyle="butt")
        elif tag == "text":
            txt = "".join(node.itertext())
            fs = float(a.get("font-size", "12")) * k
            ha = {"middle": "center", "end": "right"}.get(a.get("text-anchor", "start"), "left")
            rot = 0.0
            m = re.search(r"rotate\(\s*([-\d.]+)", a.get("transform", ""))
            if m:
                rot = float(m.group(1))
            ax.text(float(a.get("x", "0")), float(a.get("y", "0")), txt, fontsize=fs,
                    color=a.get("fill", "black"), ha=ha, va="baseline", rotation=rot,
                    family="DejaVu Sans")
        for child in node:
            walk(child)

    for child in root:
        walk(child)
    fig.savefig(png_path, dpi=dpi, facecolor="white")
    plt.close(fig)
    print(f"wrote {png_path} (dpi={dpi})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("svg")
    ap.add_argument("png")
    ap.add_argument("--dpi", type=int, default=150)
    args = ap.parse_args()
    render(args.svg, args.png, args.dpi)


if __name__ == "__main__":
    main()
