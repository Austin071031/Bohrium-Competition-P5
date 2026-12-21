#!/usr/bin/env python3
"""Build the synthetic Word example for sentence-function-review.

This is a synthetic example, not C01-C03 and not P01.
"""
from __future__ import annotations

import argparse
import shutil
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def run(text: str, highlighted: bool = False) -> str:
    rpr = '<w:rPr><w:highlight w:val="yellow"/></w:rPr>' if highlighted else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def para(runs: list[tuple[str, bool]], comment_id: str = "") -> str:
    inner = []
    if comment_id:
        inner.append(f'<w:commentRangeStart w:id="{comment_id}"/>')
    inner.extend(run(text, hl) for text, hl in runs)
    if comment_id:
        inner.append(f'<w:commentRangeEnd w:id="{comment_id}"/>')
        inner.append(f'<w:r><w:commentReference w:id="{comment_id}"/></w:r>')
    return "<w:p>" + "".join(inner) + "</w:p>"


def build_docx(path: Path) -> None:
    paragraphs = [
        para([("值得注意的是，", True), ("该合成队列的随访完成率为 82%。", False)]),
        para([
            ("本研究将干预定义为至少连续 7 天的睡眠限制。", True),
            ("该定义仅适用于成年受试者。", True),
        ]),
        para([("这一发现具有重要意义。", True)]),
        para([("检测依次按采样、离心、上清分装三步进行。", True)]),
        para([("由于样本量有限，结论尚需外推验证。", True)]),
        para([
            ("干预组得分较高，提示可能改善睡眠质量。", False),
            ("但该差异未达到统计学显著性。", True),
        ]),
        para([("与常规护理组相比，干预组平均评分高 0.8 分。", True)]),
        para(
            [
                ("主要结局指标包括", False),
                ("其一，", True),
                ("主观睡眠质量；", False),
                ("其二，", True),
                ("入睡潜伏期；", False),
                ("其三，", True),
                ("觉醒次数。", False),
            ],
            comment_id="1",
        ),
        para([("本段为未编号的讨论性上下文，不构成候选。", False)]),
    ]
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body>{"".join(paragraphs)}</w:body></w:document>'
    )
    comments = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:comments xmlns:w="{W}">'
        '<w:comment w:id="1" w:author="synthetic">同一自然段内所有序数作为一个候选，输出一次。</w:comment>'
        "</w:comments>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/comments.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
        "</Types>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" '
        'Target="comments.xml"/></Relationships>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/comments.xml", comments)


def materialize(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    build_docx(out_dir / "synthetic_case.docx")
    for name in ("input.json", "task.md"):
        src = HERE / name
        if src.is_file():
            shutil.copy(src, out_dir / name)
    return out_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build synthetic example files")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    out = args.out or Path(tempfile.mkdtemp(prefix="sentence-review-example-"))
    materialize(out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
