#!/usr/bin/env python3
"""Deterministic arithmetic cross-checks over extracted documents.

Each check emits a finding only when both sides parse unambiguously from
locatable sentences. Ambiguity is reported back through ``ambiguous`` so the
caller can note "not checked" instead of guessing. A finding always carries
both source sentences, so a reader can redo the arithmetic without reopening
the whole paper.
"""

from __future__ import annotations

import re
from typing import Any

from extract import Document, DocLine

_NUM = r"(\d+(?:\.\d+)?)"


def _sentences(doc: Document) -> list[DocLine]:
    return [ln for ln in doc.lines if ln.section not in ("references", "title")]


def _search(doc: Document, pattern: str) -> tuple[re.Match, DocLine] | None:
    rx = re.compile(pattern, re.I)
    for ln in _sentences(doc):
        m = rx.search(ln.text)
        if m:
            return m, ln
    return None


def _search_all(doc: Document, pattern: str) -> list[tuple[re.Match, DocLine]]:
    rx = re.compile(pattern, re.I)
    out = []
    for ln in _sentences(doc):
        m = rx.search(ln.text)
        if m:
            out.append((m, ln))
    return out


def _finding(calc_id: str, a: float, b: float, op: str, tol: float, verdict: str,
             ln_a: DocLine, ln_b: DocLine, note: str) -> dict[str, Any]:
    return {
        "calc_id": calc_id,
        "calc": {"a": a, "b": b, "op": op, "tolerance": tol, "verdict": verdict},
        "line_a": ln_a,
        "line_b": ln_b,
        "note": note,
    }


def check_enrolled_vs_analyzed(doc: Document) -> tuple[list[dict], list[str]]:
    """Enrolled/randomized N vs analysed N inconsistent without an explanation."""
    enrolled = _search(
        doc,
        _NUM + r"\s+(?:participants|patients|subjects|adults|mice|rats|animals)\b[^.;]{0,60}?\b(?:were |was )?(?:enrolled|randomi[sz]ed|recruited)\b"
        r"|(?:enrolled|randomi[sz]ed|recruited)\b[^.;]{0,40}?" + _NUM + r"\s+(?:participants|patients|subjects|adults|mice|rats|animals)\b",
    )
    analyzed = _search(
        doc,
        _NUM + r"\s+(?:participants|patients|subjects|adults|mice|rats|animals)\b[^.;]{0,60}?\b(?:were |was )?(?:analy[sz]ed|included in the (?:final )?analysis|completed (?:the study|both periods))\b"
        r"|(?:analy[sz]ed|included in the (?:final )?analysis)\b[^.;]{0,40}?" + _NUM + r"\s+(?:participants|patients|subjects|adults|mice|rats|animals)\b",
    )
    if not enrolled or not analyzed:
        return [], ["n_enrolled_vs_analyzed: enrolled or analyzed count not locatable"]
    (m_e, ln_e), (m_a, ln_a) = enrolled, analyzed
    n_e, n_a = float(m_e.group(1)), float(m_a.group(1))
    if n_e == n_a:
        return [], []
    # an explained difference (withdrew/lost/excluded with a matching number) is not a finding
    explain = re.compile(r"withdr(?:ew|aw)|lost to follow|excluded|discontinued|died|失访|退出|剔除", re.I)
    for ln in _sentences(doc):
        if not explain.search(ln.text):
            continue
        nums = [float(x) for x in re.findall(_NUM, ln.text)]
        if any(abs((n_e - n_a) - x) < 0.5 or abs((n_e - x) - n_a) < 0.5 for x in nums):
            return [], []
    return [
        _finding(
            "n_enrolled_vs_analyzed",
            n_e,
            n_a,
            "!=",
            0,
            "mismatch",
            ln_e,
            ln_a,
            "enrolled/randomized count differs from analyzed count and no matching explanation sentence was found",
        )
    ], []


def check_group_sum(doc: Document) -> tuple[list[dict], list[str]]:
    """Sum of group sizes should equal the stated total."""
    total = _search(doc, r"(?:total of|共|总计)\s*" + _NUM + r"\s+(?:participants|patients|subjects|adults)")
    if not total:
        total = _search(doc, _NUM + r"\s+(?:participants|patients|subjects|adults)\b[^.;]{0,60}?\b(?:were |was )?(?:enrolled|randomi[sz]ed|recruited)\b")
    groups = _search(
        doc,
        _NUM + r"\s+(?:participants |patients |subjects )?(?:were |was )?(?:assigned|allocated|randomi[sz]ed)?[^.;]{0,30}?\b(?:and|vs\.?|versus)\b[^.;]{0,30}?" + _NUM,
    )
    if not total or not groups:
        return [], ["group_sum: total or per-group counts not locatable"]
    (m_t, ln_t), (m_g, ln_g) = total, groups
    n_t = float(m_t.group(1))
    g1, g2 = float(m_g.group(1)), float(m_g.group(2))
    if abs((g1 + g2) - n_t) <= 0:
        return [], []
    return [
        _finding(
            "group_sum",
            g1 + g2,
            n_t,
            "!=",
            0,
            "mismatch",
            ln_g,
            ln_t,
            "sum of the two group sizes does not equal the stated total",
        )
    ], []


def check_percent_denominator(doc: Document) -> tuple[list[dict], list[str]]:
    """A percentage should match its n/N within one percentage point."""
    findings = []
    ambiguous = []
    rx = re.compile(_NUM + r"\s*/\s*" + _NUM + r"\s*\(?\s*" + _NUM + r"\s*%")
    seen = set()
    for ln in _sentences(doc):
        for m in rx.finditer(ln.text):
            n, total, pct = float(m.group(1)), float(m.group(2)), float(m.group(3))
            if total <= 0:
                ambiguous.append("percent_denominator: zero denominator")
                continue
            expect = 100.0 * n / total
            key = (n, total)
            if key in seen:
                continue
            seen.add(key)
            if abs(expect - pct) > 1.0:
                findings.append(
                    _finding(
                        "percent_denominator",
                        pct,
                        round(expect, 2),
                        "!=",
                        1.0,
                        "mismatch",
                        ln,
                        ln,
                        f"stated {pct}% but {n}/{total} = {expect:.1f}%",
                    )
                )
    return findings[:3], ambiguous


def check_ci_p(doc: Document) -> tuple[list[dict], list[str]]:
    """CI excluding 0 with p>=0.05, or CI containing 0 with p<0.05, is inconsistent."""
    findings = []
    rx = re.compile(
        r"(?:95%\s*(?:CI|confidence interval)[^.;]{0,30}?)"
        + _NUM + r"\s*(?:to|,|-)\s*" + _NUM + r"[^.;]{0,40}?p\s*([<=>]=?)\s*(0?\.\d+)",
        re.I,
    )
    for ln in _sentences(doc):
        m = rx.search(ln.text)
        if not m:
            continue
        lo, hi, sign, pval = float(m.group(1)), float(m.group(2)), m.group(3), float(m.group(4))
        excludes_zero = (lo > 0 and hi > 0) or (lo < 0 and hi < 0)
        sig = (sign in ("<", "<=") and pval <= 0.05) or (sign in ("=", "==") and pval < 0.05)
        if excludes_zero and not sig:
            findings.append(
                _finding("ci_p_mismatch", 0.0, pval, "ci_excludes_zero_but_p>=0.05", 0.0, "mismatch", ln, ln,
                         f"CI {lo} to {hi} excludes 0 but p {sign} {pval}"))
        elif not excludes_zero and lo < 0 < hi and sign == "<" and pval < 0.05:
            findings.append(
                _finding("ci_p_mismatch", 0.0, pval, "ci_contains_zero_but_p<0.05", 0.0, "mismatch", ln, ln,
                         f"CI {lo} to {hi} contains 0 but p {sign} {pval}"))
    return findings[:2], []


def check_events_exceed_n(doc: Document) -> tuple[list[dict], list[str]]:
    """Event count must not exceed the group size it is counted in."""
    findings = []
    rx = re.compile(_NUM + r"\s+of\s+" + _NUM + r"\s+(?:participants|patients|subjects|mice|rats|animals)")
    for ln in _sentences(doc):
        for m in rx.finditer(ln.text):
            events, total = float(m.group(1)), float(m.group(2))
            if events > total > 0:
                findings.append(
                    _finding("events_exceed_n", events, total, ">", 0, "mismatch", ln, ln,
                             f"{events} events counted in {total} participants"))
    return findings[:2], []


def check_effect_from_means(doc: Document) -> tuple[list[dict], list[str]]:
    """Reported between-group difference should match the two group means."""
    rx = re.compile(
        r"mean[^.;]{0,40}?" + _NUM + r"[^.;]{0,30}?(?:vs\.?|versus|and|compared with)[^.;]{0,30}?" + _NUM +
        r"[^.;]{0,60}?(?:mean )?difference[^.;]{0,20}?" + _NUM,
        re.I,
    )
    for ln in _sentences(doc):
        m = rx.search(ln.text)
        if not m:
            continue
        m1, m2, diff = float(m.group(1)), float(m.group(2)), float(m.group(3))
        expect = round(m1 - m2, 2)
        if abs(abs(expect) - abs(diff)) > 0.11:
            return [
                _finding("effect_from_means", diff, expect, "!=", 0.1, "mismatch", ln, ln,
                         f"means {m1} vs {m2} imply {expect}, reported difference is {diff}")
            ], []
    return [], ["effect_from_means: no sentence carried both means and the difference"]


def check_baseline_imbalance(doc: Document) -> tuple[list[dict], list[str]]:
    """v1.4.0: a 'baseline balanced' claim alongside a large numeric baseline difference."""
    claim_rx = re.compile(
        r"baseline (characteristics|demographics|variables|data).{0,60}"
        r"(similar|balanced|comparable|no significant differences)|"
        r"groups were (similar|balanced|comparable) at baseline|"
        r"组间基线(均衡|相似|一致|无显著差异)|基线(特征)?(均衡|相似)",
        re.I,
    )
    diff_rx = re.compile(
        r"(?:age|BMI|weight|score|cells?|protein|level|浓度|年龄|体重)[^.;]{0,30}?"
        + _NUM + r"[^.;]{0,25}?(?:vs\.?|versus|and|与|比)[^.;]{0,25}?" + _NUM,
        re.I,
    )
    claim_ln = next((ln for ln in _sentences(doc) if claim_rx.search(ln.text)), None)
    if not claim_ln:
        return [], ["baseline_imbalance: no balance claim locatable"]
    for ln in _sentences(doc):
        m = diff_rx.search(ln.text)
        if not m:
            continue
        a, b = float(m.group(1)), float(m.group(2))
        if a == b:
            continue
        rel = abs(a - b) / max(abs(a), abs(b))
        if rel > 0.10:
            return [
                _finding("baseline_imbalance", a, b, "!=", 0.10, "mismatch", ln, claim_ln,
                         f"文中声称基线均衡，但 {ln.text[:80]} 显示基线数值 {a} vs {b} 相差 {rel:.0%}")
            ], []
    return [], ["baseline_imbalance: balance claim found but no large numeric difference"]


def check_timepoint_missing(doc: Document) -> tuple[list[dict], list[str]]:
    """v1.4.0: claims follow-up to time T but results only report an intermediate timepoint."""
    claim_rx = re.compile(
        r"(?:follow(?:ed|ed-up)?|follow[- ]?up|随访)(?:[^.;]{0,30}?)(?:for|up to|to|of|至|达)[^0-9]{0,10}?"
        + _NUM + r"\s*(?:months?|years?|weeks?|days?|月|年|周|天)",
        re.I,
    )
    reported_rx = re.compile(r"(?:at|after|by|the)[^0-9]{0,10}?" + _NUM + r"\s*(?:months?|years?|weeks?|days?|月|年|周|天)", re.I)
    claim_ln = next((ln for ln in _sentences(doc) if claim_rx.search(ln.text)), None)
    if not claim_ln:
        return [], ["timepoint_missing: no follow-up duration claim locatable"]
    m = claim_rx.search(claim_ln.text)
    claimed = float(m.group(1))
    unit = m.group(2)
    # normalize to months
    if unit.startswith("year"):
        claimed *= 12
    elif unit.startswith("week"):
        claimed = claimed * 12 / 52.0
    elif unit.startswith("day"):
        claimed = claimed * 12 / 365.0
    reported = max(
        (float(mm.group(1)) * (12 if mm.group(2).startswith("year") else
                               12 / 52.0 if mm.group(2).startswith("week") else
                               12 / 365.0 if mm.group(2).startswith("day") else 1)
         for ln in _sentences(doc)
         if ln.line != claim_ln.line
         for mm in [reported_rx.search(ln.text)]
         if mm),
        default=0.0,
    )
    if claimed and reported and reported < claimed * 0.5:
        return [
            _finding("timepoint_missing", claimed, reported, "timepoint", claimed * 0.5, "mismatch",
                     claim_ln, next((ln for ln in _sentences(doc) if reported_rx.search(ln.text) and ln.line != claim_ln.line), claim_ln),
                     f"声称随访 {m.group(1)} {unit}，但结果只报告到更早时点（≤{reported:.0f} 个月）")
        ], []
    return [], ["timepoint_missing: claimed endpoint reported or no earlier timepoint"]


CHECKS = (
    check_enrolled_vs_analyzed,
    check_group_sum,
    check_percent_denominator,
    check_ci_p,
    check_events_exceed_n,
    check_effect_from_means,
    check_baseline_imbalance,
    check_timepoint_missing,
)


def run_checks(doc: Document) -> tuple[list[dict], list[str]]:
    findings: list[dict] = []
    ambiguous: list[str] = []
    if not doc.text.strip():
        return findings, ambiguous
    for fn in CHECKS:
        try:
            found, amb = fn(doc)
        except Exception as exc:  # noqa: BLE001 — a failed check is reported, never fatal
            found, amb = [], [f"{fn.__name__}: {type(exc).__name__}: {exc}"]
        findings.extend(found)
        ambiguous.extend(amb)
    return findings, ambiguous
