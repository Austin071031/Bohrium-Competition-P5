#!/usr/bin/env python3
"""Write a SYNTHETIC PDF that needs column order, a table, a formula, and audit."""
from __future__ import annotations

import argparse
from pathlib import Path


def escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def page_stream(lines: list[tuple[float, float, str, int]]) -> bytes:
    chunks = [f"BT /F1 {size} Tf {x:.1f} {y:.1f} Td ({escape(text)}) Tj ET" for x, y, text, size in lines]
    return ("\n".join(chunks) + "\n").encode("latin-1")


def build_pdf(stream: bytes) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{index} 0 obj\n".encode())
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    stream = page_stream(
        [
            (72, 760, "SYNTHETIC-HEADER Audit Example", 9),
            (72, 730, "1 Introduction", 13),
            (72, 700, "LEFTCOL audited sentence stays left.", 11),
            (330, 700, "RIGHTCOL audited sentence stays right.", 11),
            (72, 660, "2 Results", 13),
            (72, 636, "Condition", 11),
            (200, 636, "n", 11),
            (280, 636, "Mean", 11),
            (72, 620, "Control", 11),
            (200, 620, "12", 11),
            (280, 620, "3.40", 11),
            (72, 604, "Treatment", 11),
            (200, 604, "12", 11),
            (280, 604, "5.10", 11),
            (72, 572, "E = m c^2 (1)", 11),
            (72, 36, "SYNTHETIC-FOOTER page 1", 9),
        ]
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build_pdf(stream))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
