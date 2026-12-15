#!/usr/bin/env python3
"""SYNTHETIC stand-in for the contest-provided tools/svg2png.py.

Rasterises the restricted SVG subset used by the synthetic fixture
(polyline, line, rect, text, translate transforms) with Pillow.
CLI: python3 svg2png.py <input.svg> <output.png> [--scale N]
This file is a locally written example tool, clearly marked synthetic;
the real contest package ships its own converter.
"""
import argparse
import re
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont


def parse_style(tag):
    return tag.attrib


def render(svg_path, png_path, scale=2):
    tree = ET.parse(svg_path)
    root = tree.getroot()
    w = int(float(root.get("width", "1000")))
    h = int(float(root.get("height", "440")))
    img = Image.new("RGB", (w * scale, h * scale), "white")
    dr = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 12 * scale)
    except Exception:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 12 * scale)
        except Exception:
            font = ImageFont.load_default()

    def walk(node, dx=0.0, dy=0.0):
        tag = node.tag.split("}")[-1]
        tr = node.get("transform", "")
        m = re.search(r"translate\(([-\d.]+)[ ,]+([-\d.]+)\)", tr)
        if m:
            dx += float(m.group(1)); dy += float(m.group(2))
        a = node.attrib
        if tag == "rect":
            dr.rectangle([ (float(a["x"])+dx)*scale, (float(a["y"])+dy)*scale,
                           (float(a["x"])+float(a["width"])+dx)*scale,
                           (float(a["y"])+float(a["height"])+dy)*scale ],
                         fill=a.get("fill", "white"))
        elif tag == "line":
            dr.line([ (float(a["x1"])+dx)*scale, (float(a["y1"])+dy)*scale,
                      (float(a["x2"])+dx)*scale, (float(a["y2"])+dy)*scale ],
                    fill=a.get("stroke", "black"), width=max(1, int(float(a.get("stroke-width", "1")) * scale)))
        elif tag == "polyline":
            coords = []
            for p in a.get("points", "").split():
                xx, yy = p.split(",")
                coords.append(((float(xx)+dx)*scale, (float(yy)+dy)*scale))
            if len(coords) > 1:
                dr.line(coords, fill=a.get("stroke", "black"),
                        width=max(1, int(float(a.get("stroke-width", "1")) * scale)))
        elif tag == "text":
            txt = "".join(node.itertext())
            fs = float(a.get("font-size", "12")) * scale
            try:
                f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", int(fs))
            except Exception:
                f = font
            xx = (float(a.get("x", "0")) + dx) * scale
            yy = (float(a.get("y", "0")) + dy) * scale
            anchor = a.get("text-anchor", "start")
            tw = dr.textlength(txt, font=f)
            if anchor == "middle":
                xx -= tw / 2
            elif anchor == "end":
                xx -= tw
            dr.text((xx, yy - fs * 0.85), txt, fill=a.get("fill", "black"), font=f)
        for child in node:
            walk(child, dx, dy)

    for child in root:
        walk(child)
    img.save(png_path)
    print(f"wrote {png_path} ({w * scale}x{h * scale})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("svg")
    ap.add_argument("png")
    ap.add_argument("--scale", type=int, default=2)
    args = ap.parse_args()
    render(args.svg, args.png, args.scale)


if __name__ == "__main__":
    main()
