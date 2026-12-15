"""Image loading: Pillow first, stdlib PNG decoder fallback.

Returns a numpy uint8 array (H, W, 3). JPG without Pillow is an honest
failure (no stdlib JPEG decoder); PNG works with zlib alone.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np


def _png_stdlib(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    pos = 8
    width = height = bitdepth = colortype = None
    idat = bytearray()
    palette = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bitdepth, colortype = struct.unpack(">IIBB", chunk[:10])
        elif ctype == b"PLTE":
            palette = np.frombuffer(chunk, dtype=np.uint8).reshape(-1, 3)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bitdepth != 8 or colortype not in (0, 2, 3, 6):
        raise ValueError(f"unsupported PNG format bitdepth={bitdepth} colortype={colortype}")
    raw = zlib.decompress(bytes(idat))
    channels = {0: 1, 2: 3, 3: 1, 6: 4}[colortype]
    stride = width * channels
    out = np.zeros((height, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.int32)
    p = 0
    for y in range(height):
        ft = raw[p]
        p += 1
        line = np.frombuffer(raw[p:p + stride], dtype=np.uint8).astype(np.int32)
        p += stride
        if ft == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif ft == 2:
            line = (line + prev) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out[y] = line
        prev = line
    if colortype == 2:
        return out.reshape(height, width, 3)
    if colortype == 6:
        return out.reshape(height, width, 4)[:, :, :3]
    if colortype == 0:
        g = out.reshape(height, width)
        return np.stack([g, g, g], axis=-1)
    idx = out.reshape(height, width)
    return palette[idx]


def load_rgb(path):
    """Return (rgb uint8 HxWx3, loader_name). Raises on unreadable image."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"image not found: {path}")
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            return np.asarray(im, dtype=np.uint8), "Pillow"
    except ImportError:
        if path.suffix.lower() in (".png",):
            return _png_stdlib(path), "stdlib-png"
        raise ValueError("Pillow is required for non-PNG images (JPG)")