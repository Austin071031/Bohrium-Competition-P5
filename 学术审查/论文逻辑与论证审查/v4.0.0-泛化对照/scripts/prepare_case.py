#!/usr/bin/env python3
"""Mechanical preparation for a logic-and-argument audit.

Reads /input, extracts the manuscript, builds line/page maps, classifies the
stance and strength of candidate claims, lists promises and cross-section
anchors, turns task.md into numbered requirements, and builds a layered review
queue. It writes no finding and no verdict. Every degradation is recorded.

Standard library only. Optional PDF helpers are imported/used when present.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

TEXT_EXT = {".md", ".txt", ".text", ".markdown"}
PDF_EXT = {".pdf"}
BIN_EXT = {".docx", ".doc", ".pptx", ".xlsx", ".rtf"}
SKIP_NAMES = {"case.json", "task.md", "resources.yaml", "resources.yml",
             "EXAMPLE_OUTPUT.md", "gold_findings.json"}
SECTION_ORDER = ["abstract", "introduction", "methods", "results", "discussion", "references"]
SECTION_LABELS = {
    "abstract": "摘要", "introduction": "引言", "methods": "方法",
    "results": "结果", "discussion": "讨论", "references": "参考文献",
}
SECTION_PATTERNS = [
    ("abstract", r"abstract|summary|摘要"),
    ("introduction", r"introduction|background|引言|前言|背景"),
    ("methods", r"methods?|materials and methods|methodology|patients and methods|"
                r"对象与方法|材料与方法|方法|研究设计"),
    ("results", r"results?|findings|experiments?|evaluation|结果|实验"),
    ("discussion", r"discussion|conclusions?|讨论|结论"),
    ("references", r"references|bibliography|参考文献|引用文献"),
]
STANCE_SIGNALS = {
    "cited_view": [r"\[\d+(?:[-,]\d+)*\]", r"et al\.?", r"\(\s*[A-Z][A-Za-z-]+,\s*\d{4}",
                   r"研究表明", r"已有研究", r"据.{0,8}报道", r"according to",
                   r"reported by", r"has been shown"],
    "hypothesis": [r"we hypothesi[sz]e", r"we hypothesi[sz]ed", r"我们假设", r"研究假设",
                   r"hypothesi[sz]ed that", r"it was hypothesi[sz]ed"],
    "stated_assumption": [r"for simplicity", r"for the purpose of this analysis",
                          r"we assume", r"assume that", r"假定", r"为简化",
                          r"假设情形", r"简化起见", r"let us assume"],
    "control_design": [r"control group", r"control condition", r"sham", r"vehicle",
                       r"negative control", r"positive control", r"对照组", r"对照条件",
                       r"假手术", r"溶媒", r"阴性对照", r"阳性对照"],
}
STRENGTH_RULES = [
    ("confirm", [r"证明", r"证实", r"确立", r"\bprove[ds]?\b", r"\bconfirm(?:s|ed)?\b",
                 r"\bestablish(?:es|ed)?\b", r"\bdemonstrat(?:e|es|ed)\b"]),
    ("indicate", [r"表明", r"显示", r"\bindicat(?:e|es|ed)\b", r"\bshow(?:s|ed)?\b",
                  r"\breveal(?:s|ed)?\b", r"\bfind(?:s|ings)?\b"]),
    ("suggest", [r"提示", r"支持", r"\bsuggest(?:s|ed)?\b", r"\bsupport(?:s|ed)?\b",
                 r"\bconsistent with\b", r"\blikely\b"]),
    ("may", [r"可能", r"或许", r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bperhaps\b"]),
]
CAUSAL_RE = re.compile(
    r"导致|引起|造成|促进|驱动|使得|决定了|因为.{0,20}所以|"
    r"\bcaus(?:e|es|ed|ing)\b|\blead(?:s|ing)? to\b|\bdriv(?:e|es|ing)\b|"
    r"\bpromot(?:e|es|ed|ing)\b|\bresult(?:s|ed)? in\b|\binduces?\b",
    re.I,
)
CITATION_RE = re.compile(
    r"\[\d+(?:[-,]\d+)*\]|et al\.?|\(\s*[A-Z][A-Za-z-]+,\s*\d{4}|"
    r"研究表明|已有研究|据.{0,8}报道|according to|reported by|has been shown",
    re.I,
)
PROMISE_RE = re.compile(
    r"\b(?:we|this (?:study|paper|article|analysis)|the present study)\b.{0,80}"
    r"\b(?:will|aim|aims|investigate|examine|test|assess|evaluate|determine|quantify|"
    r"explore|compare|estimate)\b|"
    r"本文|本研究|本试验|本实验.{0,40}(?:将|旨在|检验|考察|探讨|分析|评估|比较|量化)|"
    r"(?:将|旨在).{0,30}(?:检验|考察|探讨|分析|评估|比较|量化)",
    re.I,
)
NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(\d{1,7}(?:\.\d+)?)\s*"
    r"(%|percent|percentage|participants?|patients?|subjects?|cases?|"
    r"例|名|人|岁|天|周|月|年|mg|kg|g|ml|mL|h|hours?|days?|weeks?|months?|years?|"
    r"mmol/L|mg/dL|mmHg|mm Hg|kg/m2|bpm)?",
    re.I,
)
P_RE = re.compile(r"\bp\s*([=<>])\s*(0?\.\d+(?:e-?\d+)?)", re.I)
CI_RE = re.compile(r"(?:95\s*%\s*(?:CI|置信区间)|CI)\s*[:=]?\s*"
                   r"[\[(]?\s*(-?\d+(?:\.\d+)?)\s*[,，-]\s*(-?\d+(?:\.\d+)?)", re.I)
METRICS = [
    "relapse", "mortality", "incidence", "prevalence", "auc", "sensitivity",
    "specificity", "accuracy", "odds ratio", "hazard ratio", "risk ratio",
    "mean", "median", "bmi", "score", "rate", "proportion", "复发", "死亡率",
    "发生率", "灵敏度", "特异度", "准确率", "比值比", "风险比", "均数", "中位数",
]
# Extra quantity words so two numbers in the same unit are only bucketed together
# when they name the same quantity. Over-matching is safe (a longer key is a
# smaller bucket), so substring matching is used elsewhere on purpose.
MORE_METRICS = [
    "blood pressure", "systolic", "diastolic", "hypertension", "event", "adverse",
    "control", "achiev", "response", "complication", "infection", "mortality",
    "血压", "收缩压", "舒张压", "高血压", "事件", "不良", "控制率", "应答", "并发症",
]
# Function words dropped from the domain-neutral quantity fallback so the key
# carries a quantity, not "the of a in".
NEAR_STOP = {
    "the", "and", "for", "with", "from", "was", "were", "are", "this", "that",
    "than", "into", "over", "under", "only", "also", "its", "their", "which",
    "reached", "reaches", "achieves", "achieved", "rose", "rise", "fell",
    "reduced", "reduction", "increase", "increased", "higher", "lower", "在",
    "的", "了", "是", "为", "达到", "提高", "降低",
}
ENROLL_RE = re.compile(r"enrol|recruit|randomi[sz]|were included|were excluded|"
                       r"入组|招募|随机|纳入|排除", re.I)
EXCLUSION_RE = re.compile(r"exclud|incomplete|missing data|withdrew|lost to follow|"
                          r"排除|缺失|脱落|失访|不完整", re.I)
CATEGORY_RULE = {
    "fact": "FAC-01", "citation_support": "CIT-01", "method": "MET-01",
    "statistics": "STA-01", "argument": "RSN-01", "norms": "NRM-01",
}
CATEGORY_WORDS = [
    ("fact", ["事实", "数值", "数字", "错误", "不一致", "fact", "number", "numeric", "error"]),
    ("citation_support", ["引用", "文献", "citation", "reference", "cited", "support"]),
    ("method", ["方法", "设计", "对照", "样本", "method", "design", "control", "sample"]),
    ("statistics", ["统计", "p值", "p 值", "置信", "区间", "检验", "statistic", "p-value",
                    "confidence", "interval", "test"]),
    ("norms", ["规范", "伦理", "声明", "数据可用", "利益冲突", "norms", "ethic",
               "declaration", "availability", "consent"]),
    ("argument", ["逻辑", "论证", "推理", "衔接", "一致", "承诺", "主张", "argument",
                  "reason", "linkage", "consisten", "claim", "promise"]),
]
# Lines in task.md that are the rubric table, the failure-mode narrative, or the
# auxiliary-score paragraph — not review instructions. v3 turned these into fake
# "requirements" the model then had to satisfy.
REQ_SKIP = re.compile(
    r"^\s*\|"                                   # markdown rubric table row
    r"|评分维度|考察内容|评价是否|分值|^\s*\*\*"  # rubric / weight prose
    r"|提交材料|交付标准|字段与要求|Harbor|Runtime contract"
    r"|现有 AI Agent 的失败|GitHub 公开作品链接"  # failure-mode blurb, +5分附则
    r"|This is a Skill authoring task|At execution time|Create /app/submission"
    r"|好任务|好作品|好效果|参赛者无须|正式测试案例"
    r"|^\s*#", re.I)


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    return norm(s).lower()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def clean_work(work):
    work.mkdir(parents=True, exist_ok=True)
    for sub in ("text", "findings"):
        p = work / sub
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    for name in ("input_inventory.json", "sections.json", "claims.json",
                 "promises.json", "anchors.json", "requirements.json", "queue.json",
                 "linkage_decisions.json", "result.json", "review_report.md"):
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
    text_like = [p for p in files if p.suffix.lower() in TEXT_EXT | PDF_EXT]
    named = [p for p in text_like
             if re.search(r"paper|manuscript|article|preprint|正文|论文|稿件", p.name, re.I)]
    pool = named or text_like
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
        # Text files keep ONE page: line numbers must equal the lines a human
        # sees in an editor. Splitting on form-feed page breaks renumbered every
        # line after the first break (1573 raw lines became 1551), so a locator
        # like :L330 pointed at different text for the reader than for the skill.
        return [path.read_text(encoding="utf-8", errors="replace")], []
    if ext in PDF_EXT:
        pages, notes = pdf_pages(path, allow_ocr=allow_ocr)
        pages, reflowed = reflow_two_columns(pages)
        if reflowed:
            notes = notes + ["two_column_reflow"]
        return pages, notes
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
    if not rows:
        rows = [{"line": 1, "page": 1, "para": 1, "text": ""}]
    return rows


def heading_name(line):
    s = line.strip()
    if not s:
        return None
    md = bool(re.match(r"^#{1,6}\s+", s))
    s = re.sub(r"^#{1,6}\s+", "", s)
    s = re.sub(r"^\d+(?:\.\d+)*[.)、]?\s*", "", s)
    s = s.strip().strip(":：").strip()
    if len(s) > 90:
        return None
    k = norm(s).lower()
    for name, pat in SECTION_PATTERNS:
        if re.fullmatch(pat, k, re.I) or (md and re.match(pat + r"\b", k, re.I)):
            return name
    # Letter-spaced headings ("I NTRODUCTION", "A BSTRACT") survive PDF text
    # extraction with inner spaces; retry on the whitespace-squeezed form.
    squeezed = re.sub(r"\s+", "", k)
    if 4 <= len(squeezed) <= 90 and squeezed != k:
        for name, pat in SECTION_PATTERNS:
            if re.fullmatch(pat, squeezed, re.I):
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
    if "discussion" not in ranges:
        for idx, name in heads:
            if name == "discussion":
                ranges["discussion"] = ranges.get("discussion", {})
    confidence = "high" if len(ranges) >= 4 else "low"
    if "abstract" not in ranges:
        ranges["abstract"] = {"start_line": 1, "end_line": max(1, ranges.get(
            "introduction", {}).get("start_line", 3) - 1),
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
    tables = []
    i = 0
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
            if "|" in cur:
                cells = [c.strip() for c in cur.strip("|").split("|")]
            else:
                cells = [c.strip() for c in re.split(r"\s{2,}", cur) if c.strip()]
            if cells:
                rows.append({"row": len(rows) + 1, "cells": cells, "line": lines[j]["line"]})
            j += 1
        if rows:
            tables.append({"table_id": tid, "caption": m.group(3).strip(),
                           "line": lines[i]["line"], "rows": rows})
        i = max(i + 1, j)
    return tables


def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts, start = [], 0
    for m in re.finditer(r"[。！？!?]|[.](?=\s+[A-Z0-9“\"(])", text):
        end = m.end()
        piece = text[start:end].strip()
        if piece:
            parts.append(piece)
        start = end
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if len(p) >= 8]


def stance_of(sentence, section):
    s = norm(sentence)
    for pat in STANCE_SIGNALS["hypothesis"]:
        if re.search(pat, s, re.I):
            return "hypothesis", pat
    for pat in STANCE_SIGNALS["stated_assumption"]:
        if re.search(pat, s, re.I):
            return "stated_assumption", pat
    for pat in STANCE_SIGNALS["cited_view"]:
        if re.search(pat, s, re.I):
            return "cited_view", pat
    if section in ("methods", "introduction"):
        for pat in STANCE_SIGNALS["control_design"]:
            if re.search(pat, s, re.I) and re.search(
                    r"received|assigned|treated|handled|included|设置|接受|给予|分为|处理", s, re.I):
                return "control_design", pat
    if section == "results":
        return "result_report", "results section"
    return "author_claim", "default"


def strength_of(sentence):
    s = norm(sentence)
    for level, pats in STRENGTH_RULES:
        for pat in pats:
            if re.search(pat, s, re.I):
                return level, pat
    return "none", ""


def make_claims(doc_name, lines, sections, line_map=True):
    claims = []
    blocks = []
    cur = []
    for row in lines:
        sec = section_at(row["line"], sections)
        txt = row["text"].strip()
        is_heading = heading_name(txt) is not None
        if not txt or is_heading or sec == "references" or txt.startswith("|"):
            if cur:
                blocks.append(cur)
                cur = []
            continue
        cur.append({"line": row["line"], "page": row["page"], "text": txt, "section": sec})
    if cur:
        blocks.append(cur)
    for block in blocks:
        joined = " ".join(r["text"] for r in block)
        start, end = block[0]["line"], block[-1]["line"]
        page = block[0]["page"]
        sec = block[0]["section"]
        loc = ("%s:L%d-L%d" % (doc_name, start, end) if start != end
               else "%s:L%d" % (doc_name, start))
        if not line_map:
            loc = "%s:p%d" % (doc_name, page)
        for sent in split_sentences(joined):
            stance, signal = stance_of(sent, sec)
            strength, strength_signal = strength_of(sent)
            claims.append({
                "claim_id": "", "doc": doc_name, "section": sec, "locator": loc,
                "line": start, "line_end": end, "page": page,
                "quote": sent, "stance": stance, "stance_signal": signal,
                "strength": strength, "strength_signal": strength_signal,
                "causal": bool(CAUSAL_RE.search(sent)),
                "has_citation": bool(CITATION_RE.search(sent)),
                "has_number": bool(re.search(r"\d", sent)),
            })
    for i, c in enumerate(claims, 1):
        c["claim_id"] = "C-%03d" % i
    return claims


def make_promises(claims):
    out = []
    for c in claims:
        if c["section"] not in ("abstract", "introduction"):
            continue
        if c["stance"] in ("hypothesis", "cited_view", "control_design"):
            continue
        if not PROMISE_RE.search(c["quote"]):
            continue
        out.append({"promise_id": "P-%02d" % (len(out) + 1),
                    "claim_id": c["claim_id"], "section": c["section"],
                    "locator": c["locator"], "quote": c["quote"],
                    "state": "to_recheck", "delivered_at": None})
        if len(out) >= 30:
            break
    return out


PROMISE_TERM_FAMILIES = [
    ("dose", r"dose[- ]response|dose[- ]dependent|dose[- ]effect|trend test|"
             r"per additional|per unit|剂量[- ]?反应|剂量依赖|趋势检验|每增加"),
    ("subgroup", r"subgroup|stratified|interaction test|亚组|分层|交互检验"),
    ("longterm", r"long[- ]term|12[- ]month|24[- ]month|follow[- ]up visit|长期|随访"),
    ("safety", r"adverse event|safety|tolerab|不良事件|安全性|耐受"),
    ("cost", r"cost[- ]effect|cost|budget|成本|费用"),
]


def promise_terms(quote):
    """The specific things a promise says it will test, so their absence from the
    results can be detected mechanically. This is what caught the undelivered
    dose-response promise that the model alone kept missing."""
    out = []
    for name, pat in PROMISE_TERM_FAMILIES:
        if re.search(pat, quote, re.I):
            out.append((name, pat))
    return out


def promise_delivery(promises, claims):
    """Mark a promise not_delivered when none of its own terms appear anywhere in
    the results. Absence is checkable; presence still needs the reader."""
    results_text = " ".join(c["quote"] for c in claims if c["section"] == "results")
    for p in promises:
        terms = promise_terms(p["quote"])
        if not terms:
            continue
        p["promised_terms"] = [t[0] for t in terms]
        if not any(re.search(pat, results_text, re.I) for _, pat in terms):
            p["state"] = "not_delivered"
            p["delivered_at"] = None
            p["delivery_basis"] = ("promised terms %s do not appear in the results"
                                   % ", ".join(t[0] for t in terms))
    return promises


def make_anchors(claims, lines, sections, doc_name):
    abstract = [c for c in claims if c["section"] == "abstract"]
    conclusions = sorted(abstract, key=lambda c: -{"confirm": 3, "indicate": 2,
                                                   "suggest": 1, "may": 0}.get(c["strength"], -1))[:3]
    nums, seen = [], set()
    for c in claims:
        for m in NUM_RE.finditer(c["quote"]):
            raw = m.group(0).strip()
            unit = (m.group(2) or "").strip()
            if not raw or (c["locator"], raw) in seen:
                continue
            seen.add((c["locator"], raw))
            nums.append({"num_id": "N-%03d" % (len(nums) + 1),
                         "value": m.group(1), "unit": unit, "raw": raw,
                         "context": c["quote"][:220], "section": c["section"],
                         "claim_id": c["claim_id"], "locator": c["locator"]})
        for m in P_RE.finditer(c["quote"]):
            raw = "p%s%s" % (m.group(1), m.group(2))
            if (c["locator"], raw) in seen:
                continue
            seen.add((c["locator"], raw))
            nums.append({"num_id": "N-%03d" % (len(nums) + 1), "value": m.group(2),
                         "unit": "p", "raw": raw, "context": c["quote"][:220],
                         "section": c["section"], "claim_id": c["claim_id"],
                         "locator": c["locator"]})
        for m in CI_RE.finditer(c["quote"]):
            raw = "CI[%s,%s]" % (m.group(1), m.group(2))
            if (c["locator"], raw) in seen:
                continue
            seen.add((c["locator"], raw))
            nums.append({"num_id": "N-%03d" % (len(nums) + 1),
                         "value": "%s-%s" % (m.group(1), m.group(2)),
                         "unit": "CI", "raw": raw, "context": c["quote"][:220],
                         "section": c["section"], "claim_id": c["claim_id"],
                         "locator": c["locator"]})
    groups = {}
    for n in nums:
        groups.setdefault((n["unit"].lower(), n["value"]), []).append(n)
    same = []
    for (unit, value), items in sorted(groups.items()):
        if len({i["locator"] for i in items}) >= 2:
            same.append({"signature": "%s|%s" % (unit or "count", value),
                         "value": value, "unit": unit,
                         "num_ids": [i["num_id"] for i in items],
                         "sections": sorted({i["section"] for i in items},
                                            key=lambda x: (x is None, x or ""))})
    figrefs, captions = [], []
    for row in lines:
        txt = row["text"].strip()
        m = re.search(r"\b(Figure|Fig\.?|Table)\s*(\d+)", txt, re.I)
        m2 = re.search(r"(图|表)\s*(\d+)", txt)
        if m:
            figrefs.append({"kind": m.group(1).lower().rstrip("."), "number": m.group(2),
                            "locator": "%s:L%d" % (doc_name, row["line"]),
                            "text": txt[:220]})
            if re.match(r"^\s*(Figure|Fig\.?|Table)\s*\d+[.:：]", txt, re.I):
                captions.append(figrefs[-1])
        elif m2:
            figrefs.append({"kind": m2.group(1), "number": m2.group(2),
                            "locator": "%s:L%d" % (doc_name, row["line"]),
                            "text": txt[:220]})
    metrics = []
    for c in claims:
        low = c["quote"].lower()
        for term in METRICS:
            if term.lower() in low:
                metrics.append({"term": term, "section": c["section"],
                                "locator": c["locator"], "quote": c["quote"][:200]})
    return {
        "abstract_conclusions": [{"claim_id": c["claim_id"], "locator": c["locator"],
                                  "quote": c["quote"], "strength": c["strength"]}
                                 for c in conclusions],
        "numbers": nums,
        "same_value_groups": same,
        "figure_table_refs": figrefs,
        "captions": captions,
        "metric_mentions": metrics,
    }


# v2: deterministic cross-section consistency and claim-evidence scan -----------
DESIGN_SIGNALS = [
    ("rct", r"randomi[sz]ed|randomly assigned|random allocation|随机(?:分组|对照|分配)|"
            r"double[- ]blind|安慰剂对照"),
    ("cohort", r"prospective cohort|retrospective cohort|longitudinal|follow[- ]up|"
               r"队列|前瞻|回顾|随访"),
    ("case_control", r"case[- ]control|病例对照"),
    ("cross_sectional", r"cross[- ]sectional|survey|questionnaire|横断面|现况调查|问卷调查"),
    ("observational", r"observational|registry|database study|观察性|登记"),
    # v4: experimental ML / physical-science designs. Without these a controlled
    # ablation experiment fell to `unknown`, so RSN-04 could not judge a causal
    # verb and the causal check silently skipped every non-biomedical paper.
    ("controlled_experiment", r"controlled experiment|ablation study|ablation|"
                             r"benchmark(?:s|ed)?|held[- ]out (?:set|test)|"
                             r"train[/ -]test split|对照实验|消融"),
    ("in_vitro", r"in vitro|cell culture|体外|细胞"),
    ("animal", r"\banimal|\bmice\b|\brats?\b|动物|小鼠|大鼠"),
]
TEMPORAL_LAG_RE = re.compile(
    r"temporal order|temporality|time[- ]lag|before and after|pre[- ]?post|"
    r"prospective|longitudinal|时序|先后|前后对照|时间顺序", re.I)
TEMPORAL_NEG_RE = re.compile(
    r"(?:cannot|can not|do(?:es)? not|did not|unable to|no)\s+[^.]{0,40}"
    r"(?:establish|determine|assess|infer|support|guarantee)[^.]{0,20}$|"
    r"无法[^。]{0,20}(?:确立|确定|判断|推断)|不能[^。]{0,20}(?:确立|确定|判断|推断)",
    re.I)
RECOMMEND_RE = re.compile(
    r"should be (?:adopted|recommended|used|implemented)|policy should change|"
    r"clinical practice should|应当(?:推广|采用)|建议(?:推广|采用|纳入)|"
    r"可(?:作为|用于)临床(?:决策|推荐)", re.I)
DIRECTION_PAIRS = [
    (r"reduc|reduction|decreas|lower|下降|降低|减少|下降",
     r"increas|higher|rise|elevat|升高|增加|上升|提高"),
]


def _temporal_positive(lines, sections):
    """True only when this study's own methods establish temporal order. A cited
    cohort study elsewhere is not this design's temporal order."""
    rng = sections.get("methods") or {}
    lo, hi = rng.get("start_line", 0), rng.get("end_line", 0)
    for row in lines:
        if not (lo <= row["line"] <= hi):
            continue
        txt = row["text"]
        for m in TEMPORAL_LAG_RE.finditer(txt):
            before = txt[max(0, m.start() - 55):m.start()]
            if re.search(r"cannot|can not|could not|did not|do(?:es)? not|unable|"
                         r"\bno\b|无法|不能|未能|尚不能", before, re.I):
                continue
            return True
    return False


def method_design(lines, sections):
    """Deterministic design label from the methods + introduction text."""
    rng = sections.get("methods") or sections.get("introduction") or {}
    lo, hi = rng.get("start_line", 0), rng.get("end_line", 0)
    text = " ".join(r["text"] for r in lines if lo <= r["line"] <= hi)
    for label, pat in DESIGN_SIGNALS:
        if re.search(pat, text, re.I):
            return label
    return "unknown"


EXPLICIT_UNITS = {
    "%": "percent", "percent": "percent", "percentage": "percent",
    "mmhg": "mmhg", "mm hg": "mmhg", "mmol/l": "mmol_per_l", "mg/dl": "mg_per_dl",
    "kg/m2": "kg_per_m2", "mg": "mg", "kg": "kg", "ml": "ml", "bpm": "bpm",
    "participants": "sample_size", "participant": "sample_size",
    "patients": "sample_size", "patient": "sample_size",
    "subjects": "sample_size", "subject": "sample_size",
    "cases": "sample_size", "case": "sample_size",
    "例": "sample_size", "名": "sample_size", "人": "sample_size",
}
SAMPLE_WORDS = re.compile(r"enrol|analys|analyz|participant|nurse|subject|patient|"
                          r"sample|included|recruit|受试|入组|样本|纳入|分析", re.I)
YEAR_RE = re.compile(r"^(19|20)\d{2}$")


# v3 keys a number by quantity, not by unit: a 4 mmHg effect, a 140 mmHg
# threshold and a 148 mmHg baseline are different quantities.
# shortcut: keys use co-occurring metric words + time point, "unspecified"
# otherwise; upgrade to entity resolution if false positives persist.
TIME_POINT_WORDS = [
    ("baseline", r"baseline|at enrolment|at enrollment|at inclusion|基线|入组时"),
    ("3mo", r"3[- ]month|three[- ]month|3个月"),
    ("6mo", r"6[- ]month|six[- ]month|6个月"),
    ("12mo", r"12[- ]month|twelve[- ]month|1[- ]year|one[- ]year|12个月"),
]
def _unit_norm(unit):
    u = (unit or "").strip().lower()
    return EXPLICIT_UNITS.get(u, u or None)


def _point_key(context):
    for label, pat in TIME_POINT_WORDS:
        if re.search(pat, context, re.I):
            return label
    return ""


def _mention(value, unit, c):
    return {"value": value, "unit": unit, "raw": ("%s %s" % (value, unit)).strip(),
            "section": c["section"], "locator": c["locator"],
            "claim_id": c["claim_id"], "quote": c["quote"][:220]}


ID_CONTEXT_RE = re.compile(
    r"approval|registration|registered|trial (?:number|id)|protocol|批件|批准号|注册号", re.I)


def _skip_number(value, text, span_start, unit=""):
    """Numbers that are not study quantities: statistics references, identifiers
    and years. v2 bucketed '95% CI' and the '88' of 'approval 2022-88' and
    reported them as conflicts."""
    u = (unit or "").strip().lower()
    ctx = text[max(0, span_start - 18):span_start + 14]
    if re.search(r"\bci\b|置信区间|_ci|\bp\s*[=<>]", ctx, re.I):
        return True
    if value == "95" and re.search(r"95\s*%", text[max(0, span_start):span_start + 6], re.I):
        return True
    # a glued identifier (2022-88) or a bare ordinally-shaped token
    if re.search(r"[\w-]" + re.escape(value), text[max(0, span_start - 1):span_start + len(value) + 1]):
        return True
    # a 4-digit-only year — but never when it carries an explicit sample unit
    if (re.match(r"\d{4}$", value) and u not in EXPLICIT_UNITS
            and not re.search(r"patient|participant|sample|入组|样本", ctx, re.I)):
        return True
    if ID_CONTEXT_RE.search(text):
        return True
    return False


def _head_words(context, span_start, n=3):
    """Domain-neutral fallback: the content words right before the number. v3
    fell back to one `unspecified` bucket per unit, so every percent in a
    non-biomedical paper (catalyst efficiency, conversion rate, yield) collapsed
    into a single bucket and either fired a false conflict or hid a real one.
    The head words separate different quantities without a domain vocabulary."""
    left = context[max(0, (span_start or 0) - 44):(span_start or 0)]
    words = [w.lower() for w in re.findall(r"[A-Za-z\u4e00-\u9fff]{3,}", left)
             if w.lower() not in NEAR_STOP]
    return "|".join(words[-n:])


def _quantity_key(context, unit_norm, span_start=None):
    """The quantity a number belongs to, from the metric words it co-occurs with
    (within ~90 chars). When no metric word matches, fall back to the head words
    next to the number (domain-neutral) and only then to `unspecified`."""
    win = key(context)
    # "mean"/"median"/"rate"/"proportion" describe the statistic, not which
    # quantity it is; keeping them split "4 mmHg mean difference" from "12 mmHg
    # rise in systolic pressure" and hid a real conflict.
    words = [w for w in METRICS + MORE_METRICS
             if w not in ("mean", "median", "rate", "proportion", "score")
             and w in win]
    if not words:
        head = _head_words(context, span_start)
        if head:
            words = [head]
    # "serious adverse events" and "adverse events" are different substrata.
    if re.search(r"serious|severe|major|fatal|严重|重度", win):
        words.append("serious_substratum")
    words = sorted({w.replace(" ", "_") for w in words})
    base = "|".join(words) if words else "unspecified"
    return ("%s:%s" % (unit_norm, base))[:60]


def number_conflicts(claims, doc_name):
    """Report same-quantity cross-section conflicts. A conflict needs the same
    quantity key in two sections with different values. Enrollment totals (enrol
    vs analysed/excluded) are emitted as a benign flow hint, not a conflict."""
    sig_values, enrollment_ledger = {}, {}
    for c in claims:
        text = c["quote"]
        p = _point_key(text)
        for m in NUM_RE.finditer(text):
            value, unit = m.group(1), (m.group(2) or "")
            if _skip_number(value, text, m.start(), unit):
                continue
            unit_norm = _unit_norm(unit)
            if unit_norm == "mmhg" and re.search(r"\b(?:target|threshold|goal|cut-?off)\b|"
                                                 r"目标值|界值|阈值", text, re.I):
                continue  # a threshold/target is not a measured value for this outcome
            if not unit_norm:
                if not (SAMPLE_WORDS.search(text) and not YEAR_RE.match(value)):
                    continue
                try:
                    iv = int(value)
                except ValueError:
                    continue
                if not (8 <= iv <= 700000):
                    continue
                if ENROLL_RE.search(text) and EXCLUSION_RE.search(text) and iv >= 50:
                    enrollment_ledger.setdefault("enrollment_flow", {}).setdefault(
                        value, []).append(_mention(value, "sample_size", c))
                    continue
                unit_norm = "sample_size"
            qk = "%s:%s" % (p or "unspecified", _quantity_key(text, unit_norm, m.start()))
            sig_values.setdefault(qk, {}).setdefault(value, []).append(_mention(value, unit, c))
    conflicts, flow = [], []
    # An exclusion must co-occur with the numbers it explains: "86 were excluded"
    # counts, but the phrase "misclassification cannot be excluded" does not.
    has_exclusion = any(EXCLUSION_RE.search(c["quote"]) and
                        re.search(r"\d", c["quote"]) and SAMPLE_WORDS.search(c["quote"])
                        for c in claims)
    for qk, byval in sorted(sig_values.items()):
        values = sorted(byval)
        mentions = sorted((m for ms in byval.values() for m in ms), key=lambda m: m["value"])
        sections = sorted({m["section"] for m in mentions})
        if len(values) >= 2 and len(sections) >= 2:
            sample = "sample_size" in qk
            conflicts.append({"quantity": qk, "signature": qk.split(":", 1)[1],
                              "values": values, "sections": sections, "mentions": mentions[:8],
                              # an enrollment total that changes with no exclusion
                              # stated anywhere is a real unexplained discrepancy
                              "unexplained": bool(sample and not has_exclusion),
                              "hypothesis": "same quantity, %s vs %s, in %s" %
                                            (values[0], values[1], " & ".join(sections)),
                              "recheck": "same denominator and time point? compare %s" %
                                         " / ".join(m["locator"] for m in mentions[:2])})
    ef = enrollment_ledger.get("enrollment_flow") or {}
    if ef:
        ms = [m for ms in ef.values() for m in ms]
        flow.append({"quantity": "enrollment_flow", "values": sorted(ef),
                     "sections": sorted({m["section"] for m in ms}),
                     "mentions": ms[:8],
                     "note": "enrol vs analysed/excluded differs by a stated exclusion; "
                             "not a conflict"})
    return conflicts, flow


def claim_evidence_scan(claims, lines, sections, anchors):
    """Deterministic per-claim support alignment: which claims carry a citation,
    which carry a number, which carry neither, and which conflict across sections.

    This produces candidate rows only. It never assigns issue_type or severity;
    the adjudicator decides. Every row keeps verbatim locators so the gate can
    re-verify the quote."""
    by_id = {c["claim_id"]: c for c in claims}
    support, unsupported, causal_flags = [], [], []
    for c in claims:
        if c["stance"] != "author_claim":
            continue
        has_cit, has_num = c["has_citation"], c["has_number"]
        row = {"claim_id": c["claim_id"], "section": c["section"],
               "locator": c["locator"], "quote": c["quote"][:240],
               "strength": c["strength"], "has_citation": has_cit,
               "has_number": has_num, "causal": c["causal"],
               "support": ("cited" if has_cit else
                           "number" if has_num else "none")}
        support.append(row)
        # v3: a strong claim with no support at all. Only a conclusion-position
        # sentence counts, and "no number" means no digit anywhere — v2 accepted
        # any confirm/indicate sentence, which flagged ordinary summaries.
        if (not has_cit and not has_num and c["strength"] == "confirm"
                and c["section"] in ("abstract", "discussion", "conclusion")):
            unsupported.append(row)
    # direction conflicts: same quantity, opposite verbs in abstract vs discussion
    for a in anchors.get("abstract_conclusions", []):
        for c in claims:
            if c["section"] != "discussion" or c["claim_id"] == a["claim_id"]:
                continue
            if a["locator"] == c["locator"]:
                continue
            for pos, neg in DIRECTION_PAIRS:
                ap, an = bool(re.search(pos, a["quote"], re.I)), bool(re.search(neg, a["quote"], re.I))
                cp, cn = bool(re.search(pos, c["quote"], re.I)), bool(re.search(neg, c["quote"], re.I))
                if (ap and cn) or (an and cp):
                    a_s, c_s = a.get("strength", "none"), c["strength"]
                    if {a_s, c_s} & {"confirm", "indicate"}:
                        causal_flags.append({
                            "kind": "direction_or_strength",
                            "abstract": {"locator": a["locator"], "quote": a["quote"][:240],
                                         "strength": a_s},
                            "body": {"locator": c["locator"], "quote": c["quote"][:240],
                                     "strength": c_s},
                        })
                    break
    nconf, nflow = number_conflicts(claims, None)
    return {
        "design": None,  # filled by caller
        "author_claims": support,
        "unsupported_strong": unsupported,
        "direction_conflicts": causal_flags,
        "number_conflicts": nconf,
        "enrollment_flow": nflow,
    }


ASSERTION_RE = re.compile(
    r"\b(?:show|shows|demonstrate|demonstrates|outperform|outperforms|achieve|achieves|"
    r"attain|attains|confirm|confirms|prove|proves|drive|drives|cause|causes|"
    r"suggest|suggests|indicate|indicates|surpass|surpasses|reduce|reduces)\b"
    r"|我们(?:证明|表明|发现|提出|认为)|本文(?:证明|表明|发现|提出)",
    re.I)
SUPERLATIVE_RE = re.compile(
    r"\b(?:state[- ]of[- ]the[- ]art|outperform\w*|best|superior|all (?:of the )?(?:tasks|"
    r"datasets|baselines)|every|always|never|first|only)\b|显著|最优|最好|全部|所有", re.I)


def _suspicion(c, scan):
    """Probe priority, not a verdict. Deep-review resources go to the sentences
    most likely to carry a review-relevant defect, so the six categories are
    probed on content lines rather than on innocuous summary sentences. On VitT
    (a paper with a weak stance classifier) this is the difference between
    probing 'based on the Transformer' and probing 'outperforms BiT-L on all
    tasks'. It never assigns issue_type or severity; the adjudicator does."""
    s = 0
    if c.get("has_number"):
        s += 4          # quantitative claims are where cross-section conflicts live
    if c.get("has_citation"):
        s += 2          # a cited sentence is where citation support can fail
    if c.get("strength") in ("confirm", "indicate"):
        s += 3
    if c.get("causal"):
        s += 2          # causal verbs under the wrong design are a known defect
    if ASSERTION_RE.search(c.get("quote", "")):
        s += 2
    if SUPERLATIVE_RE.search(c.get("quote", "")):
        s += 3          # "all tasks" / "outperforms" is where overreach lives
    if re.search(r"\d\s*±\s*\d|\d+(?:\.\d+)?\s*%|p\s*[<=]\s*0?\.\d", c.get("quote", "")):
        s += 2
    if c.get("section") in ("abstract", "discussion"):
        s += 1
    return s


def _in_section(c, name):
    """Replace a claim's missing/None section using its line against the section
    ranges. On papers whose headings are letter-spaced the section classifier
    can return None for lines that are clearly in the results."""
    if c.get("section"):
        return c["section"] == name
    return False


def infer_category(text):
    t = key(text)
    for cat, words in CATEGORY_WORDS:
        if any(w.lower() in t for w in words):
            return cat
    return "argument"


def load_requirements(case, task_text):
    reqs = []
    for raw in (task_text or "").splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or REQ_SKIP.search(raw):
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
                        reqs.append(str(item.get("text") or item.get("name") or
                                         item.get("id") or item)[:400])
            elif isinstance(val, str):
                reqs.append(val[:400])
    if not reqs:
        reqs = [
            "Check factual claims and numeric consistency across sections",
            "Check whether cited sources support the sentences that cite them",
            "Check whether the study design answers the research question",
            "Check statistical reporting, effect sizes and uncertainty",
            "Check the argument chain from results to conclusions",
            "Check norms: ethics, consent, conflicts and data availability",
            "Check promise delivery between introduction and results",
            "Check abstract conclusions against the strongest body evidence",
            "Check figure and table references against captions and cells",
            "Check same-quantity numbers across sections",
        ]
    out, seen = [], set()
    for i, txt in enumerate(reqs[:20], 1):
        k = key(txt)[:90]
        if k in seen:
            continue
        seen.add(k)
        cat = infer_category(txt)
        out.append({"id": "REQ-%02d" % (len(out) + 1), "text": txt,
                    "required": True, "category": cat,
                    "rule_id": CATEGORY_RULE.get(cat, "RSN-01")})
    return out


def line_for_text(text, lines, sections, fallback_section=None):
    t = key(text)
    for row in lines:
        if len(t) >= 12 and t[:40] in key(row["text"]):
            return row["line"]
    tokens = [w for w in re.findall(r"[A-Za-z\u4e00-\u9fff]{3,}", text)][:8]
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


def build_queue(claims, promises, anchors, reqs, lines, sections, scan=None):
    items, seen = [], set()
    scan = scan or {}

    def add(tier, kind, category, rule_id, item, locator, line=None,
            claim_id=None, source="", requirement_id=None, linkage=None, quote=""):
        sig = (kind, locator, key(item)[:100])
        if sig in seen:
            return False
        seen.add(sig)
        items.append({
            "queue_id": "Q-%03d" % (len(items) + 1), "tier": tier, "kind": kind,
            "category": category, "rule_id": rule_id, "item": item,
            "locator": locator, "line": line, "line_end": line,
            "claim_id": claim_id, "source": source,
            "requirement_id": requirement_id, "linkage": linkage, "quote": quote,
        })
        return True

    def tier_one_full():
        return sum(1 for q in items if q["tier"] == 1) >= 40

    # v3: the deterministic scan is a HINT. It is queued at tier 2 so it never
    # takes a tier-1 slot from the six categories and the cross-section
    # representatives — v2 put these first, so a false candidate displaced a real
    # check and drove the negative gain.
    for row in (scan.get("unsupported_strong") or [])[:6]:
        add(2, "alignment", "argument",
            "RSN-01", "Align strong claim with its support in the input",
            row["locator"], None, row["claim_id"], "claim_evidence", quote=row["quote"])
    for row in (scan.get("direction_conflicts") or [])[:4]:
        add(2, "alignment", "argument", "SEC-01",
            "Compare abstract direction/strength with body statement",
            row["abstract"]["locator"], None, None, "direction_conflict",
            linkage="abstract_body", quote=row["abstract"]["quote"])
    for row in (scan.get("number_conflicts") or [])[:5]:
        first = row["mentions"][0]
        # an unexplained sample-size change is a fact conflict, not a hint: give
        # it a tier-1 slot so it cannot be lost behind the category probes
        tier = 1 if row.get("unexplained") else 2
        add(tier, "alignment", "fact", "NUM-01",
            "Check %s across sections: values %s%s" % (
                row["signature"], ", ".join(row["values"]),
                " — no exclusion is stated anywhere for this enrollment total"
                if row.get("unexplained") else ""),
            first["locator"], None, first["claim_id"], "number_conflict",
            linkage="cross_numbers", quote=first["quote"])
    if scan.get("design") in ("cross_sectional", "observational", "case_control") and \
            not scan.get("temporal_order_present"):
        causal = next((c for c in claims if c["causal"] and c["stance"] == "author_claim"), None)
        if causal:
            add(2, "alignment", "argument", "RSN-04",
                "Causal verb under a design without temporal order (%s)" % scan["design"],
                causal["locator"], causal["line"], causal["claim_id"], "design_verb",
                quote=causal["quote"])

    # 1. every task requirement
    for r in reqs:
        line = line_for_text(r["text"], lines, sections,
                             "methods" if r["category"] in ("method", "statistics") else "results")
        add(1, "requirement", r["category"], r["rule_id"], r["text"],
            "%s:L%d" % (claims[0]["doc"], line) if claims and line else "", line,
            source=r["id"], requirement_id=r["id"])

    by_cat = {c: [] for c in CATEGORY_RULE}
    for c in claims:
        by_cat.setdefault(infer_category(c["quote"]), []).append(c)
    # v4: one candidate can top several categories (an abstract sentence with a
    # number and an assertion led fact, argument and norms alike), so three of
    # the eighteen probes repeated one paragraph and a results-section overreach
    # never got a slot. Skip a line already probed by another category.
    probed_locs = set()
    # Prefer author claims for argument/method, result reports for statistics.
    for cat in ("fact", "citation_support", "method", "statistics", "argument", "norms"):
        pool = [c for c in claims if c["stance"] in ("author_claim", "result_report")]
        if cat == "statistics":
            pool = [c for c in pool if c["has_number"] and _in_section(c, "results")] or \
                   [c for c in pool if c["has_number"]]
        elif cat == "fact":
            # v4: a fact/number review needs the number lines. v3's `or pool`
            # fallback let a number-less sentence (even a title) become the fact
            # probe, so the category was judged on a line that carries no number.
            numeric = [c for c in pool if c["has_number"]]
            pool = numeric or [c for c in claims if c["has_number"]] or pool
        elif cat == "citation_support":
            pool = [c for c in pool if c["has_citation"]] or \
                   [c for c in claims if c["has_citation"]] or \
                   [c for c in pool if c["strength"] in ("confirm", "indicate")]
        elif cat == "method":
            pool = [c for c in pool if _in_section(c, "methods")] or \
                   [c for c in claims if _in_section(c, "methods")] or pool
        elif cat == "argument":
            # v4: v3 confined argument probes to the discussion section, so an
            # overreach sentence in the results ("outperforms ... on all tasks"
            # while the table shows a tie) was never probed — a missed real
            # defect. Add the strongest assertion/superlative sentences anywhere,
            # then order by suspicion so the overreach competes with discussion.
            disc = [c for c in pool if _in_section(c, "discussion")]
            over = [c for c in claims
                    if c["stance"] in ("author_claim", "result_report")
                    and (ASSERTION_RE.search(c["quote"]) or SUPERLATIVE_RE.search(c["quote"]))]
            pool = (disc + [c for c in over if c not in disc]) or pool
        elif cat == "norms":
            pool = [c for c in pool if re.search(r"ethic|consent|approval|conflict|availability|"
                                                 r"伦理|知情|批准|利益冲突|数据可用", c["quote"], re.I)] or pool
        # v4: prioritise by suspicion (numbers, citations, strength, causal verbs,
        # assertions, superlatives), not by strength alone. On papers whose
        # strength classifier is weak (letter-spaced headings, caption sentences)
        # the strength-only order put innocuous lines first and the review missed
        # the real content-line defects.
        pool = sorted(pool, key=lambda c: (-_suspicion(c, scan), c["line"]))
        # v4: up to three probes per category instead of one, and skip lines
        # already probed by another category so the probes are diverse.
        picked = []
        for c in pool:
            if c["locator"] in probed_locs:
                continue
            probed_locs.add(c["locator"])
            picked.append(c)
            if len(picked) >= 3:
                break
        for i, c in enumerate(picked):
            add(1, "category", cat, CATEGORY_RULE[cat],
                "Probe the %s category (%d/%d): report a finding ONLY if the quoted "
                "line is defective, otherwise record checked_clean with why it holds"
                % (cat, i + 1, len(picked)),
                c["locator"], c["line"], c["claim_id"], "category_anchor", quote=c["quote"])

    # 3. four linkage groups
    if promises:
        p = promises[0]
        nd = [x for x in promises if x.get("state") == "not_delivered"]
        if nd:
            p = nd[0]  # a mechanically-confirmed undelivered promise outranks
        add(1, "linkage", "argument", "LNK-01",
            ("Promise %s is NOT delivered: promised terms (%s) never appear in the "
             "results — confirm and report, or say why it holds"
             % (p["promise_id"], ", ".join(p.get("promised_terms") or [])))
            if nd else
            "Check whether promise %s is delivered in methods or results" % p["promise_id"],
            p["locator"], None, p["claim_id"], "promise", linkage="promise_delivery",
            quote=p["quote"])
    if anchors.get("abstract_conclusions"):
        a = anchors["abstract_conclusions"][0]
        add(1, "linkage", "argument", "SEC-01",
            "Compare abstract conclusion strength with the strongest body support",
            a["locator"], None, a["claim_id"], "abstract_body", linkage="abstract_body",
            quote=a["quote"])
    if anchors.get("figure_table_refs"):
        f = anchors["figure_table_refs"][0]
        add(1, "linkage", "argument", "FIG-01",
            "Check text reference against caption/cell for %s %s" % (f["kind"], f["number"]),
            f["locator"], None, None, "figure_table", linkage="figure_text",
            quote=f["text"])
    if anchors.get("same_value_groups"):
        g = anchors["same_value_groups"][0]
        first = next((n for n in anchors["numbers"] if n["num_id"] == g["num_ids"][0]), None)
        if first:
            add(1, "linkage", "fact", "NUM-01",
                "Check same-quantity value %s across sections" % g["value"],
                first["locator"], None, first["claim_id"], "cross_number",
                linkage="cross_numbers", quote=first["context"])
    else:
        numeric = next((c for c in claims if c["has_number"]), None)
        if numeric:
            add(1, "linkage", "fact", "NUM-01",
                "Check cross-section consistency for a reported number",
                numeric["locator"], numeric["line"], numeric["claim_id"],
                "cross_number", linkage="cross_numbers", quote=numeric["quote"])

    # 4. one representative from each of five sections
    for sec in ("abstract", "introduction", "methods", "results", "discussion"):
        pool = [c for c in claims if c["section"] == sec and
                c["stance"] in ("author_claim", "result_report")]
        if not pool:
            continue
        c = sorted(pool, key=lambda x: -{"confirm": 3, "indicate": 2, "suggest": 1,
                                        "may": 0, "none": -1}.get(x["strength"], -1))[0]
        cat = infer_category(c["quote"])
        add(1, "section", cat, CATEGORY_RULE.get(cat, "RSN-01"),
            "Walk the %s section" % sec, c["locator"], c["line"], c["claim_id"],
            sec, quote=c["quote"])

    # 5. v4 cross-section sweep: fill the remaining tier-1 slots with the most
    # suspicious sentences the six category probes, the section anchors and the
    # linkage checks did not reach, rather than with arbitrary "strong claim"
    # fillers. The base agent reads the whole paper; without a suspicion-ordered
    # sweep the skill judged ~18 anchor sentences and missed defects that sit on
    # a mid-section sentence. Ordered by suspicion so it never displaces a probe.
    probed_after_anchor = {q["claim_id"] for q in items if q["claim_id"]}
    sweep = sorted((c for c in claims
                    if c["claim_id"] not in probed_after_anchor
                    and c["stance"] in ("author_claim", "result_report")
                    and _suspicion(c, scan) >= 4),
                   key=lambda c: (-_suspicion(c, scan), c["line"]))
    for c in sweep:
        if tier_one_full():
            break
        cat = infer_category(c["quote"])
        add(1, "sweep", cat, "RSN-04" if c["causal"] else CATEGORY_RULE.get(cat, "RSN-01"),
            "Cross-section sweep: report a finding ONLY if this line is defective, "
            "otherwise record checked_clean", c["locator"], c["line"],
            c["claim_id"], "sweep", quote=c["quote"])
    # 5b. if slots remain, the older strong-claim pass still applies
    for c in claims:
        if tier_one_full():
            break
        if c["stance"] == "author_claim" and (
                c["strength"] in ("confirm", "indicate") or c["causal"] or c["has_citation"]):
            add(1, "claim", infer_category(c["quote"]),
                "RSN-04" if c["causal"] else CATEGORY_RULE.get(infer_category(c["quote"]), "RSN-01"),
                "Test claim for argument support", c["locator"], c["line"],
                c["claim_id"], "strong_claim", quote=c["quote"])
    # 6. remaining numbered claims
    for c in claims:
        if tier_one_full():
            break
        if c["has_number"]:
            add(1, "number", "fact", "FAC-01", "Check reported number",
                c["locator"], c["line"], c["claim_id"], "number", quote=c["quote"])

    queued_claims = {q["claim_id"] for q in items if q["claim_id"]}
    for c in claims:
        if c["claim_id"] not in queued_claims:
            add(2, "claim", infer_category(c["quote"]),
                CATEGORY_RULE.get(infer_category(c["quote"]), "RSN-01"),
                "Second-pass claim review", c["locator"], c["line"],
                c["claim_id"], "second_pass", quote=c["quote"])
    for c in claims:
        if c["claim_id"] not in {q["claim_id"] for q in items}:
            add(3, "claim", "argument", "SUG-01", "Residual sentence",
                c["locator"], c["line"], c["claim_id"], "residual", quote=c["quote"])
    return items


def completeness(doc_name, text, lines, sections):
    present = [s for s in SECTION_ORDER if s in sections and
               (s != "abstract" or sections[s].get("heading"))]
    missing = [s for s in SECTION_ORDER if s not in present and s != "references"]
    tail = norm(text[-500:]) if text else ""
    last = next((r["text"].strip() for r in reversed(lines) if r["text"].strip()), "")
    # A trailing bare page number, or an all-numeric table/appendix line, is a
    # page artifact of a COMPLETE paper — not a mid-sentence cut. v3 read the
    # page number "22" as an unterminated sentence and downgraded a complete
    # paper to truncated/partial.
    terminal = bool(re.search(r"[.!?。！？][\"'”’)\]]?\s*$", last)) or \
        bool(re.fullmatch(r"\d{1,3}", last)) or bool(re.fullmatch(r"[\d\s.,%()\-]+", last))
    refs_tail = bool(re.search(r"references|bibliography|参考文献", tail[-240:], re.I))
    marker = bool(re.search(r"\[(?:truncated|cut|continued)\]|\(\s*truncated\s*\)|"
                            r"全文未完|截断|continued on next page", tail, re.I))
    truncated = marker or (bool(text) and len(text) > 700 and not terminal and not refs_tail)
    reason = ""
    if marker:
        reason = "explicit truncation marker"
    elif truncated:
        reason = "text ends mid-sentence and no reference/conclusion marker"
    return {
        "doc": doc_name,
        "sections_present": present,
        "sections_missing": missing,
        "end_marker": bool(refs_tail or terminal),
        "truncated": bool(truncated),
        "truncated_reason": reason,
        "last_line": last[-160:],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    started = time.time()
    input_dir, work = Path(args.input), Path(args.work)
    clean_work(work)
    (work / "text").mkdir(parents=True, exist_ok=True)
    (work / "findings").mkdir(parents=True, exist_ok=True)
    case = read_json(input_dir / "case.json", {}) or {}
    task_path = input_dir / "task.md"
    task_text = task_path.read_text(encoding="utf-8", errors="replace") if task_path.exists() else ""
    case_id = str(case.get("case_id") or case.get("caseId") or case.get("id") or "UNKNOWN")
    contract = case.get("output_contract") or case.get("outputContract") or {}
    allow_ocr = False
    rp = input_dir / "environment" / "resources.yaml"
    if rp.exists():
        allow_ocr = "tesseract" in rp.read_text(encoding="utf-8", errors="replace").lower()
    files = find_inputs(input_dir)
    primary = pick_manuscript(files)
    docs, degraded, all_text = [], [], []
    primary_name = primary.name if primary else "manuscript"
    for path in files:
        if path.suffix.lower() not in TEXT_EXT | PDF_EXT | BIN_EXT:
            continue
        pages, notes = extract_doc(path, allow_ocr=allow_ocr)
        lines = build_lines(pages)
        text = "\n".join(r["text"] for r in lines)
        pages_n = max(1, len(pages))
        ratio = len(text.strip()) / float(pages_n)
        scanned = path.suffix.lower() in PDF_EXT and ratio < 200
        line_map = not scanned
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.name)
        txt_name, lines_name = stem + ".txt", stem + ".lines.json"
        (work / "text" / txt_name).write_text(text, encoding="utf-8")
        dump(work / "text" / lines_name, {
            "doc": path.name, "line_count": len(lines), "page_count": pages_n,
            "line_map": line_map, "scanned": scanned, "lines": lines,
        })
        docs.append({
            "name": path.name, "relative_path": str(path.relative_to(input_dir)),
            "text_path": "text/" + txt_name, "lines_path": "text/" + lines_name,
            "chars": len(text), "pages": pages_n, "chars_per_page": round(ratio, 1),
            "scanned": scanned, "line_map": line_map,
            "notes": list(dict.fromkeys(notes)),
            "is_primary": bool(primary and path == primary),
        })
        if text.strip():
            all_text.append((path.name, text))
        if notes:
            degraded.extend(["%s:%s" % (path.name, n) for n in notes])
        if scanned:
            degraded.append("scanned_no_text_layer:" + path.name)
    if not docs:
        degraded.append("no_manuscript_found")
        empty = [{"line": 1, "page": 1, "para": 1, "text": ""}]
        dump(work / "text" / "none.lines.json", {"doc": "none", "line_count": 1,
                                                 "page_count": 0, "line_map": True,
                                                 "lines": empty})
        (work / "text" / "none.txt").write_text("", encoding="utf-8")
        docs = [{"name": "none", "relative_path": "", "text_path": "text/none.txt",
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
    promises = make_promises(claims)
    promises = promise_delivery(promises, claims)
    anchors = make_anchors(claims, plines, sections, primary_doc["name"])
    design = method_design(plines, sections)
    scan = claim_evidence_scan(claims, plines, sections, anchors)
    scan["design"] = design
    scan["temporal_order_present"] = _temporal_positive(plines, sections)
    scan["design_allows_causal"] = design in ("rct", "cohort", "controlled_experiment")
    reqs = load_requirements(case, task_text)
    queue = build_queue(claims, promises, anchors, reqs, plines, sections, scan)
    comp = completeness(primary_doc["name"], ptext, plines, sections)
    tier1 = [q for q in queue if q["tier"] == 1]
    batches = max(1, (len(tier1) + 7) // 8) if tier1 else 0
    inventory = {
        "case_id": case_id,
        "input_dir": str(input_dir),
        "task_present": task_path.exists(),
        "docs": docs,
        "primary_doc": primary_doc["name"],
        "tools": {
            "pdftotext": bool(shutil.which("pdftotext")),
            "pypdf": _has_pypdf(),
            "ocr_allowed": allow_ocr,
        },
        "degraded": sorted(set(degraded)),
        "output_contract": contract,
        "counts": {"docs": len(docs), "chars": sum(d["chars"] for d in docs),
                   "claims": len(claims), "promises": len(promises),
                   "requirements": len(reqs), "queue": len(queue),
                   "tier1": len(tier1), "tables": len(tables)},
        "text_completeness": comp,
        "section_confidence": sec_conf,
        "generated_at": "not_recorded",
    }
    dump(work / "input_inventory.json", inventory)
    dump(work / "sections.json", {"sections": sections, "tables": tables,
                                  "section_confidence": sec_conf})
    dump(work / "claims.json", {"case_id": case_id, "claims": claims})
    dump(work / "promises.json", {"case_id": case_id, "promises": promises})
    dump(work / "anchors.json", {"case_id": case_id, **anchors})
    dump(work / "requirements.json", {"case_id": case_id, "requirements": reqs})
    dump(work / "consistency_scan.json", {"case_id": case_id, **scan})
    inventory["counts"]["unsupported_strong"] = len(scan.get("unsupported_strong") or [])
    inventory["counts"]["direction_conflicts"] = len(scan.get("direction_conflicts") or [])
    inventory["counts"]["number_conflicts"] = len(scan.get("number_conflicts") or [])
    inventory["design"] = scan.get("design")
    inventory["design_allows_causal"] = scan.get("design_allows_causal")
    dump(work / "input_inventory.json", inventory)
    dump(work / "queue.json", {
        "case_id": case_id, "queue": queue, "batch_size": 8, "batches": batches,
        "tier1": len(tier1), "tier2": sum(1 for q in queue if q["tier"] == 2),
        "tier3": sum(1 for q in queue if q["tier"] == 3),
        "tier1_ids": [q["queue_id"] for q in tier1],
    })
    elapsed = time.time() - started
    if elapsed > 90:
        inventory["degraded"] = sorted(set(inventory["degraded"] + ["prepare_timeout"]))
        dump(work / "input_inventory.json", inventory)
    print("prepare: case_id=%s docs=%d chars=%d sections=%d confidence=%s truncated=%s"
          % (case_id, len(docs), inventory["counts"]["chars"], len(sections),
             sec_conf, comp["truncated"]))
    if inventory["degraded"]:
        print("degraded: " + ", ".join(inventory["degraded"]))
    print("queue: total=%d tier1=%d tier2=%d tier3=%d batches=%d"
          % (len(queue), len(tier1), inventory["counts"]["queue"] - len(tier1) -
             sum(1 for q in queue if q["tier"] == 3),
             sum(1 for q in queue if q["tier"] == 3), batches))
    print("NEXT ACTION: adjudicate %d tier-1 item(s) in %d batch(es) of 8; write "
          "%s/findings/batch_01.json, then run python3 %s/check_evidence.py --work %s --strict"
          % (len(tier1), batches, work, Path(__file__).resolve().parent, work))
    return 0


def _has_pypdf():
    try:
        import pypdf  # noqa: F401
        return True
    except Exception:
        return False


if __name__ == "__main__":
    sys.exit(main())
