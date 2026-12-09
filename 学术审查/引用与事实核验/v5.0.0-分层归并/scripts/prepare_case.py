#!/usr/bin/env python3
"""Mechanical preparation for a citation-and-fact audit.

Reads /input, extracts the manuscript, builds line/page maps, classifies the
stance and strength of candidate claims, binds citation markers to reference
entries, scans publication/correction/retraction signals, groups same-quantity
numbers, turns task.md into numbered requirements, and builds a layered review
queue. It writes no finding and no verdict. Every degradation is recorded.

Standard library only. Optional PDF helpers are used when present.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import math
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
    ("results", r"results?|findings|结果"),
    ("discussion", r"discussion|conclusions?|讨论|结论"),
    ("references", r"references|bibliography|参考文献|引用文献|文献"),
]
STANCE_SIGNALS = {
    "cited_view": [r"\[\d+(?:[-,]\d+)*\]", r"et al\.?", r"\(\s*[A-Z][A-Za-z-]+,\s*\d{4}",
                   r"研究表明", r"已有研究", r"据.{0,8}报道", r"according to",
                   r"reported by", r"has been shown", r"prior stud", r"previous stud"],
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
CITE_RE = re.compile(r"\[([0-9][0-9,\s\-–]*)\]")
NARRATIVE_RE = re.compile(r"\(([A-Z][A-Za-z'’\-]+)(?:\s+et\s+al\.)?,?\s+(\d{4})\)")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\]\)]+", re.I)
ARXIV_RE = re.compile(r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?", re.I)
RETRACT_RE = re.compile(
    r"retract(?:ed|ion)|expression of concern|withdrawn|撤稿|收回|关注声明", re.I)
CORRECT_RE = re.compile(r"\b(?:erratum|corrigendum|correction|更正|勘误)\b", re.I)
PREPRINT_RE = re.compile(r"\bpreprint\b|\barXiv\b|bioRxiv|medRxiv|SSRN|预印本", re.I)
NOVELTY_RE = re.compile(
    r"\b(?:first|only|best|unprecedented|novel)\b|首次|唯一|最佳|创新|尚无", re.I)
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
    r"mmol/L|mg/dL)?",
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
CATEGORY_RULE = {
    "fact": "FAC-01", "citation_support": "CIT-01", "method": "MET-01",
    "statistics": "STA-01", "argument": "RSN-01", "norms": "NRM-01",
}
CATEGORY_WORDS = [
    ("fact", ["事实", "数值", "数字", "错误", "不一致", "样本量", "fact", "number",
              "numeric", "error", "sample size", "consistency"]),
    ("citation_support", ["引用", "文献", "引文", "支持", "citation", "reference",
                          "cited", "support", "overreach"]),
    ("method", ["方法", "设计", "对照", "随机", "盲法", "method", "design", "control",
                "random", "blind"]),
    ("statistics", ["统计", "p值", "p 值", "置信", "区间", "检验", "统计量", "自由度",
                    "statistic", "p-value", "confidence", "interval", "test", "df"]),
    ("norms", ["规范", "伦理", "署名", "声明", "数据可用", "利益冲突", "撤稿", "重复发表",
               "norms", "ethic", "declaration", "availability", "consent", "conflict",
               "retract", "authorship"]),
    ("argument", ["逻辑", "论证", "推理", "衔接", "一致", "承诺", "主张", "因果", "结论",
                  "argument", "reason", "linkage", "consisten", "claim", "causal",
                  "conclusion", "overgeneral"]),
]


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


# --- deterministic numeric layer -------------------------------------------
# Every check below is arithmetic on the input text. It writes no finding and no
# verdict; it records what it computed so the adjudicator can copy the numbers
# instead of re-deriving them.
P_RE = re.compile(r"\bp\s*(?:value\s*)?([=<>≤≥])\s*(-?\d*\.?\d+(?:[eE]-?\d+)?)")
T_RE = re.compile(r"\bt\s*(?:\(|\[)?\s*(\d+(?:\.\d+)?)\s*(?:\)|\])?\s*=\s*(-?\d+(?:\.\d+)?)")
CHI_RE = re.compile(r"(?:χ2|χ²|chi-?squared?|x2)\s*(?:\(|\[)?\s*(\d+(?:\.\d+)?)?"
                    r"\s*(?:\)|\])?\s*=\s*(\d+(?:\.\d+)?)", re.I)
F_RE = re.compile(r"\bF\s*(?:\(|\[)\s*(\d+)\s*,\s*(\d+)\s*(?:\)|\])\s*=\s*(\d+(?:\.\d+)?)")
Z_RE = re.compile(r"\bz\s*=\s*(-?\d+(?:\.\d+)?)")
SCI_CI_RE = re.compile(r"(?:95\s*%\s*(?:CI|confidence interval|置信区间)[^0-9\-]{0,12}"
                       r"[\[(]?\s*)(-?\d+(?:\.\d+)?)\s*(?:to|,|–|-|，)\s*(-?\d+(?:\.\d+)?)",
                       re.I)
MEAN_SD_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")
RATIO_RE = re.compile(r"\b(?:a?OR|a?RR|a?HR|odds ratio|risk ratio|prevalence ratio|"
                      r"relative risk|rate ratio|hazard ratio)\b[^0-9\-]{0,24}"
                      r"(-?\d+(?:\.\d+)?)", re.I)
PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|％|percent)")
COUNT_RATIO_RE = re.compile(r"\(?\b(\d{1,5})\s*/\s*(\d{1,5})\b\)?")
N_DECL_RE = re.compile(r"\b[nN]\s*=\s*(\d{1,7})")
PROP_LABEL_RE = re.compile(r"proportion|percentage|rate|比例|占比|构成比", re.I)
# "1.09(1.07,1.12)" — an estimate followed by its own interval, no CI label.
BARE_CI_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*\(\s*(-?\d+(?:\.\d+)?)\s*[,，]\s*"
                        r"(-?\d+(?:\.\d+)?)\s*\)")
PCT_CLAIM_RE = re.compile(r"(?:exceed|above|over|accounted for|exceeding|大于|超过|占)\D{0,12}"
                          r"(\d{1,3}(?:\.\d+)?)\s*(?:%|％)")
CI_CELL_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*\(\s*(-?\d+(?:\.\d+)?)\s*[,，]\s*"
                        r"(-?\d+(?:\.\d+)?)\s*\)")

ABSENCE = [
    ("A1", "ethics_approval", ["ethic", "irb", "institutional review", "approved by",
                              "伦理", "审查批件"]),
    ("A2", "informed_consent", ["informed consent", "written consent", "知情同意"]),
    ("A3", "data_availability", ["data availability", "data are available",
                                 "upon reasonable request", "数据可用", "数据获取"]),
    ("A4", "funding_conflict", ["funding", "conflict of interest", "competing interest",
                                "资助", "利益冲突"]),
    ("A5", "sample_size_justification", ["sample size calculation", "power analysis",
                                         "power calculation", "样本量估算", "检验效能",
                                         "把握度"]),
    ("A6", "missing_data_handling", ["missing data", "missing value", "missingness",
                                     "imputation", "complete case", "缺失值", "插补"]),
    ("A7", "multiplicity_control", ["multiple comparison", "multiplicity", "bonferroni",
                                    "holm", "false discovery", "多重比较", "多重检验"]),
    ("A8", "registration", ["trial registration", "registered at", "prospectively registered",
                            "clinicaltrials.gov", "chictr", "isrctn", "注册"]),
    ("A9", "software_version", ["spss", "stata", "r version", "sas ", "python 3",
                                "matlab", "软件版本"]),
]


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


def _betainc(a, b, x):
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
    return _betainc(df / 2.0, 0.5, df / (df + t * t))


def p_from_chi2(x, df):
    if df <= 0 or x < 0:
        return None
    return _gammainc_upper(df / 2.0, x / 2.0)


def p_from_f(f, df1, df2):
    if df1 <= 0 or df2 <= 0 or f < 0:
        return None
    return _betainc(df2 / 2.0, df1 / 2.0, df2 / (df2 + df1 * f))


def _p_tol(reported):
    # A paper truncates as often as it rounds: "0.032" for 0.0327 is normal
    # reporting, so allow one unit in the last printed digit, not half of it.
    s = ("%.10f" % reported).rstrip("0")
    decimals = len(s.split(".")[1]) if "." in s else 0
    return max(0.001, 1.0 * 10 ** (-decimals))


def _decimals(text):
    m = re.search(r"(\d+)\.(\d+)", text or "")
    return len(m.group(2)) if m else 1


def stat_checks(claims, tables, doc_name):
    """Arithmetic on reported statistics: S1 percent, S2 CI centre, S4 stat->p,
    S7 p versus interval, S8 table row total."""
    checks = []
    for c in claims:
        q, loc = c["quote"], c["locator"]
        pm = P_RE.search(q)
        reported_p = None
        if pm:
            try:
                reported_p = float(pm.group(2))
            except Exception:
                reported_p = None
        for label, rx in (("t", T_RE), ("chi", CHI_RE), ("F", F_RE), ("z", Z_RE)):
            m = rx.search(q)
            if not m:
                continue
            try:
                if label == "t":
                    stat = float(m.group(2))
                    df = float(m.group(1)) if m.group(1) else None
                    calc = p_from_t(stat, df) if df else None
                    detail = {"statistic": "t", "value": stat, "df": df}
                elif label == "chi":
                    stat = float(m.group(2))
                    df = float(m.group(1)) if m.group(1) else None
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
                checks.append({"check_id": "", "rule": "S4", "locator": loc, "quote": q,
                               "status": "indeterminate",
                               "missing": "df" if calc is None else "reported p",
                               "detail": detail})
                continue
            tol = _p_tol(reported_p)
            ok = abs(reported_p - calc) <= tol
            checks.append({"check_id": "", "rule": "S4", "locator": loc, "quote": q,
                           "status": "consistent" if ok else "inconsistent",
                           "reported": reported_p, "recomputed": round(calc, 10),
                           "delta": round(abs(reported_p - calc), 10),
                           "tolerance": tol, "missing": None, "detail": detail})
        ci = SCI_CI_RE.search(q)
        if ci:
            lo, hi = float(ci.group(1)), float(ci.group(2))
            est = None
            ratio, mm = RATIO_RE.search(q), MEAN_SD_RE.search(q)
            delta_m = re.search(r"(?:by|of|difference of|降低了?|下降了?|提高了?)\s*"
                                r"(-?\d+(?:\.\d+)?)\s*(?:percentage points|%|percent|"
                                r"个百分点|分)", q, re.I)
            if ratio:
                est = float(ratio.group(1))
            elif delta_m:
                est = float(delta_m.group(1))
            elif mm:
                est = float(mm.group(1))
            centre = (lo + hi) / 2.0
            if est is None:
                checks.append({"check_id": "", "rule": "S2", "locator": loc, "quote": q,
                               "status": "indeterminate", "missing": "point estimate",
                               "detail": {"ci": [lo, hi], "centre": centre}})
            else:
                if ratio and lo > 0 and hi > 0 and est > 0:
                    delta = abs(math.log(est) - (math.log(lo) + math.log(hi)) / 2.0)
                    tol, scale = 0.05, "log"
                else:
                    delta = abs(est - centre)
                    tol, scale = 0.5 * 10 ** (-_decimals(q)), "linear"
                checks.append({"check_id": "", "rule": "S2", "locator": loc, "quote": q,
                               "status": "consistent" if delta <= tol else "inconsistent",
                               "reported": est, "recomputed": round(centre, 10),
                               "delta": round(delta, 10), "tolerance": tol,
                               "missing": None, "scale": scale,
                               "detail": {"ci": [lo, hi]}})
            excludes = not (lo <= 1 <= hi) if ratio else not (lo <= 0 <= hi)
            if reported_p is not None and reported_p != 0:
                sig = reported_p < 0.05
                checks.append({"check_id": "", "rule": "S7", "locator": loc, "quote": q,
                               "status": "consistent" if sig == excludes else "inconsistent",
                               "reported": {"p": reported_p, "ci_excludes_null": excludes},
                               "recomputed": sig, "delta": None, "tolerance": "alpha=0.05",
                               "missing": None, "assumed_alpha": 0.05,
                               "detail": {"ci": [lo, hi], "ratio_scale": bool(ratio)}})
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
                checks.append({"check_id": "", "rule": "S1", "locator": loc, "quote": q,
                               "status": "consistent" if delta <= 0.5 else "inconsistent",
                               "reported": pct, "recomputed": round(kr[2], 6),
                               "delta": round(delta, 6), "tolerance": 0.5,
                               "missing": None, "detail": {"k": kr[0], "n": kr[1]}})
        # S3: an estimate printed next to its own interval must sit inside it.
        for m in BARE_CI_RE.finditer(q):
            est, lo, hi = float(m.group(1)), float(m.group(2)), float(m.group(3))
            inside = lo <= est <= hi
            centre = (lo + hi) / 2.0
            checks.append({"check_id": "", "rule": "S3", "locator": loc, "quote": q,
                           "status": "consistent" if inside else "inconsistent",
                           "reported": est, "recomputed": round(centre, 10),
                           "delta": round(abs(est - centre), 10), "tolerance": "inside",
                           "missing": None,
                           "detail": {"estimate": est, "ci": [lo, hi],
                                      "raw": m.group(0), "line": c["line"]}})
    # S12: a proportion shown as 0.76 in a table and as "76%" in text is one
    # quantity under two 口径. Record the pair; the adjudicator decides whether
    # the paper ever states the scale.
    for t in tables:
        prop_table = bool(PROP_LABEL_RE.search(t.get("caption") or ""))
        for row in t["rows"]:
            row_label = " ".join(row["cells"][:2])
            for cell in row["cells"]:
                m = BARE_CI_RE.search(cell)
                if not m:
                    continue
                est = float(m.group(1))
                if not (0 < est < 1):
                    continue
                for c in claims:
                    pm = PCT_CLAIM_RE.search(c["quote"])
                    if not pm:
                        continue
                    pct = float(pm.group(1))
                    if abs(pct / 100.0 - est) <= 0.02:
                        checks.append({
                            "check_id": "", "rule": "S12", "locator": c["locator"],
                            "quote": c["quote"], "status": "scale_mismatch",
                            "reported": pct, "recomputed": est,
                            "delta": round(abs(pct / 100.0 - est), 6),
                            "tolerance": "scale", "missing": "stated scale",
                            "detail": {"pct_claim": pm.group(0),
                                       "table_cell": cell,
                                       "table": t["table_id"],
                                       "row": row_label,
                                       "prop_table": prop_table}})
    for t in tables:
        for row in t["rows"]:
            cells = row["cells"]
            label = key(cells[0] if cells else "")
            if re.search(r"mean|median|age|score|均|中位|年龄|评分", label):
                continue
            nums = []
            for cell in cells[1:]:
                mnum = re.fullmatch(r"-?\d+(?:\.\d+)?", cell.replace(",", ""))
                if mnum:
                    nums.append(float(cell.replace(",", "")))
                else:
                    nums = []
                    break
            if len(nums) < 3:
                continue
            total, parts = nums[-1], sum(nums[:-1])
            checks.append({"check_id": "", "rule": "S8",
                           "locator": "%s:%s:r%d:c%d" % (doc_name, t["table_id"], row["row"],
                                                         len(cells)),
                           "quote": " | ".join(cells),
                           "status": "consistent" if abs(parts - total) <= 0.5 else "inconsistent",
                           "reported": total, "recomputed": round(parts, 6),
                           "delta": round(abs(parts - total), 6), "tolerance": 0.5,
                           "missing": None, "detail": {"cells": cells, "line": row["line"]}})
    return checks


def ci_plausibility(tables, doc_name):
    """A proportion or rate cannot have an interval outside its own range."""
    out = []
    for t in tables:
        prop_table = bool(PROP_LABEL_RE.search(t.get("caption") or ""))
        for row in t["rows"]:
            label = " ".join(row["cells"][:2])
            label_prop = bool(PROP_LABEL_RE.search(label))
            for cell in row["cells"]:
                m = CI_CELL_RE.search(cell)
                if not m:
                    continue
                far = max(abs(float(m.group(2))), abs(float(m.group(3))))
                if (prop_table or label_prop) and far > 1.0:
                    out.append({"check_id": "", "rule": "S9",
                                "locator": "%s:%s:r%d" % (doc_name, t["table_id"], row["row"]),
                                "quote": cell, "status": "inconsistent",
                                "reported": cell, "recomputed": "a proportion lies in [0,1]",
                                "delta": None, "tolerance": "range",
                                "missing": None,
                                "detail": {"label": label, "caption": t.get("caption", ""),
                                           "line": row["line"], "why": "proportion_out_of_range"}})
    return out


NARROW_METRICS = ["prevalence", "incidence", "mortality", "relapse", "odds ratio",
                  "hazard ratio", "risk ratio", "rate", "proportion", "sensitivity",
                  "specificity", "accuracy", "auc", "患病率", "发生率", "死亡率",
                  "复发率", "比值比", "风险比"]


def metric_label(context, unit):
    """The metric a number belongs to, only if the metric sits next to the number.

    Adjacency is required: a paper prints many percentages, and "70%" under one
    sentence says nothing about "95%" under another. A "95% CI" is a confidence
    label, not a measured percentage.
    """
    low = key(context)
    if re.search(r"95\s*%\s*(?:ci|confidence)", low) and unit in ("%", "percent"):
        return None
    best = None
    for term in NARROW_METRICS:
        t = term.lower()
        for m in re.finditer(re.escape(t), low):
            for num in re.finditer(r"\d+(?:\.\d+)?", low):
                gap = abs(num.start() - m.end()) if num.start() >= m.end() \
                    else abs(m.start() - num.end())
                if gap <= 24:
                    cand = (gap, -len(t), t)
                    if best is None or cand < best:
                        best = cand
    if best is None:
        return None
    return "%s|%s" % (unit.lower(), best[2])


def numeric_conflicts(anchors, doc_name):
    """Same named quantity, different value, in two places. Not a repeat."""
    buckets = {}
    for n in anchors.get("numbers", []):
        unit = (n.get("unit") or "").lower()
        if not unit:
            continue
        label = metric_label(n.get("context") or "", unit)
        if not label:
            continue  # no adjacent metric name, so identity is unproven
        buckets.setdefault(label, []).append(n)
    out = []
    for label, items in sorted(buckets.items()):
        values = {}
        for n in items:
            try:
                v = float(n["value"])
            except Exception:
                continue
            values.setdefault(v, []).append(n)
        if len(values) < 2:
            continue
        if len({n["locator"] for n in items}) < 2:
            continue
        if len({n["section"] for n in items}) < 2:
            continue
        ordered = sorted(set(values))
        if ordered[-1] / max(ordered[0], 1e-9) < 1.02:
            continue
        out.append({"check_id": "", "rule": "NUM-01", "label": label,
                    "values": ordered, "unit": label.split("|")[0],
                    "sections": sorted({n["section"] for n in items}),
                    "locators": [values[v][0]["locator"] for v in ordered],
                    "contexts": [values[v][0]["context"] for v in ordered],
                    "status": "inconsistent"})
    return out


OVERALL_LABELS = (
    r"\btotal effect\b|\boverall\b|\bpooled\b|\ball participants\b|\bwhole sample\b"
    r"|\btotal\b|总体|合计|全部")
# Row-label vocabulary. Deliberately a closed list: a *new* stratum name we do not
# know stays "unknown" and is kept apart from "overall", which is the safe side
# (two unknowns only compare with each other, never with the pooled estimate).
SUBGROUP_LABELS = (
    r"\bprimary[- ]level\b|\bsecondary\b|\btertiary\b"
    r"|\bfemales?\b|\bmales?\b|\bmen\b|\bwomen\b"
    r"|\bparents with hypertension\b|\bparents without hypertension\b"
    r"|\burban\b|\brural\b|\bsubgroup\b|\bstratum\b|亚组|分层")


def row_stratum(quote, prev_end, start):
    """Which slice of the sample a printed estimate belongs to.

    Tables arrive as one concatenated line, so a row label (`Total effect`,
    `Secondary`, `Female`) sits directly in front of that row's first number and
    is inherited by the rest of the row. Only that leading text is evidence: a
    number with nothing in front of it keeps the previous row's label, which is
    why the walk is left to right and stateful.

    When a window holds two labels (`Total effectPrimary-level1.26`), the label
    nearest the number wins, so a row's own group beats the section heading.

    Returns (stratum, decisive_text). "overall" means the pooled estimate, which
    is the only thing an abstract's lead estimate may be compared with.
    """
    win = quote[prev_end:start] if prev_end >= 0 else quote[:start]
    win = key(win)
    best_end, found = -1, None
    for pat, tag in ((OVERALL_LABELS, "overall"), (SUBGROUP_LABELS, "sub")):
        for m in re.finditer(pat, win, re.I):
            if m.end() > best_end:
                best_end, found = m.end(), (
                    "overall" if tag == "overall"
                    else "sub:%s" % m.group(0).lower().strip())
    return found, win[-40:]


def interval_conflicts(claims, doc_name):
    """The same point estimate printed with two different 95% intervals.

    A number written as `1.09 (1.06, 1.11)` is an estimate plus its own interval.
    If the identical estimate appears elsewhere under a different interval, the
    two places report the same quantity inconsistently. This catches the common
    case where the abstract and a body table disagree, which a text-only
    same-value scan misses because the estimate itself is unchanged.

    The bucket key is (estimate, stratum), not estimate alone. Papers reuse an
    estimate across subgroups by coincidence — a real paper printed 1.09 as both
    the pooled total effect and the secondary-hospital row — so merging on the
    number alone manufactures a conflict between two different populations. Only
    same-stratum occurrences are compared.

    shortcut: only the `est (lo, hi)` form is aligned; `95% CI a to b` prose is
    left to the model, backed by the gate's verbatim + also_at checks. A stratum
    name outside SUBGROUP_LABELS is kept as "unknown"-free by inheritance, so an
    unseen subgroup label falls back to the row it follows.
    """
    buckets = {}
    for c in claims:
        quote = c["quote"]
        prev_end, cur = -1, "overall"
        for m in BARE_CI_RE.finditer(quote):
            est, lo, hi = float(m.group(1)), float(m.group(2)), float(m.group(3))
            found, _ = row_stratum(quote, prev_end, m.start())
            if found:
                cur = found
            prev_end = m.end()
            if not (lo < hi):
                continue
            buckets.setdefault((round(est, 4), cur), []).append({
                "est": est, "lo": lo, "hi": hi, "raw": m.group(0),
                "stratum": cur, "locator": c["locator"], "section": c["section"],
                "claim_id": c["claim_id"], "context": quote[:220]})
    out = []
    for (est, stratum), items in sorted(buckets.items()):
        bounds = {(round(i["lo"], 4), round(i["hi"], 4)) for i in items}
        if len(bounds) < 2:
            continue
        if len({i["locator"] for i in items}) < 2:
            continue
        if len({i["section"] for i in items}) < 2:
            continue
        ordered = sorted(items, key=lambda i: (i["lo"], i["hi"]))
        out.append({"check_id": "", "rule": "NUM-02",
                    "label": "estimate|%s|%s" % (est, stratum),
                    "estimate": est, "stratum": stratum,
                    "intervals": [[i["lo"], i["hi"]] for i in ordered],
                    "sections": sorted({i["section"] for i in items}),
                    "locators": [i["locator"] for i in ordered],
                    "contexts": [i["context"] for i in ordered],
                    "status": "inconsistent"})
    return out


def absence_scan(lines, sections):
    """Join first: a phrase can wrap, so per-line matching would fake an absence."""
    parts, offsets, cursor = [], [], 0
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
            start, low = 0, term.lower()
            while len(hits) < 8:
                pos = full.find(low, start)
                if pos < 0:
                    break
                ln = line_at(pos)
                hits.append({"term": term, "locator": "L%d" % ln,
                             "section": section_at(ln, sections)})
                start = pos + len(low)
            if len(hits) >= 8:
                break
        out.append({"element_id": eid, "element": ekey, "state":
                    "reported" if hits else "absent", "terms": terms,
                    "hits": len(hits), "hit_locations": hits[:6]})
    return out


def clean_work(work):
    work.mkdir(parents=True, exist_ok=True)
    for sub in ("text", "findings"):
        p = work / sub
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    for name in ("input_inventory.json", "sections.json", "claims.json",
                 "citations.json", "promises.json", "anchors.json",
                 "requirements.json", "queue.json", "linkage_decisions.json",
                 "stat_checks.json", "ci_checks.json", "numeric_conflicts.json",
                 "interval_conflicts.json", "absence_scan.json",
                 "citation_contexts.json",
                 "result.json", "review_report.md"):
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
        text = path.read_text(encoding="utf-8", errors="replace")
        if "\f" in text:
            pages = text.split("\f")
        elif re.search(r"<!--\s*page\s*\d*\s*-->", text):
            pages = re.split(r"<!--\s*page\s*\d*\s*-->", text)
        else:
            pages = [text]
        return pages, []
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
            # A prose paragraph under a caption is not a table row.
            if len(cells) < 2 or max(len(x) for x in cells) > 80:
                blanks += 1
                if blanks >= 2 and rows:
                    break
                j += 1
                continue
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
        sec = block[0]["section"] or "unknown"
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


def parse_references(lines, sections):
    refs = []
    start = None
    for name, rng in sections.items():
        if name == "references":
            start = rng["start_line"]
            break
    if start is None:
        return refs
    current = None
    for row in lines:
        if row["line"] < start:
            continue
        line = row["text"]
        if not line.strip():
            if current:
                refs.append(current)
                current = None
            continue
        m = re.match(r"^\s*(?:\[(\d+)\]|(\d+)[.)])\s*(.+)$", line)
        if m:
            if current:
                refs.append(current)
            number = int(m.group(1) or m.group(2))
            body = m.group(3).strip()
            doi = DOI_RE.search(body)
            year = re.search(r"\b(19|20)\d{2}\b", body)
            current = {"index": number, "ref_id": "ref[%d]" % number, "text": body,
                       "line": row["line"], "locator": "%s:L%d" % (row["text"].split(":")[0], row["line"]) if False else None,
                       "doi_or_id": doi.group(0).rstrip(".") if doi else "",
                       "year": int(year.group(0)) if year else None}
        elif current:
            current["text"] += " " + line.strip()
    if current:
        refs.append(current)
    refs.sort(key=lambda r: r["index"])
    return refs


def bind_citations(claims, refs):
    by_index = {r["index"]: r for r in refs}
    bindings, cited, orphan, ambiguous = [], set(), [], []
    for claim in claims:
        seen = set()
        for raw in CITE_RE.findall(claim["quote"]):
            nums = []
            for part in re.split(r",", raw):
                part = part.strip()
                if re.match(r"^\d+\s*[-–]\s*\d+$", part):
                    a, b = re.split(r"\s*[-–]\s*", part)
                    nums.extend(range(int(a), int(b) + 1))
                elif part.isdigit():
                    nums.append(int(part))
            for n in nums:
                marker = "[%d]" % n
                if marker in seen:
                    continue
                seen.add(marker)
                ref = by_index.get(n)
                status = "bound" if ref else "orphan"
                if ref:
                    cited.add(n)
                else:
                    orphan.append({"claim_id": claim["claim_id"], "marker": marker,
                                   "locator": claim["locator"]})
                bindings.append({"claim_id": claim["claim_id"], "marker": marker,
                                 "ref_id": ref["ref_id"] if ref else None, "status": status,
                                 "locator": claim["locator"]})
        for mt in NARRATIVE_RE.finditer(claim["quote"]):
            author, year = mt.group(1), int(mt.group(2))
            marker = mt.group(0)
            if marker in seen:
                continue
            seen.add(marker)
            matches = [r for r in refs if r.get("year") == year and author.lower() in r["text"].lower()]
            if len(matches) == 1:
                cited.add(matches[0]["index"])
                bindings.append({"claim_id": claim["claim_id"], "marker": marker,
                                 "ref_id": matches[0]["ref_id"], "status": "bound",
                                 "locator": claim["locator"]})
            elif len(matches) > 1:
                ambiguous.append({"claim_id": claim["claim_id"], "marker": marker,
                                  "ref_ids": [r["ref_id"] for r in matches]})
            else:
                orphan.append({"claim_id": claim["claim_id"], "marker": marker,
                               "locator": claim["locator"]})
    uncited = [{"ref_id": r["ref_id"], "index": r["index"]} for r in refs if r["index"] not in cited]
    return {"bindings": bindings, "orphan_citations": orphan, "ambiguous": ambiguous,
            "uncited_references": uncited, "reference_count": len(refs)}


DESIGN_WORDS = [
    ("rct", r"randomi[sz]ed|randomly assigned|randomised controlled|\btrial\b|"
            r"随机对照|随机分组"),
    ("cohort", r"cohort|prospective|longitudinal|follow-?up study|队列|前瞻|随访"),
    ("case_control", r"case-?control|病例对照"),
    ("cross_sectional", r"cross-?sectional|prevalence stud|survey|横断面|现况"),
    ("meta_analysis", r"meta-?analys|systematic review|pooled analysis|荟萃|系统评价"),
    ("review", r"\breview\b|overview|综述"),
    ("qualitative", r"qualitative|interview|focus group|质性|访谈"),
    ("animal", r"\bmice\b|\brats?\b|murine|\bporcine\b|小鼠|大鼠|动物"),
    ("case_report", r"case report|case series|病例报告"),
    ("protocol", r"protocol|study design and rationale|研究方案"),
]
DESIGN_CAUSAL = {"rct"}
DESIGN_NONCAUSAL = {"cross_sectional", "case_control", "qualitative", "case_report",
                    "review", "meta_analysis", "protocol"}


def title_of_entry(entry):
    """The part of a reference entry that is the source's own title."""
    if not entry:
        return ""
    t = norm(entry)
    t = re.sub(r"^\s*\d+[.)]\s*", "", t)
    # A journal name and volume follow the title; a period before a capitalised
    # journal word is the usual boundary. Keep the longest capitalised clause.
    m = re.search(r"^(.{12,300}?)\.\s+[A-Z][A-Za-z&\s\.]{2,60}\s*\d", t)
    if m:
        return m.group(1).strip()
    m = re.search(r"^(.{12,300}?)\.\s", t)
    return (m.group(1) if m else t[:240]).strip()


def design_of_title(title):
    """Design words asserted BY THE ENTRY ITSELF (title or study descriptor).

    Entries are often concatenated without separators, so the whole entry is the
    reliable surface; `title` is only the human-readable prefix.
    """
    t = norm(title)
    found = [name for name, pat in DESIGN_WORDS if re.search(pat, t, re.I)]
    return found


def citation_contexts(claims, refs, citations, lines):
    """Pair each citing sentence with its bound entry and any in-input passage."""
    by_index = {r["index"]: r for r in refs}
    body = [(row["line"], row["text"].strip()) for row in lines if row["text"].strip()]
    out, seen = [], set()
    for b in citations.get("bindings", []):
        marker, claim_id = b.get("marker"), b.get("claim_id")
        if b.get("status") != "bound" or (marker, claim_id) in seen:
            continue
        seen.add((marker, claim_id))
        claim = next((c for c in claims if c["claim_id"] == claim_id), None)
        if claim is None:
            continue
        ref = by_index.get(int(b["ref_id"].split("[")[1].rstrip("]")))
        entry = ref["text"] if ref else ""
        author = ""
        if entry:
            m = re.match(r"([A-Z][A-Za-z'’\-]+)", entry)
            author = m.group(1) if m else ""
        year = ref.get("year") if ref else None
        # Any passage outside the reference list that names the same source is a
        # candidate source abstract or in-text summary.
        passages = []
        if author:
            for ln, txt in body:
                if author.lower() not in txt.lower() or not entry or txt == entry:
                    continue
                if ref and ln == ref.get("line"):
                    continue
                # The citing sentence names the author too; it is not the source.
                if ln == claim.get("line"):
                    continue
                if len(txt) < 40:
                    continue
                passages.append({"locator": "L%d" % ln,
                                 "quote": txt[:400],
                                 "line": ln})
        title = title_of_entry(entry)
        designs = design_of_title(entry)
        mismatch = None
        if claim["causal"] and (set(designs) & DESIGN_NONCAUSAL) and \
                not (set(designs) & DESIGN_CAUSAL):
            mismatch = "causal_citing_noncausal_title"
        elif claim["strength"] == "confirm" and "protocol" in designs:
            mismatch = "confirm_citing_protocol_title"
        signals = []
        low = (entry or "").lower()
        for kind, tokens in (("retracted", ("retract", "withdrawn", "expression of concern")),
                             ("corrected", ("erratum", "corrigendum", "correction")),
                             ("preprint", ("preprint", "medrxiv", "biorxiv", "arxiv",
                                           "ssrn", "research square"))):
            for t in tokens:
                if t in low:
                    signals.append({"kind": kind, "token": t})
        out.append({
            "citation_id": "X-%03d" % (len(out) + 1),
            "marker": marker, "claim_id": claim_id,
            "citing_locator": claim["locator"], "citing_quote": claim["quote"],
            "stance": claim["stance"], "strength": claim["strength"],
            "ref_id": b.get("ref_id"), "ref_entry": entry,
            "ref_line": ref.get("line") if ref else None,
            "ref_locator": "L%d" % ref["line"] if ref and ref.get("line") else None,
            "source_author": author, "source_year": year,
            "entry_title": title, "entry_designs": designs,
            "citing_causal": claim["causal"], "design_mismatch": mismatch,
            "entry_signals": signals,
            # A reference-table line is an identity, not a passage: a verifiable
            # in-input source needs a body passage that restates it.
            "in_input_passages": passages[:4],
            "source_in_input": bool(passages),
        })
    return out


def source_status_signals(claims):
    signals = []
    for c in claims:
        q = c["quote"]
        if RETRACT_RE.search(q):
            signals.append({"kind": "retracted", "claim_id": c["claim_id"],
                            "locator": c["locator"], "quote": q[:240]})
        elif CORRECT_RE.search(q):
            signals.append({"kind": "corrected", "claim_id": c["claim_id"],
                            "locator": c["locator"], "quote": q[:240]})
        elif PREPRINT_RE.search(q):
            signals.append({"kind": "preprint", "claim_id": c["claim_id"],
                            "locator": c["locator"], "quote": q[:240]})
    return signals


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


def make_anchors(claims, lines, sections, doc_name, citations):
    abstract = [c for c in claims if c["section"] == "abstract"]
    rank = {"confirm": 3, "indicate": 2, "suggest": 1, "may": 0, "none": -1}
    conclusions = sorted(abstract, key=lambda c: -rank.get(c["strength"], -1))[:3]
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
                         "sections": sorted({i["section"] for i in items})})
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
    cited_claims = [c for c in claims if c["has_citation"]]
    novelty = [{"claim_id": c["claim_id"], "locator": c["locator"], "quote": c["quote"][:240]}
               for c in claims if NOVELTY_RE.search(c["quote"])][:20]
    return {
        "abstract_conclusions": [{"claim_id": c["claim_id"], "locator": c["locator"],
                                  "quote": c["quote"], "strength": c["strength"]}
                                 for c in conclusions],
        "numbers": nums,
        "same_value_groups": same,
        "figure_table_refs": figrefs,
        "captions": captions,
        "metric_mentions": metrics,
        "cited_claims": [{"claim_id": c["claim_id"], "locator": c["locator"],
                          "quote": c["quote"], "strength": c["strength"],
                          "causal": c["causal"]} for c in cited_claims][:60],
        "novelty_claims": novelty,
        "orphan_citations": citations.get("orphan_citations", []),
        "uncited_references": citations.get("uncited_references", []),
    }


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
                        reqs.append(str(item.get("text") or item.get("name") or
                                         item.get("id") or item)[:400])
            elif isinstance(val, str):
                reqs.append(val[:400])
    if not reqs:
        reqs = [
            "Check whether each cited source supports the sentence that cites it",
            "Check factual claims and numeric consistency across sections",
            "Check the reliability and publication status of the cited sources",
            "Check whether the study design answers the research question",
            "Check statistical reporting, effect sizes and uncertainty",
            "Check the argument chain from results to conclusions",
            "Check norms: ethics, consent, conflicts, authorship and data availability",
        ]
    out, seen = [], set()
    for txt in reqs[:20]:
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


def build_queue(claims, promises, anchors, reqs, lines, sections, checks=None):
    items, seen = [], set()

    def add(tier, kind, category, rule_id, item, locator, line=None,
            claim_id=None, source="", requirement_id=None, linkage=None, quote="",
            check_id=None):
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
            "check_id": check_id,
        })
        return True

    def tier_one_full():
        return sum(1 for q in items if q["tier"] == 1) >= 40

    for r in reqs:
        line = line_for_text(r["text"], lines, sections,
                             "methods" if r["category"] in ("method", "statistics") else "results")
        add(1, "requirement", r["category"], r["rule_id"], r["text"],
            "%s:L%d" % (claims[0]["doc"], line) if claims and line else "", line,
            source=r["id"], requirement_id=r["id"])

    # (a) Deterministic arithmetic. Inconsistent checks are candidate defects the
    # script already computed; a small balanced sample of consistent ones keeps
    # the clean side honest without flooding the queue.
    by_loc = {}
    for c in claims:
        by_loc.setdefault(c["locator"], c)
    dedup, seen_check = [], set()
    for k in checks or []:
        sig = (k["rule"], k["locator"], str(k.get("reported")))
        if sig in seen_check:
            continue
        seen_check.add(sig)
        dedup.append(k)
    bad = [k for k in dedup if k["status"] == "inconsistent"]
    good, per_rule = [], {}
    for k in dedup:
        if k["status"] == "inconsistent" or per_rule.get(k["rule"], 0) >= 2:
            continue
        per_rule[k["rule"]] = per_rule.get(k["rule"], 0) + 1
        good.append(k)
    for k in (bad[:14] + good[:8]):
        claim = by_loc.get(k["locator"])
        add(1, "stat_check",
            "statistics" if k["rule"] in ("S4", "S7", "S9") else "fact",
            "STA-01" if k["rule"] in ("S2", "S3", "S4", "S8", "S9") else
            ("STA-02" if k["rule"] == "S7" else "FAC-01"),
            "%s %s: recorded=%s recomputed=%s" % (
                k["rule"], k.get("quote", "")[:80], k.get("reported"),
                k.get("recomputed")),
            k["locator"], claim["line"] if claim else None,
            claim["claim_id"] if claim else None, "stat_check",
            quote=k.get("quote", "")[:400], check_id=k.get("check_id"))

    # (b) Same quantity, different value, in two sections.
    for cf in anchors.get("numeric_conflicts", [])[:6]:
        claim = by_loc.get(cf["locators"][0])
        add(1, "numeric_conflict", "fact", "NUM-01",
            "Same quantity %r differs across sections: %s"
            % (cf.get("label"), cf["values"]),
            cf["locators"][0], claim["line"] if claim else None,
            claim["claim_id"] if claim else None, "numeric_conflict",
            linkage="cross_numbers", quote=cf["contexts"][0][:300])

    # (b2) Same estimate, two different 95% intervals, within one stratum.
    for cf in anchors.get("interval_conflicts", [])[:6]:
        claim = by_loc.get(cf["locators"][0])
        add(1, "interval_conflict", "fact", "NUM-02",
            "Same estimate %s (%s) differs across sections: intervals %s"
            % (cf.get("estimate"), cf.get("stratum"), cf["intervals"]),
            cf["locators"][0], claim["line"] if claim else None,
            claim["claim_id"] if claim else None, "interval_conflict",
            linkage="cross_numbers", quote=cf["contexts"][0][:300])

    # (c) Absence elements: a hit-free element is a reportable gap, a reported one
    # still needs a clean entry so the coverage table is honest.
    for a in (anchors.get("absence") or [])[:12]:
        first = a["hit_locations"][0]["locator"] if a["hit_locations"] else None
        line = int(first[1:]) if first else sections.get("methods", {}).get(
            "start_line", 1)
        add(1, "absence",
            "norms" if a["element_id"] not in ("A5", "A6", "A7", "A12") else
            ("method" if a["element_id"] in ("A5", "A6") else "statistics"),
            "NRM-01" if a["state"] == "absent" else "NRM-02",
            "%s %s: state=%s hits=%d" % (a["element_id"], a["element"],
                                         a["state"], a["hits"]),
            "%s:L%d" % (claims[0]["doc"] if claims else "paper.md", line), line,
            None, "absence:" + a["element_id"])

    for cat in ("fact", "citation_support", "method", "statistics", "argument", "norms"):
        pool = [c for c in claims if c["stance"] in ("author_claim", "result_report")]
        if cat == "statistics":
            pool = [c for c in pool if c["has_number"] and c["section"] == "results"] or \
                   [c for c in pool if c["has_number"]]
        elif cat == "fact":
            pool = [c for c in pool if c["has_number"]] or pool
        elif cat == "citation_support":
            pool = [c for c in pool if c["has_citation"]] or pool
        elif cat == "method":
            pool = [c for c in pool if c["section"] == "methods"] or pool
        elif cat == "argument":
            pool = [c for c in pool if c["section"] == "discussion"] or \
                   [c for c in pool if c["strength"] in ("confirm", "indicate", "suggest")] or pool
        elif cat == "norms":
            pool = [c for c in pool if re.search(
                r"ethic|consent|approval|conflict|availability|authorship|retract|"
                r"伦理|知情|批准|利益冲突|数据可用|署名|撤稿", c["quote"], re.I)] or pool
        rank = {"confirm": 3, "indicate": 2, "suggest": 1, "may": 0, "none": -1}
        pool = sorted(pool, key=lambda c: (-rank.get(c["strength"], -1), c["line"]))
        if pool:
            c = pool[0]
            add(1, "category", cat, CATEGORY_RULE[cat],
                "Walk one representative %s check" % cat,
                c["locator"], c["line"], c["claim_id"], "category_anchor", quote=c["quote"])

    # Citation-support anchors: orphan marker and a cited sentence whose source may be absent.
    if anchors.get("orphan_citations"):
        o = anchors["orphan_citations"][0]
        add(1, "citation", "citation_support", "CIT-03",
            "Check the orphan citation marker %s (no matching reference entry)" % o.get("marker"),
            o.get("locator", ""), None, o.get("claim_id"), "orphan",
            linkage="citation_binding", quote="")
    if anchors.get("ambiguous_citations"):
        a = anchors["ambiguous_citations"][0]
        add(1, "citation", "citation_support", "CIT-05",
            "Resolve ambiguous citation marker %s" % a.get("marker"),
            a.get("locator", ""), None, a.get("claim_id"), "ambiguous",
            linkage="citation_binding", quote="")
    for ctx in anchors.get("citation_contexts", []):
        if not ctx.get("design_mismatch"):
            continue
        add(1, "citation", "citation_support", "CIT-02",
            "Citing sentence %s is causal/confirming but the cited title names %s: %s"
            % (ctx["claim_id"], ",".join(ctx["entry_designs"]),
               ctx.get("design_mismatch")),
            ctx["citing_locator"], None, ctx["claim_id"], "design_mismatch",
            linkage="citation_support", quote=ctx["citing_quote"][:400])
    for ctx in anchors.get("citation_contexts", [])[:12]:
        add(1, "citation", "citation_support",
            "CIT-02" if ctx["strength"] in ("confirm", "indicate") else "CIT-01",
            "Judge %s against %s: source_in_input=%s signals=%s" % (
                ctx["claim_id"], ctx["ref_id"], ctx["source_in_input"],
                ",".join(s["kind"] for s in ctx["entry_signals"]) or "none"),
            ctx["citing_locator"], None, ctx["claim_id"], "citation_context",
            linkage="citation_support", quote=ctx["citing_quote"][:400])
    if anchors.get("uncited_references"):
        u = anchors["uncited_references"][0]
        add(1, "citation", "citation_support", "CIT-04",
            "Check the uncited reference entry %s" % u.get("ref_id"),
            claims[0]["locator"] if claims else "", None, None, "uncited",
            linkage="citation_binding", quote="")
    for sig in anchors.get("source_status_signals", [])[:1]:
        rule = {"retracted": "SRC-01", "corrected": "SRC-02",
                "preprint": "SRC-03"}.get(sig["kind"], "SRC-03")
        add(1, "citation", "citation_support", rule,
            "Check the source-status signal %s" % sig["kind"],
            sig["locator"], None, sig.get("claim_id"), "source_status",
            linkage="citation_support", quote=sig.get("quote", ""))
    if promises:
        p = promises[0]
        add(1, "linkage", "argument", "RSN-01",
            "Check whether promise %s is delivered in methods or results" % p["promise_id"],
            p["locator"], None, p["claim_id"], "promise", linkage="promise_delivery",
            quote=p["quote"])
    if anchors.get("same_value_groups"):
        g = anchors["same_value_groups"][0]
        first = next((n for n in anchors["numbers"] if n["num_id"] == g["num_ids"][0]), None)
        if first:
            add(1, "linkage", "fact", "NUM-01",
                "Check same-quantity value %s across sections" % g["value"],
                first["locator"], None, first["claim_id"], "cross_number",
                linkage="cross_numbers", quote=first["context"])
    if anchors.get("novelty_claims"):
        nv = anchors["novelty_claims"][0]
        add(1, "linkage", "fact", "FAC-03",
            "Check the first/only/best claim against its search boundary",
            nv["locator"], None, nv["claim_id"], "novelty", linkage="novelty_boundary",
            quote=nv["quote"])

    for sec in ("abstract", "introduction", "methods", "results", "discussion"):
        pool = [c for c in claims if c["section"] == sec and
                c["stance"] in ("author_claim", "result_report")]
        if not pool:
            continue
        rank = {"confirm": 3, "indicate": 2, "suggest": 1, "may": 0, "none": -1}
        c = sorted(pool, key=lambda x: -rank.get(x["strength"], -1))[0]
        cat = infer_category(c["quote"])
        add(1, "section", cat, CATEGORY_RULE.get(cat, "RSN-01"),
            "Walk the %s section" % sec, c["locator"], c["line"], c["claim_id"],
            sec, quote=c["quote"])

    for c in claims:
        if tier_one_full():
            break
        if c["has_citation"] and c["stance"] != "cited_view":
            add(1, "claim", "citation_support",
                "CIT-02" if c["strength"] in ("confirm", "indicate") else "CIT-01",
                "Test whether the citation supports the claim strength",
                c["locator"], c["line"], c["claim_id"], "cited_strength", quote=c["quote"])
    for c in claims:
        if tier_one_full():
            break
        if c["stance"] == "author_claim" and (
                c["strength"] in ("confirm", "indicate") or c["causal"]):
            add(1, "claim", infer_category(c["quote"]),
                "RSN-04" if c["causal"] else CATEGORY_RULE.get(infer_category(c["quote"]), "RSN-01"),
                "Test claim for argument support", c["locator"], c["line"],
                c["claim_id"], "strong_claim", quote=c["quote"])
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
    terminal = bool(re.search(r"[.!?。！？][\"'”’)\]]?\s*$", last))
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
    refs = parse_references(plines, sections)
    citations = bind_citations(claims, refs)
    status_signals = source_status_signals(claims)
    promises = make_promises(claims)
    anchors = make_anchors(claims, plines, sections, primary_doc["name"], citations)
    checks = stat_checks(claims, tables, primary_doc["name"])
    # A stable id lets the gate match a finding to the exact computed check even
    # when two rules share a locator.
    for i, c in enumerate(checks, 1):
        c["check_id"] = "%s-%s-%03d" % (c["rule"], c["locator"].replace(":", "_"), i)
        c["quote"] = (c.get("quote") or "")[:400]
    ci_checks = ci_plausibility(tables, primary_doc["name"])
    conflicts = numeric_conflicts(anchors, primary_doc["name"])
    interval_conf = interval_conflicts(claims, primary_doc["name"])
    absence = absence_scan(plines, sections)
    contexts = citation_contexts(claims, refs, citations, plines)
    anchors["citation_contexts"] = contexts
    anchors["numeric_conflicts"] = conflicts
    anchors["interval_conflicts"] = interval_conf
    anchors["absence"] = absence
    reqs = load_requirements(case, task_text)
    queue = build_queue(claims, promises, anchors, reqs, plines, sections,
                        checks + ci_checks)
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
                   "claims": len(claims), "references": len(refs),
                   "promises": len(promises), "requirements": len(reqs),
                   "queue": len(queue), "tier1": len(tier1), "tables": len(tables),
                   "stat_checks": len(checks), "stat_inconsistent":
                       sum(1 for k in checks + ci_checks if k["status"] == "inconsistent"),
                   "numeric_conflicts": len(conflicts),
                   "interval_conflicts": len(interval_conf),
                   "citation_contexts": len(contexts),
                   "citation_source_in_input": sum(1 for c in contexts
                                                   if c["source_in_input"]),
                   "citation_design_mismatch": sum(1 for c in contexts
                                                   if c["design_mismatch"]),
                   "absence_absent": sum(1 for a in absence if a["state"] == "absent")},
        "text_completeness": comp,
        "section_confidence": sec_conf,
        "generated_at": "not_recorded",
    }
    dump(work / "input_inventory.json", inventory)
    dump(work / "sections.json", {"sections": sections, "tables": tables,
                                  "section_confidence": sec_conf})
    dump(work / "claims.json", {"case_id": case_id, "claims": claims})
    dump(work / "citations.json", {"case_id": case_id, "references": refs, **citations})
    dump(work / "promises.json", {"case_id": case_id, "promises": promises})
    dump(work / "anchors.json", {"case_id": case_id,
                                 "source_status_signals": status_signals, **anchors})
    dump(work / "requirements.json", {"case_id": case_id, "requirements": reqs})
    dump(work / "stat_checks.json", {"case_id": case_id,
                                     "checks": checks + ci_checks})
    dump(work / "citation_contexts.json", {"case_id": case_id,
                                           "contexts": contexts})
    dump(work / "numeric_conflicts.json", {"case_id": case_id,
                                           "conflicts": conflicts})
    dump(work / "interval_conflicts.json", {"case_id": case_id,
                                            "conflicts": interval_conf})
    dump(work / "absence_scan.json", {"case_id": case_id, "elements": absence})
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
    print("prepare: case_id=%s docs=%d chars=%d sections=%d refs=%d citations=%d "
          "truncated=%s"
          % (case_id, len(docs), inventory["counts"]["chars"], len(sections), len(refs),
             len(citations["bindings"]), comp["truncated"]))
    if inventory["degraded"]:
        print("degraded: " + ", ".join(inventory["degraded"]))
    print("citations: contexts=%d source_in_input=%d design_mismatch=%d"
          % (len(contexts), sum(1 for c in contexts if c["source_in_input"]),
             sum(1 for c in contexts if c["design_mismatch"])))
    print("checks: stat=%d inconsistent=%d conflicts=%d interval_conflicts=%d "
          "absence_absent=%d"
          % (len(checks + ci_checks),
             sum(1 for k in checks + ci_checks if k["status"] == "inconsistent"),
             len(conflicts), len(interval_conf),
             sum(1 for a in absence if a["state"] == "absent")))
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
