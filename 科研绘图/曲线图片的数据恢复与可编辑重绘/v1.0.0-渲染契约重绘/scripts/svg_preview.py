#!/usr/bin/env python3
"""Local SVG->PNG preview for direction B (visual inspection aid, not scoring).

Rasterises the vector subset this skill emits so a human can eyeball the
re-rendered figure. Requires Pillow. Usage: svg_preview.py <in.svg> <out.png>
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

SVG = "{http://www.w3.org/2000/svg}"


def _c(s, dflt=None):
    if not s or s == "none":
        return dflt
    s = s.strip()
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    return dflt


def _f(sz):
    try:
        return ImageFont.load_default(size=max(8, int(sz)))
    except Exception:
        return ImageFont.load_default()


def render(svg_path, png_path):
    root = ET.parse(svg_path).getroot()
    W, H = int(float(root.get("width", 960))), int(float(root.get("height", 640)))
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)

    def go(el, inh):
        st = dict(inh)
        for k in ("fill", "stroke", "stroke-width", "font-size"):
            if el.get(k):
                st[k] = el.get(k)
        tag = el.tag.replace(SVG, "")
        if tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            w, h = float(el.get("width", 0)), float(el.get("height", 0))
            fc, sc = _c(el.get("fill", st.get("fill"))), _c(el.get("stroke", st.get("stroke")))
            if fc:
                dr.rectangle([x, y, x + w, y + h], fill=fc)
            if sc:
                dr.rectangle([x, y, x + w, y + h], outline=sc, width=int(float(st.get("stroke-width", 1))))
        elif tag == "line":
            dr.line([float(el.get("x1", 0)), float(el.get("y1", 0)),
                     float(el.get("x2", 0)), float(el.get("y2", 0))],
                    fill=_c(el.get("stroke", st.get("stroke")), (0, 0, 0)),
                    width=int(float(el.get("stroke-width", st.get("stroke-width", 1)))))
        elif tag == "polyline":
            pts = [tuple(map(float, p.split(","))) for p in el.get("points", "").split()]
            if len(pts) > 1:
                dr.line(pts, fill=_c(el.get("stroke", st.get("stroke")), (0, 0, 0)),
                        width=int(float(el.get("stroke-width", st.get("stroke-width", 2)))))
        elif tag == "text":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            s = "".join(el.itertext())
            fs = float(el.get("font-size", st.get("font-size", 13)))
            ft = _f(fs)
            if el.get("text-anchor") in ("middle", "end"):
                bb = dr.textbbox((0, 0), s, font=ft)
                x -= (bb[2] - bb[0]) * (1 if el.get("text-anchor") == "end" else 0.5)
            dr.text((x, y - fs), s, fill=_c(el.get("fill", st.get("fill")), (0, 0, 0)), font=ft)
        for ch in el:
            go(ch, st)

    go(root, {"fill": "#000000", "stroke": None, "stroke-width": "1", "font-size": "13"})
    img.save(png_path)
    return png_path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: svg_preview.py <in.svg> <out.png>", file=sys.stderr)
        sys.exit(2)
    render(sys.argv[1], sys.argv[2])
    print(f"preview -> {sys.argv[2]}")