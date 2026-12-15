#!/usr/bin/env python3
"""Tiny SVG->PNG preview rasteriser for LOCAL VISUAL INSPECTION only.

Handles the vector subset this skill emits (rect/line/polyline/text/g).
It is NOT a scoring path and NOT a general SVG renderer; it exists so a
human (or multimodal agent) can eyeball the re-rendered figure. Requires
Pillow. Usage: svg_preview.py <figure.svg> <preview.png>
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NS = "{http://www.w3.org/2000/svg}"


def _col(s, default=None):
    if not s or s == "none":
        return default
    s = s.strip()
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    return default


def _font(size):
    try:
        return ImageFont.load_default(size=max(8, int(size)))
    except Exception:
        return ImageFont.load_default()


def render(svg_path, png_path):
    root = ET.parse(svg_path).getroot()
    W = int(float(root.get("width", 960)))
    H = int(float(root.get("height", 640)))
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    def walk(el, inh):
        st = dict(inh)
        for k in ("fill", "stroke", "stroke-width", "font-size"):
            if el.get(k):
                st[k] = el.get(k)
        tag = el.tag.replace(NS, "")
        if tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            w, h = float(el.get("width", 0)), float(el.get("height", 0))
            f = _col(el.get("fill", st.get("fill")))
            s = _col(el.get("stroke", st.get("stroke")))
            if f:
                d.rectangle([x, y, x + w, y + h], fill=f)
            if s:
                d.rectangle([x, y, x + w, y + h], outline=s, width=int(float(st.get("stroke-width", 1))))
        elif tag == "line":
            s = _col(el.get("stroke", st.get("stroke")), (0, 0, 0))
            d.line([float(el.get("x1", 0)), float(el.get("y1", 0)),
                    float(el.get("x2", 0)), float(el.get("y2", 0))],
                   fill=s, width=int(float(el.get("stroke-width", st.get("stroke-width", 1)))))
        elif tag == "polyline":
            pts = [tuple(map(float, p.split(","))) for p in el.get("points", "").split()]
            s = _col(el.get("stroke", st.get("stroke")), (0, 0, 0))
            if len(pts) >= 2:
                d.line(pts, fill=s, width=int(float(el.get("stroke-width", st.get("stroke-width", 2)))))
        elif tag == "text":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            txt = "".join(el.itertext())
            f = _col(el.get("fill", st.get("fill")), (0, 0, 0))
            fs = float(el.get("font-size", st.get("font-size", 13)))
            anchor = el.get("text-anchor", "start")
            ft = _font(fs)
            if anchor == "middle":
                bb = d.textbbox((0, 0), txt, font=ft)
                x -= (bb[2] - bb[0]) / 2
            elif anchor == "end":
                bb = d.textbbox((0, 0), txt, font=ft)
                x -= (bb[2] - bb[0])
            if el.get("transform", "").startswith("rotate"):
                d.text((x, y), txt, fill=f, font=ft)  # rotation approximated for preview
            else:
                d.text((x, y - fs), txt, fill=f, font=ft)
        for ch in el:
            walk(ch, st)

    walk(root, {"fill": "#000000", "stroke": None, "stroke-width": "1", "font-size": "13"})
    img.save(png_path)
    return png_path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: svg_preview.py <figure.svg> <preview.png>", file=sys.stderr)
        sys.exit(2)
    render(sys.argv[1], sys.argv[2])
    print(f"preview -> {sys.argv[2]}")