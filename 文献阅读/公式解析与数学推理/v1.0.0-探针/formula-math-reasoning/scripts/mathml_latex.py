"""Mechanical MathML → LaTeX. No scientific interpretation."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

# shortcut: common glyphs only; extend when a case uses rarer symbols.
SYMBOLS = {
    "∂": r"\partial",
    "∑": r"\sum",
    "∫": r"\int",
    "∏": r"\prod",
    "±": r"\pm",
    "∓": r"\mp",
    "×": r"\times",
    "·": r"\cdot",
    "∗": r"\ast",
    "−": "-",
    "–": "-",
    "—": "-",
    "≤": r"\leq",
    "≥": r"\geq",
    "≠": r"\neq",
    "≈": r"\approx",
    "∼": r"\sim",
    "≃": r"\simeq",
    "≡": r"\equiv",
    "∞": r"\infty",
    "∝": r"\propto",
    "→": r"\rightarrow",
    "←": r"\leftarrow",
    "↔": r"\leftrightarrow",
    "′": r"^{\prime}",
    "″": r"^{\prime\prime}",
    "ℏ": r"\hbar",
    "°": r"^{\circ}",
    "ℓ": r"\ell",
    "∇": r"\nabla",
    "∈": r"\in",
    "⋅": r"\cdot",
    "…": r"\ldots",
    "α": r"\alpha",
    "β": r"\beta",
    "γ": r"\gamma",
    "δ": r"\delta",
    "ε": r"\varepsilon",
    "ϵ": r"\epsilon",
    "ζ": r"\zeta",
    "η": r"\eta",
    "θ": r"\theta",
    "ϑ": r"\vartheta",
    "ι": r"\iota",
    "κ": r"\kappa",
    "λ": r"\lambda",
    "μ": r"\mu",
    "ν": r"\nu",
    "ξ": r"\xi",
    "π": r"\pi",
    "ρ": r"\rho",
    "σ": r"\sigma",
    "τ": r"\tau",
    "υ": r"\upsilon",
    "φ": r"\varphi",
    "ϕ": r"\phi",
    "χ": r"\chi",
    "ψ": r"\psi",
    "ω": r"\omega",
    "Α": r"\mathrm{A}",
    "Β": r"\mathrm{B}",
    "Γ": r"\Gamma",
    "Δ": r"\Delta",
    "Ε": r"\mathrm{E}",
    "Ζ": r"\mathrm{Z}",
    "Η": r"\mathrm{H}",
    "Θ": r"\Theta",
    "Ι": r"\mathrm{I}",
    "Κ": r"\mathrm{K}",
    "Λ": r"\Lambda",
    "Μ": r"\mathrm{M}",
    "Ν": r"\mathrm{N}",
    "Ξ": r"\Xi",
    "Π": r"\Pi",
    "Ρ": r"\mathrm{P}",
    "Σ": r"\Sigma",
    "Τ": r"\mathrm{T}",
    "Υ": r"\Upsilon",
    "Φ": r"\Phi",
    "Χ": r"\mathrm{X}",
    "Ψ": r"\Psi",
    "Ω": r"\Omega",
}


def local_tag(tag: str) -> str:
    if tag is None:
        return ""
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def children(el: ET.Element) -> list[ET.Element]:
    return list(el)


def escape_text(text: str) -> str:
    if not text:
        return ""
    out = []
    for ch in text:
        if ch in SYMBOLS:
            out.append(SYMBOLS[ch])
        elif ch in r"#$%&_{}":
            out.append("\\" + ch)
        elif ch == "\\":
            out.append(r"\backslash")
        elif ch == "~":
            out.append(r"\sim")
        elif ch.isspace():
            if ch == " ":
                out.append(" ")
            # skip newlines inside math
        else:
            out.append(ch)
    return "".join(out)


def join_tex(parts: list[str]) -> str:
    out = ""
    for part in parts:
        if out and part and re.search(r'\\[A-Za-z]+$', out) and part[0].isalpha():
            out += " "
        out += part
    return out


def wrap_braces(s: str) -> str:
    s = s.strip()
    if not s:
        return "{}"
    if len(s) == 1 or (s.startswith("{") and s.endswith("}")):
        return s if s.startswith("{") else f"{{{s}}}"
    return f"{{{s}}}"


def node_to_latex(el: ET.Element) -> str:
    tag = local_tag(el.tag).lower()
    if tag in {"math", "mrow", "mstyle", "semantics", "none"}:
        parts = []
        if tag != "semantics":
            parts.append(join_tex([node_to_latex(c) for c in children(el)]))
        else:
            # structural children only; annotation is captured separately
            for c in children(el):
                ct = local_tag(c.tag).lower()
                if ct in {"annotation", "annotation-xml"}:
                    continue
                parts.append(node_to_latex(c))
        return "".join(parts)
    if tag == "mspace":
        return " "
    if tag in {"mi", "mn", "mtext", "ms"}:
        raw = "".join(el.itertext())
        return escape_text(raw)
    if tag == "mo":
        raw = "".join(el.itertext())
        return escape_text(raw)
    if tag == "mfrac":
        kids = children(el)
        num = node_to_latex(kids[0]) if len(kids) > 0 else ""
        den = node_to_latex(kids[1]) if len(kids) > 1 else ""
        return rf"\frac{wrap_braces(num)}{wrap_braces(den)}"
    if tag == "msqrt":
        inner = join_tex([node_to_latex(c) for c in children(el)])
        return rf"\sqrt{wrap_braces(inner)}"
    if tag == "mroot":
        kids = children(el)
        base = node_to_latex(kids[0]) if kids else ""
        idx = node_to_latex(kids[1]) if len(kids) > 1 else ""
        return rf"\sqrt[{idx}]{wrap_braces(base)}"
    if tag == "msub":
        kids = children(el)
        base = node_to_latex(kids[0]) if kids else ""
        sub = node_to_latex(kids[1]) if len(kids) > 1 else ""
        return f"{base}_{wrap_braces(sub)}"
    if tag == "msup":
        kids = children(el)
        base = node_to_latex(kids[0]) if kids else ""
        sup = node_to_latex(kids[1]) if len(kids) > 1 else ""
        return f"{base}^{wrap_braces(sup)}"
    if tag == "msubsup":
        kids = children(el)
        base = node_to_latex(kids[0]) if kids else ""
        sub = node_to_latex(kids[1]) if len(kids) > 1 else ""
        sup = node_to_latex(kids[2]) if len(kids) > 2 else ""
        return f"{base}_{wrap_braces(sub)}^{wrap_braces(sup)}"
    if tag in {"munder", "munderover", "mover"}:
        kids = children(el)
        base = node_to_latex(kids[0]) if kids else ""
        under = node_to_latex(kids[1]) if len(kids) > 1 else ""
        over = node_to_latex(kids[2]) if len(kids) > 2 else ""
        if tag == "mover":
            return rf"\overset{wrap_braces(under)}{wrap_braces(base)}"
        if tag == "munder":
            return rf"\underset{wrap_braces(under)}{wrap_braces(base)}"
        return rf"\underset{wrap_braces(under)}{{\overset{wrap_braces(over)}{wrap_braces(base)}}}"
    if tag == "mfenced":
        open_d = el.get("open", "(")
        close_d = el.get("close", ")")
        sep = el.get("separators", ",")
        bits = [node_to_latex(c) for c in children(el)]
        mid = (sep[0] if sep else ",").join(bits)
        return f"{escape_text(open_d)}{mid}{escape_text(close_d)}"
    if tag == "mtable":
        rows = []
        for row in children(el):
            if local_tag(row.tag).lower() != "mtr":
                continue
            cells = [node_to_latex(c) for c in children(row) if local_tag(c.tag).lower() in {"mtd", "mtr"} or True]
            # only mtd
            cells = [node_to_latex(c) for c in children(row) if local_tag(c.tag).lower() == "mtd"]
            rows.append(" & ".join(cells))
        return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"
    if tag == "mtd":
        return join_tex([node_to_latex(c) for c in children(el)])
    if tag in {"annotation", "annotation-xml"}:
        return ""
    if tag in {"mpadded", "menclose", "mphantom"}:
        return join_tex([node_to_latex(c) for c in children(el)])
    # unknown wrapper: still walk children; do not drop terms
    if children(el):
        return join_tex([node_to_latex(c) for c in children(el)])
    return escape_text("".join(el.itertext()))


def annotation_tex(el: ET.Element) -> str | None:
    for node in el.iter():
        if local_tag(node.tag).lower() != "annotation":
            continue
        enc = (node.get("encoding") or "").lower()
        if "tex" in enc or enc in {"application/x-tex", "latex"}:
            text = "".join(node.itertext()).strip()
            if text:
                return text
    return None


def math_to_latex(el: ET.Element) -> tuple[str, str | None]:
    structural = node_to_latex(el)
    structural = re.sub(r" {2,}", " ", structural).strip()
    return structural, annotation_tex(el)


def _symbol_latex(el: ET.Element) -> str:
    return node_to_latex(el).strip()


def collect_identifiers(el: ET.Element) -> list[str]:
    """Composite symbols first (C_{V}), then remaining bare mi tokens."""
    found: list[str] = []
    seen: set[str] = set()

    def add(sym: str) -> None:
        if not sym or sym in seen:
            return
        seen.add(sym)
        found.append(sym)

    for node in el.iter():
        tag = local_tag(node.tag).lower()
        if tag not in {"msub", "msup", "msubsup"}:
            continue
        kids = children(node)
        if not kids:
            continue
        base_tag = local_tag(kids[0].tag).lower()
        # only simple decorated identifiers, not a subscripted fraction
        if base_tag not in {"mi", "mn", "msub", "msup"}:
            continue
        add(_symbol_latex(node))
    for node in el.iter():
        if local_tag(node.tag).lower() != "mi":
            continue
        add("".join(node.itertext()).strip())
    return found


def _selfcheck() -> None:
    xml = """
    <math xmlns="http://www.w3.org/1998/Math/MathML">
      <msub><mi>C</mi><mi>V</mi></msub>
      <mo>=</mo>
      <msub>
        <mrow>
          <mo>(</mo>
          <mfrac>
            <mrow><mo>&#8706;</mo><mi>U</mi></mrow>
            <mrow><mo>&#8706;</mo><mi>T</mi></mrow>
          </mfrac>
          <mo>)</mo>
        </mrow>
        <mi>V</mi>
      </msub>
    </math>
    """
    el = ET.fromstring(xml)
    latex, _ann = math_to_latex(el)
    assert r"C_{V}" in latex, latex
    assert r"\frac" in latex, latex
    assert r"\partial" in latex, latex
    assert r"\partial U" in latex, latex
    ids = collect_identifiers(el)
    assert "C" in ids and "U" in ids and "T" in ids and "V" in ids, ids


if __name__ == "__main__":
    _selfcheck()
    print("mathml_latex selfcheck ok")
