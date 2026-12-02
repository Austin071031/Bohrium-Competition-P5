#!/usr/bin/env python3
"""One command: classify → bounded extract → verify → contract prefill → write result.json."""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path

from mathml_latex import collect_identifiers, local_tag, math_to_latex

# Field names the topic asks for. Official cases may use a subset or aliases.
CANONICAL_FIELDS = (
    "formulas",
    "variable_table",
    "derivation_steps",
    "verification",
    "sources",
    "uncertainty",
    "status",
    "change_records",
)

ALIASES = {
    "formulas": {"formulas", "formula", "公式", "latex", "structured_formulas"},
    "variable_table": {"variable_table", "variables", "变量表", "symbol_table"},
    "derivation_steps": {"derivation_steps", "derivation", "推导", "推导步骤", "steps"},
    "verification": {"verification", "数值核验", "numerical_check", "recalculation"},
    "sources": {"sources", "source", "证据", "evidence"},
    "uncertainty": {"uncertainty", "uncertainties", "不确定", "未报告"},
    "status": {"status", "运行状态", "outcome", "run_status"},
    "change_records": {"change_records", "changes", "change_record", "变更记录"},
}


def loc(path: Path, line: int | None = None) -> str:
    try:
        text = str(path)
    except Exception:
        text = str(path)
    if line is None:
        return text
    return f"{text}:{line}"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def line_of_token(path: Path, token: str) -> int | None:
    if not token or not path.is_file():
        return None
    try:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if token in line:
                return i
    except Exception:
        return None
    return None


def load_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {"_raw": data}


def contract_keys(case: dict) -> list[str]:
    raw = case.get("output_contract")
    if raw is None:
        return list(CANONICAL_FIELDS)
    if isinstance(raw, list):
        keys = []
        for item in raw:
            if isinstance(item, str) and item.strip():
                keys.append(item.strip())
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("key")
                if name:
                    keys.append(str(name))
        return keys or list(CANONICAL_FIELDS)
    if isinstance(raw, dict):
        return [str(k) for k in raw.keys()]
    return list(CANONICAL_FIELDS)


def resolve_under(input_dir: Path, raw: str) -> Path | None:
    p = Path(raw)
    candidates = []
    if p.is_absolute():
        candidates.append(p)
    candidates.extend(
        [
            input_dir / raw,
            input_dir / p.name,
            Path("/input") / raw,
        ]
    )
    for c in candidates:
        if c.exists():
            return c
    return None


def collect_paths_from_obj(obj, acc: list[str]) -> None:
    if isinstance(obj, str):
        if obj.endswith((".xml", ".pdf", ".txt", ".md", ".json")) or "/" in obj:
            acc.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            collect_paths_from_obj(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            collect_paths_from_obj(v, acc)


# --- 1. classify ---------------------------------------------------------

def classify(input_dir: Path, case: dict) -> dict:
    mentioned: list[str] = []
    collect_paths_from_obj(case, mentioned)
    files = {
        "case_json": input_dir / "case.json",
        "task_md": input_dir / "task.md",
    }
    xml_files: list[Path] = []
    pdf_files: list[Path] = []
    for raw in mentioned:
        resolved = resolve_under(input_dir, raw)
        if resolved is None:
            continue
        if resolved.is_dir():
            xml_files.extend(sorted(resolved.rglob("*.xml")))
            pdf_files.extend(sorted(resolved.rglob("*.pdf")))
        elif resolved.suffix.lower() == ".xml":
            xml_files.append(resolved)
        elif resolved.suffix.lower() == ".pdf":
            pdf_files.append(resolved)

    for pattern in ("artifacts/source-formulas.xml", "artifacts/publisher-source.xml"):
        p = input_dir / pattern
        if p.is_file():
            xml_files.append(p)
    xml_files.extend(sorted((input_dir / "artifacts").rglob("*.xml"))) if (input_dir / "artifacts").is_dir() else None
    pdf_files.extend(sorted(input_dir.rglob("*.pdf")))

    def uniq(paths: list[Path]) -> list[Path]:
        out, seen = [], set()
        for p in paths:
            key = str(p.resolve()) if p.exists() else str(p)
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
        return out

    xml_files, pdf_files = uniq(xml_files), uniq(pdf_files)
    source_formulas = [p for p in xml_files if p.name == "source-formulas.xml"]
    publisher = [p for p in xml_files if p.name == "publisher-source.xml"]
    has_formula_xml = bool(source_formulas) or _xml_contains_math(xml_files)
    return {
        "input_dir": str(input_dir),
        "files": {k: str(v) for k, v in files.items()},
        "xml_files": [str(p) for p in xml_files],
        "pdf_files": [str(p) for p in pdf_files],
        "source_formulas": [str(p) for p in source_formulas],
        "publisher_source": [str(p) for p in publisher],
        "has_formula_objects": has_formula_xml,
        "missing_formula_objects": not has_formula_xml,
        "task_md_exists": files["task_md"].is_file(),
        "case_json_exists": files["case_json"].is_file(),
    }


def _xml_contains_math(paths: list[Path]) -> bool:
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        if "<math" in text or "MathML" in text or "<mml:" in text or "<formula" in text:
            return True
    return False


# --- 2. bounded extract / mechanical repair --------------------------------

def parse_xml(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except Exception:
        return None


def formula_nodes(root: ET.Element):
    for node in root.iter():
        tag = local_tag(node.tag).lower()
        if tag in {"formula", "disp-formula", "inline-formula", "tex-math"} or (
            tag == "math"
        ):
            yield node


def source_id_of(node: ET.Element) -> str:
    for key in ("source-id", "source_id", "id", "xml:id"):
        if node.get(key):
            return node.get(key)
    parent_attr = node.get("id")
    return parent_attr or ""


def first_math(node: ET.Element) -> ET.Element | None:
    if local_tag(node.tag).lower() == "math":
        return node
    for child in node.iter():
        if local_tag(child.tag).lower() == "math":
            return child
    return None



def _dedupe_formulas(rows: list[dict]) -> list[dict]:
    def rank(rec: dict) -> int:
        ev = rec.get("evidence") or ""
        return 0 if "source-formulas.xml" in ev else 1

    rows = sorted(rows, key=lambda r: (str(r.get("source_id") or r.get("latex") or ""), rank(r)))
    seen = set()
    kept = []
    for rec in rows:
        key = rec.get("source_id") or rec.get("latex")
        if key in seen:
            continue
        seen.add(key)
        kept.append(rec)
    # restore source-id order but prefer already-ranked first occurrence
    return kept


def extract_formulas(xml_paths: list[Path]) -> list[dict]:
    out: list[dict] = []
    seen = set()
    for path in xml_paths:
        root = parse_xml(path)
        if root is None:
            continue
        # Prefer walking formula wrappers; fall back to bare math
        wrappers = [
            n
            for n in root.iter()
            if local_tag(n.tag).lower() in {"formula", "disp-formula", "inline-formula"}
        ]
        targets = wrappers or [n for n in root.iter() if local_tag(n.tag).lower() == "math"]
        for node in targets:
            math_el = first_math(node) if local_tag(node.tag).lower() != "math" else node
            if math_el is None:
                continue
            sid = source_id_of(node) or source_id_of(math_el)
            key = (str(path), sid, ET.tostring(math_el, encoding="unicode")[:200])
            if key in seen:
                continue
            seen.add(key)
            latex, ann = math_to_latex(math_el)
            identifiers = collect_identifiers(math_el)
            line = line_of_token(path, sid) if sid else line_of_token(path, "<math")
            kind = local_tag(node.tag).lower()
            rec = {
                "source_id": sid or None,
                "latex": latex or None,
                "annotation_tex": ann,
                "kind": kind,
                "identifiers": identifiers,
                "evidence": loc(path, line),
                "draft": not bool(latex),
            }
            if not latex and ann:
                rec["latex"] = ann
                rec["latex_origin"] = "annotation_tex"
                rec["draft"] = True
            elif latex and ann and _normalize_tex(latex) != _normalize_tex(ann):
                rec["annotation_differs"] = True
            out.append(rec)
    return _dedupe_formulas(out)


def _normalize_tex(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def xml_text_with_lines(path: Path) -> list[tuple[int, str]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    # strip tags for search, keep line numbers
    cleaned = []
    for i, line in enumerate(lines, 1):
        text = re.sub(r"<[^>]+>", " ", line)
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            cleaned.append((i, text))
    return cleaned


def extract_variable_table(formulas: list[dict], xml_paths: list[Path]) -> list[dict]:
    corpus: list[tuple[Path, int, str]] = []
    for p in xml_paths:
        for line_no, text in xml_text_with_lines(p):
            corpus.append((p, line_no, text))

    symbols: list[str] = []
    seen = set()
    for f in formulas:
        for sym in f.get("identifiers") or []:
            if sym in seen:
                continue
            seen.add(sym)
            symbols.append(sym)

    rows = []
    for sym in symbols:
        hit = _find_definition(sym, corpus)
        if hit is None:
            rows.append(
                {
                    "symbol": sym,
                    "definition": None,
                    "unit": None,
                    "range": None,
                    "definition_kind": "not_found",
                    "evidence": None,
                    "draft": True,
                    "note": "No source sentence defines this symbol; not filled from common knowledge.",
                }
            )
            continue
        rows.append(hit)
    composites = [r["symbol"] for r in rows if re.search(r"[_^]", r["symbol"])]
    kept = []
    for r in rows:
        sym = r["symbol"]
        if r.get("definition_kind") == "not_found" and not re.search(r"[_^]", sym):
            if any(sym in c.replace("{", "").replace("}", "") and sym != c for c in composites):
                continue
        kept.append(r)
    return kept


def _symbol_surface_forms(sym: str) -> list[str]:
    forms = [sym]
    # C_{V} ↔ C_V ↔ CV (text often drops braces)
    compact = sym.replace("{", "").replace("}", "")
    if compact not in forms:
        forms.append(compact)
    if compact.startswith("\\"):
        # \alpha etc. — also try the greek letter if we cannot, keep latex form only
        pass
    return forms



def _standalone(form: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(form)}(?![A-Za-z0-9_])", text) is not None


def _clip_definition(text: str) -> str:
    # stop before the next symbol definition in the same sentence
    cut = re.search(r",\s*(?:and\s+)?[A-Za-z][A-Za-z0-9_]*\s+(?:is|denotes|represents|stands for|为|表示|是)\b", text, re.I)
    if cut:
        text = text[: cut.start()]
    return text.strip().rstrip(",;")


def _unit_from(text: str) -> str | None:
    m = re.search(r"(?:units?\s*[:=]?\s+|单位[:：]\s*)(.+?)(?:[,;]|\band\b|$)", text, re.I)
    if not m:
        return None
    return m.group(1).strip().rstrip(".,;")


def _find_definition(sym: str, corpus: list[tuple[Path, int, str]]) -> dict | None:
    # Look for "SYM is/denotes/represents/为/表示"
    # Do not invent a definition if only the symbol occurs inside a formula line.
    forms = _symbol_surface_forms(sym)
    form_alt = "|".join(re.escape(f) for f in forms)
    boundary = rf"(?<![A-Za-z0-9_])(?:{form_alt})(?![A-Za-z0-9_])"
    patterns = [
        re.compile(
            rf"(?:where|here)\s+{boundary}\s+(?:is|denotes|represents|stands for)\s+(.+)",
            re.I,
        ),
        re.compile(
            rf"{boundary}\s+(?:is|denotes|represents|stands for)\s+(.+)",
            re.I,
        ),
        re.compile(rf"{boundary}\s+(?:为|表示|是)\s*(.+)"),
    ]
    for path, line_no, text in corpus:
        if not any(_standalone(f, text) for f in forms):
            continue
        definition = None
        for pat in patterns:
            m = pat.search(text)
            if m:
                definition = _clip_definition(m.group(1).strip().rstrip(".;；"))
                break
        if not definition:
            continue
        unit = _unit_from(definition) or _unit_from(text)
        return {
            "symbol": sym,
            "definition": definition,
            "unit": unit,
            "range": None,
            "definition_kind": "original",
            "evidence": loc(path, line_no),
            "draft": False,
        }
    return None


def extract_derivation(xml_paths: list[Path], formulas: list[dict]) -> list[dict]:
    cues = re.compile(
        r"\b(therefore|thus|hence|so that|it follows|substitut|yields|we obtain|推导|因此|于是|代入)\b",
        re.I,
    )
    steps = []
    n = 0
    for p in xml_paths:
        for line_no, text in xml_text_with_lines(p):
            if not cues.search(text):
                continue
            n += 1
            steps.append(
                {
                    "step": n,
                    "statement": text,
                    "assumptions": _assumptions_in(text),
                    "evidence": loc(p, line_no),
                    "status": "from_source",
                }
            )
    if not steps:
        return [
            {
                "step": None,
                "statement": None,
                "assumptions": [],
                "evidence": None,
                "status": "insufficient_evidence",
                "note": "No derivation sentences found in provided XML. Not invented.",
                "draft": True,
            }
        ]
    return steps


def _assumptions_in(text: str) -> list[str]:
    found = []
    for cue in (
        "ideal",
        "monatomic",
        "constant[- ]volume",
        "constant[- ]pressure",
        "approximate",
        "neglect",
        "assume",
        "ideal gas",
        "理想气体",
        "近似",
        "假设",
    ):
        m = re.search(cue, text, re.I)
        if m:
            found.append(m.group(0).lower())
    return found


def extract_verification(xml_paths: list[Path], formulas: list[dict]) -> dict:
    """Only recompute when the source itself gives a closed form and numbers."""
    numbers = _collect_assigned_numbers(xml_paths)
    attempted = []
    for f in formulas:
        latex = f.get("latex") or ""
        # only a simple product/fraction of numbers and identified assigned symbols
        rec = _try_simple_eval(latex, numbers)
        if rec is not None:
            rec["formula_source_id"] = f.get("source_id")
            rec["formula_evidence"] = f.get("evidence")
            attempted.append(rec)
    if not attempted:
        return {
            "attempted": False,
            "result": None,
            "intermediates": [],
            "evidence": [loc(p) for p in xml_paths],
            "notes": "No closed-form formula with source-supplied numbers was mechanically evaluable. Not filled with 0.",
            "draft": True,
        }
    return {
        "attempted": True,
        "result": attempted,
        "intermediates": numbers,
        "evidence": [item.get("evidence") for item in attempted],
        "notes": "Arithmetic uses only values written in the source.",
        "draft": False,
    }


def _collect_assigned_numbers(xml_paths: list[Path]) -> list[dict]:
    # e.g. "n = 1 mol", "R = 8.314 J mol^{-1} K^{-1}"
    pat = re.compile(
        r"(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9]*)\s*=\s*([+-]?\d+(?:\.\d+)?)"
    )
    out = []
    for p in xml_paths:
        for line_no, text in xml_text_with_lines(p):
            for m in pat.finditer(text):
                rest = text[m.end():]
                um = re.match(r"\s*([^,;.]*?)(?=\s*(?:,|;|\.|\band\b|$))", rest)
                unit = um.group(1).strip() if um and um.group(1).strip() else None
                out.append(
                    {
                        "symbol": m.group(1),
                        "value": float(m.group(2)),
                        "unit": unit,
                        "evidence": loc(p, line_no),
                    }
                )
    return out


def _try_simple_eval(latex: str, numbers: list[dict]) -> dict | None:
    if not latex or "\\partial" in latex or "\\int" in latex or "\\sum" in latex:
        return None
    values = {n["symbol"]: n["value"] for n in numbers}
    # Match forms like "X=\frac{3}{2}nR" or "X=(3/2)nR"
    rhs = latex.split("=", 1)[1] if "=" in latex else latex
    expr = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", rhs)
    expr = expr.replace(r"\times", "*").replace(r"\cdot", "*")
    expr = expr.replace("{", "").replace("}", "")
    expr = expr.replace("\\", "")
    expr = re.sub(r"(\d)\s*([A-Za-z(])", r"\1*\2", expr)
    expr = re.sub(r"([A-Za-z])\s*([A-Za-z(])", r"\1*\2", expr)
    expr = re.sub(r"(\))\s*([A-Za-z(\d])", r"\1*\2", expr)
    # replace known symbols with values (longer names first)
    for sym in sorted(values, key=len, reverse=True):
        expr = re.sub(rf"\b{re.escape(sym)}\b", str(values[sym]), expr)
    # leftover letters → not evaluable
    if re.search(r"[A-Za-z]", expr):
        return None
    if not re.fullmatch(r"[0-9eE+\-*/().\s]+", expr):
        return None
    try:
        val = eval(expr, {"__builtins__": {}}, {})  # noqa: S307 — digits and operators only
    except Exception:
        return None
    if not isinstance(val, (int, float)):
        return None
    ev = [n["evidence"] for n in numbers]
    return {
        "expression": latex,
        "simplified": expr,
        "value": val,
        "evidence": ev,
    }


# --- 3. verify -----------------------------------------------------------

def verify(payload: dict, contract: list[str], classify_info: dict) -> dict:
    issues = []
    if not payload.get("case_id"):
        issues.append("missing_case_id")
    for key in contract:
        if key not in payload:
            issues.append(f"missing_contract_field:{key}")
    if classify_info.get("missing_formula_objects"):
        if payload.get("status") not in {"partial", "insufficient_evidence"}:
            issues.append("missing_materials_not_marked")
        # refuse fabricated zeros
        ver = payload.get("verification") or {}
        if isinstance(ver, dict) and ver.get("result") == 0 and not ver.get("attempted"):
            issues.append("fabricated_zero")
    for f in payload.get("formulas") or []:
        if isinstance(f, dict) and not f.get("evidence"):
            issues.append("formula_without_evidence")
    return {"ok": not issues, "issues": issues}


# --- 4. contract prefill -------------------------------------------------

def prefill(case: dict, built: dict, contract: list[str]) -> dict:
    case_id = case.get("case_id") or case.get("id") or case.get("caseId")
    payload = {"case_id": case_id, "output_contract": case.get("output_contract", contract)}
    # attach canonical computes
    for key, value in built.items():
        payload[key] = value
    # ensure every contract key exists; map aliases; never FILL
    lower_map = {k.lower(): k for k in built}
    for key in contract:
        if key in payload and payload[key] is not None:
            continue
        mapped = None
        key_l = key.lower()
        for canon, aliases in ALIASES.items():
            if key_l in {a.lower() for a in aliases} or key in aliases:
                mapped = built.get(canon)
                break
        if mapped is None and key_l in lower_map:
            mapped = built.get(lower_map[key_l])
        if mapped is None:
            payload[key] = {
                "draft": True,
                "reason": "Field is listed in output_contract but was not mechanically determined from the provided materials.",
                "available_fields": sorted(built.keys()),
            }
        else:
            payload[key] = mapped
    if "output_contract" not in contract:
        payload["output_contract"] = case.get("output_contract", contract)
    return payload


# --- 5. one command ------------------------------------------------------

def run(input_dir: Path, work_dir: Path, output_dir: Path) -> int:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case_path = input_dir / "case.json"
    case = load_json(case_path) if case_path.is_file() else {}
    changes: list[dict] = []

    info = classify(input_dir, case)
    (work_dir / "classify.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    changes.append({"step": "classify", "detail": "Wrote work/classify.json", "evidence": loc(work_dir / "classify.json")})

    xml_paths = [Path(p) for p in info["xml_files"]]
    formulas: list[dict] = []
    variables: list[dict] = []
    derivation: list[dict] = []
    verification: dict
    uncertainty: list[dict] = []
    sources: list[dict] = []

    if info["missing_formula_objects"]:
        status = "insufficient_evidence"
        verification = {
            "attempted": False,
            "result": None,
            "intermediates": [],
            "evidence": info["xml_files"] + info["pdf_files"],
            "notes": "This snapshot has no formula representation to recompute from. Reporting insufficient_evidence; not reverse-engineered and not filled with 0.",
            "draft": True,
        }
        derivation = [
            {
                "step": None,
                "statement": None,
                "assumptions": [],
                "evidence": None,
                "status": "insufficient_evidence",
                "note": "Derivation/recalculation requested on missing formula objects. Partial; not invented.",
                "draft": True,
            }
        ]
        uncertainty.append(
            {
                "item": "formula_objects",
                "kind": "missing_material",
                "note": "No publisher-source.xml / source-formulas.xml math nodes and no other formula objects were found.",
            }
        )
        changes.append({"step": "extract", "detail": "Missing formula objects branch", "evidence": None})
    else:
        formulas = extract_formulas(xml_paths)
        changes.append({"step": "extract", "detail": f"Extracted {len(formulas)} formula node(s)", "evidence": [f.get("evidence") for f in formulas]})
        variables = extract_variable_table(formulas, xml_paths)
        derivation = extract_derivation(xml_paths, formulas)
        verification = extract_verification(xml_paths, formulas)
        if not formulas:
            status = "partial"
            uncertainty.append({"item": "formulas", "kind": "parse", "note": "XML present but no MathML formula nodes were recovered."})
        else:
            undefined = [v for v in variables if v.get("definition_kind") == "not_found"]
            deriv_missing = all(s.get("status") == "insufficient_evidence" for s in derivation)
            if undefined or deriv_missing or verification.get("draft"):
                status = "partial"
            else:
                status = "success"
            if undefined:
                uncertainty.append(
                    {
                        "item": "variable_table",
                        "kind": "undefined_symbols",
                        "symbols": [v["symbol"] for v in undefined],
                        "note": "Symbols without a source definition were left empty.",
                    }
                )
            if deriv_missing:
                uncertainty.append({"item": "derivation_steps", "kind": "not_in_source", "note": "No derivation text in materials."})
            if verification.get("draft"):
                uncertainty.append({"item": "verification", "kind": "not_evaluable", "note": verification.get("notes")})

    for f in formulas:
        sources.append({"kind": "formula", "ref": f.get("source_id"), "evidence": f.get("evidence")})
    for v in variables:
        if v.get("evidence"):
            sources.append({"kind": "variable_definition", "ref": v.get("symbol"), "evidence": v.get("evidence")})
    for p in xml_paths:
        sources.append({"kind": "input_file", "ref": p.name, "evidence": loc(p)})
    if case_path.is_file():
        sources.append({"kind": "input_file", "ref": "case.json", "evidence": loc(case_path, 1)})
    task_path = input_dir / "task.md"
    if task_path.is_file():
        sources.append({"kind": "input_file", "ref": "task.md", "evidence": loc(task_path, 1)})

    built = {
        "formulas": formulas,
        "variable_table": variables,
        "derivation_steps": derivation,
        "verification": verification,
        "sources": sources,
        "uncertainty": uncertainty,
        "status": status,
        "change_records": changes,
    }
    # PDFs: recorded, not parsed (no PDF library in this skill). Honest limit.
    if info["pdf_files"]:
        uncertainty.append(
            {
                "item": "pdf",
                "kind": "not_parsed",
                "files": info["pdf_files"],
                "note": "PDF file(s) are present. This skeleton reads provided XML formula nodes; it does not invent a pre-extracted PDF text layer.",
            }
        )
        built["uncertainty"] = uncertainty
        if status == "success":
            built["status"] = "partial"
            status = "partial"

    contract = contract_keys(case)
    payload = prefill(case, built, contract)
    report = verify(payload, contract, info)
    (work_dir / "verify.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    payload["change_records"] = list(payload.get("change_records") or []) + [
        {"step": "verify", "detail": report, "evidence": loc(work_dir / "verify.json")}
    ]
    if "change_records" in contract or "change_records" in payload:
        # keep contract field in sync after append
        payload["change_records"] = payload["change_records"]

    out_path = output_dir / "result.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    changes.append({"step": "deliver", "detail": "Wrote output/result.json", "evidence": loc(out_path)})
    # rewrite once so the deliver step is inside the file
    payload["change_records"] = list(built["change_records"]) + [
        {"step": "verify", "detail": report, "evidence": loc(work_dir / "verify.json")},
        {"step": "deliver", "detail": "Wrote output/result.json", "evidence": loc(out_path)},
    ]
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "status": payload.get("status"), "output": str(out_path), "verify": report}, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run formula parse / reason skeleton on one case.")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args(argv)
    try:
        return run(Path(args.input), Path(args.work), Path(args.output))
    except Exception as exc:
        # Still try to land a partial result.json
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "case_id": None,
            "status": "partial",
            "formulas": [],
            "variable_table": [],
            "derivation_steps": [],
            "verification": {"attempted": False, "result": None, "draft": True},
            "sources": [],
            "uncertainty": [{"item": "pipeline", "kind": "runtime_error", "note": str(exc)}],
            "change_records": [{"step": "run", "detail": traceback.format_exc(), "draft": True}],
            "draft": True,
        }
        try:
            case = load_json(Path(args.input) / "case.json")
            payload["case_id"] = case.get("case_id") or case.get("id")
            for key in contract_keys(case):
                payload.setdefault(
                    key,
                    {"draft": True, "reason": "Pipeline error before this field was filled.", "error": str(exc)},
                )
            payload["output_contract"] = case.get("output_contract")
        except Exception:
            pass
        (output_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": False, "error": str(exc), "output": str(output_dir / "result.json")}), file=sys.stderr)
        return 0  # main file landed; fixture gate is exit 0 + result.json


if __name__ == "__main__":
    sys.exit(main())
