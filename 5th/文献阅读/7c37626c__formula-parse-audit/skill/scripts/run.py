#!/usr/bin/env python3
"""Integrated formula parse: structure ledger first, then source gates.

MathML structure is recorded with source IDs. Definitions, derivation
quotes, and numeric checks must survive a source audit. Missing objects
stay missing.
"""
from __future__ import annotations

import argparse
import ast
import json
import operator
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

FIELDS = (
    "formulas", "variable_table", "derivation_steps", "verification",
    "sources", "uncertainty", "status", "change_records",
)
BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow,
}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
GLYPHS = {
    "∂": r"\partial", "∑": r"\sum", "∫": r"\int", "−": "-", "×": r"\times",
    "·": r"\cdot", "≤": r"\leq", "≥": r"\geq", "α": r"\alpha", "β": r"\beta",
    "γ": r"\gamma", "μ": r"\mu", "λ": r"\lambda", "σ": r"\sigma", "π": r"\pi",
    "ω": r"\omega", "θ": r"\theta", "Δ": r"\Delta",
}


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_case(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}


def local_name(tag: str) -> str:
    return (tag or "").rsplit("}", 1)[-1].lower()


def lineno(path: Path, token: str) -> int | None:
    if not token or not path.is_file():
        return None
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if token in line:
            return i
    return None


def evidence_of(path: Path, token: str) -> str:
    n = lineno(path, token)
    return f"{path.name}:{n}" if n else path.name


def contract_fields(case: dict) -> list[str]:
    raw = case.get("output_contract")
    if isinstance(raw, list):
        names = []
        for item in raw:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict):
                key = item.get("name") or item.get("field") or item.get("key")
                if key:
                    names.append(str(key))
        return names or list(FIELDS)
    if isinstance(raw, dict):
        req = raw.get("required")
        if isinstance(req, list) and req:
            return [str(x) for x in req]
        return [str(k) for k in raw]
    return list(FIELDS)


def list_xml(root: Path) -> list[Path]:
    found = []
    if (root / "artifacts").is_dir():
        found.extend(sorted((root / "artifacts").rglob("*.xml")))
    found.extend(sorted(root.glob("*.xml")))
    out, seen = [], set()
    for path in found:
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            out.append(path)
    return out


def encode_text(text: str) -> str:
    buf = []
    for ch in text or "":
        buf.append(GLYPHS.get(ch, ch))
    return "".join(buf)


def braced(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("{") and text.endswith("}"):
        return text
    return "{" + text + "}"


def concat(parts: list[str]) -> str:
    out = ""
    for part in parts:
        if out and part and re.search(r"\\[A-Za-z]+$", out) and part[0].isalpha():
            out += " "
        out += part
    return out


def render(el: ET.Element) -> str:
    name = local_name(el.tag)
    kids = list(el)
    if name in {"math", "mrow", "mstyle", "mtd", "mpadded", "menclose"}:
        return concat([render(c) for c in kids])
    if name == "semantics":
        return concat([render(c) for c in kids if local_name(c.tag) not in {"annotation", "annotation-xml"}])
    if name in {"annotation", "annotation-xml"}:
        return ""
    if name in {"mi", "mn", "mo", "mtext", "ms"}:
        return encode_text("".join(el.itertext()))
    if name == "mfrac" and len(kids) >= 2:
        return r"\frac" + braced(render(kids[0])) + braced(render(kids[1]))
    if name == "msqrt":
        return r"\sqrt" + braced(concat([render(c) for c in kids]))
    if name == "mroot" and len(kids) >= 2:
        return r"\sqrt[" + render(kids[1]) + "]" + braced(render(kids[0]))
    if name == "msub" and len(kids) >= 2:
        return render(kids[0]) + "_" + braced(render(kids[1]))
    if name == "msup" and len(kids) >= 2:
        return render(kids[0]) + "^" + braced(render(kids[1]))
    if name == "msubsup" and len(kids) >= 3:
        return render(kids[0]) + "_" + braced(render(kids[1])) + "^" + braced(render(kids[2]))
    if name == "mfenced":
        sep = (el.get("separators") or ",")[:1] or ","
        return encode_text(el.get("open", "(")) + sep.join(render(c) for c in kids) + encode_text(el.get("close", ")"))
    if name == "mtable":
        rows = []
        for row in kids:
            if local_name(row.tag) != "mtr":
                continue
            rows.append(" & ".join(render(c) for c in row if local_name(c.tag) == "mtd"))
        return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"
    if kids:
        return concat([render(c) for c in kids])
    return encode_text("".join(el.itertext()))


def tex_annotation(el: ET.Element) -> str | None:
    for node in el.iter():
        if local_name(node.tag) != "annotation":
            continue
        enc = (node.get("encoding") or "").lower()
        if "tex" in enc or enc in {"latex", "application/x-tex"}:
            text = "".join(node.itertext()).strip()
            if text:
                return text
    return None


def symbol_list(el: ET.Element) -> list[str]:
    found, seen = [], set()
    for node in el.iter():
        if local_name(node.tag) in {"msub", "msup", "msubsup"}:
            kids = list(node)
            if kids and local_name(kids[0].tag) in {"mi", "mn"}:
                token = render(node)
                if token not in seen:
                    seen.add(token)
                    found.append(token)
    for node in el.iter():
        if local_name(node.tag) == "mi":
            token = "".join(node.itertext()).strip()
            if token and token not in seen:
                seen.add(token)
                found.append(token)
    return found


def node_id(el: ET.Element) -> str:
    for key in ("source-id", "source_id", "id"):
        if el.get(key):
            return el.get(key) or ""
    return ""


def parse_tree(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except Exception:
        return None


def build_ledger(paths: list[Path]) -> list[dict]:
    rows = []
    seen_ids = set()
    ordered = sorted(paths, key=lambda p: (0 if p.name == "source-formulas.xml" else 1, p.name))
    for path in ordered:
        tree = parse_tree(path)
        if tree is None:
            continue
        wrappers = [n for n in tree.iter() if local_name(n.tag) in {"formula", "disp-formula", "inline-formula"}]
        targets = wrappers or [n for n in tree.iter() if local_name(n.tag) == "math"]
        for node in targets:
            math = node if local_name(node.tag) == "math" else next((c for c in node.iter() if local_name(c.tag) == "math"), None)
            if math is None:
                continue
            sid = node_id(node) or node_id(math)
            if sid and sid in seen_ids:
                continue
            if sid:
                seen_ids.add(sid)
            latex = re.sub(r" {2,}", " ", render(math)).strip()
            ann = tex_annotation(math) or tex_annotation(node)
            rows.append({
                "source_id": sid or None,
                "latex": latex,
                "structural_latex": latex,
                "annotation_tex": ann,
                "annotation_differs": bool(ann and latex and ann.replace(" ", "") != latex.replace(" ", "")),
                "identifiers": symbol_list(math),
                "evidence": evidence_of(path, sid or "<math"),
                "file": path.name,
            })
    return rows


def source_spans(root: Path, xmls: list[Path]) -> list[tuple[Path, str]]:
    spans = []
    for path in xmls:
        tree = parse_tree(path)
        if tree is None:
            continue
        spans.append((path, "\n".join(t.strip() for t in tree.itertext() if t and t.strip())))
    for path in [root / "task.md", *sorted(root.rglob("*.md")), *sorted(root.rglob("*.txt"))]:
        if path.is_file():
            spans.append((path, path.read_text(encoding="utf-8", errors="replace")))
    # unique paths, keep first
    out, seen = [], set()
    for path, text in spans:
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            out.append((path, text))
    return out


DEF = re.compile(
    r"\b(?P<sym>[A-Za-z][A-Za-z0-9]{0,8})\b\s+(?:is|denotes|represents|为|表示)\s+(?P<defn>[^.;。；\n]{3,90})",
    re.I,
)
DERIV = re.compile(r"[^.\n]*(?:substitut|therefore|hence|assuming|from Eq|we obtain|代入|因此|假设)[^.\n]*[.\n]?", re.I)
ASSIGN = re.compile(r"\b([A-Za-z])\s*=\s*([-+]?\d+(?:\.\d+)?)\b")
WHEN = re.compile(
    r"(?:when|if|当)\s+(.+?)(?:,|，)\s*(?:the source states\s+)?([A-Za-z])\s*=\s*([-+]?\d+(?:\.\d+)?)",
    re.I,
)


def locate_quote(spans: list[tuple[Path, str]], quote: str) -> str | None:
    for path, text in spans:
        if quote and quote in text:
            return evidence_of(path, quote[:36])
    return None


def audit_variables(formulas: list[dict], spans: list[tuple[Path, str]]) -> tuple[list[dict], list[dict]]:
    text = "\n".join(t for _, t in spans)
    defs = {m.group("sym"): (m.group("defn").strip(), m.group(0)) for m in DEF.finditer(text)}
    symbols = []
    for rec in formulas:
        for tok in rec.get("identifiers") or []:
            bare = re.sub(r"[_^{}\\]", "", tok)
            for cand in (tok, bare):
                if cand and cand not in symbols and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", cand or ""):
                    symbols.append(cand)
            if tok not in symbols:
                symbols.append(tok)
    rows, rejected = [], []
    seen = set()
    for sym in symbols:
        if sym in seen:
            continue
        seen.add(sym)
        hit = defs.get(sym)
        if not hit or re.match(r"not\b", hit[0], re.I):
            if hit and re.match(r"not\b", hit[0], re.I):
                rejected.append({"symbol": sym, "reason": "negated", "quote": hit[1]})
            rows.append({
                "symbol": sym, "definition": None, "definition_kind": "not_found",
                "unit": None, "evidence": None, "gate": "hold",
            })
            continue
        defn, quote = hit
        loc = locate_quote(spans, quote)
        if not loc:
            rejected.append({"symbol": sym, "reason": "quote missing", "quote": quote})
            rows.append({
                "symbol": sym, "definition": None, "definition_kind": "not_found",
                "unit": None, "evidence": None, "gate": "reject",
            })
            continue
        unit = None
        um = re.search(r"\bin\s+(kg|m/s|J|K|Pa|mol)\b", defn)
        if um:
            unit = um.group(1)
        rows.append({
            "symbol": sym, "definition": defn, "definition_kind": "original",
            "unit": unit, "evidence": loc, "quote": quote, "gate": "admit",
        })
    return rows, rejected


def audit_derivation(spans: list[tuple[Path, str]], missing: bool) -> list[dict]:
    if missing:
        return [{
            "step": 1,
            "text": "Formula objects are missing; derivation is not reconstructed.",
            "status": "insufficient_evidence",
            "assumptions": [],
            "evidence": None,
        }]
    text = "\n".join(t for _, t in spans)
    steps = []
    for i, match in enumerate(DERIV.finditer(text), 1):
        sent = match.group(0).strip()
        loc = locate_quote(spans, sent[:36])
        if not loc:
            continue
        steps.append({
            "step": i,
            "text": sent,
            "status": "quoted",
            "assumptions": [sent] if re.search(r"assum", sent, re.I) else [],
            "evidence": loc,
        })
    return steps or [{
        "step": 1,
        "text": "No derivation sentence was found in the source.",
        "status": "insufficient_evidence",
        "assumptions": [],
        "evidence": None,
    }]


def to_arith(latex: str) -> str | None:
    s = (latex or "").replace(" ", "")
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", s)
    s = s.replace("{", "").replace("}", "").replace("^", "**")
    if "=" in s:
        s = s.split("=", 1)[1]
    s = re.sub(r"\\[A-Za-z]+", "", s)
    if not s or not re.fullmatch(r"[0-9A-Za-z+\-*/().]+", s):
        return None
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"(\d)([A-Za-z(])", r"\1*\2", s)
        s = re.sub(r"([A-Za-z)])(\d)", r"\1*\2", s)
        s = re.sub(r"([A-Za-z)])([A-Za-z(])", r"\1*\2", s)
    return s


def eval_arith(expr: str, env: dict[str, float]) -> float:
    tree = ast.parse(expr, mode="eval")

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            return float(env[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in BINOPS:
            return BINOPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            return UNARY[type(node.op)](walk(node.operand))
        raise ValueError("unsupported")

    return walk(tree)


def audit_numeric(formulas: list[dict], spans: list[tuple[Path, str]], missing: bool) -> dict:
    if missing:
        return {"attempted": False, "reason": "missing formula objects; no zero fill", "computed": None, "match": None}
    text = "\n".join(t for _, t in spans)
    when = WHEN.search(text)
    assigns = {m.group(1): float(m.group(2)) for m in ASSIGN.finditer(text)}
    stated_sym = stated_val = None
    if when:
        for m in ASSIGN.finditer(when.group(1)):
            assigns[m.group(1)] = float(m.group(2))
        stated_sym, stated_val = when.group(2), float(when.group(3))
    target = None
    for rec in formulas:
        latex = rec.get("latex") or ""
        if stated_sym and latex.startswith(stated_sym):
            target = rec
            break
        if target is None and "=" in latex:
            target = rec
    if not target or stated_val is None:
        return {"attempted": False, "reason": "source lacks closed form or numbers", "computed": None, "stated": stated_val, "match": None}
    expr = to_arith(target.get("latex") or "")
    env = {k: v for k, v in assigns.items() if k != stated_sym}
    if not expr:
        return {"attempted": False, "reason": "formula is not closed arithmetic", "computed": None, "stated": stated_val, "match": None}
    try:
        computed = eval_arith(expr, env)
    except Exception as exc:
        return {"attempted": True, "reason": str(exc), "computed": None, "stated": stated_val, "match": False, "expr": expr}
    match = abs(computed - stated_val) <= 1e-9 * max(1.0, abs(stated_val))
    return {
        "attempted": True, "expr": expr, "assignments": env, "computed": computed,
        "stated": stated_val, "match": match, "source_id": target.get("source_id"),
        "reason": "matched source statement" if match else "does not match source statement",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()
    root, work, out = Path(args.input_root), Path(args.work), Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    case_path = Path(args.case) if Path(args.case).is_file() else root / "case.json"
    case = read_case(case_path)
    case_id = case.get("case_id") or ""
    fields = contract_fields(case)
    if not case_path.is_file():
        payload = {
            "case_id": case_id, "status": "input_error", "status_reason": "case.json missing",
            "formulas": [], "variable_table": [], "derivation_steps": [],
            "verification": {"attempted": False}, "sources": [],
            "uncertainty": ["case.json missing"], "change_records": [],
        }
        for key in fields:
            payload.setdefault(key, {"draft": True})
        write_json(out / "result.json", payload)
        return 0

    xmls = list_xml(root)
    formulas = build_ledger(xmls)
    spans = source_spans(root, xmls)
    missing = not formulas
    variables, rejected = audit_variables(formulas, spans)
    steps = audit_derivation(spans, missing)
    verification = audit_numeric(formulas, spans, missing)
    uncertainty = []
    if missing:
        uncertainty.append("No formula objects. Formulas were not reverse-engineered.")
    for rec in formulas:
        if rec.get("annotation_differs"):
            uncertainty.append(f"{rec.get('source_id')}: annotation differs from structure; structure kept.")
    if rejected:
        uncertainty.append(f"{len(rejected)} definitions failed the source gate.")
    if any(row["definition_kind"] == "not_found" for row in variables):
        uncertainty.append("Some symbols have no source definition.")
    if verification.get("attempted") and verification.get("match") is False:
        uncertainty.append("Numeric check failed.")
    if not missing and not verification.get("attempted"):
        uncertainty.append("Numeric check was not attempted.")

    if missing:
        status = "insufficient_evidence"
    elif uncertainty:
        status = "partial"
    else:
        status = "success"

    ledger = {"formulas": formulas, "variables": variables}
    audit = {"rejected_definitions": rejected, "verification": verification}
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "missing formula objects" if missing else "ledger then source audit",
        "formulas": formulas,
        "variable_table": variables,
        "derivation_steps": steps,
        "verification": verification,
        "sources": [{"file": p.name} for p in xmls],
        "uncertainty": uncertainty,
        "change_records": [{"action": "ledger+audit", "formulas": len(formulas), "rejected": len(rejected)}],
        "limits": "Structure first, then source gates. No invented formulas or zero fill.",
    }
    for key in fields:
        payload.setdefault(key, {"draft": True, "computed": "parse-audit"})
    write_json(work / "ledger.json", ledger)
    write_json(out / "ledger.json", ledger)
    write_json(out / "audit.json", audit)
    write_json(out / "result.json", payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
