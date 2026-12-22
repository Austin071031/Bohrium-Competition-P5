#!/usr/bin/env python3
"""Write a SYNTHETIC two-column PDF used only as a local example."""
from __future__ import annotations

import argparse
from pathlib import Path


def escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def page_stream(lines: list[tuple[float, float, str, int]]) -> bytes:
    chunks = []
    for x, y, text, size in lines:
        chunks.append(f"BT /F1 {size} Tf {x:.1f} {y:.1f} Td ({escape(text)}) Tj ET")
    return ("\n".join(chunks) + "\n").encode("latin-1")


def build_pdf(pages: list[bytes]) -> bytes:
    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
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
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


def synthetic_pages() -> list[bytes]:
    page1 = page_stream(
        [
            (72, 760, "SYNTHETIC-HEADER Journal of Fake Parsing", 9),
            (72, 730, "Two Column Reading Order Example", 14),
            (72, 690, "LEFTCOL alpha paragraph starts here.", 11),
            (72, 674, "LEFTCOL continues without joining the right.", 11),
            (72, 658, "LEFTCOL third line stays in column one.", 11),
            (330, 690, "RIGHTCOL beta paragraph starts here.", 11),
            (330, 674, "RIGHTCOL continues as a separate stream.", 11),
            (330, 658, "RIGHTCOL third line stays in column two.", 11),
            (72, 36, "SYNTHETIC-FOOTER page 1", 9),
        ]
    )
    page2 = page_stream(
        [
            (72, 760, "SYNTHETIC-HEADER Journal of Fake Parsing", 9),
            (72, 700, "LEFTCOL page two still left.", 11),
            (330, 700, "RIGHTCOL page two still right.", 11),
            (72, 36, "SYNTHETIC-FOOTER page 2", 9),
        ]
    )
    return [page1, page2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build_pdf(synthetic_pages()))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
