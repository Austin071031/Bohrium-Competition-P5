#!/usr/bin/env python3
"""Mechanical preparation for a methods-and-statistics audit.

One command does everything that can be done without judgement:

  * extract the manuscript (text, PDF via pdftotext / pypdf / byte level / OCR)
  * build line and page maps, detect sections and tables
  * cut the text into sentence-level claims with verbatim quotes and locators
  * pull every reported statistic (p, test statistic, df, CI, n, percentages,
    means, ratios) and run the deterministic arithmetic checks in S1-S10
  * scan the whole document for the absence-reporting terms in A1-A15
  * turn task.md into numbered requirements
  * build a layered queue whose first tier is capped at 40 items

It writes no finding and no verdict. Standard library only.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

TEXT_EXT = {".md", ".txt", ".text", ".markdown"}
PDF_EXT = {".pdf"}
BIN_EXT = {".docx", ".doc", ".pptx", ".xlsx", ".rtf"}
SKIP_NAMES = {"case.json", "task.md", "resources.yaml", "resources.yml",
              "EXAMPLE_OUTPUT.md", "gold_findings.json"}
SECTION_ORDER = ["abstract", "introduction", "methods", "results",
                 "discussion", "references"]
SECTION_PATTERNS = [
    ("abstract", r"abstract|summary|摘要"),
    ("introduction", r"introduction|background|引言|前言|背景"),
    ("methods", r"methods?|materials and methods|methodology|patients and methods|"
                r"statistical analys[ie]s|对象与方法|材料与方法|方法|统计学处理|统计分析"),
    ("results", r"results?|findings|结果"),
    ("discussion", r"discussion|conclusions?|讨论|结论"),
    ("references", r"references|bibliography|参考文献|引用文献"),
]

FACETS = ["design", "variables", "statistics", "sample_size", "reporting"]
CATEGORIES = ["fact", "citation_support", "method", "statistics", "argument", "norms"]
FACET_LABEL = {
    "design": ("P1", "研究设计"), "variables": ("P2", "变量定义"),
    "statistics": ("P3", "统计方法"), "sample_size": ("P4", "样本量与效能"),
    "reporting": ("P5", "结果报告"),
}

# --- statistic patterns -----------------------------------------------------
P_RE = re.compile(r"\bp\s*(?:value\s*)?([=<>≤≥])\s*(-?\d*\.?\d+(?:[eE]-?\d+)?)")
T_RE = re.compile(r"\bt\s*(?:\(|\[)?\s*(\d+(?:\.\d+)?)\s*(?:\)|\])?\s*=\s*(-?\d+(?:\.\d+)?)")
CHI_RE = re.compile(r"(?:χ2|χ²|chi-?squared?|x2)\s*(?:\(|\[)?\s*(\d+(?:\.\d+)?)?"
                    r"\s*(?:\)|\])?\s*=\s*(\d+(?:\.\d+)?)", re.I)
F_RE = re.compile(r"\bF\s*(?:\(|\[)\s*(\d+)\s*,\s*(\d+)\s*(?:\)|\])\s*=\s*"
                  r"(\d+(?:\.\d+)?)")
Z_RE = re.compile(r"\bz\s*=\s*(-?\d+(?:\.\d+)?)")
CI_RE = re.compile(r"(?:95\s*%\s*(?:CI|confidence interval|置信区间)[^0-9\-]{0,12}"
                   r"[\[(]?\s*)(-?\d+(?:\.\d+)?)\s*(?:to|,|–|-|，)\s*(-?\d+(?:\.\d+)?)",
                   re.I)
MEAN_SD_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")
RATIO_RE = re.compile(r"\b(?:a?OR|a?RR|a?HR|odds ratio|risk ratio|prevalence ratio|"
                      r"relative risk|rate ratio|hazard ratio)\b[^0-9\-]{0,24}"
                      r"(-?\d+(?:\.\d+)?)", re.I)
PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|％|percent)")
COUNT_RATIO_RE = re.compile(r"\(?\b(\d{1,5})\s*/\s*(\d{1,5})\b\)?")
N_RE = re.compile(r"\bn\s*=\s*(\d{1,6})", re.I)

# --- absence elements (A1-A15) ---------------------------------------------
ABSENCE = [
    ("A1", "sample_size_justification", ["sample size", "power analysis", "power calculation",
                                         "样本量", "检验效能", "把握度", "功效"]),
    ("A2", "randomisation", ["randomi", "randomly assigned", "随机"]),
    ("A3", "allocation_concealment", ["allocation conceal", "sealed envelope", "central randomi",
                                      "分配隐藏", "随机信封"]),
    ("A4", "blinding", ["blinded", "blinding", "masked", "double-blind", "单盲", "双盲", "盲法"]),
    ("A5", "primary_endpoint", ["primary outcome", "primary endpoint", "primary end point",
                                "main outcome", "we aimed", "we examined", "examined the association",
                                "examined the relationship", "aimed to", "objective was",
                                "we set out", "our objective", "主要终点", "主要结局",
                                "主要指标", "主要目的", "旨在"]),
    ("A6", "missing_data", ["missing data", "missing value", "missingness", "imputation",
                            "complete case", "lost to follow-up", "excluded from the analysis",
                            "were analysed", "were analyzed", "with complete",
                            "缺失值", "缺失数据", "插补", "失访", "排除", "纳入分析"]),
    ("A7", "multiplicity", ["multiple comparison", "multiplicity", "bonferroni", "holm",
                            "false discovery", "多重比较", "多重检验"]),
    ("A8", "effect_and_ci", ["confidence interval", "95% ci", "effect size", "置信区间", "效应量"]),
    ("A9", "exact_p", ["p value", "p-value", "p =", "p=", "p值", "p 值"]),
    ("A10", "model_covariates", ["adjusted for", "adjusting for", "adjusted model",
                                 "covariate", "multivariable", "multivariate", "mixed model",
                                 "including age", "included in the model", "校正",
                                 "协变量", "多因素", "调整"]),
    ("A11", "ethics_approval", ["ethic", "irb", "institutional review", "approved by",
                                "伦理", "审查批件", "知情同意"]),
    ("A12", "registration", ["registered", "registration", "clinicaltrials.gov", "chictr",
                             "注册"]),
    ("A13", "data_availability", ["data availability", "data are available", "upon request",
                                  "数据可用", "数据获取"]),
    ("A14", "funding_conflict", ["funding", "conflict of interest", "competing interest",
                                 "资助", "利益冲突"]),
    ("A15", "software_version", ["version", "spss", "r version", "stata", "sas ", "软件", "版本"]),
]
ABSENCE_APPLIES = {
    "A2": {"rct"}, "A3": {"rct"}, "A4": {"rct"}, "A12": {"rct"},
    "A1": {"rct", "cohort", "case_control", "cross_sectional", "unknown"},
    "A5": {"rct", "cohort", "case_control", "cross_sectional", "unknown"},
}
ALL_DESIGNS = {"rct", "cohort", "case_control", "cross_sectional", "animal", "cell",
               "secondary", "qualitative", "unknown"}


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    return norm(s).lower()


def dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


# --- distribution helpers ---------------------------------------------------
def _betacf(a, b, x):
    tiny = 1e-30
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def betainc(a, b, x):
    """Regularised incomplete beta I_x(a,b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1 - x) / b


def _gammainc_upper(s, x):
    if x <= 0:
        return 1.0
    if x < s + 1:
        term = 1.0 / s
        total = term
        n = s
        for _ in range(500):
            n += 1
            term *= x / n
            total += term
            if abs(term) < abs(total) * 1e-14:
                break
        return 1.0 - total * math.exp(-x + s * math.log(x) - math.lgamma(s))
    tiny = 1e-30
    b = x + 1 - s
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 500):
        an = -i * (i - s)
        b += 2
        d = an * d + b
        d = 1 / (d if abs(d) > tiny else tiny)
        c = b + an / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-14:
            break
    return math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def p_from_z(z):
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def p_from_t(t, df):
    if df <= 0:
        return None
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def p_from_chi2(x, df):
    if df <= 0 or x < 0:
        return None
    return _gammainc_upper(df / 2.0, x / 2.0)


def p_from_f(f, df1, df2):
    if df1 <= 0 or df2 <= 0 or f < 0:
        return None
    return betainc(df2 / 2.0, df1 / 2.0, df2 / (df2 + df1 * f))


def zcrit(a=0.05):
    # inverse normal by bisection, no dependency
    lo, hi = 0.0, 6.0
    target = 1 - a / 2.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --- extraction -------------------------------------------------------------
def clean_work(work):
    work.mkdir(parents=True, exist_ok=True)
    for sub in ("text", "findings"):
        p = work / sub
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    for name in ("input_inventory.json", "sections.json", "claims.json",
                 "stat_checks.json", "absence_scan.json", "numeric_conflicts.json",
                 "inference_checks.json", "requirements.json", "queue.json",
                 "result.json", "audit_report.md"):
        p = work / name
        if p.is_file():
            p.unlink()


def find_inputs(input_dir):
    out = []
    for p in sorted(input_dir.rglob("*")):
        if not p.is_file() or p.name in SKIP_NAMES or p.name.startswith("."):
            continue
        out.append(p)
    return out


def pick_manuscript(files):
    pool = [p for p in files if p.suffix.lower() in TEXT_EXT | PDF_EXT]
    named = [p for p in pool if re.search(r"paper|manuscript|article|preprint|正文|论文|稿件",
                                          p.name, re.I)]
    pool = named or pool
    if not pool:
        return None
    return sorted(pool, key=lambda p: (-p.stat().st_size, str(p)))[0]


def pdf_pages(path, allow_ocr=False):
    notes = []
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                               capture_output=True, timeout=60)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.decode("utf-8", "replace").split("\f"), notes
            notes.append("pdftotext_empty")
        except Exception:
            notes.append("pdftotext_failed")
    else:
        notes.append("pdftotext_missing")
    try:
        import pypdf  # type: ignore
        reader = pypdf.PdfReader(str(path))
        pages = [(pg.extract_text() or "") for pg in reader.pages]
        if any(p.strip() for p in pages):
            return pages, notes + ["pypdf_used"]
        notes.append("pypdf_empty")
    except Exception:
        notes.append("pypdf_failed")
    try:
        raw = path.read_bytes().decode("latin-1", "replace")
        chunks = re.findall(r"\(([^()]{4,})\)", raw)
        text = " ".join(chunks).replace("\\(", "(").replace("\\)", ")")
        if len(text.strip()) >= 120:
            return text.split("\f"), notes + ["byte_level_used"]
    except Exception:
        notes.append("byte_level_failed")
    if allow_ocr and shutil.which("pdftoppm") and shutil.which("tesseract"):
        try:
            import tempfile
            with tempfile.TemporaryDirectory() as td:
                stem = str(Path(td) / "page")
                subprocess.run(["pdftoppm", "-png", "-r", "150", "-f", "1", "-l", "8",
                                str(path), stem], capture_output=True, timeout=90)
                pages = []
                for png in sorted(Path(td).glob("page-*.png")):
                    r = subprocess.run(["tesseract", str(png), "-", "-l", "eng"],
                                       capture_output=True, timeout=60)
                    pages.append(r.stdout.decode("utf-8", "replace"))
                if any(p.strip() for p in pages):
                    return pages, notes + ["ocr_tesseract_used"]
        except Exception:
            notes.append("ocr_failed")
    return [""], notes + ["no_text_layer"]


def reflow_two_columns(pages):
    out, changed = [], False
    for ptxt in pages:
        lines = (ptxt or "").splitlines()
        positions = []
        for ln in lines:
            for m in re.finditer(r" {3,}", ln):
                if ln[:m.start()].strip() and ln[m.end():].strip():
                    positions.append(m.start())
                    break
        if len(positions) < 4:
            out.append(ptxt)
            continue
        boundary = sorted(positions)[len(positions) // 2]
        lefts, rights, full = [], [], []
        for ln in lines:
            hit = None
            for m in re.finditer(r" {3,}", ln):
                if abs(m.start() - boundary) <= 8:
                    hit = m
                    break
            if hit and ln[:hit.start()].strip() and ln[hit.end():].strip():
                lefts.append(ln[:hit.start()].strip())
                rights.append(ln[hit.end():].strip())
            elif ln.strip():
                full.append(ln.strip())
        if len(lefts) >= 4 and len(rights) >= 4:
            out.append("\n".join(lefts + rights + full))
            changed = True
        else:
            out.append(ptxt)
    return out, changed


def extract_doc(path, allow_ocr=False):
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        text = path.read_text(encoding="utf-8", errors="replace")
        if "\f" in text:
            return text.split("\f"), []
        if re.search(r"<!--\s*page\s*\d*\s*-->", text):
            return re.split(r"<!--\s*page\s*\d*\s*-->", text), []
        return [text], []
    if ext in PDF_EXT:
        pages, notes = pdf_pages(path, allow_ocr=allow_ocr)
        pages, reflowed = reflow_two_columns(pages)
        return pages, notes + (["two_column_reflow"] if reflowed else [])
    if ext in BIN_EXT:
        return [""], ["binary_document_unsupported:" + ext]
    return [""], ["unsupported_extension:" + ext]


def build_lines(pages):
    rows, n, para = [], 0, 0
    for pi, ptxt in enumerate(pages or [""], 1):
        in_para = False
        for raw in (ptxt or "").splitlines():
            n += 1
            txt = raw.rstrip()
            if txt.strip():
                if not in_para:
                    para += 1
                    in_para = True
            else:
                in_para = False
            rows.append({"line": n, "page": pi, "para": max(1, para), "text": txt})
    return rows or [{"line": 1, "page": 1, "para": 1, "text": ""}]


def heading_name(line):
    s = line.strip()
    if not s:
        return None
    md = bool(re.match(r"^#{1,6}\s+", s))
    s = re.sub(r"^#{1,6}\s+", "", s)
    s = re.sub(r"^\d+(?:\.\d+)*[.)\u3001]?\s*", "", s)
    s = s.strip().strip(":：").strip()
    if len(s) > 90:
        return None
    k = norm(s).lower()
    for name, pat in SECTION_PATTERNS:
        if re.fullmatch(pat, k, re.I) or (md and re.match(pat + r"\b", k, re.I)):
            return name
    return None


def find_sections(lines):
    heads = []
    for i, row in enumerate(lines):
        name = heading_name(row["text"])
        if name:
            heads.append((i, name))
    ranges, used = {}, set()
    for j, (idx, name) in enumerate(heads):
        if name in used:
            continue
        end = heads[j + 1][0] if j + 1 < len(heads) else len(lines) - 1
        ranges[name] = {"start_line": idx + 1, "end_line": max(idx + 1, end + 1),
                        "heading": lines[idx]["text"].strip(), "confidence": "high"}
        used.add(name)
    confidence = "high" if len(ranges) >= 4 else "low"
    if "abstract" not in ranges:
        ranges["abstract"] = {"start_line": 1,
                              "end_line": max(1, ranges.get("introduction", {})
                                              .get("start_line", 3) - 1),
                              "heading": "", "confidence": "low"}
    return ranges, confidence


def section_at(line, sections):
    best = None
    for name, rng in sections.items():
        if rng["start_line"] <= line <= rng["end_line"]:
            if best is None or rng["start_line"] >= sections[best]["start_line"]:
                best = name
    return best


def find_tables(lines):
    tables, i = [], 0
    while i < len(lines):
        txt = lines[i]["text"]
        m = re.match(r"^\s*(Table|表)\s*(\d+)\s*[.:：]?\s*(.*)$", txt, re.I)
        if not m:
            i += 1
            continue
        tid = ("Table " if m.group(1).lower() == "table" else "表") + m.group(2)
        rows, j, blanks = [], i + 1, 0
        while j < len(lines) and j < i + 120:
            cur = lines[j]["text"].strip()
            if not cur:
                blanks += 1
                if blanks >= 2 and rows:
                    break
                j += 1
                continue
            blanks = 0
            if re.match(r"^\s*(Table|表)\s*\d+", cur, re.I):
                break
            cells = ([c.strip() for c in cur.strip("|").split("|")] if "|" in cur
                     else [c.strip() for c in re.split(r"\s{2,}", cur) if c.strip()])
            if cells:
                rows.append({"row": len(rows) + 1, "cells": cells,
                             "line": lines[j]["line"]})
            j += 1
        if rows:
            tables.append({"table_id": tid, "caption": m.group(3).strip(),
                           "line": lines[i]["line"], "rows": rows})
        i = max(i + 1, j)
    return tables


def split_sentences(text):
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    parts, start = [], 0
    for m in re.finditer(r"[。！？!?]|[.](?=\s+[A-Z0-9\u201c\"(])", text):
        piece = text[start:m.end()].strip()
        if piece:
            parts.append(piece)
        start = m.end()
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if len(p) >= 8]


def make_claims(doc_name, lines, sections, line_map=True):
    claims, blocks, cur = [], [], []
    for row in lines:
        sec = section_at(row["line"], sections)
        txt = row["text"].strip()
        if not txt or heading_name(txt) is not None or sec == "references" \
                or txt.startswith("|"):
            if cur:
                blocks.append(cur)
                cur = []
            continue
        cur.append({"line": row["line"], "page": row["page"], "text": txt,
                    "section": sec})
    if cur:
        blocks.append(cur)
    for block in blocks:
        joined = " ".join(r["text"] for r in block)
        start, end = block[0]["line"], block[-1]["line"]
        page, sec = block[0]["page"], block[0]["section"]
        loc = ("%s:L%d-L%d" % (doc_name, start, end) if start != end
               else "%s:L%d" % (doc_name, start))
        if not line_map:
            loc = "%s:p%d" % (doc_name, page)
        for sent in split_sentences(joined):
            claims.append({
                "claim_id": "", "doc": doc_name, "section": sec, "locator": loc,
                "line": start, "line_end": end, "page": page, "quote": sent,
                "has_number": bool(re.search(r"\d", sent)),
                "has_p": bool(P_RE.search(sent)),
                "has_t": bool(T_RE.search(sent) or Z_RE.search(sent)
                              or CHI_RE.search(sent) or F_RE.search(sent)),
                "has_ci": bool(CI_RE.search(sent)),
                "has_n": bool(N_RE.search(sent)),
                "has_significance": bool(re.search(
                    r"significant|显著|non-?significant|不显著|trend|趋势", sent, re.I)),
                "has_causal": bool(re.search(
                    r"caus|leads? to|results? in|drives?|reduces?|increases?|"
                    r"导致|引起|降低|升高|改善", sent, re.I)),
            })
    for i, c in enumerate(claims, 1):
        c["claim_id"] = "C-%03d" % i
    return claims


def _close(a, b, abs_tol, rel_tol=0.0):
    if a is None or b is None:
        return None
    d = abs(a - b)
    if d <= abs_tol:
        return True
    return bool(rel_tol and b and d / abs(b) <= rel_tol)


def _p_tol(reported):
    s = ("%.10f" % reported).rstrip("0")
    decimals = len(s.split(".")[1]) if "." in s else 0
    return max(0.0005, 0.5 * 10 ** (-decimals))


def stat_checks(claims, tables, doc_name):
    checks = []
    for c in claims:
        q = c["quote"]
        loc = c["locator"]
        pm = P_RE.search(q)
        reported_p = None
        if pm:
            try:
                reported_p = float(pm.group(2))
            except Exception:
                reported_p = None
        # S4 statistic -> p
        for label, rx, args in (
                ("t", T_RE, "t"), ("chi", CHI_RE, "chi"), ("F", F_RE, "f"), ("z", Z_RE, "z")):
            m = rx.search(q)
            if not m:
                continue
            try:
                if label == "t":
                    stat, df = float(m.group(2)), (float(m.group(1)) if m.group(1) else None)
                    calc = p_from_t(stat, df) if df else None
                    detail = {"statistic": "t", "value": stat, "df": df}
                elif label == "chi":
                    stat = float(m.group(2))
                    df = (float(m.group(1)) if m.group(1) else None)
                    calc = p_from_chi2(stat, df) if df else None
                    detail = {"statistic": "chi2", "value": stat, "df": df}
                elif label == "F":
                    stat = float(m.group(3))
                    df1, df2 = float(m.group(1)), float(m.group(2))
                    calc = p_from_f(stat, df1, df2)
                    detail = {"statistic": "F", "value": stat, "df": [df1, df2]}
                else:
                    stat = float(m.group(1))
                    calc = p_from_z(stat)
                    detail = {"statistic": "z", "value": stat, "df": None}
            except Exception:
                continue
            if calc is None or reported_p is None:
                checks.append({
                    "check_id": "", "rule": "S4", "locator": loc, "quote": q,
                    "status": "indeterminate",
                    "missing": ("df" if calc is None else "reported p"),
                    "detail": detail})
                continue
            tol = _p_tol(reported_p)
            ok = _close(reported_p, calc, tol, 0.05)
            checks.append({
                "check_id": "", "rule": "S4", "locator": loc, "quote": q,
                "status": "consistent" if ok else "inconsistent",
                "reported": reported_p, "recomputed": round(calc, 10),
                "delta": abs(reported_p - calc), "tolerance": tol,
                "missing": None, "detail": detail})
        # S2 CI centre and S7 direction
        ci = CI_RE.search(q)
        if ci:
            lo, hi = float(ci.group(1)), float(ci.group(2))
            est = None
            mm = MEAN_SD_RE.search(q)
            ratio = RATIO_RE.search(q)
            delta_m = re.search(r"(?:by|of|difference of|降低了?|下降了?|提高了?)\s*"
                                r"(-?\d+(?:\.\d+)?)\s*(?:percentage points|%|percent|"
                                r"个百分点|分|mmHg|mm Hg|kg|bpm|beats|points|units|"
                                r"mg/dL|mmol/L|years|weeks|days)", q, re.I)
            if ratio:
                est = float(ratio.group(1))
            elif delta_m:
                est = float(delta_m.group(1))
            elif mm:
                est = float(mm.group(1))
            centre = (lo + hi) / 2.0
            if est is None:
                checks.append({
                    "check_id": "", "rule": "S2", "locator": loc, "quote": q,
                    "status": "indeterminate", "missing": "point estimate",
                    "detail": {"ci": [lo, hi], "centre": centre}})
            else:
                if ratio and lo > 0 and hi > 0 and est > 0:
                    lg = (math.log(lo) + math.log(hi)) / 2.0
                    delta = abs(math.log(est) - lg)
                    tol, scale = 0.05, "log"
                else:
                    delta = abs(est - centre)
                    tol, scale = 0.5 * 10 ** (-_decimals(q)), "linear"
                checks.append({
                    "check_id": "", "rule": "S2", "locator": loc, "quote": q,
                    "status": "consistent" if delta <= tol else "inconsistent",
                    "reported": est, "recomputed": round(centre, 10),
                    "delta": round(delta, 10), "tolerance": tol,
                    "missing": None, "scale": scale,
                    "detail": {"ci": [lo, hi]}})
            # S7 direction: alpha assumed 0.05
            if ratio:
                excludes_null = not (lo <= 1 <= hi)
            else:
                excludes_null = not (lo <= 0 <= hi)
            if reported_p is not None and reported_p != 0:
                sig = reported_p < 0.05
                checks.append({
                    "check_id": "", "rule": "S7", "locator": loc, "quote": q,
                    "status": "consistent" if sig == excludes_null else "inconsistent",
                    "reported": {"p": reported_p, "ci_excludes_null": excludes_null},
                    "recomputed": sig, "delta": None, "tolerance": "alpha=0.05",
                    "missing": None, "assumed_alpha": 0.05,
                    "detail": {"ci": [lo, hi], "ratio_scale": bool(ratio)}})
        # S1 percent against k/n
        for m in PCT_RE.finditer(q):
            pct = float(m.group(1))
            kr = None
            for cand in COUNT_RATIO_RE.finditer(q):
                num, den = float(cand.group(1)), float(cand.group(2))
                if den > 0:
                    calc = num / den * 100.0
                    if abs(calc - pct) < 12:
                        kr = (num, den, calc)
                        break
            if kr:
                delta = abs(pct - kr[2])
                checks.append({
                    "check_id": "", "rule": "S1", "locator": loc, "quote": q,
                    "status": "consistent" if delta <= 0.5 else "inconsistent",
                    "reported": pct, "recomputed": round(kr[2], 6),
                    "delta": round(delta, 6), "tolerance": 0.5, "missing": None,
                    "detail": {"k": kr[0], "n": kr[1]}})
            elif pct > 100:
                checks.append({
                    "check_id": "", "rule": "S1", "locator": loc, "quote": q,
                    "status": "inconsistent", "reported": pct,
                    "recomputed": None, "delta": None, "tolerance": 100,
                    "missing": None, "detail": {"percent_over_100": True}})
        # S10 p format
        if reported_p is not None and pm.group(2) in ("0.000", ".000"):
            checks.append({
                "check_id": "", "rule": "S10", "locator": loc, "quote": q,
                "status": "inconsistent", "reported": pm.group(2),
                "recomputed": "<0.001", "delta": None, "tolerance": "format",
                "missing": None, "detail": {"p_printed_as_zero": True}})
        # S6 mean+/-SD with n -> SE
        mm = MEAN_SD_RE.search(q)
        nn = N_RE.search(q)
        if mm and nn:
            sd, n = float(mm.group(2)), float(nn.group(1))
            if n > 1:
                se = sd / math.sqrt(n)
                checks.append({
                    "check_id": "", "rule": "S6", "locator": loc, "quote": q,
                    "status": "unspecified", "reported": {"mean": float(mm.group(1)),
                                                          "sd": sd, "n": n},
                    "recomputed": round(se, 6), "delta": None,
                    "tolerance": "error bar label must say SD or SE",
                    "missing": "error-bar label", "detail": {"kind": "sd_se"}})
    # S8 table row sums, S3 CI width vs SE
    for t in tables:
        for row in t["rows"]:
            label = key(row["cells"][0] if row["cells"] else "")
            if re.search(r"mean|median|age|score|rate|比例|均|中位|年龄|评分", label):
                continue  # means do not add up; only counts do
            nums = []
            for cell in row["cells"][1:]:
                mnum = re.fullmatch(r"-?\d+(?:\.\d+)?", cell.replace(",", ""))
                if mnum:
                    nums.append(float(cell.replace(",", "")))
                else:
                    nums = []
                    break
            if len(nums) >= 3:
                total = nums[-1]
                parts = sum(nums[:-1])
                checks.append({
                    "check_id": "", "rule": "S8", "locator": "%s:%s:r%d" %
                    (doc_name, t["table_id"], row["row"]), "quote": " | ".join(row["cells"]),
                    "status": "consistent" if abs(parts - total) <= 0.5 else "inconsistent",
                    "reported": total, "recomputed": round(parts, 6),
                    "delta": round(abs(parts - total), 6), "tolerance": 0.5,
                    "missing": None, "detail": {"cells": row["cells"],
                                                "line": row["line"]}})
    for i, c in enumerate(checks, 1):
        c["check_id"] = "K-%03d" % i
    return checks


def _decimals(text):
    m = re.search(r"\d+\.(\d+)", text or "")
    return len(m.group(1)) if m else 0


def infer_design(text):
    t = key(text)
    ev = []
    # Prefer the study's own self-description. A design word that appears only in
    # a citation or background sentence ("several cohort studies report") must not
    # win over the design the study actually ran.
    self_desc = []
    for m in re.finditer(r"(this (?:was|is) (?:an? )?|we (?:conducted|performed|did) "
                         r"(?:an? )?|a )([a-z-]+(?: [a-z-]+)?) (?:study|survey|analysis|"
                         r"trial|cohort|cross-sectional)", t):
        self_desc.append(m.group(0))
    sd = " ".join(self_desc)
    def has(pat, src):
        return re.search(pat, src)
    if has(r"randomi[sz]ed|randomly assigned|随机分组|随机分为", sd) or \
            has(r"(?:this (?:was|is) (?:an? )?|we (?:conducted|performed) (?:an? )?)"
                r"randomi[sz]ed", t):
        ev.append("randomised")
    if has(r"cross-?sectional|横断面|现况调查", sd) or \
            re.search(r"this (?:was|is) (?:an? )?two-centre cross-sectional|"
                      r"this (?:was|is) (?:an? )?cross-sectional", t):
        ev.append("cross_sectional")
    if has(r"case-?control|病例对照", sd):
        ev.append("case_control")
    if has(r"cohort|prospective", sd) or re.search(
            r"this (?:was|is) (?:an? )?prospective|prospective (?:single-centre )?cohort", t):
        ev.append("cohort")
    if has(r"\bmice\b|\brats?\b|\bmurine\b|小鼠|大鼠|动物", sd):
        ev.append("animal")
    if has(r"cell line|in vitro|细胞系|细胞实验", sd):
        ev.append("cell")
    if has(r"secondary analysis|post-?hoc analysis|二次分析", sd):
        ev.append("secondary")
    if has(r"qualitative|interview|质性|访谈", sd):
        ev.append("qualitative")
    # fall back to whole-text detection only when self-description found nothing
    if not ev:
        if re.search(r"randomi[sz]ed|randomly assigned|随机分组|随机分为", t):
            ev.append("randomised")
        elif re.search(r"cross-?sectional|横断面|现况调查", t):
            ev.append("cross_sectional")
        elif re.search(r"case-?control|病例对照", t):
            ev.append("case_control")
        elif re.search(r"cohort|队列|随访|followed for|were followed|prospective", t):
            ev.append("cohort")
        elif re.search(r"\bmice\b|\brats?\b|\bmurine\b|小鼠|大鼠|动物", t):
            ev.append("animal")
        elif re.search(r"cell line|in vitro|细胞系|细胞实验", t):
            ev.append("cell")
        elif re.search(r"secondary analysis|post-?hoc analysis|二次分析", t):
            ev.append("secondary")
        elif re.search(r"qualitative|interview|质性|访谈", t):
            ev.append("qualitative")
    if "randomised" in ev:
        design = "rct"
    elif "case_control" in ev:
        design = "case_control"
    elif "cohort" in ev:
        design = "cohort"
    elif "cross_sectional" in ev:
        design = "cross_sectional"
    elif "animal" in ev:
        design = "animal"
    elif "cell" in ev:
        design = "cell"
    elif "secondary" in ev:
        design = "secondary"
    elif "qualitative" in ev:
        design = "qualitative"
    else:
        design = "unknown"
    return design, ev


def absence_scan(lines, sections, design):
    # Join first: a phrase can wrap across a line break, so per-line matching
    # would report a false absence.
    offsets, cursor = [], 0
    parts = []
    for row in lines:
        t = key(row["text"])
        offsets.append((cursor, cursor + len(t), row["line"]))
        parts.append(t)
        cursor += len(t) + 1
    full = " ".join(parts)

    def line_at(pos):
        for start, end, ln in offsets:
            if start <= pos <= end:
                return ln
        return offsets[-1][2] if offsets else 1

    out = []
    for eid, ekey, terms in ABSENCE:
        hits = []
        for term in terms:
            start = 0
            low = term.lower()
            while True:
                pos = full.find(low, start)
                if pos < 0:
                    break
                ln = line_at(pos)
                hits.append({"term": term, "locator_hint": "L%d" % ln,
                             "section": section_at(ln, sections)})
                start = pos + len(low)
                if len(hits) >= 8:
                    break
            if len(hits) >= 8:
                break
        applies = ABSENCE_APPLIES.get(eid)
        applicable = True if applies is None else (design in applies)
        if not applicable:
            state = "not_applicable"
        elif hits:
            state = "reported"
        else:
            state = "absent"
        out.append({
            "element_id": eid, "element": ekey, "design": design,
            "applicable": applicable, "state": state,
            "terms": terms, "hits": len(hits),
            "hit_locations": hits[:6],
        })
    return out


# --- C* cross-section numeric conflict (same quantity, different value) -----
QUANT_PATTERNS = [
    ("proportion", PCT_RE, 1),
    ("estimate", re.compile(r"\b(?:a?OR|a?RR|a?HR|β|beta|HR|RR|OR)\s*=\s*"
                            r"(-?\d+(?:\.\d+)?)", re.I), 1),
    ("p", P_RE, 2),
    ("mean", re.compile(r"(?:mean|平均值?|均数)\D{0,12}(-?\d+(?:\.\d+)?)", re.I), 1),
]
N_DECL_RE = re.compile(r"(?:n\s*=\s*|\bof\s+)(\d{2,6})\b")
_CITE_RE = re.compile(r"\[(\d{1,3})(?:\s*[-–,]\s*(\d{1,3}))?\]")
STOP = {"the", "and", "for", "with", "was", "were", "that", "this", "from", "than",
        "into", "among", "between", "group", "groups", "total", "overall"}


def _content_tokens(text):
    toks = re.findall(r"[A-Za-z\u4e00-\u9fff]{3,}", key(text))
    return {t for t in toks if t not in STOP}


def _label_before(text, pos, back=44):
    """Content tokens immediately before a number, the local name of the
    quantity (e.g. 'prevalence of hypertension was'). Two numbers are the same
    quantity only when this label matches; this is what keeps '28% high-load'
    from colliding with '19% low-load' in the same sentence."""
    window = key(text)[max(0, pos - back):pos]
    return _content_tokens(window)


def numeric_conflicts(claims, doc_name):
    """Pair the *same named quantity* reported with different values. A pair is
    only a conflict when the two numbers carry a matching local label and come
    from different sentences, so two groups in one sentence do not collide."""
    out = []
    for quant, rx, gi in QUANT_PATTERNS:
        hits = []
        for c in claims:
            q = c["quote"]
            for m in rx.finditer(q):
                try:
                    val = float(m.group(gi))
                except Exception:
                    continue
                # "95% CI" / "95% confidence interval" is the interval level, not
                # a reported proportion.
                tail = q[m.end():m.end() + 14]
                if quant == "proportion" and re.match(
                        r"\s*(?:%|percent)?\s*(?:ci|confidence|置信)", tail, re.I):
                    continue
                hits.append({"locator": c["locator"], "line": c["line"],
                             "value": val, "quote": q,
                             "label": _label_before(q, m.start())})
        for i in range(len(hits)):
            for j in range(i + 1, len(hits)):
                a, b = hits[i], hits[j]
                if a["value"] == b["value"] or a["quote"] == b["quote"]:
                    continue
                la, lb = a["label"], b["label"]
                if not la or not lb:
                    continue
                jac = len(la & lb) / float(len(la | lb))
                if jac < 0.5:
                    continue
                out.append({
                    "conflict_id": "", "quantity": quant,
                    "shared_terms": sorted(la & lb)[:6],
                    "first": {"locator": a["locator"], "value": a["value"],
                              "quote": a["quote"][:200]},
                    "second": {"locator": b["locator"], "value": b["value"],
                               "quote": b["quote"][:200]},
                    "delta": round(abs(a["value"] - b["value"]), 6),
                })
    seen, uniq = set(), []
    for c in out:
        k = (c["quantity"], c["first"]["locator"], c["first"]["value"],
             c["second"]["locator"], c["second"]["value"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    for i, c in enumerate(uniq, 1):
        c["conflict_id"] = "X-%03d" % i
    return uniq


# --- C* n reconciliation across flow / abstract / table --------------------
def n_reconciliation(claims, tables, doc_name):
    """Collect every analysed-n statement and report the distinct values, so a
    table n that disagrees with the abstract n is a machine-visible conflict."""
    observed = {}
    for c in claims:
        for m in N_DECL_RE.finditer(c["quote"]):
            observed.setdefault(int(m.group(1)), []).append(
                {"locator": c["locator"], "quote": c["quote"][:200],
                 "section": c["section"]})
    for t in tables:
        for row in t["rows"]:
            label = key(row["cells"][0] if row["cells"] else "")
            if re.search(r"\bn\b|total|合计|人数|例数", label):
                for cell in row["cells"][1:]:
                    if re.fullmatch(r"\d{2,6}", cell.strip()):
                        observed.setdefault(int(cell.strip()), []).append(
                            {"locator": "%s:%s:r%d" % (doc_name, t["table_id"], row["row"]),
                             "quote": " | ".join(row["cells"]), "section": "table"})
    values = sorted(observed)
    groups = {str(v): observed[v] for v in values}
    return {"values": values, "n": len(values), "groups": groups,
            "candidate_conflict": len(values) > 1}


# --- C* inference consistency: p / CI / multiplicity / model-variable -------
def inference_consistency(claims, tables, design, doc_name):
    """Machine-derivable inference defects the model would otherwise eyeball."""
    """Machine-derivable inference defects the model would otherwise eyeball."""
    out = []
    for c in claims:
        q = c["quote"]
        pm = P_RE.search(q)
        reported_p = float(pm.group(2)) if pm else None
        ci = CI_RE.search(q)
        # C1: significance word disagrees with reported p
        sig_word = re.search(r"significant|显著", q, re.I)
        nonsig_word = re.search(r"non-?significant|not significant|不显著|无统计学差异",
                                q, re.I)
        if reported_p is not None and (sig_word or nonsig_word):
            is_sig = reported_p < 0.05
            claims_sig = bool(sig_word) and not bool(nonsig_word)
            if is_sig != claims_sig:
                out.append({"rule": "C1", "locator": c["locator"], "quote": q,
                            "status": "inconsistent",
                            "detail": {"reported_p": reported_p,
                                       "text_claims_significant": claims_sig}})
        # C2: CI excludes null but p >= 0.05, or CI includes null but p < 0.05
        if ci is not None and reported_p is not None:
            lo, hi = float(ci.group(1)), float(ci.group(2))
            ratio = bool(RATIO_RE.search(q))
            excludes_null = (not (lo <= 1 <= hi)) if ratio else (not (lo <= 0 <= hi))
            sig = reported_p < 0.05
            if sig != excludes_null:
                out.append({"rule": "C2", "locator": c["locator"], "quote": q,
                            "status": "inconsistent",
                            "detail": {"p": reported_p, "ci": [lo, hi],
                                       "ci_excludes_null": excludes_null,
                                       "ratio_scale": ratio}})
        # C3: causal verb with a design that cannot by itself support causation.
        _c3 = re.search(r"\b(causes?|caused|causing|leads? to|results? in|drives?|"
                        r"reduces?|increases?|improves?)\b|"
                        r"导致|引起|降低|升高|改善", q, re.I)
        # "a leading cause of", "risk factor for" are background framing, not an
        # author causal claim, so they never fire.
        _frame = re.search(r"leading cause|risk factor|associated with|"
                           r"leading (?:modifiable )?(?:risk|factor)", q, re.I)
        if _c3 and not _frame and design in (
                        "cross_sectional", "case_control", "cohort", "secondary", "unknown"):
            # only when the manuscript itself does not already hedge
            if not re.search(r"associat|correlat|suggests?|may|可能|相关|提示", q, re.I):
                out.append({"rule": "C3", "locator": c["locator"], "quote": q,
                            "status": "inconsistent",
                            "detail": {"design": design, "non_causal_design": True}})
    # C4: multiple pairwise tests with no correction word anywhere. Count the
    # outcomes enumerated after "tests for X, Y and Z", not just sentences.
    n_tests = 0
    for c in claims:
        q = c["quote"]
        m = re.search(r"t tests? for ([^.;]+)", q, re.I)
        if m:
            n_tests += len(re.split(r",|\band\b|、|，", m.group(1)))
        elif re.search(r"\bt\s*test|t检验|卡方|χ2|chi-?squared", q, re.I):
            n_tests += 1
    corrected = any(re.search(r"bonferroni|holm|tukey|校正|多重|adjust", c["quote"], re.I)
                    for c in claims)
    if n_tests >= 3 and not corrected:
        loc = next((c["locator"] for c in claims
                    if re.search(r"t tests? for", c["quote"], re.I)), claims[0]["locator"])
        q = next((c["quote"] for c in claims
                  if re.search(r"t tests? for", c["quote"], re.I)), q)
        out.append({"rule": "C4", "locator": loc, "quote": q,
                    "status": "inconsistent",
                    "detail": {"pairwise_tests": n_tests, "correction_found": False}})
    # C5: a continuous variable split at the median and then used as a grouping
    for c in claims:
        q = c["quote"]
        if re.search(r"median", q, re.I) and re.search(
                r"split|divided|dichotom|group|分组|切点|threshold|cut-?point|二分", q, re.I):
            out.append({"rule": "C5", "locator": c["locator"], "quote": q,
                        "status": "inconsistent",
                        "detail": {"median_split": True}})
    # C6: post-hoc subgroup estimates reported with no interaction test. A
    # within-group p or CI is not evidence that the subgroup differs.
    has_interaction = any(re.search(r"interaction|交互作用|交互检验", c["quote"], re.I)
                          for c in claims)
    if not has_interaction:
        sub = [c for c in claims
               if re.search(r"post-?hoc|subgroup|stratif|亚组|分层", c["quote"], re.I)
               and re.search(r"\bOR\b|\bRR\b|\bHR\b|odds ratio|risk ratio",
                             c["quote"], re.I)]
        if sub:
            sc = sub[0]
            out.append({"rule": "C6", "locator": sc["locator"], "quote": sc["quote"],
                        "status": "inconsistent",
                        "detail": {"subgroup_estimates": len(sub),
                                   "interaction_test_found": False}})
    seen, uniq = set(), []
    for c in out:
        k = (c["rule"], c["locator"], c["quote"][:60])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    for i, c in enumerate(uniq, 1):
        c["check_id"] = "I-%03d" % i
    return uniq


def citation_argument_checks(claims, lines, sections, design, doc_name):
    """Deterministic citation-integrity and argument-strength checks.

    These reach the `citation_support` and `argument` review categories that the
    arithmetic, absence and inference engines never touch. Every rule fires only
    on a mechanical marker, so a manuscript that is clean produces no item.
    """
    out = []
    ref_rng = sections.get("references")
    ref_lines = [r for r in lines if ref_rng
                 and ref_rng["start_line"] <= r["line"] <= ref_rng["end_line"]]
    ref_ids = set()
    for r in ref_lines:
        m = re.match(r"\s*(\d{1,3})[.)]\s+\S", r["text"])
        if m:
            ref_ids.add(int(m.group(1)))
    body = "\n".join(r["text"] for r in lines
                     if not (ref_rng and ref_rng["start_line"] <= r["line"]
                             <= ref_rng["end_line"]))
    numeric_style = bool(_CITE_RE.search(body)) or bool(ref_ids)
    author_year = bool(re.search(r"\([A-Z][A-Za-z]+(?:\s+et al\.?)?,?\s+\d{4}\)", body))
    # CIT-04: an in-text numeric citation with no matching reference entry.
    cited = {}
    for r in lines:
        if ref_rng and ref_rng["start_line"] <= r["line"] <= ref_rng["end_line"]:
            continue
        for m in _CITE_RE.finditer(r["text"]):
            for g in (m.group(1), m.group(2)):
                if g:
                    cited.setdefault(int(g), []).append(
                        {"locator": "%s:L%d" % (doc_name, r["line"]),
                         "quote": r["text"].strip()})
    for num, cs in sorted(cited.items()):
        if num not in ref_ids:
            c = cs[0]
            out.append({"rule": "CIT-04", "locator": c["locator"], "quote": c["quote"],
                        "status": "inconsistent",
                        "detail": {"citation_index": num, "in_reference_list": False}})
    # CIT-05: numbered reference entries the body text never cites (numeric style
    # only, so an author-year manuscript cannot be flagged by construction).
    if ref_ids and not author_year:
        uncited = sorted(ref_ids - set(cited))
        if uncited:
            first = min(uncited)
            r0 = next((r for r in ref_lines
                       if re.match(r"\s*%d[.)]" % first, r["text"])), None)
            if r0:
                out.append({"rule": "CIT-05",
                            "locator": "%s:L%d" % (doc_name, r0["line"]),
                            "quote": r0["text"].strip()[:160],
                            "status": "inconsistent",
                            "detail": {"uncited_reference_ids": uncited[:10],
                                       "reference_count": len(ref_ids)}})
    bounded = design in ("cross_sectional", "case_control", "secondary", "unknown")
    for c in claims:
        q = c["quote"]
        # ARG-03: bounded sample generalised to a wider population.
        if bounded and re.search(
                r"generali[sz]|extrapolat|推广|适用于所有|"
                r"all (?:hospital |the )?(?:staff|patients|nurses|adults|workers)\b", q, re.I):
            out.append({"rule": "ARG-03", "locator": c["locator"], "quote": q,
                        "status": "inconsistent",
                        "detail": {"design": design, "generalisation": True}})
        # ARG-01: proof/establishment wording on a design that cannot prove it.
        if bounded and (re.search(r"\b(?:prove[sd]?|establish(?:es|ed)?|demonstrates?)\b"
                                  r"[^.;]{0,40}\bcaus", q, re.I)
                        or re.search(r"证明[^。；]{0,20}(?:导致|引起|因果)|证实[^。；]{0,20}因果", q)):
            out.append({"rule": "ARG-01", "locator": c["locator"], "quote": q,
                        "status": "inconsistent",
                        "detail": {"design": design, "proof_wording": True}})
    seen, uniq = set(), []
    for c in out:
        k = (c["rule"], c["locator"], c["quote"][:60])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    for i, c in enumerate(uniq, 1):
        c["check_id"] = "J-%03d" % i
    return uniq


def model_diagnostics(claims, doc_name):
    """Two model-fit facts a reviewer must check but that plain reading skips:
    events per variable for a fitted regression, and whether a dichotomised
    cut-point carries a source. Both are mechanical when the numbers exist.
    """
    out = []
    text = " ".join(c["quote"] for c in claims)
    events = None
    for c in claims:
        m = re.search(r"(\d+)\s+participants?\s+(?:developed|had|experienced)|"
                      r"(\d+)\s+(?:incident|new)\s+(?:cases|events)|"
                      r"(\d+)\s+(?:events|outcomes)\b", c["quote"], re.I)
        if m:
            events = int(next(g for g in m.groups() if g))
            ev_loc = c["locator"]
            ev_quote = c["quote"]
            break
    # Covariates named in an explicit model sentence only, so a sentence about
    # tests or exclusion criteria cannot inflate the variable count.
    cov = set()
    model_loc, model_quote = None, None
    for c in claims:
        q = c["quote"]
        if not re.search(r"logistic|logit|cox|linear regression|regression model|"
                         r"回归模型|logistic回归", q, re.I):
            continue
        model_loc, model_quote = c["locator"], q
        for m in re.finditer(r"with\s+(.{10,200}?)\s+as covariates", q, re.I):
            for part in re.split(r",|，| and |、", m.group(1)):
                w = part.strip().strip(".")
                if 2 <= len(w) <= 40 and not re.search(r"\d", w):
                    cov.add(w.lower())
        for m in re.finditer(r"adjust(?:ed)? for\s+(.{10,200}?)(?:\.|;|$)", q, re.I):
            for part in re.split(r",|，| and |、", m.group(1)):
                w = part.strip().strip(".")
                if 2 <= len(w) <= 40 and not re.search(r"\d", w):
                    cov.add(w.lower())
    n_cov = len(cov)
    if events and n_cov >= 2 and re.search(r"logistic|logit|cox|regression", text, re.I):
        epv = events / float(n_cov)
        if epv < 10:
            # Anchor the defect at the model specification, which is what must
            # change; the event count is carried in the detail, not the locator.
            out.append({"rule": "STA-15",
                        "locator": model_loc or ev_loc,
                        "quote": (model_quote or ev_quote)[:200],
                        "status": "inconsistent",
                        "detail": {"events": events, "covariates": n_cov,
                                   "covariate_names": sorted(cov),
                                   "events_per_variable": round(epv, 2),
                                   "threshold": 10,
                                   "event_locator": ev_loc}})
    # a dichotomised continuous variable presented as a clinical threshold with
    # no source: "dichotomised at X" / "divided at the median" + a label claim.
    for c in claims:
        q = c["quote"]
        if re.search(r"dichotom|divided into|split at|cut-?point|二分|分组", q, re.I) \
                and re.search(r"threshold|obesity|cut-?off|界值|切点|阈值", q, re.I) \
                and not re.search(r"\[|\bet al\b|guideline|WHO|defined by|指南", q):
            out.append({"rule": "VAR-09", "locator": c["locator"], "quote": q,
                        "status": "inconsistent",
                        "detail": {"cut_point_without_source": True}})
    seen, uniq = set(), []
    for c in out:
        k = (c["rule"], c["locator"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    for i, c in enumerate(uniq, 1):
        c["check_id"] = "M-%03d" % i
    return uniq


def load_requirements(case, task_text):
    reqs = []
    for raw in (task_text or "").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^(?:[-*+]|\d+[.)]|\[\s*[xX ]?\s*\])\s*(.+)$", s)
        if m:
            txt = m.group(1).strip()
        elif re.search(r"审查|检查|核对|评估|判断|review|check|verify|assess|evaluate|"
                       r"identify|must|required", s, re.I) and len(s) >= 8:
            txt = s
        else:
            continue
        txt = re.sub(r"\s+", " ", txt).strip()
        if len(txt) >= 6:
            reqs.append(txt[:400])
    if not reqs and isinstance(case, dict):
        for k in ("review_facets", "checks", "requirements", "focus", "must_check"):
            val = case.get(k)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, str):
                        reqs.append(item[:400])
                    elif isinstance(item, dict):
                        reqs.append(str(item.get("text") or item.get("name")
                                         or item.get("id") or item)[:400])
            elif isinstance(val, str):
                reqs.append(val[:400])
    if not reqs:
        reqs = [
            "审查研究设计类型与所回答的研究问题是否匹配",
            "审查暴露、结局、协变量与分组变量的定义与编码是否一致",
            "审查统计方法与数据结构和分布假设是否匹配",
            "审查样本量估算依据与实际入组、失访处理",
            "审查效应量、置信区间、精确 p 值与统计量自由度是否一致",
            "核对摘要、正文与表格中的同一数值是否一致",
            "区分事实错误、证据不足、规范缺项与建议性意见",
            "对无法确认的条目标记待复核，不凭空补结论",
        ]
    out, seen = [], set()
    for txt in reqs[:20]:
        k = key(txt)[:90]
        if k in seen:
            continue
        seen.add(k)
        facet = infer_facet(txt)
        out.append({"id": "REQ-%02d" % (len(out) + 1), "text": txt,
                    "required": True, "facet": facet})
    return out


FACET_WORDS = [
    ("design", ["设计", "对照", "随机", "盲法", "偏倚", "design", "control", "randomi",
                "blind", "bias"]),
    ("variables", ["变量", "定义", "编码", "切点", "单位", "缺失", "variable", "definition",
                   "coding", "cut-point", "unit", "missing"]),
    ("statistics", ["统计", "检验", "p值", "p 值", "置信", "区间", "多重", "交互",
                    "statistic", "p-value", "confidence", "interval", "multiple",
                    "interaction", "model"]),
    ("sample_size", ["样本量", "效能", "把握度", "入组", "失访", "sample size", "power",
                     "enrol", "attrition", "dropout"]),
    ("reporting", ["报告", "效应量", "精确", "自由度", "图表", "规范", "report",
                   "effect size", "exact", "degrees of freedom", "table", "figure"]),
]


def infer_facet(text):
    t = key(text)
    for facet, words in FACET_WORDS:
        if any(w in t for w in words):
            return facet
    return "reporting"


def line_for_text(text, lines, sections, fallback_section=None):
    t = key(text)
    for row in lines:
        if len(t) >= 12 and t[:40] in key(row["text"]):
            return row["line"]
    tokens = re.findall(r"[A-Za-z\u4e00-\u9fff]{3,}", text)[:8]
    best, best_score = None, 0
    for row in lines:
        lt = key(row["text"])
        score = sum(1 for w in tokens if w.lower() in lt)
        if score > best_score:
            best, best_score = row["line"], score
    if best and best_score >= 2:
        return best
    if fallback_section and fallback_section in sections:
        return sections[fallback_section]["start_line"]
    return lines[0]["line"] if lines else None


def _absence_anchor(lines, sections, element_id):
    """Pick a substantive sentence line for an omission finding.

    An omitted element has no line of its own, so the review anchors it on the
    section where it belongs (methods for design/analysis elements, results for
    reporting ones) at the first real sentence, never a heading or a blank.
    """
    want = "results" if element_id in ("A8", "A9", "A13", "A14") else "methods"
    rng = sections.get(want) or sections.get("methods") or {}
    lo = rng.get("start_line", 1)
    hi = rng.get("end_line", lo)
    for r in lines:
        if lo <= r["line"] <= hi and r["text"].strip() \
                and not r["text"].lstrip().startswith("#") \
                and len(r["text"].strip()) >= 20:
            return r["line"]
    # fallback: first non-heading line anywhere
    for r in lines:
        if r["text"].strip() and not r["text"].lstrip().startswith("#"):
            return r["line"]
    return lines[0]["line"] if lines else 1


def build_queue(claims, checks, absence, reqs, lines, sections, doc_name,
                conflicts=None, ninfo=None, inferences=None, citarg=None,
                diag=None):
    items, seen = [], set()

    def add(tier, kind, facet, item, locator, line=None, claim_id=None,
            source="", requirement_id=None, check_id=None, element_id=None,
            quote=""):
        sig = (kind, locator, key(item)[:100])
        if sig in seen:
            return False
        seen.add(sig)
        items.append({
            "queue_id": "Q-%03d" % (len(items) + 1), "tier": tier, "kind": kind,
            "facet": facet, "item": item, "locator": locator, "line": line,
            "claim_id": claim_id, "source": source,
            "requirement_id": requirement_id, "check_id": check_id,
            "element_id": element_id, "quote": quote,
        })
        return True

    def tier1_full():
        return sum(1 for q in items if q["tier"] == 1) >= 40

    by_claim = {c["claim_id"]: c for c in claims}
    by_check = {}
    for k in checks:
        by_check.setdefault(k["locator"], []).append(k)

    # (a) every task requirement
    for r in reqs:
        fallback = "methods" if r["facet"] in ("statistics", "sample_size") else "results"
        line = line_for_text(r["text"], lines, sections, fallback)
        add(1, "requirement", r["facet"], r["text"],
            "%s:L%d" % (doc_name, line) if line else "", line,
            source=r["id"], requirement_id=r["id"])

    # (b) one arithmetic check per facet-worthy rule
    for rule, facet in (("S4", "statistics"), ("S2", "reporting"), ("S7", "reporting"),
                        ("S1", "reporting"), ("S8", "reporting"), ("S10", "reporting")):
        cand = [k for k in checks if k["rule"] == rule]
        if not cand:
            continue
        k = sorted(cand, key=lambda x: (x["status"] != "inconsistent", x["locator"]))[0]
        claim = next((c for c in claims if c["locator"] == k["locator"]), None)
        add(1, "stat_check", facet,
            "核对 %s 的算术一致性" % rule, k["locator"],
            claim["line"] if claim else None, claim["claim_id"] if claim else None,
            "stat_check", check_id=k["check_id"], quote=k["quote"])

    # (b2) cross-section numeric conflicts: same named quantity, different value
    for x in conflicts or []:
        add(1, "conflict", "reporting",
            "对账同量跨节冲突 %s" % x["quantity"], x["first"]["locator"],
            None, None, "conflict", check_id=x["conflict_id"],
            quote=x["first"]["quote"])

    # (b3) inference-consistency checks (p/CI, causal verb, multiplicity)
    for c in inferences or []:
        facet = ("design" if c["rule"] == "C3"
                 else "variables" if c["rule"] == "C5"
                 else "statistics")
        add(1, "inference", facet,
            "核对推断一致性 %s" % c["rule"], c["locator"], None, None,
            "inference", check_id=c["check_id"], quote=c["quote"])

    # (b3b) citation integrity and argument strength: the two review categories
    # the arithmetic and absence engines never reach.
    for c in citarg or []:
        facet = "reporting" if c["rule"].startswith("CIT") else "design"
        add(1, "citarg", facet,
            "核对引证/论证 %s" % c["rule"], c["locator"], None, None,
            "citarg", check_id=c["check_id"], quote=c["quote"])

    # (b3c) model diagnostics: events-per-variable and cut-point provenance
    for c in diag or []:
        facet = "statistics" if c["rule"] == "STA-15" else "variables"
        add(1, "diag", facet,
            "核对模型诊断 %s" % c["rule"], c["locator"], None, None,
            "diag", check_id=c["check_id"], quote=c["quote"])

    # (b4) n reconciliation: one item naming the distinct analysed-n values
    if ninfo and ninfo.get("candidate_conflict"):
        loc = (ninfo["groups"][str(ninfo["values"][0])][0]["locator"]
               if ninfo["groups"].get(str(ninfo["values"][0])) else "")
        add(1, "n_reconcile", "sample_size",
            "核对 n 在摘要/正文/表格是否一致", loc, None, None, "n_reconcile",
            quote="distinct analysed-n values: %s" % ninfo["values"])

    # (c) absence candidates, inapplicable ones go to the clean side
    for a in absence:
        if a["state"] == "not_applicable":
            continue
        facet = ("sample_size" if a["element_id"] in ("A1", "A12")
                 else "design" if a["element_id"] in ("A2", "A3", "A4", "A5")
                 else "variables" if a["element_id"] in ("A6", "A10")
                 else "reporting")
        # An omission has no line of its own, so anchor it on a substantive
        # sentence in the section where the element should have appeared, with
        # that sentence as the verbatim quote. A heading line carries no quote
        # and would fail the gate.
        if a["hit_locations"]:
            loc = "%s:%s" % (doc_name, a["hit_locations"][0]["locator_hint"])
            line = int(a["hit_locations"][0]["locator_hint"][1:])
        else:
            line = _absence_anchor(lines, sections, a["element_id"])
            loc = "%s:L%d" % (doc_name, line)
        quote = next((r["text"].strip() for r in lines if r["line"] == line), "")
        add(1, "absence", facet,
            "确认要素 %s(%s) 是否在全文报告" % (a["element_id"], a["element"]),
            loc, line, element_id=a["element_id"],
            source="absence:" + a["element_id"], quote=quote)

    # (d) one representative per facet and per section
    for facet in FACETS:
        pool = [c for c in claims if c["section"] in ("methods", "results")]
        if facet == "design":
            pool = [c for c in claims if c["section"] in ("methods", "introduction")]
        elif facet == "variables":
            pool = [c for c in claims if c["section"] == "methods" and c["has_number"]]
        elif facet == "statistics":
            pool = [c for c in claims if c["has_t"] or c["has_p"]]
        elif facet == "sample_size":
            pool = [c for c in claims if c["has_n"]]
        elif facet == "reporting":
            pool = [c for c in claims if c["section"] == "results"]
        if pool:
            c = sorted(pool, key=lambda x: (-x["has_number"], x["line"]))[0]
            add(1, "facet_anchor", facet, "Walk the %s facet" % facet,
                c["locator"], c["line"], c["claim_id"], "facet_anchor",
                quote=c["quote"])

    for sec in ("abstract", "introduction", "methods", "results", "discussion"):
        pool = [c for c in claims if c["section"] == sec]
        if not pool:
            continue
        c = sorted(pool, key=lambda x: (-x["has_number"], x["line"]))[0]
        add(1, "section", infer_facet(c["quote"]), "Walk the %s section" % sec,
            c["locator"], c["line"], c["claim_id"], sec, quote=c["quote"])

    # (e) every signalled claim
    for c in claims:
        if tier1_full():
            break
        if c["has_p"] or c["has_t"] or c["has_ci"] or c["has_significance"] \
                or c["has_number"]:
            facet = ("statistics" if (c["has_p"] or c["has_t"] or c["has_ci"])
                     else "reporting")
            add(1, "claim", facet, "Adjudicate the reported statistic",
                c["locator"], c["line"], c["claim_id"], "signal", quote=c["quote"])

    queued = {q["claim_id"] for q in items if q["claim_id"]}
    for c in claims:
        if c["claim_id"] in queued:
            continue
        facet = infer_facet(c["quote"])
        add(2, "claim", facet, "Second-pass claim review",
            c["locator"], c["line"], c["claim_id"], "second_pass", quote=c["quote"])
    for c in claims:
        if c["claim_id"] in {q["claim_id"] for q in items}:
            continue
        add(3, "claim", "reporting", "Residual sentence",
            c["locator"], c["line"], c["claim_id"], "residual", quote=c["quote"])
    return items


def completeness(text, lines, sections):
    present = [s for s in SECTION_ORDER if s in sections
               and (s != "abstract" or sections[s].get("heading"))]
    missing = [s for s in SECTION_ORDER if s not in present and s != "references"]
    last = next((r["text"].strip() for r in reversed(lines) if r["text"].strip()), "")
    terminal = bool(re.search(r"[.!?。！？][\"'\u201d\u2019)\]]?\s*$", last))
    refs_tail = bool(re.search(r"references|bibliography|参考文献", (text or "")[-400:], re.I))
    marker = bool(re.search(r"\[(?:truncated|cut|continued)\]|\(\s*truncated\s*\)|"
                            r"全文未完|截断|continued on next page", (text or "")[-800:], re.I))
    truncated = marker or (bool(text) and len(text) > 700 and not terminal and not refs_tail)
    reason = ("explicit truncation marker" if marker else
              "text ends mid-sentence and no reference/conclusion marker"
              if truncated else "")
    return {"sections_present": present, "sections_missing": missing,
            "end_marker": bool(refs_tail or terminal), "truncated": bool(truncated),
            "truncated_reason": reason, "last_line": last[-160:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    input_dir, work = Path(args.input), Path(args.work)
    clean_work(work)
    (work / "text").mkdir(parents=True, exist_ok=True)
    (work / "findings").mkdir(parents=True, exist_ok=True)
    case = read_json(input_dir / "case.json", {}) or {}
    task_path = input_dir / "task.md"
    task_text = (task_path.read_text(encoding="utf-8", errors="replace")
                 if task_path.exists() else "")
    case_id = str(case.get("case_id") or case.get("caseId") or case.get("id") or "UNKNOWN")
    contract = case.get("output_contract") or case.get("outputContract") or {}
    allow_ocr = False
    rp = input_dir / "environment" / "resources.yaml"
    if rp.exists():
        allow_ocr = "tesseract" in rp.read_text(encoding="utf-8", errors="replace").lower()
    files = find_inputs(input_dir)
    primary = pick_manuscript(files)
    docs, degraded = [], []
    for path in files:
        if path.suffix.lower() not in TEXT_EXT | PDF_EXT | BIN_EXT:
            continue
        pages, notes = extract_doc(path, allow_ocr=allow_ocr)
        lines = build_lines(pages)
        text = "\n".join(r["text"] for r in lines)
        pages_n = max(1, len(pages))
        ratio = len(text.strip()) / float(pages_n)
        scanned = path.suffix.lower() in PDF_EXT and ratio < 200
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.name)
        (work / "text" / (stem + ".txt")).write_text(text, encoding="utf-8")
        dump(work / "text" / (stem + ".lines.json"),
             {"doc": path.name, "line_count": len(lines), "page_count": pages_n,
              "line_map": not scanned, "scanned": scanned, "lines": lines})
        docs.append({"name": path.name, "text_path": "text/" + stem + ".txt",
                     "lines_path": "text/" + stem + ".lines.json", "chars": len(text),
                     "pages": pages_n, "chars_per_page": round(ratio, 1),
                     "scanned": scanned, "line_map": not scanned,
                     "notes": list(dict.fromkeys(notes)),
                     "is_primary": bool(primary and path == primary)})
        degraded.extend("%s:%s" % (path.name, n) for n in notes)
        if scanned:
            degraded.append("scanned_no_text_layer:" + path.name)
    if not docs:
        degraded.append("no_manuscript_found")
        dump(work / "text" / "none.lines.json",
             {"doc": "none", "line_count": 1, "page_count": 0, "line_map": True,
              "lines": [{"line": 1, "page": 1, "para": 1, "text": ""}]})
        (work / "text" / "none.txt").write_text("", encoding="utf-8")
        docs = [{"name": "none", "text_path": "text/none.txt",
                 "lines_path": "text/none.lines.json", "chars": 0, "pages": 0,
                 "chars_per_page": 0.0, "scanned": False, "line_map": True,
                 "notes": [], "is_primary": True}]
    primary_doc = next((d for d in docs if d["is_primary"]), docs[0])
    pdata = read_json(work / primary_doc["lines_path"], {}) or {}
    plines = pdata.get("lines") or [{"line": 1, "page": 1, "para": 1, "text": ""}]
    ptext = (work / primary_doc["text_path"]).read_text(encoding="utf-8", errors="replace")
    sections, sec_conf = find_sections(plines)
    tables = find_tables(plines)
    claims = make_claims(primary_doc["name"], plines, sections, primary_doc["line_map"])
    checks = stat_checks(claims, tables, primary_doc["name"])
    design, design_ev = infer_design(ptext)
    absence = absence_scan(plines, sections, design)
    conflicts = numeric_conflicts(claims, primary_doc["name"])
    ninfo = n_reconciliation(claims, tables, primary_doc["name"])
    inferences = inference_consistency(claims, tables, design, primary_doc["name"])
    citarg = citation_argument_checks(claims, plines, sections, design, primary_doc["name"])
    diag = model_diagnostics(claims, primary_doc["name"])
    reqs = load_requirements(case, task_text)
    queue = build_queue(claims, checks, absence, reqs, plines, sections,
                        primary_doc["name"], conflicts=conflicts, ninfo=ninfo,
                        inferences=inferences, citarg=citarg, diag=diag)
    comp = completeness(ptext, plines, sections)
    tier1 = [q for q in queue if q["tier"] == 1]
    batches = max(1, (len(tier1) + 7) // 8) if tier1 else 0
    doc_name = primary_doc["name"]
    for k in checks:
        if ":" in k["locator"] and not k["locator"].startswith(doc_name):
            k["locator"] = doc_name + ":" + k["locator"].split(":", 1)[1]
    inventory = {
        "case_id": case_id, "task_present": task_path.exists(), "docs": docs,
        "primary_doc": doc_name,
        "tools": {"pdftotext": bool(shutil.which("pdftotext")),
                  "pypdf": _has_pypdf(), "ocr_allowed": allow_ocr},
        "design_type": design, "design_evidence": design_ev,
        "degraded": sorted(set(degraded)), "output_contract": contract,
        "counts": {"docs": len(docs), "chars": sum(d["chars"] for d in docs),
                   "claims": len(claims), "stat_checks": len(checks),
                   "inconsistent": sum(1 for k in checks if k["status"] == "inconsistent"),
                   "conflicts": len(conflicts), "inferences": len(inferences),
                   "citation_argument": len(citarg), "model_diagnostics": len(diag),
                   "n_distinct": ninfo.get("n", 0),
                   "requirements": len(reqs), "queue": len(queue),
                   "tier1": len(tier1), "tables": len(tables)},
        "text_completeness": comp, "section_confidence": sec_conf,
        "generated_at": "not_recorded",
    }
    dump(work / "input_inventory.json", inventory)
    dump(work / "sections.json", {"sections": sections, "tables": tables,
                                  "section_confidence": sec_conf})
    dump(work / "claims.json", {"case_id": case_id, "claims": claims})
    dump(work / "stat_checks.json", {"case_id": case_id, "checks": checks})
    dump(work / "absence_scan.json", {"case_id": case_id, "design": design,
                                      "elements": absence})
    dump(work / "numeric_conflicts.json", {"case_id": case_id,
                                           "conflicts": conflicts})
    dump(work / "inference_checks.json", {"case_id": case_id, "design": design,
                                          "checks": inferences,
                                          "n_reconciliation": ninfo})
    dump(work / "citation_argument.json", {"case_id": case_id, "design": design,
                                           "checks": citarg})
    dump(work / "model_diagnostics.json", {"case_id": case_id, "checks": diag})
    dump(work / "requirements.json", {"case_id": case_id, "requirements": reqs})
    dump(work / "queue.json", {"case_id": case_id, "queue": queue, "batch_size": 8,
                               "batches": batches, "tier1": len(tier1),
                               "tier1_ids": [q["queue_id"] for q in tier1]})
    print("prepare: case_id=%s docs=%d chars=%d sections=%d design=%s truncated=%s"
          % (case_id, len(docs), inventory["counts"]["chars"], len(sections),
             design, comp["truncated"]))
    print("stat_checks: total=%d inconsistent=%d indeterminate=%d"
          % (len(checks), inventory["counts"]["inconsistent"],
             sum(1 for k in checks if k["status"] == "indeterminate")))
    print("absence: absent=%d reported=%d not_applicable=%d"
          % (sum(1 for a in absence if a["state"] == "absent"),
             sum(1 for a in absence if a["state"] == "reported"),
             sum(1 for a in absence if a["state"] == "not_applicable")))
    print("conflicts: total=%d  inferences: total=%d  n_distinct=%d"
          % (len(conflicts), len(inferences), ninfo.get("n", 0)))
    if inventory["degraded"]:
        print("degraded: " + ", ".join(inventory["degraded"]))
    print("queue: total=%d tier1=%d batches=%d" % (len(queue), len(tier1), batches))
    print("NEXT ACTION: adjudicate the %d tier-1 item(s) listed in queue.json "
          "tier1_ids, in %d batch(es) of 8; write %s/findings/batch_01.json, then "
          "run finalize_result.py. Tier 2/3 are optional depth and are not needed "
          "for status=success."
          % (len(tier1), batches, work))
    return 0


def _has_pypdf():
    try:
        import pypdf  # noqa: F401
        return True
    except Exception:
        return False


if __name__ == "__main__":
    sys.exit(main())
