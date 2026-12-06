#!/usr/bin/env python3
"""v1.5.0: what each study found (key_results) and what the body of evidence says.

Two new deterministic blocks, added on top of the v1.4.0 quality appraisal
without touching a single grade:

1. ``extract_key_results(doc)`` reads the *results* of one full-text paper —
   primary outcome, effect estimate with CI/p, sample size, follow-up, harms —
   and anchors every entry to a verbatim quote plus a page/line/table locator.
   A number that is not character-identical inside its own quote is dropped, not
   repaired; a sentence whose numbers cannot be resolved to one reading is
   reported as ambiguous and not emitted. Nothing is ever guessed.

2. ``build_synthesis(...)`` assembles the case-level ``证据综合`` block: which
   studies are in, what they found, what the whole set supports, how certain
   that is (mechanically from the included overall levels), where studies
   disagree, and an explicit statement that no quantitative pooling was done.

The rule table at the top is mirrored in ``recheck.py`` so a second reader can
replay every entry against the fresh document.

No network, no model calls.
"""

from __future__ import annotations

import re
import subprocess
from typing import Any

from extract import Document, DocLine, _index, normalize

VERSION = "1.5.0"

MAX_KEY_RESULTS = 8
MAX_EFFECTS = 6
QUOTE_MAX = 320
KINDS = ("primary_outcome", "effect_estimate", "sample_size", "follow_up", "harm")
MEASURES = ("MD", "SMD", "RR", "OR", "HR", "RD", "beta", "other")

# --------------------------------------------------------------------------
# pattern table (recheck.py keeps an identical copy and replays it)
# --------------------------------------------------------------------------
NUMPART = r"-?\d+(?:\.\d+)?"
CIWORD = r"95\s*%\s*(?:CI|conﬁdence interval|confidence interval|可信区间)"
DASH = r"(?:[–—−-]|to|至)"

PRIMARY_RX = re.compile(r"primary (?:outcome|endpoint)s?|主要(?:结局|终点)", re.I)
# a) a named effect measure with its point estimate. The abbreviation is matched
#    case-sensitively on purpose: a case-insensitive \bOR\b also matches the
#    English word "or" ("620, 640, or 663 objective"), which is not a result.
MEASURE_RX = re.compile(r"(?<![A-Za-z])(MD|SMD|RR|OR|HR|RD)\b\s*[=:]?\s*(" + NUMPART + r")")
BETA_RX = re.compile(r"(?<![A-Za-z])(beta|β)\s*[=:]?\s*(" + NUMPART + r")", re.I)
# b) a reported difference
DIFF_RX = re.compile(r"\b(?:mean |adjusted |between[- ]group |group )?difference\b[^.;\d]{0,30}?(" + NUMPART + r")", re.I)
# c) a fold change
FOLD_RX = re.compile(r"(" + NUMPART + r")\s*[- ]?fold\b", re.I)
# d) a proportion whose 95% CI follows it: "21.1%, 95% CI: 13.0-27.2%"
# the outcome label directly in front of the proportion is captured too:
# "hypertension (21.1%, 95% CI: 13.0-27.2%)" -> label "hypertension".
PCT_CI_RX = re.compile(
    r"([A-Za-z][A-Za-z \-]{2,60}?)\s*\(\s*(" + NUMPART + r")\s*%\s*,\s*" + CIWORD
    + r"\s*:?\s*(" + NUMPART + r")\s*" + DASH + r"\s*(" + NUMPART + r")\s*%\s*\)",
    re.I,
)
# e) a self-contained value with its own CI: "2.36 (95% CI: 1.46-3.83)"
POINT_CI_RX = re.compile(
    r"(" + NUMPART + r")\s*\(\s*" + CIWORD + r"[^.;\d]{0,12}?(" + NUMPART + r")\s*" + DASH + r"\s*(" + NUMPART + r")\s*\)",
    re.I,
)
# f) a percentage with a bracketed interval and no explicit "95% CI" label
BRACKET_CI_RX = re.compile(
    r"(" + NUMPART + r")\s*%\s*[\[\(]\s*(" + NUMPART + r")\s*" + DASH + r"\s*(" + NUMPART + r")\s*[\]\)]",
    re.I,
)
# g) a within-group before-after range with its p value: "10.2-14.9 nmol/L, p = 0.004"
RANGE_P_RX = re.compile(
    r"(" + NUMPART + r")\s*%?\s*" + DASH + r"\s*(" + NUMPART + r")\s*%?[^.;\d]{0,30}?p\s*([=<>])\s*(0?\.\d+|\d+(?:\.\d+)?)",
    re.I,
)
CI_RX = re.compile(CIWORD + r"[^.;\d]{0,24}?(" + NUMPART + r")\s*" + DASH + r"\s*(" + NUMPART + r")", re.I)
CIWORD_RX = re.compile(CIWORD, re.I)
P_RX = re.compile(r"\bp\s*([=<>≤≥])\s*(0?\.\d+|\d+(?:\.\d+)?)", re.I)
N_RX = re.compile(r"\bn\s*=\s*(\d+)", re.I)
N_VERB_RX = re.compile(
    r"(\d+)\s+(?:participants|patients|subjects|adults|women|men|mice|rats|animals)"
    r"\s*(?:were|was)?\s*(?:enrolled|randomi[sz]ed|recruited|assigned|included|analy[sz]ed|completed)",
    re.I,
)
FOLLOWUP_RX = re.compile(
    r"(?:follow[- ]?up|随访)[^.;]{0,40}?(\d+(?:\.\d+)?)\s*(months?|years?|weeks?|days?|月|年|周|天)",
    re.I,
)
HARM_RX = re.compile(r"\b(?:adverse events?|adverse effects?|harms?|side effects?|不良事件|副作用)\b", re.I)
GROUP_RX = re.compile(r"\b([A-Za-z][A-Za-z0-9\-]{1,24})\s+(?:group|arm)\b", re.I)
UNIT_RX = re.compile(r"\s*(nmol/L|mmol/L|µmol/L|umol/L|mg/dL|kg/m2|kg|mmHg|cm|mm|mL|%|points?|years?|months?|weeks?)\b", re.I)
RANGE_CONTEXT_RX = re.compile(
    r"%|nmol|mmol|kg|mmHg|score|level|mass|fat|BMI|testosterone|prevalence|rate|proportion|median|mean", re.I
)
YEAR_RX = re.compile(r"^(?:19|20)\d\d$")

EFFECT_SECTIONS = ("results", "abstract", "body")
SAMPLE_SECTIONS = ("methods", "results", "abstract", "body")
DURATION_SECTIONS = ("methods", "results", "abstract", "body")
HARM_NEGATIVE_RX = re.compile(r"\bno\b|\bnot\b|\bwithout\b|\bnone\b|未|无", re.I)
# a reported null finding is a result too: "did not differ ... (p = 0.653)"
NULL_RESULT_RX = re.compile(
    r"did not differ|no (?:statistically )?significant (?:difference|change)|did not change|"
    r"remained (?:stable|unchanged)|no difference was (?:found|observed)|"
    r"未(?:见|发现)?(?:显著)?差异|无(?:显著)?差异|未见显著变化", re.I
)
# a reference entry is not a result even when it contains "adverse events" or n=.
REFERENCE_LIKE_RX = re.compile(r"doi\.org|https?://|\bet al\.|^\s*\[\d+\]|^\s*\d+\.\s+[A-Z]", re.I)
# a power calculation or a design assumption states what the study planned,
# not what it found ("To detect a difference of 10% ... 16 patients per arm").
DESIGN_ASSUMPTION_RX = re.compile(
    r"power (calculation|analysis)|sample size (calculation|was|were)|to detect a difference|"
    r"were required|were needed|assuming|检验效能|把握度|样本量(计算|估算)", re.I
)
ABBREV = {"vs", "e.g", "i.e", "no", "fig", "table", "dr", "mr", "ms", "approx",
          "ca", "cf", "al", "et", "st", "resp", "ref", "eq", "sec", "suppl", "median"}
# a line-wrapped PDF column ends mid-clause: a quote may end on a word, but not
# on a bare digit, a comma, a dangling bracket or an unfinished "95%".
BAD_TAIL = (",", ";", ":", "(", "[", "-", "–", "—", "−", "/")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _squash(text: str) -> str:
    """Collapse layout whitespace; word order and every character are kept."""
    return re.sub(r"\s+", " ", text).strip()


def reading_document(doc: Document) -> tuple[Document, bool]:
    """A reading-order view of the same file, used only for key_results.

    ``pdftotext -layout`` (the appraisal's text layer) keeps the physical page
    geometry, so on a two-column paper the right column is spliced into the left
    column's lines and section headers disappear. The result blocks need whole
    sentences, so they read the same PDF without ``-layout``: same file, same
    pages, reading order. The appraisal rows are untouched — a grade never sees
    this view. Locators on these entries carry ``text_layer: reading_order``.
    """
    if doc.suffix != ".pdf":
        return doc, False
    try:
        proc = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", doc.path, "-"],
            check=False, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        return doc, False
    text = proc.stdout or ""
    if proc.returncode != 0 or not text.strip():
        return doc, False
    pages = [pg for pg in text.split("\f")]
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    if not pages:
        pages = [text]
    out = Document(doc_id=doc.doc_id, path=doc.path, suffix=doc.suffix, text=text, pages=pages)
    _index(text, pages, out)
    return out, True


def _sentences(ln: DocLine) -> list[str]:
    """Sentence-ish units inside one indexed line.

    The split is abbreviation-aware ("vs." does not end a sentence) and drops
    the shapes that cannot stand as a result on their own: a continuation
    fragment (lower-case or opening-bracket start), a fragment that ends
    mid-number / mid-bracket / inside an unfinished CI, and unbalanced brackets.
    """
    text = ln.text.strip()
    parts: list[str] = []
    start = 0
    for m in re.finditer(r"[.。]\s+(?=[A-Z(\d])", text):
        before = text[:m.start()]
        last = re.split(r"[\s(]", before)[-1].lower()
        if last in ABBREV:
            continue
        parts.append(text[start:m.end()].strip())
        start = m.end()
    parts.append(text[start:].strip())
    out = []
    for part in parts:
        if not part:
            continue
        if part[0].islower() or part[0] in ")](":
            continue
        if part[-1].isdigit() or part.endswith(BAD_TAIL) or part.rstrip().endswith("95%"):
            continue
        if part.count("(") != part.count(")") or part.count("[") != part.count("]"):
            continue
        out.append(_squash(part))
    return out


def _num_in_text(raw: Any, text: str) -> bool:
    """True when the numeric literal appears character-identical in the text."""
    if raw is None:
        return True
    needle = str(raw).lstrip("+")
    return needle in normalize(text)


def _clean_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _fnum(value: float | None) -> str:
    if value is None:
        return ""
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text else "0"


def _value_strings(value: dict[str, Any]) -> list[str]:
    """The literal numbers a value claims, exactly as they appear in the source.

    The raw literal is what gets checked against the quote ("5" must not be
    rewritten as "5.0"); the float fields exist for machine use only.
    """
    raws = value.get("raws") or {}
    out: list[str] = []
    for key in ("estimate", "ci_low", "ci_high", "n", "n_a", "n_b", "p_value",
                "range_low", "range_high", "amount"):
        if key in raws and raws[key] is not None:
            out.append(str(raws[key]))
            continue
        raw = value.get(key)
        if isinstance(raw, (int, float)):
            out.append(str(int(raw)) if float(raw).is_integer() else str(raw))
    return out


def _signature(candidate: dict[str, Any]) -> tuple:
    """Identity of a result: same kind and same numbers is the same finding."""
    value = candidate.get("value") or {}
    return (
        candidate.get("kind"),
        value.get("measure"),
        value.get("estimate"), value.get("ci_low"), value.get("ci_high"),
        value.get("range_low"), value.get("range_high"), value.get("p"),
        value.get("n"), value.get("amount"), value.get("duration"), value.get("outcome"),
        value.get("outcome_label"),
    )


def _value_ok(value: dict[str, Any], quote: str) -> bool:
    return all(_num_in_text(s, quote) for s in _value_strings(value))


def _text_ok(text: str) -> bool:
    """Guard against table rows: a result needs words, not only numbers."""
    return len(re.findall(r"[A-Za-z\u4e00-\u9fff]", text)) >= 12


def _unit_after(text: str, end: int) -> str | None:
    m = UNIT_RX.match(text, end)
    return m.group(1) if m else None


def _blank_effect(measure: str, kind: str) -> dict[str, Any]:
    return {
        "measure": measure, "estimate": None, "ci_low": None, "ci_high": None,
        "p": None, "p_sign": None, "p_value": None,
        "group_a": None, "group_b": None, "n_a": None, "n_b": None,
        "unit": None, "value_kind": kind, "range_low": None, "range_high": None,
        # the literal spellings as printed, used by the quote/number check
        "raws": {},
    }


def _with_p(value: dict[str, Any], text: str) -> dict[str, Any]:
    ps = P_RX.findall(text)
    if len(ps) == 1:
        value["p_sign"] = ps[0][0]
        value["p_value"] = _clean_float(ps[0][1])
        value["p"] = f"{ps[0][0]}{_fnum(value['p_value'])}"
        value["raws"]["p_value"] = ps[0][1]
    return value


LABEL_STOP = re.compile(
    r"^(?:and|or|followed by|with|the|most prevalent|prevalent|followed|by|of|for|was|were|is|are|"
    r"showed|show|observed|were seen|in|on|at|to|symptom|symptoms)\s+", re.I)


def _clean_label(label: str | None) -> str | None:
    """Reduce a captured lead-in to the outcome name it introduces.

    The capture window is deliberately wide (it must reach back over wording
    like "the most prevalent comorbidities were"), so the label is trimmed from
    both ends: connectives off the front, and only the last two words kept.
    """
    if not label:
        return None
    cleaned = label.strip(" ,;:-")
    for _ in range(4):
        new_cleaned = LABEL_STOP.sub("", cleaned).strip()
        if new_cleaned == cleaned:
            break
        cleaned = new_cleaned
    tokens = [t for t in re.split(r"\s+", cleaned) if t]
    if len(tokens) > 2:
        cleaned = " ".join(tokens[-2:])
        for _ in range(4):
            new_cleaned = LABEL_STOP.sub("", cleaned).strip()
            if new_cleaned == cleaned:
                break
            cleaned = new_cleaned
    return cleaned.strip(" ,;:-")[:40] or None


def _point_ci_entry(text: str, estimate_raw: str, low_raw: str, high_raw: str,
                    kind: str, groups: list[str]) -> dict[str, Any]:
    """One self-contained "value with its own interval" candidate."""
    value = _blank_effect("other", kind)
    value["estimate"] = _clean_float(estimate_raw)
    value["ci_low"] = _clean_float(low_raw)
    value["ci_high"] = _clean_float(high_raw)
    value["unit"] = "%" if kind == "proportion" else None
    value["group_a"] = groups[0] if len(groups) == 2 else None
    value["group_b"] = groups[1] if len(groups) == 2 else None
    value["raws"].update({"estimate": estimate_raw, "ci_low": low_raw, "ci_high": high_raw})
    _with_p(value, text)
    return {"kind": "effect_estimate", "value": value, "confidence": "direct",
            "extract_rule": "effect.value_with_ci", "text": text}


# --------------------------------------------------------------------------
# key results
# --------------------------------------------------------------------------
def _effect_candidates(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse one sentence into effect-estimate candidates.

    Every branch is self-contained: either the sentence carries exactly one
    numeric reading, or the reading is spelled out by the pattern itself
    (a value directly followed by its own confidence interval). Anything else is
    returned as ambiguous and not emitted.
    """
    ambiguous: list[str] = []
    measures = MEASURE_RX.findall(text) + BETA_RX.findall(text)
    diffs = DIFF_RX.findall(text)
    folds = FOLD_RX.findall(text)
    pcts = PCT_CI_RX.findall(text)
    points = POINT_CI_RX.findall(text)
    brackets = BRACKET_CI_RX.findall(text)
    ranges = RANGE_P_RX.findall(text)
    cis = CI_RX.findall(text)

    if points or brackets:
        if diffs:
            return [], ["同一句既有差值又有『数值+CI』结构，解析不唯一，未收"]
        if measures:
            # "MD -4.2 (95% CI -6.1 to -2.3)" is ONE result: the named measure
            # and the bracketed interval describe the same number. Anything
            # else is a genuine ambiguity and is not emitted.
            if len(measures) == 1 and points:
                raw_measure, estimate_raw = measures[0]
                match = next((pt for pt in points if pt[0] == estimate_raw), None)
                if match:
                    measure = raw_measure.strip()
                    measure = "beta" if measure.lower() in ("beta", "β") else measure.upper()
                    groups = GROUP_RX.findall(text)
                    entry = _point_ci_entry(text, match[0], match[1], match[2], "point", groups)
                    entry["value"]["measure"] = measure if measure in MEASURES else "other"
                    entry["extract_rule"] = "effect.measure_ci_p"
                    return [entry], ambiguous
            return [], ["同一句既有独立效应量又有『数值+CI』结构，解析不唯一，未收"]
        groups = GROUP_RX.findall(text)
        out = []
        for estimate_raw, low_raw, high_raw in points:
            out.append(_point_ci_entry(text, estimate_raw, low_raw, high_raw, "point", groups))
        for estimate_raw, low_raw, high_raw in brackets:
            out.append(_point_ci_entry(text, estimate_raw, low_raw, high_raw, "proportion", groups))
        return out, ambiguous

    if measures or diffs:
        if len(measures) > 1 or len(diffs) > 1 or (measures and diffs):
            return [], ["多个效应量候选，解析不唯一，未收"]
        if len(cis) > 1:
            return [], ["多个区间候选，解析不唯一，未收"]
        if CIWORD_RX.search(text) and not cis:
            # the CI label is there but its numbers were wrapped onto the next
            # column line; a bare estimate would drop required structure.
            return [], ["CI 标签与数字不在一行，结构不完整，未收"]
        if measures:
            raw_measure, estimate_raw = measures[0]
            measure = raw_measure.strip()
            measure = "beta" if measure.lower() in ("beta", "β") else measure.upper()
        else:
            measure, estimate_raw = "other", diffs[0]
        value = _blank_effect(measure if measure in MEASURES else "other", "point")
        value["estimate"] = _clean_float(estimate_raw)
        value["raws"]["estimate"] = estimate_raw
        if cis:
            value["ci_low"] = _clean_float(cis[0][0])
            value["ci_high"] = _clean_float(cis[0][1])
            value["raws"]["ci_low"], value["raws"]["ci_high"] = cis[0][0], cis[0][1]
        value["unit"] = _unit_after(text, text.find(estimate_raw) + len(estimate_raw))
        _with_p(value, text)
        confidence = "direct" if (value["ci_low"] is not None and value["ci_high"] is not None) else "inferred"
        rule = "effect.measure_ci_p" if confidence == "direct" else "effect.measure_p_fallback"
        return [{"kind": "effect_estimate", "value": value, "confidence": confidence,
                 "extract_rule": rule, "text": text}], ambiguous

    if pcts:
        # every "proportion (95% CI a-b)" pair is self-contained: one sentence
        # may legitimately report several of them (fever, cough, fatigue ...).
        out = []
        for label, estimate_raw, low_raw, high_raw in pcts[:3]:
            value = _blank_effect("other", "proportion")
            value["estimate"] = _clean_float(estimate_raw)
            value["ci_low"] = _clean_float(low_raw)
            value["ci_high"] = _clean_float(high_raw)
            value["unit"] = "%"
            value["outcome_label"] = _clean_label(label)
            value["raws"].update({"estimate": estimate_raw, "ci_low": low_raw, "ci_high": high_raw})
            _with_p(value, text)
            out.append({"kind": "effect_estimate", "value": value, "confidence": "direct",
                        "extract_rule": "effect.proportion_with_ci", "text": text})
        if len(pcts) > 3:
            ambiguous.append(f"同一句有 {len(pcts)} 个『比例+CI』，只收前 3 个")
        return out, ambiguous

    if folds:
        if len(folds) > 1:
            return [], ["多个倍数候选，解析不唯一，未收"]
        value = _blank_effect("other", "fold")
        value["estimate"] = _clean_float(folds[0])
        value["unit"] = "fold"
        value["raws"]["estimate"] = folds[0]
        return [{"kind": "effect_estimate", "value": value, "confidence": "direct",
                 "extract_rule": "effect.fold_change", "text": text}], ambiguous

    if ranges:
        # every "low-high ... p = x" match is self-contained: one sentence may
        # report several before-after changes, each with its own p value.
        if not RANGE_CONTEXT_RX.search(text):
            return [], ["区间句缺少结果语境词，未收"]
        out = []
        for low_raw, high_raw, sign, p_raw in ranges[:3]:
            low, high = _clean_float(low_raw), _clean_float(high_raw)
            if low is None or high is None:
                continue
            if YEAR_RX.match(low_raw) and YEAR_RX.match(high_raw):
                ambiguous.append("候选是年份区间而非结果值，未收")
                continue
            value = _blank_effect("other", "within_group_change")
            value["range_low"] = low
            value["range_high"] = high
            value["p_sign"] = sign
            value["p_value"] = _clean_float(p_raw)
            value["p"] = f"{sign}{_fnum(value['p_value'])}"
            value["raws"].update({"range_low": low_raw, "range_high": high_raw, "p_value": p_raw})
            out.append({"kind": "effect_estimate", "value": value, "confidence": "direct",
                        "extract_rule": "effect.within_group_change_p", "text": text})
        if len(ranges) > 3:
            ambiguous.append(f"同一句有 {len(ranges)} 个前后区间，只收前 3 个")
        if out:
            return out, ambiguous

    if NULL_RESULT_RX.search(text):
        ps = P_RX.findall(text)
        if len(ps) == 1:
            value = _blank_effect("other", "null_result")
            value["p_sign"], value["p_value"] = ps[0][0], _clean_float(ps[0][1])
            value["p"] = f"{ps[0][0]}{_fnum(value['p_value'])}"
            value["raws"]["p_value"] = ps[0][1]
            return [{"kind": "effect_estimate", "value": value, "confidence": "direct",
                     "extract_rule": "effect.null_result_p", "text": text}], ambiguous
        return [], ambiguous + ["阴性结果句缺少唯一 p 值，未收"]

    return [], ambiguous


def _entry(kind: str, text: str, value: dict[str, Any], ln: DocLine,
           rule: str, confidence: str, doc: Document,
           text_layer: str = "layout") -> dict[str, Any]:
    locator = doc.locator(ln)
    locator["text_layer"] = text_layer
    return {
        "kind": kind,
        "text": text,
        "value": value,
        "quote": text[:QUOTE_MAX],
        "locator": locator,
        "extract_rule": rule,
        "confidence": confidence,
    }


def extract_key_results(doc: Document) -> dict[str, Any]:
    """Deterministic result extraction for one document. Never raises."""
    out: dict[str, Any] = {
        "key_results": [],
        "not_extractable": [],
        "ambiguous_extractions": [],
        "extract_rule_table": "results.v1.5",
    }
    if not doc.text.strip():
        out["not_extractable"].append({
            "doc_id": doc.doc_id,
            "reason": "no extractable text layer (scanned or unreadable file); no result was invented",
        })
        return out

    work_doc, reading_used = reading_document(doc)
    out["text_layer"] = "reading_order" if reading_used else "layout"
    entries: list[dict[str, Any]] = []
    sections_with_text = {ln.section for ln in work_doc.lines}
    # a reference-list line is not a result even when it carries "adverse
    # events" or "n ="; on column-merged PDFs the reference list is often
    # mis-sectioned as body/abstract, so the filter is content-based.
    usable = [ln for ln in work_doc.lines if not REFERENCE_LIKE_RX.search(ln.text)
              and not DESIGN_ASSUMPTION_RX.search(ln.text)]
    # a two-column PDF often defeats the header detector entirely; when the
    # document exposes no results/abstract section, the methods text is the only
    # remaining reading surface, so it is accepted for result extraction.
    has_result_section = any(ln.section in ("results", "abstract") for ln in usable)
    effect_sections = EFFECT_SECTIONS if has_result_section else EFFECT_SECTIONS + ("methods",)
    effect_lines = [ln for ln in usable if ln.section in effect_sections]
    sample_lines = [ln for ln in usable if ln.section in SAMPLE_SECTIONS]
    duration_lines = [ln for ln in usable if ln.section in DURATION_SECTIONS]

    def add(candidate: dict[str, Any], ln: DocLine) -> bool:
        if len(entries) >= MAX_KEY_RESULTS:
            return False
        if not _text_ok(candidate["quote"]):
            out["ambiguous_extractions"].append(
                f"{doc.doc_id} p{ln.page} L{ln.line}: 引文只有表格数字没有句子，整条未收")
            return False
        if not _value_ok(candidate["value"], candidate["quote"]):
            out["ambiguous_extractions"].append(
                f"{doc.doc_id} p{ln.page} L{ln.line}: 数字未在引文中逐字出现，整条降级未收")
            return False
        signature = _signature(candidate)
        for existing in entries:
            if _signature(existing) == signature:
                return False
        entries.append(candidate)
        return True

    # 1) primary outcome: the sentence that names the trial's primary endpoint
    primary_taken = False
    for pool in (effect_lines, [l for l in work_doc.lines if l.section == "methods"]):
        for ln in pool:
            if primary_taken:
                break
            for sent in _sentences(ln):
                if len(sent) > QUOTE_MAX:
                    out["ambiguous_extractions"].append(
                        f"{doc.doc_id} p{ln.page} L{ln.line}: 主要结局句超长，未收")
                    continue
                if not PRIMARY_RX.search(sent):
                    continue
                value = {"outcome": sent[:160], "named": True,
                         "reported_result": bool(re.search(r"\d", sent))}
                add(_entry("primary_outcome", sent, value, ln, "primary.named_endpoint", "direct", work_doc, out["text_layer"]), ln)
                primary_taken = True
                break

    # 2) effect estimates
    for ln in effect_lines:
        if len([e for e in entries if e["kind"] == "effect_estimate"]) >= MAX_EFFECTS:
            break
        for sent in _sentences(ln):
            if len(sent) > QUOTE_MAX:
                continue
            if len([e for e in entries if e["kind"] == "effect_estimate"]) >= MAX_EFFECTS:
                break
            cands, ambiguous = _effect_candidates(sent)
            out["ambiguous_extractions"].extend(f"{doc.doc_id} p{ln.page} L{ln.line}: {a}" for a in ambiguous)
            for cand in cands:
                if len([e for e in entries if e["kind"] == "effect_estimate"]) >= MAX_EFFECTS:
                    break
                add(_entry(cand["kind"], cand["text"], cand["value"], ln,
                           cand["extract_rule"], cand["confidence"], work_doc, out["text_layer"]), ln)

    # 3) harms
    for ln in effect_lines + [l for l in work_doc.lines if l.section == "discussion"]:
        if len([e for e in entries if e["kind"] == "harm"]) >= 2:
            break
        if not HARM_RX.search(ln.text):
            continue
        for sent in _sentences(ln):
            if len(sent) > QUOTE_MAX or not HARM_RX.search(sent):
                continue
            n = None
            m = N_RX.search(sent)
            if m:
                n = int(m.group(1))
            if n is None and not HARM_NEGATIVE_RX.search(sent):
                continue
            value = {"description": sent[:160], "n": n}
            add(_entry("harm", sent, value, ln, "harm.adverse_event_sentence", "direct", work_doc, out["text_layer"]), ln)

    # 4) sample size: an explicit n= or a count with its enrolment verb.
    #    Up to three distinct counts are kept (total, per arm), each anchored.
    for ln in sample_lines:
        if len([e for e in entries if e["kind"] == "sample_size"]) >= 3:
            break
        if not (N_RX.search(ln.text) or N_VERB_RX.search(ln.text)):
            continue
        for sent in _sentences(ln):
            if len(sent) > QUOTE_MAX:
                continue
            m = N_RX.search(sent) or N_VERB_RX.search(sent)
            if not m:
                continue
            raw = m.group(1)
            value = {"n": int(raw), "population": sent[:160], "raws": {"n": raw}}
            add(_entry("sample_size", sent, value, ln, "sample.n_enrolled_or_analysed", "direct", work_doc, out["text_layer"]), ln)
            break

    # 5) follow-up duration: only an explicit "follow-up" statement counts
    for ln in duration_lines:
        if len([e for e in entries if e["kind"] == "follow_up"]) >= 2:
            break
        if not FOLLOWUP_RX.search(ln.text):
            continue
        for sent in _sentences(ln):
            if len(sent) > QUOTE_MAX or not FOLLOWUP_RX.search(sent):
                continue
            mm = FOLLOWUP_RX.search(sent)
            value = {"duration": f"{mm.group(1)} {mm.group(2)}", "amount": _clean_float(mm.group(1)),
                     "unit": mm.group(2), "raws": {"amount": mm.group(1)}}
            add(_entry("follow_up", sent, value, ln, "followup.duration_sentence", "direct", work_doc, out["text_layer"]), ln)
            break

    out["key_results"] = entries
    if not entries:
        reason = "结果段未给出可解析的文本结果"
        if not ({"results", "abstract", "body"} & sections_with_text):
            reason = "文档没有 results/abstract 文本段（可能只有图表或非研究性文本）"
        elif out["ambiguous_extractions"]:
            reason = "结果句存在但解析不唯一，保守弃权：" + out["ambiguous_extractions"][0]
        out["not_extractable"].append({"doc_id": doc.doc_id, "reason": reason})
    return out


# --------------------------------------------------------------------------
# evidence synthesis
# --------------------------------------------------------------------------
CERTAINTY_RULE = (
    "纳入 ≥1 篇且全部低风险→高；任一高风险→低；无纳入或全部不可评价→极低；其余→中"
)
RISK_RANK = {"低风险": 0, "中等风险": 1, "证据不足": 2, "高风险": 3}
LEVELS = ("低风险", "中等风险", "高风险", "证据不足", "不可评价")
DOC_CONFIDENCE = {"低风险": "high", "中等风险": "moderate", "高风险": "low",
                  "证据不足": "very_low", "不可评价": "very_low"}
KIND_CN = {"effect_estimate": "效应量", "sample_size": "样本量", "harm": "不良事件",
           "follow_up": "随访时点", "primary_outcome": "主要结局命名"}


def _kind_cn(kind: str) -> str:
    return KIND_CN.get(kind, kind)


def _certainty(included: list[dict[str, Any]], all_levels: list[str]) -> dict[str, Any]:
    inputs = [d["overall_level"] for d in included]
    if not included or all(level == "不可评价" for level in inputs):
        level = "极低"
    elif all(level == "低风险" for level in inputs):
        level = "高"
    elif any(level == "高风险" for level in inputs):
        level = "低"
    else:
        level = "中"
    return {"level": level, "rule": CERTAINTY_RULE, "inputs": inputs,
            "quality_distribution": {lv: all_levels.count(lv) for lv in LEVELS}}


def _research_question(case: dict[str, Any], task_text: str) -> dict[str, Any]:
    for key in ("research_question", "question", "研究问题", "科研问题", "题目"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return {"text": value.strip()[:500], "locator": f"case.json:{key}"}
    for line in (task_text or "").splitlines():
        line = line.strip().lstrip("#").strip()
        if len(line) > 12:
            return {"text": line[:500], "locator": "task.md:1"}
    return {"text": "", "locator": None}


def _overall_support(appraisal: dict[str, Any] | None, item: dict[str, Any]) -> dict[str, Any]:
    """A pointer to the appraisal record behind one document's overall level.

    The overall level is computed from the bias rows, so the support names the
    first such row (id + locator) rather than quoting anything: nothing here is
    presented as a sentence from the paper.
    """
    appraisal = appraisal or {}
    row = next((r for r in appraisal.get("rows", []) if r.get("family") == "bias_risk"), None)
    return {
        "doc_id": item.get("doc_id"),
        "kind": "appraisal_overall",
        "overall_level": item.get("overall_level"),
        "row_id": (row or {}).get("row_id"),
        "locator": (row or {}).get("locator") or {"file": item.get("doc_id"), "page": None,
                                                 "line": None, "section": "bias_risk"},
    }


def _answer_claims(included: list[dict[str, Any]], appraisals: list[dict[str, Any]],
                   certainty: dict[str, Any]) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    by_id = {a["doc_id"]: a for a in appraisals}
    preference = ("effect_estimate", "sample_size", "harm", "follow_up", "primary_outcome")
    for item in included:
        doc_id = item["doc_id"]
        refs = item.get("key_results_refs") or []
        if not refs:
            continue
        chosen = next((r for kind in preference for r in refs if r["kind"] == kind), refs[0])
        kr = next((k for k in by_id[doc_id]["key_results"]
                   if k["locator"] == chosen["locator"] and k["kind"] == chosen["kind"]),
                  by_id[doc_id]["key_results"][0])
        claim = f"{doc_id} 报告的{_kind_cn(kr['kind'])}：{kr['text'][:180]}"
        claims.append({
            "claim": claim,
            "support": [{"doc_id": doc_id, "kind": "key_results", "locator": kr["locator"],
                         "quote": kr["quote"][:200]}],
            "confidence": DOC_CONFIDENCE.get(item["overall_level"], "very_low"),
        })
    if included:
        claims.append({
            "claim": ("纳入的 %d 篇研究分别给出上述结果；证据确定性为%s，不做定量合并。"
                      % (len(included), certainty["level"])),
            "support": [_overall_support(by_id.get(d["doc_id"]), d) for d in included],
            "confidence": DOC_CONFIDENCE.get(
                "低风险" if certainty["level"] == "高" else
                "中等风险" if certainty["level"] == "中" else
                "高风险" if certainty["level"] == "低" else "不可评价", "very_low"),
        })
    else:
        supports = [_overall_support(a, {"doc_id": a["doc_id"], "overall_level":
                                         (a.get("overall") or {}).get("level") or "不可评价"})
                    for a in appraisals]
        if supports:
            claims.append({
                "claim": "没有任何一篇材料达到可纳入的证据水平，因此不对科研问题给出结论。",
                "support": supports,
                "confidence": "very_low",
            })
    return claims


def _sig(value: dict[str, Any]) -> bool | None:
    lo, hi = value.get("ci_low"), value.get("ci_high")
    if lo is None or hi is None:
        return None
    if (lo > 0 and hi > 0) or (lo < 0 and hi < 0):
        return True
    if lo <= 0 <= hi:
        return False
    return None


def _conflicts(included: list[dict[str, Any]], by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Same measure reported with incompatible significance across studies."""
    by_measure: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
    for item in included:
        appraisal = by_id[item["doc_id"]]
        for kr in appraisal.get("key_results", []):
            if kr["kind"] != "effect_estimate":
                continue
            measure = (kr["value"] or {}).get("measure")
            if not measure or measure == "other":
                continue
            by_measure.setdefault(measure, []).append((item, kr))
    conflicts: list[dict[str, Any]] = []
    for measure, entries in by_measure.items():
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                (item_a, kr_a), (item_b, kr_b) = entries[i], entries[j]
                if item_a["doc_id"] == item_b["doc_id"]:
                    continue
                va, vb = kr_a["value"] or {}, kr_b["value"] or {}
                sig_a, sig_b = _sig(va), _sig(vb)
                opposite = (
                    va.get("estimate") is not None and vb.get("estimate") is not None
                    and va["estimate"] * vb["estimate"] < 0
                )
                if not ((sig_a is not None and sig_b is not None and sig_a != sig_b) or opposite):
                    continue
                rank_a = RISK_RANK.get(item_a["overall_level"], 9)
                rank_b = RISK_RANK.get(item_b["overall_level"], 9)
                worse = "a" if (sig_a is False and sig_b is True) else "b" if (sig_b is False and sig_a is True) else None
                explains: Any = None
                if rank_a == rank_b:
                    explains = False
                elif worse == "a" and rank_a > rank_b:
                    explains = True
                elif worse == "b" and rank_b > rank_a:
                    explains = True
                conflicts.append({
                    "topic": f"{measure} 报告方向/显著性不一致",
                    "positions": [
                        {"doc_id": item_a["doc_id"], "quote": kr_a["quote"][:200],
                         "locator": kr_a["locator"], "overall_level": item_a["overall_level"]},
                        {"doc_id": item_b["doc_id"], "quote": kr_b["quote"][:200],
                         "locator": kr_b["locator"], "overall_level": item_b["overall_level"]},
                    ],
                    "quality_explains": explains,
                    "rule": "conflict.same_measure_significance.v1.5",
                })
    return conflicts[:6]


def build_synthesis(docs: list[Document], appraisals: list[dict[str, Any]],
                    case: dict[str, Any], task_text: str) -> dict[str, Any]:
    """Assemble the case-level 证据综合 block from already-computed blocks."""
    by_id = {a["doc_id"]: a for a in appraisals}
    by_doc = {d.doc_id: d for d in docs}
    all_levels: list[str] = []
    included: list[dict[str, Any]] = []
    unsure = excluded = 0
    for appraisal in appraisals:
        doc = by_doc.get(appraisal["doc_id"])
        level = (appraisal.get("overall") or {}).get("level") or "不可评价"
        all_levels.append(level)
        if doc is None or not doc.text.strip() or level == "不可评价":
            # nothing could be read or appraised: the study cannot enter the
            # answer at all.
            excluded += 1
            continue
        if not appraisal.get("key_results"):
            # appraisable, but no result could be located in it; a human has to
            # open it before it can support the answer.
            unsure += 1
            continue
        refs = [
            {"index": i, "kind": kr["kind"], "locator": kr["locator"]}
            for i, kr in enumerate(appraisal.get("key_results", []))
        ]
        included.append({"doc_id": appraisal["doc_id"], "overall_level": level,
                         "key_results_refs": refs})

    certainty = _certainty(included, all_levels)
    review_refs = [
        {"doc_id": a["doc_id"], "row_id": entry.get("row_id"), "item_id": entry.get("item_id"),
         "why": entry.get("why")}
        for a in appraisals for entry in (a.get("review_queue") or [])
    ]
    not_poolable = {
        "reason": ("各研究在人群、干预/暴露、结局定义与随访时点上不一致，且纳入研究数量与质量不足以支持"
                   "定量合并；本块只逐条呈现研究结果与质量，不给出合并效应量、不给出异质性统计量。"),
        "rule": "synthesis.no_pooling.v1.5",
        "pooled_effect": None,
    }
    return {
        "research_question": _research_question(case, task_text),
        "included": included,
        "excluded_count": excluded,
        "unsure_count": unsure,
        "quality_distribution": certainty["quality_distribution"],
        "answer": _answer_claims(included, appraisals, certainty),
        "certainty": certainty,
        "conflicts": _conflicts(included, by_id),
        "not_poolable": not_poolable,
        "human_review_refs": review_refs,
        "inclusion_rule": ("纳入=有可评文本且定位到 ≥1 条 key_results；待定=可评但抽不到结果（需人工开原文）；"
                           "排除=无文本层或不可评价。风险等级不决定纳入，只进入 certainty 的机械计算。"),
        "assembly": ("第一段（确定性）内装配：included/计数/质量分布/certainty 由脚本从既有块机械推出，"
                     "answer.support 只能指向 key_results 或评价行；第二阶段只允许改写 claim 措辞。"),
    }


def merge_claims(synthesis: dict[str, Any], fill: dict[str, Any]) -> tuple[int, list[str]]:
    """Stage-2 reword merge: position-addressable claim text only.

    The agent may rephrase ``answer[i].claim``. Support lists, counts, levels and
    every number are frozen: a rewrite that changes the numeric tokens is
    rejected and reported, never applied.
    """
    applied = 0
    rejected: list[str] = []
    answers = synthesis.get("answer") or []
    rewrites = fill.get("answers") if isinstance(fill, dict) else None
    if not isinstance(rewrites, list):
        return 0, ["synthesis fill had no 'answers' list; nothing merged"]
    for entry in rewrites:
        if not isinstance(entry, dict):
            rejected.append("entry is not an object")
            continue
        index = entry.get("index")
        claim = entry.get("claim")
        if not isinstance(index, int) or not (0 <= index < len(answers)):
            rejected.append(f"index out of range: {index!r}")
            continue
        if not isinstance(claim, str) or not claim.strip() or len(claim) > 500:
            rejected.append(f"claim at {index} is empty or too long")
            continue
        before = answers[index].get("claim") or ""
        if sorted(re.findall(r"\d+(?:\.\d+)?", before)) != sorted(re.findall(r"\d+(?:\.\d+)?", claim)):
            rejected.append(f"claim at {index} changes numeric tokens; kept the deterministic wording")
            continue
        answers[index]["claim"] = claim.strip()
        answers[index]["claim_rewritten_by_agent"] = True
        applied += 1
    return applied, rejected

