#!/usr/bin/env python3
"""Verification layer: prove the composed discussion is clean, complete and faithful.

This is not a post-hoc string rewriter. The composer builds on the spine, so the
verifier's job is to certify five properties and mark the outcome `partial`
(never hide a failure) when any cannot be certified:

  V1 open-question integrity   an unverified spine item is never stated as a defect
  V2 no unsupported caveat     no empty defensive phrase absent from all materials
  V3 anchor fidelity           every protected anchor of every mandatory unit survives
                               verbatim (numbers, units, CI intervals, p-values)
  V4 hedge & polarity fidelity hedged mechanisms keep their hedges; negative results
                               keep their negative polarity and are never flipped
  V5 coverage & delivery       every mandatory unit is represented; no table / self-
                               assessment appended; word range respected
"""

from __future__ import annotations

from typing import Any

import re

from spine import (NEG_POLARITY, hedges, normalize, number_values, protected_spans,
                   sig_tokens, token_overlap)

DEFECT_RE = re.compile(
    r"未被?控制|未控制|未报告为|存在缺陷|设计缺陷|方法缺陷|"
    r"failed to control|did not control|did not report|was not measured|a flaw|a defect", re.I)

CAVEAT_PHRASES = (
    "不排除", "可能受多种因素影响", "有待进一步研究", "尚需更多研究",
    "受限于样本量", "结果可能不准确", "可能存在偏倚", "由于本研究的局限",
    "potentially limited", "may be affected by unknown factors",
    "further research is needed", "should be interpreted with caution",
    "cannot be ruled out", "due to limitations of this study",
)

STRENGTH_WORDS = ("证明", "证实了因果", "导致了这一差异", "proves", "proves that",
                  "demonstrates cause", "caused by")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[。！？!?；;])\s*", text) if s.strip()]


def _present(haystack: str, needle: str) -> bool:
    return normalize(needle) in normalize(haystack)


def audit(text: str, spine_obj: dict[str, Any], materials_text: str, lang: str,
          minimum: int | None = None, maximum: int | None = None,
          word_count: int | None = None, has_table: bool = False) -> dict[str, Any]:
    units = spine_obj.get("units", [])
    findings: list[dict[str, Any]] = []

    # V1 open-question integrity: no unverified topic becomes a declarative defect,
    # and every unverified item appears in an interrogative / open-question construction.
    open_cue = re.compile(
        r"[?？]|是否|会不会|能否|有没有|有待|尚待|待核实|待确认|open question|"
        r"\bwhether\b|remains? (?:unknown|unclear|unresolved)|awaits? follow-up", re.I)
    for unit in units:
        if unit["role"] != "open":
            continue
        topic = sig_tokens(unit["text"])
        relevant = [s for s in _sentences(text)
                    if len(sig_tokens(s) & topic) >= min(2, max(1, len(topic)))]
        for sent in _sentences(text):
            if (sent.rstrip().endswith(("？", "?")) or open_cue.search(sent)):
                continue
            if DEFECT_RE.search(sent) and len(sig_tokens(sent) & topic) >= min(2, max(1, len(topic))):
                findings.append({"code": "V1", "detail": f"open item written as defect: {unit['text'][:30]}",
                                 "sentence": sent})
        if topic and not relevant:
            findings.append({"code": "V1", "detail": f"open item missing from body: {unit['text'][:30]}",
                             "sentence": ""})
        if not any(open_cue.search(s) for s in relevant):
            findings.append({"code": "V1", "detail": f"open item not phrased as an open question: {unit['text'][:30]}",
                             "sentence": ""})

    # V2 unsupported caveat: a hedge phrase in the body that appears in no material.
    for phrase in CAVEAT_PHRASES:
        if _present(text, phrase) and not _present(materials_text, phrase):
            findings.append({"code": "V2", "detail": f"unsupported caveat phrase: {phrase}", "sentence": ""})

    # V3 anchor fidelity: every anchor of every mandatory unit survives verbatim.
    body_norm = normalize(text)
    for unit in units:
        if not unit.get("mandatory"):
            continue
        if unit["role"] in {"open", "future"}:
            # Open/future items are paraphrased into question/next-step syntax;
            # their numbers (if any) must still survive.
            for num in unit["numbers"]:
                if num not in number_values(text):
                    findings.append({"code": "V3", "detail": f"number lost: {num} in {unit['id']}", "sentence": ""})
            continue
        for anchor in unit["anchors"]:
            if normalize(anchor) not in body_norm:
                findings.append({"code": "V3", "detail": f"anchor lost: {anchor} from {unit['id']}", "sentence": ""})
        for num in unit["numbers"]:
            if num not in number_values(text):
                findings.append({"code": "V3", "detail": f"number lost: {num} from {unit['id']}", "sentence": ""})
    # No fabricated numbers: every numeric token in the body must exist in the materials
    # (or in a protected construction built from them).
    material_nums = number_values(materials_text)
    for num in sorted(number_values(text) - material_nums):
        # Allow ordinal/time connectives that are not claims? No: fail closed.
        findings.append({"code": "V3", "detail": f"number not in materials: {num}", "sentence": ""})

    # V4 hedge & polarity fidelity.
    for unit in units:
        if not unit.get("mandatory"):
            continue
        if unit["role"] == "mechanism":
            for hedge in unit["hedges"]:
                if hedge and not _present(text, hedge):
                    findings.append({"code": "V4", "detail": f"mechanism hedge lost: {hedge}", "sentence": ""})
        if unit["role"] == "negative":
            if NEG_POLARITY.search(unit["text"]) and not NEG_POLARITY.search(text):
                findings.append({"code": "V4", "detail": "negative polarity lost", "sentence": ""})
            for neg_num in number_values(unit["text"]):
                if neg_num not in number_values(text):
                    findings.append({"code": "V4", "detail": f"negative-result number lost: {neg_num}", "sentence": ""})
    for word in STRENGTH_WORDS:
        if _present(text, word):
            findings.append({"code": "V4", "detail": f"strength-inflating wording present: {word}", "sentence": ""})

    # V5 coverage and delivery.
    for unit in units:
        if not unit.get("mandatory"):
            continue
        if not _present(text, unit["text"]):
            if token_overlap(text, unit["text"]) < 0.45:
                findings.append({"code": "V5", "detail": f"mandatory unit missing: {unit['id']} {unit['text'][:30]}",
                                 "sentence": ""})
    if has_table:
        findings.append({"code": "V5", "detail": "a table or self-assessment leaked into the body", "sentence": ""})
    count = word_count
    if count is None:
        from spine import count_words
        count = count_words(text, lang)
    if minimum is not None and count < minimum:
        findings.append({"code": "V5", "detail": f"word count {count} below min {minimum}", "sentence": ""})
    if maximum is not None and count > maximum:
        findings.append({"code": "V5", "detail": f"word count {count} above max {maximum}", "sentence": ""})

    counts = {f"V{i}": sum(1 for f in findings if f["code"] == f"V{i}") for i in range(1, 6)}
    return {"passed": not findings, "findings": findings, "counts": counts, "word_count": count}


def has_table(text: str) -> bool:
    if re.search(r"(来源表|自评表|source\s+table|self-?assess)", text, re.I):
        return True
    return bool(re.search(r"^\|.+\|\s*$\n^\|[-:| ]+\|\s*$", text, re.M))
