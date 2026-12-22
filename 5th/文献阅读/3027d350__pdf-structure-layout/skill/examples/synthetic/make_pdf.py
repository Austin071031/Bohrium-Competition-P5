#!/usr/bin/env python3
"""Write a SYNTHETIC single-column PDF with sections, a table, and a formula."""
from __future__ import annotations

import argparse
from pathlib import Path


def escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def page_stream(lines: list[tuple[float, float, str, int]]) -> bytes:
    chunks = [f"BT /F1 {size} Tf {x:.1f} {y:.1f} Td ({escape(text)}) Tj ET" for x, y, text, size in lines]
    return ("\n".join(chunks) + "\n").encode("latin-1")


def build_pdf(pages: list[bytes]) -> bytes:
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{3 + i * 2} 0 R" for i in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_id = 3 + len(pages) * 2
    for i, stream in enumerate(pages):
        page_id = 3 + i * 2
        content_id = page_id + 1
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
            ).encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{index} 0 obj\n".encode())
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    page = page_stream(
        [
            (72, 740, "Synthetic Structure Paper", 16),
            (72, 710, "Abstract", 13),
            (72, 692, "This synthetic note records a table and one numbered formula.", 11),
            (72, 660, "1 Introduction", 13),
            (72, 642, "Section text stays under the numbered heading.", 11),
            (72, 610, "2 Results", 13),
            (72, 588, "Condition", 11),
            (200, 588, "n", 11),
            (280, 588, "Mean", 11),
            (72, 572, "Control", 11),
            (200, 572, "12", 11),
            (280, 572, "3.40", 11),
            (72, 556, "Treatment", 11),
            (200, 556, "12", 11),
            (280, 556, "5.10", 11),
            (72, 524, "E = m c^2     (1)", 11),
            (72, 492, "References", 13),
            (72, 474, "Example A. Synthetic source. 2026.", 11),
        ]
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build_pdf([page]))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
