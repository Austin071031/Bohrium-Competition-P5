#!/usr/bin/env python3
"""Extra synthetic docx fixtures for the v2 selftest.

Synthetic only: not C01-C03, not P01. Builds small OOXML documents that exercise
prescription overreach, sociology-style ethics/theory/method cues, causal overreach,
and section headings for context-window checks.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _run(text: str, highlighted: bool = False, bold: bool = False) -> str:
    rpr = ""
    if highlighted or bold:
        parts = []
        if bold:
            parts.append("<w:b/>")
        if highlighted:
            parts.append('<w:highlight w:val="yellow"/>')
        rpr = "<w:rPr>" + "".join(parts) + "</w:rPr>"
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _para(runs: list[tuple[str, bool]], style: str = "") -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return "<w:p>" + ppr + "".join(_run(t, h) for t, h in runs) + "</w:p>"


def _docx(path: Path, paragraphs: list) -> None:
    body = []
    for item in paragraphs:
        if isinstance(item, tuple) and item and item[0] == "__style__":
            body.append(_para(item[1], item[2]))
        else:
            body.append(_para(item))
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body>{"".join(body)}</w:body></w:document>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>'
    )
    ct = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc)


def build_prescription_docx(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _docx(
        path,
        [
            [("本横断面调查发现，植被覆盖度与土壤有机碳呈正相关。", False)],
            [("因此，必须在全区立即全面推行禁牧政策并严格管控。", True)],
            [("本研究仅基于 12 个样点，不能推断因果关系。", True)],
        ],
    )


def build_sociology_docx(path: Path) -> None:
    """Synthetic sociology proposal fixture with headings, ethics, theory and methods."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _docx(
        path,
        [
            ("__style__", [("一、研究命题", False)], "Heading1"),
            [("本研究的核心命题是：社区参与能否提升基层治理效能。", True)],
            ("__style__", [("二、伦理边界", False)], "Heading1"),
            [("本研究经伦理委员会审查并取得知情同意，访谈资料匿名化处理。", True)],
            [("研究者应恪守价值中立，不编造或篡改资料。", True)],
            ("__style__", [("三、理论框架", False)], "Heading1"),
            [("分析基于社会资本理论框架，以信任与互惠规范作为核心分析概念。", True)],
            ("__style__", [("四、方法与步骤", False)], "Heading1"),
            [("研究采用参与观察与半结构化访谈，第一步为开放编码，第二步为轴心编码。", True)],
            [("抽样遵循最大差异抽样标准，直至信息饱和。", True)],
            [("值得注意的是，该调查直接导致了地方治理模式的全面变革。", True)],
            [("这项研究必将为基层治理现代化注入新动能。", True)],
            [
                ("研究内容分三个相互衔接的部分：", False),
                ("第一，", True), ("机制分析；", False),
                ("第二，", True), ("比较案例；", False),
                ("第三，", True), ("政策建议。", False),
            ],
            [("上述发现具有重要意义。", True)],
        ],
    )


def build_locked_docx(path: Path) -> None:
    """Synthetic fixture with an author-locked paragraph."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _docx(
        path,
        [
            [("值得注意的是，该锁定段落属于作者只读范围。", True)],
            [("此外，该段落可编辑并包含可清理包装。", True)],
        ],
    )


def build_scope_notes_docx(path: Path) -> None:
    """Synthetic fixture where the author's scope note lives in the Word body."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _docx(
        path,
        [
            [("作者编辑范围：C03-1 所在段落锁定为只读；其余段落可编辑。", False)],
            [("值得注意的是，该段属于锁定段落。", True)],
            [("首先，", True), ("本研究覆盖三个县域。", False)],
        ],
    )
