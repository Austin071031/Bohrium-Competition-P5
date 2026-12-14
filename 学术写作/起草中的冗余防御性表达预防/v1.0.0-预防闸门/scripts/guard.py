#!/usr/bin/env python3
"""Prevention guard: audit a discussion draft against the research materials.

Four invariants (see references/prevention-guards.md):
  F1 defect inflation   -- a question became a stated defect
  F2 unsupported caveat -- a hedge no material supports
  F3 dropped boundary   -- a design boundary / negative result went missing
  F4 strength inflation -- a hedged record claim asserted flat

The guard returns findings plus repaired text; F1/F2/F4 are repaired in place,
F3 is reported because it needs regeneration.
"""

from __future__ import annotations

import re
from typing import Any

CAVEAT_PHRASES = (
    "不排除", "可能受多种因素影响", "有待进一步研究", "尚需更多研究",
    "受限于样本量", "结果可能不准确", "可能存在偏倚", "由于本研究的局限",
    "potentially limited", "may be affected by unknown factors",
    "further research is needed", "should be interpreted with caution",
    "cannot be ruled out", "due to limitations of this study",
)

DEFECT_VERBS = ("未控制", "未报告", "未测量", "存在缺陷", "failed to", "did not control",
                "did not report", "was not measured", "a flaw")

HEDGES = ("可能", "或许", "也许", "或许会", "may", "might", "could", "suggests",
          "is likely to", "appears to", "seems to")

CONDITION_MARKERS = ("在...条件下", "仅在", "当...时", "if", "when", "under the condition",
                     "only when", "conditional on")

SPLIT = re.compile(r"(?<=[。！？!?；;])\s*")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SPLIT.split(text) if s.strip()]


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def _present(text: str, phrase: str) -> bool:
    return normalize(phrase) in normalize(text)


def significant_tokens(text: str) -> set[str]:
    """Latin words length>=4 plus CJK 2-grams, for topic-overlap matching."""
    words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", text)}
    words |= {w.rstrip("s") for w in words if w.endswith("s") and len(w) > 4}
    tokens = set(words)
    cjk = re.findall(r"[\u4e00-\u9fff]", text)
    tokens |= {cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)}
    return tokens


def finding(code: str, invariant: str, detail: str, sentence: str = "",
            repaired_to: str = "") -> dict[str, Any]:
    return {
        "code": code,
        "invariant": invariant,
        "detail": detail,
        "sentence": sentence,
        "repaired_to": repaired_to,
        "repaired": bool(repaired_to),
    }


def as_question(text: str, lang: str) -> str:
    stripped = text.strip().rstrip("。.;；")
    if lang == "zh":
        if stripped.endswith(("？", "?")):
            return stripped
        if re.search(r"是否|会不会|能否|有没有|尚不|未明|未知", stripped):
            return stripped + "？"
        return f"{stripped}，这一点是否成立尚待核实？"
    lowered = stripped[0].lower() + stripped[1:] if stripped else stripped
    if stripped.endswith(("?", "？")):
        return stripped
    if re.match(r"(whether|is|are|does|do|can|could|might|what|how)\b", lowered, re.I):
        return lowered[0].upper() + lowered[1:] + "?"
    return "Whether " + lowered + " remains unverified in the records."


def sentence(text: str, lang: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    if lang == "zh":
        return stripped if stripped.endswith(("。", "！", "？", "；", ".", "?", "!")) else stripped + "。"
    stripped = stripped[0].upper() + stripped[1:]
    return stripped if stripped.endswith((".", "?", "!", ";")) else stripped + "."


def audit(draft: str, materials_text: str, unverified_texts: list[str],
          boundary_texts: list[str], negative_texts: list[str],
          record_texts: list[str], lang: str) -> tuple[str, list[dict[str, Any]]]:
    """Return (possibly repaired draft, findings)."""
    findings: list[dict[str, Any]] = []
    material_norm = normalize(materials_text)
    body = draft
    sents = sentences(body)

    # F1: an unverified item written as a declarative defect (topic overlap)
    unverified_tokens = [(item, significant_tokens(item)) for item in unverified_texts]
    for s in sentences(body):
        if s.rstrip().endswith(("？", "?")) or not any(v in s for v in DEFECT_VERBS):
            continue
        s_tokens = significant_tokens(s)
        for item, tokens in unverified_tokens:
            if tokens and len(s_tokens & tokens) >= min(2, len(tokens)):
                q = as_question(s.rstrip("。."), lang)
                body = body.replace(s, q)
                findings.append(finding("F1", "defect inflation",
                                        f"unverified item stated as a defect: {item[:32]}", s, q))
                break

    # F2: caveat phrase not in the materials
    for phrase in CAVEAT_PHRASES:
        if _present(body, phrase) and not _present(material_norm, phrase):
            for s in sentences(body):
                if _present(s, phrase):
                    body = body.replace(s, "").replace("  ", " ")
                    findings.append(finding("F2", "unsupported caveat",
                                            f"caveat phrase outside the materials: {phrase}", s, ""))
                    break

    # F3: a declared boundary / negative result missing from the draft
    for label, group in (("design boundary", boundary_texts), ("negative result", negative_texts)):
        for item in group:
            key = normalize(item)[:10]
            if key and key not in normalize(body):
                findings.append(finding("F3", "dropped boundary",
                                        f"{label} not reflected in the draft: {item}"))

    # F4: a hedged record claim asserted flat
    for rec in record_texts:
        hedge = next((h for h in HEDGES if _present(rec, h)), None)
        condition = next((c for c in CONDITION_MARKERS if _present(rec, c)), None)
        marker = hedge or condition
        if not marker:
            continue
        key = normalize(rec)[:12]
        for s in sentences(body):
            if key and key in normalize(s) and not _present(s, marker):
                restored = s.rstrip("。.") + ("（" + marker + "）" if lang == "zh" else f" ({marker})")
                restored += "。" if lang == "zh" else "."
                body = body.replace(s, restored)
                findings.append(finding("F4", "strength inflation",
                                        f"hedged record claim stated flat: {marker}", s, restored))
                break

    body = re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"
    return body, findings


def passed(findings: list[dict[str, Any]]) -> bool:
    return not any(f["code"] in {"F1", "F2", "F4"} and not f["repaired"] for f in findings) \
        and not any(f["code"] == "F3" for f in findings)
