#!/usr/bin/env python3
"""Extra synthetic fixtures: prescription overreach and an author lock."""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _run(text: str, highlighted: bool = False) -> str:
    rpr = '<w:rPr><w:highlight w:val="yellow"/></w:rPr>' if highlighted else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def write_docx(path: Path, paragraphs: list[list[tuple[str, bool]]]) -> None:
    body = "".join("<w:p>" + "".join(_run(t, h) for t, h in runs) + "</w:p>" for runs in paragraphs)
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>'
    )
    types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc)


def build_prescription_docx(path: Path) -> None:
    write_docx(path, [
        [("本横断面调查发现，植被覆盖度与土壤有机碳呈正相关。", False)],
        [("因此，必须在全区立即全面推行禁牧政策并严格管控。", True)],
        [("本研究仅基于 12 个样点，不能推断因果关系。", True)],
    ])


def build_lock_docx(path: Path) -> None:
    write_docx(path, [
        [("作者范围：锁定 C01-1，该定义句保持原文，不得修改。", False)],
        [("本研究将暴露定义为连续佩戴记录仪满 7 天。", True)],
    ])
