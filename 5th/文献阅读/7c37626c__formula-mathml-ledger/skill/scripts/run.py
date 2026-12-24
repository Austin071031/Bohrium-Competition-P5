#!/usr/bin/env python3
"""Upstream formula ledger: keep MathML structure, source IDs, and locators.

Structural conversion is the product. TeX annotations are recorded beside
the structure and never silently overwrite it. Missing formula objects stay
missing. This skill does not invent a derivation or a numeric check.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

CANONICAL = (
    "formulas",
    "variable_table",
    "derivation_steps",
    "verification",
    "sources",
    "uncertainty",
    "status",
    "change_records",
)

GLYPH = {
    "∂": r"\partial", "∑": r"\sum", "∫": r"\int", "∏": r"\prod",
    "±": r"\pm", "×": r"\times", "·": r"\cdot", "−": "-", "–": "-",
    "≤": r"\leq", "≥": r"\geq", "≠": r"\neq", "≈": r"\approx",
    "∼": r"\sim", "∞": r"\infty", "→": r"\rightarrow", "′": r"^{\prime}",
    "∇": r"\nabla", "∈": r"\in", "⋅": r"\cdot", "…": r"\ldots",
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta",
    "ε": r"\varepsilon", "ϵ": r"\epsilon", "ζ": r"\zeta", "η": r"\eta",
    "θ": r"\theta", "ι": r"\iota", "κ": r"\kappa", "λ": r"\lambda",
    "μ": r"\mu", "ν": r"\nu", "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho",
    "σ": r"\sigma", "τ": r"\tau", "υ": r"\upsilon", "φ": r"\varphi",
    "ϕ": r"\phi", "χ": r"\chi", "ψ": r"\psi", "ω": r"\omega",
    "Γ": r"\Gamma", "Δ": r"\Delta", "Θ": r"\Theta", "Λ": r"\Lambda",
    "Ξ": r"\Xi", "Π": r"\Pi", "Σ": r"\Sigma", "Υ": r"\Upsilon",
    "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega",
}


def dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {"_raw": data}


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if tag else ""


def line_of(path: Path, token: str) -> int | None:
    if not token or not path.is_file():
        return None
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if token in line:
            return i
    return None


def loc(path: Path, token: str = "") -> str:
    n = line_of(path, token) if token else None
    return f"{path.name}:{n}" if n else path.name


def contract_keys(case: dict) -> list[str]:
    raw = case.get("output_contract")
    if isinstance(raw, list):
        keys = []
        for item in raw:
            if isinstance(item, str) and item.strip():
                keys.append(item.strip())
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("key")
                if name:
                    keys.append(str(name))
        return keys or list(CANONICAL)
    if isinstance(raw, dict):
        req = raw.get("required")
        if isinstance(req, list) and req:
            return [str(x) for x in req]
        return [str(k) for k in raw.keys()] or list(CANONICAL)
    return list(CANONICAL)


def looks_like_formula_markup(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    return "<math" in text or "<formula" in text or "MathML" in text or "source-id=" in text


def xml_files(root: Path) -> list[Path]:
    found: list[Path] = []
    names = (
        "source-formulas.xml",
        "publisher-source.xml",
        "source-formulas.txt",
        "publisher-source.txt",
    )
    for name in names:
        p = root / "artifacts" / name
        if p.is_file():
            found.append(p)
    search_roots = [root]
    if (root / "artifacts").is_dir():
        search_roots.append(root / "artifacts")
    for base in search_roots:
        found.extend(sorted(base.rglob("*.xml")))
        for path in sorted(base.rglob("*.txt")):
            if looks_like_formula_markup(path):
                found.append(path)
    out, seen = [], set()
    for p in found:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def escape_math(text: str) -> str:
    out = []
    for ch in text or "":
        if ch in GLYPH:
            out.append(GLYPH[ch])
        elif ch in r"#$%&_{}":
            out.append("\\" + ch)
        elif ch == "\\":
            out.append(r"\backslash")
        elif ch.isspace():
            if ch == " ":
                out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def join_tex(parts: list[str]) -> str:
    out = ""
    for part in parts:
        if out and part and re.search(r"\\[A-Za-z]+$", out) and part[0].isalpha():
            out += " "
        out += part
    return out


def brace(s: str) -> str:
    s = (s or "").strip()
    if not s:
        return "{}"
    if len(s) == 1:
        return "{" + s + "}"
    if s.startswith("{") and s.endswith("}"):
        return s
    return "{" + s + "}"


def to_latex(el: ET.Element) -> str:
    tag = local(el.tag).lower()
    kids = list(el)
    if tag in {"math", "mrow", "mstyle", "mpadded", "menclose", "mphantom", "mtd"}:
        return join_tex([to_latex(c) for c in kids])
    if tag == "semantics":
        return join_tex([to_latex(c) for c in kids if local(c.tag).lower() not in {"annotation", "annotation-xml"}])
    if tag in {"annotation", "annotation-xml"}:
        return ""
    if tag == "mspace":
        return " "
    if tag in {"mi", "mn", "mtext", "ms", "mo"}:
        return escape_math("".join(el.itertext()))
    if tag == "mfrac" and len(kids) >= 2:
        return r"\frac" + brace(to_latex(kids[0])) + brace(to_latex(kids[1]))
    if tag == "msqrt":
        return r"\sqrt" + brace(join_tex([to_latex(c) for c in kids]))
    if tag == "mroot" and len(kids) >= 2:
        return r"\sqrt[" + to_latex(kids[1]) + "]" + brace(to_latex(kids[0]))
    if tag == "msub" and len(kids) >= 2:
        return to_latex(kids[0]) + "_" + brace(to_latex(kids[1]))
    if tag == "msup" and len(kids) >= 2:
        return to_latex(kids[0]) + "^" + brace(to_latex(kids[1]))
    if tag == "msubsup" and len(kids) >= 3:
        return to_latex(kids[0]) + "_" + brace(to_latex(kids[1])) + "^" + brace(to_latex(kids[2]))
    if tag == "mfenced":
        open_d = escape_math(el.get("open", "("))
        close_d = escape_math(el.get("close", ")"))
        sep = (el.get("separators") or ",")[:1] or ","
        return open_d + sep.join(to_latex(c) for c in kids) + close_d
    if tag == "mtable":
        rows = []
        for row in kids:
            if local(row.tag).lower() != "mtr":
                continue
            cells = [to_latex(c) for c in row if local(c.tag).lower() == "mtd"]
            rows.append(" & ".join(cells))
        return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"
    if tag in {"munder", "mover", "munderover"} and kids:
        base = to_latex(kids[0])
        under = to_latex(kids[1]) if len(kids) > 1 else ""
        over = to_latex(kids[2]) if len(kids) > 2 else ""
        if tag == "mover":
            return r"\overset" + brace(under) + brace(base)
        if tag == "munder":
            return r"\underset" + brace(under) + brace(base)
        return r"\underset" + brace(under) + "{" + r"\overset" + brace(over) + brace(base) + "}"
    if kids:
        return join_tex([to_latex(c) for c in kids])
    return escape_math("".join(el.itertext()))


def annotation_tex(el: ET.Element) -> str | None:
    for node in el.iter():
        if local(node.tag).lower() != "annotation":
            continue
        enc = (node.get("encoding") or "").lower()
        if "tex" in enc or enc in {"latex", "application/x-tex"}:
            text = "".join(node.itertext()).strip()
            if text:
                return text
    return None


def identifiers(el: ET.Element) -> list[str]:
    found, seen = [], set()

    def add(sym: str) -> None:
        if sym and sym not in seen:
            seen.add(sym)
            found.append(sym)

    for node in el.iter():
        tag = local(node.tag).lower()
        if tag in {"msub", "msup", "msubsup"}:
            kids = list(node)
            if kids and local(kids[0].tag).lower() in {"mi", "mn", "msub", "msup"}:
                add(to_latex(node))
    for node in el.iter():
        if local(node.tag).lower() == "mi":
            add("".join(node.itertext()).strip())
    return found


def source_id(node: ET.Element) -> str:
    for key in ("source-id", "source_id", "id", "{http://www.w3.org/XML/1998/namespace}id"):
        if node.get(key):
            return node.get(key) or ""
    return ""


def first_math(node: ET.Element) -> ET.Element | None:
    if local(node.tag).lower() == "math":
        return node
    for child in node.iter():
        if local(child.tag).lower() == "math":
            return child
    return None


def parse_xml(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except Exception:
        return None


def extract_ledger(paths: list[Path]) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple] = set()
    ordered = sorted(paths, key=lambda p: (0 if p.name.startswith("source-formulas.") else 1, str(p)))
    for path in ordered:
        root = parse_xml(path)
        if root is None:
            continue
        wrappers = [
            n for n in root.iter()
            if local(n.tag).lower() in {"formula", "disp-formula", "inline-formula"}
        ]
        targets = wrappers or [n for n in root.iter() if local(n.tag).lower() == "math"]
        for node in targets:
            math_el = first_math(node)
            if math_el is None:
                continue
            sid = source_id(node) or source_id(math_el)
            blob = ET.tostring(math_el, encoding="unicode")[:240]
            key = (sid or blob, blob)
            if key in seen:
                continue
            seen.add(key)
            latex = re.sub(r" {2,}", " ", to_latex(math_el)).strip()
            ann = annotation_tex(math_el) or annotation_tex(node)
            rec = {
                "source_id": sid or None,
                "latex": latex or None,
                "structural_latex": latex or None,
                "annotation_tex": ann,
                "annotation_differs": bool(ann and latex and ann.replace(" ", "") != latex.replace(" ", "")),
                "identifiers": identifiers(math_el),
                "kind": local(node.tag).lower(),
                "evidence": loc(path, sid or "<math"),
                "file": path.name,
            }
            rows.append(rec)
    # Prefer source-formulas.xml when the same source_id appears twice.
    by_id: dict[str, dict] = {}
    kept: list[dict] = []
    for rec in rows:
        sid = rec.get("source_id")
        if not sid:
            kept.append(rec)
            continue
        prev = by_id.get(sid)
        if prev is None:
            by_id[sid] = rec
            kept.append(rec)
        elif not str(prev.get("file") or "").startswith("source-formulas.") and str(rec.get("file") or "").startswith("source-formulas."):
            kept[kept.index(prev)] = rec
            by_id[sid] = rec
    return kept


def xml_plain_text(paths: list[Path]) -> str:
    chunks = []
    for path in paths:
        root = parse_xml(path)
        if root is None:
            continue
        chunks.append(" ".join(t.strip() for t in root.itertext() if t and t.strip()))
    return "\n".join(chunks)


DEF_PAT = re.compile(
    r"(?:where\s+)?(?P<sym>[A-Za-z][A-Za-z0-9_]{0,12}|[α-ωΑ-Ω])\s+"
    r"(?:is|denotes|represents|stands for|为|表示|是)\s+(?P<defn>[^.;。；\n]{3,80})",
    re.I,
)


def variable_rows(formulas: list[dict], text: str, paths: list[Path]) -> list[dict]:
    symbols = []
    seen = set()
    for rec in formulas:
        for sym in rec.get("identifiers") or []:
            if sym not in seen:
                seen.add(sym)
                symbols.append(sym)
    defs = {}
    for m in DEF_PAT.finditer(text):
        defs[m.group("sym")] = m.group("defn").strip()
    rows = []
    for sym in symbols:
        bare = re.sub(r"[_^{}\\]", "", sym)
        definition = defs.get(sym) or defs.get(bare)
        if definition and re.match(r"not\b", definition, re.I):
            definition = None
        evidence = None
        if definition:
            for path in paths:
                n = line_of(path, definition[:24])
                if n:
                    evidence = f"{path.name}:{n}"
                    break
        rows.append({
            "symbol": sym,
            "definition": definition,
            "definition_kind": "original" if definition else "not_found",
            "unit": None,
            "evidence": evidence,
        })
    return rows


def read_pdf_text(root: Path) -> str:
    texts = []
    for pdf in sorted(root.rglob("*.pdf")):
        try:
            import shutil
            import subprocess
            exe = shutil.which("pdftotext")
            if not exe:
                continue
            proc = subprocess.run([exe, "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                texts.append(proc.stdout)
        except Exception:
            continue
    return "\n".join(texts)


def write_result(output: Path, payload: dict) -> None:
    dump(output / "result.json", payload)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()

    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case_path = Path(args.case)
    if not case_path.is_file():
        case_path = input_root / "case.json"
    case = load_json(case_path)
    case_id = case.get("case_id") or ""
    keys = contract_keys(case)

    if not case_path.is_file():
        payload = {
            "case_id": case_id,
            "status": "input_error",
            "status_reason": "case.json is missing",
            "formulas": [],
            "variable_table": [],
            "derivation_steps": [],
            "verification": {"attempted": False, "reason": "no input"},
            "sources": [],
            "uncertainty": ["case.json missing"],
            "change_records": [],
        }
        for key in keys:
            payload.setdefault(key, {"draft": True, "reason": "input_error"})
        write_result(output, payload)
        return 0

    paths = xml_files(input_root)
    formulas = extract_ledger(paths)
    text = xml_plain_text(paths)
    task = input_root / "task.md"
    if task.is_file():
        text += "\n" + task.read_text(encoding="utf-8", errors="replace")
    text += "\n" + read_pdf_text(input_root)
    variables = variable_rows(formulas, text, paths)

    missing = not formulas
    uncertainty = []
    if missing:
        uncertainty.append("No MathML formula objects were found. Formulas were not reverse-engineered.")
    for rec in formulas:
        if rec.get("annotation_differs"):
            uncertainty.append(
                f"{rec.get('source_id')}: TeX annotation differs from structural conversion; structure kept."
            )
        if not rec.get("latex"):
            uncertainty.append(f"{rec.get('source_id')}: structural conversion empty.")

    derivation = [{
        "step": 1,
        "text": "Derivation was not reconstructed from formula structure alone.",
        "status": "insufficient_evidence" if missing else "not_in_scope",
        "evidence": None,
    }]
    verification = {
        "attempted": False,
        "reason": "This ledger skill records structure only. Numeric substitution is out of scope.",
        "value": None,
    }
    status = "insufficient_evidence" if missing else ("partial" if uncertainty else "success")
    sources = [{"file": p.name, "role": "formula-xml"} for p in paths]
    if task.is_file():
        sources.append({"file": "task.md", "role": "task"})

    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "formula objects missing" if missing else "MathML structure ledger written",
        "formulas": formulas,
        "variable_table": variables,
        "derivation_steps": derivation,
        "verification": verification,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": [{"action": "ledger", "detail": f"{len(formulas)} formula rows"}],
        "limits": "Structure ledger only. No invented formulas, no zero-fill.",
    }
    for key in keys:
        if key not in payload:
            payload[key] = payload.get("formulas") if "formula" in key.lower() else {
                "draft": True,
                "computed": "mathml-ledger",
                "note": "contract key copied from available ledger fields",
            }
    dump(work / "ledger.json", {"formulas": formulas, "variables": variables})
    dump(output / "ledger.json", {"formulas": formulas, "variables": variables})
    write_result(output, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
