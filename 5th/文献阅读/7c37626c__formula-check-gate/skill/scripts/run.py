#!/usr/bin/env python3
"""Process-quality gate for formula explanation and numeric checks.

Definitions must be quoted from the source. Derivation steps must be source
sentences. A numeric check runs only when the source writes both a closed
form and the numbers. Unknown values stay unknown. Zero is never a fill.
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

CANONICAL = (
    "formulas", "variable_table", "derivation_steps", "verification",
    "sources", "uncertainty", "status", "change_records",
)
OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
GREEK = {
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "μ": "mu",
    "λ": "lambda", "σ": "sigma", "ω": "omega", "π": "pi", "θ": "theta",
}


def save(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}


def tag_of(el: ET.Element) -> str:
    return (el.tag or "").rsplit("}", 1)[-1].lower()


def find_line(path: Path, needle: str) -> int | None:
    if not needle or not path.is_file():
        return None
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if needle in line:
            return i
    return None


def locator(path: Path, needle: str) -> str:
    n = find_line(path, needle)
    return f"{path.name}:{n}" if n else path.name


def keys_from_contract(case: dict) -> list[str]:
    raw = case.get("output_contract")
    if isinstance(raw, list):
        out = []
        for item in raw:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("key")
                if name:
                    out.append(str(name))
        return out or list(CANONICAL)
    if isinstance(raw, dict):
        req = raw.get("required")
        if isinstance(req, list) and req:
            return [str(x) for x in req]
        return [str(k) for k in raw]
    return list(CANONICAL)


def looks_like_formula_markup(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    return "<math" in text or "<formula" in text or "MathML" in text or "source-id=" in text


def collect_xml(root: Path) -> list[Path]:
    hits = []
    art = root / "artifacts"
    if art.is_dir():
        hits.extend(sorted(art.rglob("*.xml")))
        for path in sorted(art.rglob("*.txt")):
            if looks_like_formula_markup(path):
                hits.append(path)
    hits.extend(sorted(root.glob("*.xml")))
    for path in sorted(root.glob("*.txt")):
        if looks_like_formula_markup(path):
            hits.append(path)
    uniq, seen = [], set()
    for p in hits:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def glyph(text: str) -> str:
    table = {
        "∂": r"\partial", "−": "-", "×": r"\times", "·": r"\cdot",
        "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "μ": r"\mu",
        "λ": r"\lambda", "σ": r"\sigma", "ω": r"\omega", "π": r"\pi",
    }
    out = []
    for ch in text or "":
        out.append(table.get(ch, ch))
    return "".join(out)


def wrap(s: str) -> str:
    s = (s or "").strip() or ""
    if s.startswith("{") and s.endswith("}"):
        return s
    return "{" + s + "}"


def join_tex(parts: list[str]) -> str:
    out = ""
    for part in parts:
        if out and part and re.search(r"\\[A-Za-z]+$", out) and part[:1].isalpha():
            out += " "
        out += part
    return out


def mathml_to_tex(el: ET.Element) -> str:
    name = tag_of(el)
    kids = list(el)
    if name in {"math", "mrow", "mstyle", "semantics", "mtd", "mpadded"}:
        usable = [c for c in kids if tag_of(c) not in {"annotation", "annotation-xml"}]
        return join_tex([mathml_to_tex(c) for c in usable])
    if name in {"mi", "mn", "mo", "mtext"}:
        return glyph("".join(el.itertext()))
    if name == "mfrac" and len(kids) >= 2:
        return r"\frac" + wrap(mathml_to_tex(kids[0])) + wrap(mathml_to_tex(kids[1]))
    if name == "msub" and len(kids) >= 2:
        return mathml_to_tex(kids[0]) + "_" + wrap(mathml_to_tex(kids[1]))
    if name == "msup" and len(kids) >= 2:
        return mathml_to_tex(kids[0]) + "^" + wrap(mathml_to_tex(kids[1]))
    if name == "msubsup" and len(kids) >= 3:
        return mathml_to_tex(kids[0]) + "_" + wrap(mathml_to_tex(kids[1])) + "^" + wrap(mathml_to_tex(kids[2]))
    if name == "msqrt":
        return r"\sqrt" + wrap(join_tex([mathml_to_tex(c) for c in kids]))
    if kids:
        return join_tex([mathml_to_tex(c) for c in kids])
    return glyph("".join(el.itertext()))


def xml_root(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except Exception:
        return None


def formula_id(node: ET.Element) -> str:
    for key in ("source-id", "id", "source_id"):
        if node.get(key):
            return node.get(key) or ""
    return ""


def extract_formulas(paths: list[Path]) -> list[dict]:
    rows = []
    seen = set()
    ordered = sorted(paths, key=lambda p: (0 if p.name.startswith("source-formulas.") else 1, p.name))
    for path in ordered:
        root = xml_root(path)
        if root is None:
            continue
        nodes = [n for n in root.iter() if tag_of(n) in {"formula", "disp-formula", "inline-formula"}]
        if not nodes:
            nodes = [n for n in root.iter() if tag_of(n) == "math"]
        for node in nodes:
            math = node if tag_of(node) == "math" else next((c for c in node.iter() if tag_of(c) == "math"), None)
            if math is None:
                continue
            sid = formula_id(node) or formula_id(math)
            key = sid or mathml_to_tex(math)
            if key in seen:
                continue
            seen.add(key)
            ids = []
            for mi in math.iter():
                if tag_of(mi) == "mi":
                    tok = "".join(mi.itertext()).strip()
                    if tok and tok not in ids:
                        ids.append(tok)
            rows.append({
                "source_id": sid or None,
                "latex": mathml_to_tex(math).strip(),
                "identifiers": ids,
                "evidence": locator(path, sid or "<math"),
            })
    return rows


def gather_text(root: Path, xmls: list[Path]) -> tuple[str, list[tuple[Path, str]]]:
    spans: list[tuple[Path, str]] = []
    chunks = []
    for path in xmls:
        tree = xml_root(path)
        if tree is None:
            continue
        text = "\n".join(t.strip() for t in tree.itertext() if t and t.strip())
        spans.append((path, text))
        chunks.append(text)
    for path in [root / "task.md", *sorted(root.rglob("*.txt")), *sorted(root.rglob("*.md"))]:
        if path.is_file() and path.name != "case.json":
            text = path.read_text(encoding="utf-8", errors="replace")
            spans.append((path, text))
            chunks.append(text)
    return "\n".join(chunks), spans


DEF_RE = re.compile(
    r"\b(?P<sym>[A-Za-z][A-Za-z0-9]{0,8})\b\s+(?:is|denotes|represents|为|表示)\s+(?P<defn>[^.;。；\n]{3,90})",
    re.I,
)
UNIT_RE = re.compile(r"\b(?:in|单位)\s+(?P<unit>kg|m/s|J|K|Pa|mol|s|m)\b", re.I)
DERIV_RE = re.compile(
    r"[^.\n]*(?:substitut|therefore|hence|assuming|from Eq|we obtain|代入|因此|假设)[^.\n]*[.\n]?",
    re.I,
)
ASSIGN_RE = re.compile(r"\b([A-Za-z])\s*=\s*([-+]?\d+(?:\.\d+)?)\b")
WHEN_RE = re.compile(
    r"(?:when|if|当)\s+(.+?)(?:,|，)\s*(?:the source states\s+)?([A-Za-z])\s*=\s*([-+]?\d+(?:\.\d+)?)",
    re.I,
)


def quote_in_source(spans: list[tuple[Path, str]], quote: str) -> str | None:
    for path, text in spans:
        if quote and quote in text:
            return locator(path, quote[:40])
    return None


def variable_gate(formulas: list[dict], text: str, spans: list[tuple[Path, str]]) -> tuple[list[dict], list[dict]]:
    symbols = []
    for rec in formulas:
        for tok in rec.get("identifiers") or []:
            if tok not in symbols:
                symbols.append(tok)
    found = {}
    for m in DEF_RE.finditer(text):
        found[m.group("sym")] = (m.group("defn").strip(), m.group(0))
    rows, rejected = [], []
    for sym in symbols:
        hit = found.get(sym)
        if not hit:
            rows.append({
                "symbol": sym,
                "definition": None,
                "definition_kind": "not_found",
                "unit": None,
                "evidence": None,
                "gate": "hold",
            })
            continue
        defn, quote = hit
        if re.match(r"not\b", defn, re.I):
            rejected.append({"symbol": sym, "reason": "negated definition", "quote": quote})
            rows.append({
                "symbol": sym, "definition": None, "definition_kind": "not_found",
                "unit": None, "evidence": None, "gate": "reject",
            })
            continue
        evidence = quote_in_source(spans, quote) or quote_in_source(spans, defn[:24])
        unit = None
        um = UNIT_RE.search(defn)
        if um:
            unit = um.group("unit")
        if not evidence:
            rejected.append({"symbol": sym, "reason": "quote not in source", "quote": quote})
            rows.append({
                "symbol": sym, "definition": None, "definition_kind": "not_found",
                "unit": None, "evidence": None, "gate": "reject",
            })
            continue
        rows.append({
            "symbol": sym,
            "definition": defn,
            "definition_kind": "original",
            "unit": unit,
            "evidence": evidence,
            "quote": quote,
            "gate": "admit",
        })
    return rows, rejected


def derivation_gate(text: str, spans: list[tuple[Path, str]], missing: bool) -> list[dict]:
    if missing:
        return [{
            "step": 1,
            "text": "No formula object is present, so derivation is not reconstructed.",
            "status": "insufficient_evidence",
            "assumptions": [],
            "evidence": None,
        }]
    steps = []
    for i, m in enumerate(DERIV_RE.finditer(text), 1):
        sent = m.group(0).strip()
        evidence = quote_in_source(spans, sent[:40])
        if not evidence:
            continue
        assumptions = []
        if re.search(r"assum", sent, re.I):
            assumptions.append(sent)
        steps.append({
            "step": i,
            "text": sent,
            "status": "quoted",
            "assumptions": assumptions,
            "evidence": evidence,
        })
    if not steps:
        steps.append({
            "step": 1,
            "text": "No derivation sentence was found in the source.",
            "status": "insufficient_evidence",
            "assumptions": [],
            "evidence": None,
        })
    return steps


def safe_eval(expr: str, env: dict[str, float]) -> float:
    tree = ast.parse(expr, mode="eval")

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in env:
                raise ValueError(node.id)
            return float(env[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        raise ValueError(type(node).__name__)

    return walk(tree)


def latex_to_expr(latex: str) -> str | None:
    s = latex.replace(" ", "")
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", s)
    s = re.sub(r"\\frac([0-9A-Za-z])([0-9A-Za-z])", r"((\1)/(\2))", s)
    s = s.replace("{", "").replace("}", "")
    s = s.replace("^", "**")
    if "=" in s:
        s = s.split("=", 1)[1]
    s = re.sub(r"\\[A-Za-z]+", "", s)
    if not s or not re.fullmatch(r"[0-9A-Za-z+\-*/().]+", s):
        return None
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"(\d)([A-Za-z])", r"\1*\2", s)
        s = re.sub(r"([A-Za-z])(\d)", r"\1*\2", s)
        s = re.sub(r"([A-Za-z\)])([A-Za-z\(])", r"\1*\2", s)
        s = re.sub(r"(\))(\d)", r"\1*\2", s)
        s = re.sub(r"(\d)(\()", r"\1*\2", s)
    return s


def numeric_gate(formulas: list[dict], text: str, missing: bool) -> dict:
    if missing:
        return {
            "attempted": False,
            "reason": "formula objects missing; unknown values are not filled with 0",
            "computed": None,
            "stated": None,
            "match": None,
        }
    when = WHEN_RE.search(text)
    assigns = {m.group(1): float(m.group(2)) for m in ASSIGN_RE.finditer(text)}
    if when:
        for m in ASSIGN_RE.finditer(when.group(1)):
            assigns[m.group(1)] = float(m.group(2))
        stated_sym = when.group(2)
        stated_val = float(when.group(3))
    else:
        stated_sym, stated_val = None, None
    target = None
    for rec in formulas:
        latex = rec.get("latex") or ""
        if stated_sym and latex.startswith(stated_sym):
            target = rec
            break
        if target is None and "=" in latex:
            target = rec
    if not target or not assigns or stated_val is None:
        return {
            "attempted": False,
            "reason": "source does not supply both a closed form and the numbers",
            "computed": None,
            "stated": stated_val,
            "match": None,
            "assignments": assigns,
        }
    expr = latex_to_expr(target.get("latex") or "")
    if not expr:
        return {
            "attempted": False,
            "reason": "closed form could not be reduced to arithmetic",
            "computed": None,
            "stated": stated_val,
            "match": None,
        }
    env = {k: v for k, v in assigns.items() if k != stated_sym}
    try:
        computed = safe_eval(expr, env)
    except Exception as exc:
        return {
            "attempted": True,
            "reason": f"substitution failed: {exc}",
            "computed": None,
            "stated": stated_val,
            "match": False,
            "expr": expr,
            "assignments": env,
        }
    match = abs(computed - stated_val) <= 1e-9 * max(1.0, abs(stated_val))
    return {
        "attempted": True,
        "expr": expr,
        "assignments": env,
        "computed": computed,
        "stated": stated_val,
        "match": match,
        "reason": "recomputed from source numbers" if match else "computed value differs from the source statement",
        "source_id": target.get("source_id"),
    }


def metric_notes(text: str) -> list[str]:
    notes = []
    for m in re.finditer(r"\b(?:accuracy|F1|RMSE|n)\s*[=:]\s*[-+]?\d+(?:\.\d+)?%?", text, re.I):
        notes.append(m.group(0))
    return notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--input-root", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    root, work, out = Path(args.input_root), Path(args.work), Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    case_path = Path(args.case) if Path(args.case).is_file() else root / "case.json"
    case = read_json(case_path)
    case_id = case.get("case_id") or ""
    keys = keys_from_contract(case)
    if not case_path.is_file():
        payload = {
            "case_id": case_id, "status": "input_error", "status_reason": "case.json missing",
            "formulas": [], "variable_table": [], "derivation_steps": [],
            "verification": {"attempted": False}, "sources": [], "uncertainty": ["case.json missing"],
            "change_records": [],
        }
        for k in keys:
            payload.setdefault(k, {"draft": True})
        save(out / "result.json", payload)
        return 0

    xmls = collect_xml(root)
    formulas = extract_formulas(xmls)
    text, spans = gather_text(root, xmls)
    missing = not formulas
    variables, rejected = variable_gate(formulas, text, spans)
    steps = derivation_gate(text, spans, missing)
    verification = numeric_gate(formulas, text, missing)
    uncertainty = []
    if missing:
        uncertainty.append("Formula objects are absent. Metrics may be listed; formulas are not invented.")
        metrics = metric_notes(text)
    else:
        metrics = []
    if rejected:
        uncertainty.append(f"{len(rejected)} definition candidates failed the source-quote gate.")
    if verification.get("attempted") and verification.get("match") is False:
        uncertainty.append("Numeric check did not match the source statement.")
    if any(v["definition_kind"] == "not_found" for v in variables):
        uncertainty.append("Some symbols have no source definition.")

    status = "insufficient_evidence" if missing else "success"
    if not missing and (uncertainty or not verification.get("attempted")):
        status = "partial"
    if verification.get("match") is False:
        status = "partial"

    audit = {
        "rejected_definitions": rejected,
        "verification": verification,
        "metrics_seen": metrics,
        "gates": ["source-quote", "no-zero-fill", "closed-form-only"],
    }
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": "missing formula objects" if missing else "gated explanation and check",
        "formulas": formulas,
        "variable_table": variables,
        "derivation_steps": steps,
        "verification": verification,
        "sources": [{"file": p.name} for p in xmls] + [{"file": "task.md"}],
        "uncertainty": uncertainty,
        "change_records": [{"action": "gate", "rejected": len(rejected)}],
        "metrics": metrics,
        "limits": "Definitions without a source quote are held. Unknown numbers are not filled with 0.",
    }
    for k in keys:
        payload.setdefault(k, {"draft": True, "computed": "check-gate"})
    save(work / "audit.json", audit)
    save(out / "audit.json", audit)
    save(out / "result.json", payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
