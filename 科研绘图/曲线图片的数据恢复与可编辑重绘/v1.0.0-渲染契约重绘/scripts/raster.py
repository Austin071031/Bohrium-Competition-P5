"""Raster access + plot-box geometry for direction B.

Independent implementation (no shared code with direction A). Loads RGB via
Pillow with a stdlib PNG fallback, locates the plot box by dark-run projection,
and exposes the pixel<->value mapping implied by the box edges == axis limits.
"""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

import numpy as np


def _png_fallback(path):
    raw_bytes = Path(path).read_bytes()
    assert raw_bytes[:8] == b"\x89PNG\r\n\x1a\n", "not PNG"
    i, idat, w, h, ct = 8, bytearray(), None, None, None
    while i < len(raw_bytes):
        ln = struct.unpack(">I", raw_bytes[i:i + 4])[0]
        tag = raw_bytes[i + 4:i + 8]
        body = raw_bytes[i + 8:i + 8 + ln]
        i += 12 + ln
        if tag == b"IHDR":
            w, h, _, ct = struct.unpack(">IIBB", body[:10])
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
    assert ct in (2, 6), "fallback supports RGB/RGBA PNG only"
    ch = 3 if ct == 2 else 4
    buf = zlib.decompress(bytes(idat))
    stride = w * ch
    rows = np.zeros((h, stride), np.int32)
    prev = np.zeros(stride, np.int32)
    p = 0
    for y in range(h):
        f = buf[p]; p += 1
        cur = np.frombuffer(buf[p:p + stride], np.uint8).astype(np.int32); p += stride
        if f == 1:
            for k in range(ch, stride):
                cur[k] = (cur[k] + cur[k - ch]) & 255
        elif f == 2:
            cur = (cur + prev) & 255
        elif f == 3:
            for k in range(stride):
                a = cur[k - ch] if k >= ch else 0
                cur[k] = (cur[k] + ((a + prev[k]) >> 1)) & 255
        elif f == 4:
            for k in range(stride):
                a = cur[k - ch] if k >= ch else 0
                b = prev[k]
                c = prev[k - ch] if k >= ch else 0
                q = a + b - c
                pa, pb, pc = abs(q - a), abs(q - b), abs(q - c)
                cur[k] = (cur[k] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows[y] = cur
        prev = cur
    arr = rows.astype(np.uint8).reshape(h, w, ch)
    return arr[:, :, :3]


def load(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(str(path))
    try:
        from PIL import Image
        with Image.open(path) as im:
            return np.asarray(im.convert("RGB"), np.uint8), "Pillow"
    except ImportError:
        if path.suffix.lower() == ".png":
            return _png_fallback(path), "stdlib-png"
        raise ValueError("Pillow required for JPG")


def find_box(rgb):
    lum = rgb.astype(float) @ np.array([0.299, 0.587, 0.114])
    spread = rgb.max(2).astype(int) - rgb.min(2).astype(int)
    ink = (lum < 150) & (spread < 45)
    H, W = ink.shape
    xa, xb = int(W * 0.05), int(W * 0.95)
    ya, yb = int(H * 0.05), int(H * 0.95)
    rows = ink[:, xa:xb].sum(1)
    cols = ink[ya:yb, :].sum(0)
    bot = int(np.argmax(rows[int(H * 0.45):]) + int(H * 0.45))
    bot = bot if rows[bot] >= 0.3 * (xb - xa) else None
    left = int(np.argmax(cols[:int(W * 0.6)]))
    left = left if cols[left] >= 0.3 * (yb - ya) else None
    top = None
    if bot:
        seg = rows[:bot - 8]
        t = int(np.argmax(seg))
        top = t if seg[t] >= 0.3 * (xb - xa) else None
    right = None
    if left:
        seg = cols[left + 8:]
        r = int(np.argmax(seg)) + left + 8
        right = r if seg.max() >= 0.3 * (yb - ya) else None
    return {"left": left, "right": right, "top": top, "bottom": bot, "H": H, "W": W}


class Mapper:
    """pixel <-> value for one axis, from box edges == contract limits."""

    def __init__(self, axis, box, orient):
        self.type = axis["type"]
        self.lo, self.hi = axis["lo"], axis["hi"]
        self.orient = orient
        if orient == "x":
            self.e0, self.e1 = box["left"], box["right"]
        else:
            self.e0, self.e1 = box["bottom"], box["top"]
        self.ok = self.e0 is not None and self.e1 is not None and self.e0 != self.e1
        if self.type == "log":
            self.zlo, self.zhi = math.log10(max(self.lo, 1e-12)), math.log10(max(self.hi, 1e-12))
        else:
            self.zlo, self.zhi = self.lo, self.hi

    def px2val(self, px):
        if not self.ok:
            return None
        z = self.zlo + (px - self.e0) / (self.e1 - self.e0) * (self.zhi - self.zlo)
        return 10 ** z if self.type == "log" else z

    def val2px(self, val):
        if not self.ok or self.zhi == self.zlo:
            return None
        z = math.log10(max(val, 1e-12)) if self.type == "log" else val
        return self.e0 + (z - self.zlo) / (self.zhi - self.zlo) * (self.e1 - self.e0)