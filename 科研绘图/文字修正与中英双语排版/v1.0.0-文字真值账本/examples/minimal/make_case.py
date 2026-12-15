#!/usr/bin/env python3
"""Generate the synthetic raster used by this minimal example.

The generated figure is intentionally plain: white background, solid boxes and
large high-contrast labels.  It contains no real scientific data and is not an
official test case.  Run this in a scratch directory; do not commit the PNG.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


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
    W, H = 1100, 680
    image = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(image)
    title_font, body_font, small = font(34), font(27), font(23)

    def centered(box, text, fnt, fill="#111827"):
        x0, y0, x1, y1 = box
        b = fnt.getbbox(text, anchor="ls")
        w = fnt.getlength(text)
        baseline = (y0 + y1) / 2 - (b[1] + b[3]) / 2
        draw.text(((x0 + x1) / 2 - w / 2, baseline), text, font=fnt, fill=fill, anchor="ls")

    draw.rectangle((2, 2, W - 3, H - 3), outline="#cbd5e1", width=3)
    draw.text((W / 2, 52), "Feature Extraction Pipeline", font=title_font, fill="#0f172a", anchor="ms")

    nodes = [
        ((70, 150, 300, 240), "Data Input", "#e0f2fe"),
        ((400, 150, 690, 240), "Feature Extraction", "#dcfce7"),
        ((790, 150, 1030, 240), "Model Training", "#fef3c7"),
    ]
    for (x0, y0, x1, y1), text, fill in nodes:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=fill, outline="#31506b", width=3)
        centered((x0, y0, x1, y1), text, body_font)

    arrow(draw, (302, 195), (396, 195))
    arrow(draw, (692, 195), (788, 195))

    # A second row keeps the glossary exercise under a realistic amount of text.
    draw.rounded_rectangle((400, 350, 690, 440), radius=14, fill="#fce7f3", outline="#31506b", width=3)
    centered((400, 350, 690, 440), "Learning Rate η", body_font)
    draw.rounded_rectangle((790, 350, 1030, 440), radius=14, fill="#ede9fe", outline="#31506b", width=3)
    centered((790, 350, 1030, 440), "Accuracy", body_font)
    arrow(draw, (692, 395), (788, 395))

    # Formula/condition label: the glossary does not translate it.
    centered((70, 500, 550, 560), "p < 0.05", small, "#b91c1c")
    # A geometric relation the edit must not touch.
    draw.line([(70, 610), (560, 610)], fill="#64748b", width=3)
    draw.ellipse((576, 596, 604, 624), outline="#64748b", width=3)
    draw.line([(604, 610), (660, 610)], fill="#64748b", width=3)
    image.save(out_path)
    print("wrote synthetic example:", out_path, image.size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="original.png")
    args = parser.parse_args()
    main(Path(args.out))
