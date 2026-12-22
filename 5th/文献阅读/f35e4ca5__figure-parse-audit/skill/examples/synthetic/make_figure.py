#!/usr/bin/env python3
"""Write a synthetic bar-chart PNG. Not an official case."""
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    width, height = 360, 220
    pixels = bytearray(b"\xff" * (width * height * 3))

    def put(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            i = (y * width + x) * 3
            pixels[i : i + 3] = bytes(color)

    # axes
    for y in range(30, 190):
        put(40, y, (0, 0, 0))
    for x in range(40, 330):
        put(x, 190, (0, 0, 0))
    # bars
    for x in range(80, 130):
        for y in range(110, 190):
            put(x, y, (50, 50, 50))
    for x in range(170, 220):
        for y in range(70, 190):
            put(x, y, (90, 90, 90))
    for x in range(260, 310):
        for y in range(130, 190):
            put(x, y, (30, 30, 30))
    write_png(Path(args.out), width, height, bytes(pixels))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
