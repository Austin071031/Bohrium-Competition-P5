#!/usr/bin/env python3
"""Generate the synthetic raster for the v2 layout/preservation example.

The figure is deliberately simple and synthetic.  It contains a long-title
target, a bilingual label, Chinese labels and a threshold to delete.  Arrows,
box borders and a legend are non-target graphics that the audit will protect.
No official case data is used.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def centered(draw, box, text, fnt, fill="black"):
    x0, y0, x1, y1 = box
    bb = fnt.getbbox(text, anchor="ls")
    width = fnt.getlength(text)
    baseline = (y0 + y1) / 2 - (bb[1] + bb[3]) / 2
    draw.text(((x0 + x1) / 2 - width / 2, baseline), text, font=fnt, fill=fill, anchor="ls")


def arrow(draw, start, end, fill="#31506b", width=4):
    draw.line([start, end], fill=fill, width=width)
    x0, y0 = start
    x1, y1 = end
    if abs(x1 - x0) >= abs(y1 - y0):
        sign = 1 if x1 > x0 else -1
        draw.polygon([(x1, y1), (x1 - 16 * sign, y1 - 8), (x1 - 16 * sign, y1 + 8)], fill=fill)
    else:
        sign = 1 if y1 > y0 else -1
        draw.polygon([(x1, y1), (x1 - 8, y1 - 16 * sign), (x1 + 8, y1 - 16 * sign)], fill=fill)


def main(out_path: Path):
    image = Image.new("RGB", (1100, 720), "white")
    draw = ImageDraw.Draw(image)
    title = load(36)
    body = load(28)
    small = load(26)
    draw.rectangle((2, 2, 1097, 717), outline="#cbd5e1", width=3)
    draw.text((550, 55), "RA Mechanism", font=title, fill="#0f172a", anchor="ms")

    boxes = [
        ((80, 170, 430, 280), "Data Input", "#e0f2fe"),
        ((520, 170, 900, 280), "Feature Extraction", "#dcfce7"),
        ((80, 380, 430, 490), "Accuracy", "#fce7f3"),
        ((520, 380, 900, 490), "Model Training", "#fef3c7"),
    ]
    for box, text, fill in boxes:
        draw.rounded_rectangle(box, radius=14, fill=fill, outline="#31506b", width=3)
        centered(draw, box, text, body)

    arrow(draw, (435, 225), (515, 225))
    arrow(draw, (710, 285), (710, 375))

    # Non-target threshold annotation and a non-target legend.
    centered(draw, (215, 558, 385, 614), "p < 0.05", small, "#b91c1c")
    draw.line([(620, 604), (760, 604)], fill="#64748b", width=3)
    draw.ellipse((778, 588, 810, 620), outline="#64748b", width=3)
    draw.line([(812, 604), (948, 604)], fill="#64748b", width=3)
    centered(draw, (860, 566, 960, 590), "legend", load(20), "#475569")

    image.save(out_path)
    print("wrote synthetic layout example:", out_path, image.size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="original.png")
    args = parser.parse_args()
    main(Path(args.out))
