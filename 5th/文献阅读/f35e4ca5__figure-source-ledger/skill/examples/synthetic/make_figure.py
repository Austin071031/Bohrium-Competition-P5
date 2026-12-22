#!/usr/bin/env python3
"""Write a synthetic schematic PNG with the stdlib. Not an official case."""
from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, width: int, height: int, rgb: bytes) -> None:
    raw = b"".join(b"\x00" + rgb[y * width * 3 : (y + 1) * width * 3] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    width, height = 360, 220
    pixels = bytearray(width * height * 3)
    for i in range(0, len(pixels), 3):
        pixels[i : i + 3] = b"\xff\xff\xff"

    def put(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            pixels[idx : idx + 3] = bytes(color)

    def rect(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        for x in range(x0, x1):
            put(x, y0, color)
            put(x, y1 - 1, color)
        for y in range(y0, y1):
            put(x0, y, color)
            put(x1 - 1, y, color)

    rect(16, 16, 344, 204, (0, 0, 0))
    rect(40, 50, 160, 170, (90, 90, 90))
    for t in range(80):
        put(180 + t, 160 - t, (0, 0, 0))
        put(260 + t, 80 + t, (0, 0, 0))
    write_png(Path(args.out), width, height, bytes(pixels))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
