#!/usr/bin/env python3
"""Stdlib PNG codec: decoder for the consistency gate, minimal encoder for
the honest fallback raster. No third-party dependency on this path.

Decoder: 8-bit non-interlaced PNG, colour types 0/2/4/6 (grayscale, RGB,
gray+alpha, RGBA), all five scanline filters. Encoder: RGB8, filter 0.
Fallback renderer draws rects/lines/polylines of the template subset;
text is NOT rasterised by the fallback and that limitation is disclosed.
"""
from __future__ import annotations

import struct
import zlib


class Png:
    def __init__(self, w, h, rows, channels):
        self.w, self.h = w, h
        self.rows = rows          # list of bytearray, each w*channels
        self.channels = channels

    def pixel(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return (255, 255, 255)
        row = self.rows[y]
        i = x * self.channels
        if self.channels >= 3:
            return (row[i], row[i + 1], row[i + 2])
        v = row[i]
        return (v, v, v)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w, h, depth, ctype, interlace = 8, [], None, None, None, None, None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if depth != 8 or interlace != 0 or ctype not in (0, 2, 4, 6):
        raise ValueError(f"unsupported PNG format depth={depth} ctype={ctype} interlace={interlace}")
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(b"".join(idat))
    stride = w * ch
    rows, prev = [], bytearray(stride)
    p = 0
    for _ in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, prev[i], c)) & 255
        elif ft != 0:
            raise ValueError(f"bad filter {ft}")
        rows.append(line)
        prev = line
    return Png(w, h, rows, ch)


def _chunk(typ, body):
    return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF)


def encode_rgb(w, h, rows, path):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + _chunk(b"IDAT", zlib.compress(raw, 6))
           + _chunk(b"IEND", b""))
    open(path, "wb").write(png)


def _hex_color(s, default=(0, 0, 0)):
    s = str(s).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        try:
            return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return default
    return {"black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
            "blue": (0, 0, 255), "green": (0, 128, 0)}.get(str(s).lower(), default)


def render_fallback(inv, path, scale=2):
    """Minimal raster of rects/lines/polylines; text omitted (disclosed)."""
    w, h = int(inv.width * scale), int(inv.height * scale)
    rows = [bytearray([255]) * (w * 3) for _ in range(h)]

    def put(x, y, col):
        if 0 <= x < w and 0 <= y < h:
            i = x * 3
            rows[y][i], rows[y][i + 1], rows[y][i + 2] = col

    def seg(x0, y0, x1, y1, col, width):
        x0, y0, x1, y1 = x0 * scale, y0 * scale, x1 * scale, y1 * scale
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        r = max(0, int(width * scale / 2))
        for i in range(n + 1):
            t = i / n
            x, y = int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r + r:
                        put(x + dx, y + dy, col)

    for el in inv.elements:
        if el["tag"] == "rect" and el["fill"] not in ("none", None):
            col = _hex_color(el["fill"], (255, 255, 255))
            for y in range(int(el["y"] * scale), int((el["y"] + el["h"]) * scale)):
                for x in range(int(el["x"] * scale), int((el["x"] + el["w"]) * scale)):
                    put(x, y, col)
        elif el["tag"] == "line" and el["stroke"] != "none":
            seg(el["x1"], el["y1"], el["x2"], el["y2"], _hex_color(el["stroke"]), el["stroke_width"])
        elif el["tag"] in ("polyline", "path") and el["stroke"] != "none":
            pts = el["points"]
            col = _hex_color(el["stroke"])
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                seg(x0, y0, x1, y1, col, el["stroke_width"])
    encode_rgb(w, h, rows, path)
    return {"exporter": "internal_fallback",
            "note": "stdlib scanline raster of geometry only; text not rasterised by fallback"}
