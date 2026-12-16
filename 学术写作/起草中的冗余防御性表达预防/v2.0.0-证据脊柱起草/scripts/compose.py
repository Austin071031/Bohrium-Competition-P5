#!/usr/bin/env python3
"""Compose an evidence-spine discussion: synthesis-first, not draft-then-chop.

The composer walks the typed spine once and builds a four-layer academic
discussion directly in fluent prose:

  Layer 1  findings + negative results + mechanistic interpretation
  Layer 2  study design, assays, sampling and statistics
  Layer 3  applicability boundaries, statistical power and scale-up scope
  Layer 4  unresolved questions (as open questions) and follow-up work

Open questions are drafted as questions at inception, so a topic or concern can
never first appear as a stated defect. Every mandatory unit contributes its
numeric anchors, confidence intervals, hedges and polarity verbatim.
"""

from __future__ import annotations

import re
from typing import Any

from spine import (BOUNDARY, FACT, FUTURE, NEGATIVE, UNVERIFIED, ci_specs,
                   count_words, hedges, normalize, number_values, protected_spans,
                   sig_tokens, token_overlap)

# Phrases that make a sentence a defect claim (never used by the composer).
DEFECT_WORDS_ZH = ("未控制", "未报告为", "存在缺陷", "设计缺陷", "方法缺陷")
DEFECT_WORDS_EN = ("failed to control", "did not control", "did not report",
                   "was not measured", "a flaw", "a defect")

UNSUPPORTED_CAVEATS = (
    "不排除", "可能受多种因素影响", "有待进一步研究", "尚需更多研究",
    "受限于样本量", "结果可能不准确", "可能存在偏倚", "由于本研究的局限",
    "potentially limited", "may be affected by unknown factors",
    "further research is needed", "should be interpreted with caution",
    "cannot be ruled out", "due to limitations of this study",
)


def _strip_end(text: str) -> str:
    return text.strip().rstrip("。.;； ")


def _end(text: str, lang: str) -> str:
    text = text.strip()
    if not text:
        return ""
    if lang == "zh":
        return text if text.endswith(("。", "！", "？")) else text.rstrip("；;，, ") + "。"
    text = text[0].upper() + text[1:]
    return text if text.endswith((".", "?", "!")) else text.rstrip("; ") + "."


def _clean_open(text: str, lang: str) -> str:
    """Turn a raw open-question record into a clean subjunctive question."""
    text = text.strip()
    text = re.sub(r"[（(][^（）()]*?(?:材料未记录|未记录|不作推断|not recorded|unrecorded|no record)[^（）()]*?[）)]",
                  "", text).strip()
    text = text.rstrip("？?。.；; ")
    if lang == "zh":
        if re.search(r"是否|会不会|能否|有没有|如何|为何|为什么", text):
            return text + "？"
        return f"{text}是否成立？"
    text = text.strip()
    if re.match(r"(whether|is|are|does|do|can|could|might|what|how|why|did)\b", text, re.I):
        return text[0].upper() + text[1:] + "?"
    if text.lower().startswith("whether "):
        return text[0].upper() + text[1:] + "?"
    return f"Whether {text[0].lower() + text[1:]} remains to be tested?"


def _naturalize_zh(role: str, text: str) -> str:
    """Light, meaning-preserving smoothing of record-style Chinese clauses."""
    text = _strip_end(text)
    if role == "design":
        text = text.replace("；", "，")
        text = re.sub(r"非随机[，,]\s*按批次顺序分配", "分组为非随机、按批次顺序分配", text)
        text = re.sub(r"^非随机[，,]\s*", "分组为非随机，", text)
        text = text.replace("未随机化也未设盲", "未随机化、未设盲")
    if role == "method":
        text = re.sub(r"([，,；;])\s*(?=\d+(?:\.\d+)?\s*(?:°C|℃))", r"\1在 ", text)
        text = re.sub(r"(温度|条件下)\s*(?=\d+(?:\.\d+)?\s*(?:°C|℃))", r"\1", text)
        if "并报告 95% 置信区间" in text:
            text = text.replace("并并报告", "并报告")
        else:
            text = re.sub(r"报告\s*95%\s*置信区间", "并报告 95% 置信区间", text)
    if role == "scale":
        text = text.replace("目前只做到", "仅做到").replace("目前仅到", "仅到")
        text = text.replace("尚未在更大规模或另一厂重复", "尚未在更大规模或另一厂重复验证")
    if role == "boundary":
        text = text.replace("；", "，")
    return _strip_end(text)


def _naturalize_en(role: str, text: str) -> str:
    text = _strip_end(text)
    if role == "design":
        text = text.replace("; ", ", and ")
    return text


def _mechanism_anaphora(text: str, lang: str) -> str:
    """Replace a leading repeated subject with an anaphor while keeping hedges."""
    text = _strip_end(text)
    if lang == "zh":
        m = re.match(r"^[^，。]{0,18}?(?:差异|差别|变化)(?=(?:可能|或许|也许|似|部分|与))", text)
        if m:
            return "这一差异" + text[m.end():]
        return text
    m = re.match(r"^(?:the\s+|a\s+)?(?:difference|differences|variation|gap)\s+in\s+[^,.;]+?\s+(?=(?:may|might|could|is likely|appears))", text, re.I)
    if m:
        return "This difference " + text[m.end():]
    return text


def _open_sentence(unit_text: str, lang: str) -> str:
    q = _clean_open(unit_text, lang)
    if lang == "zh":
        return f"{q}现有材料尚未记录这一点，仍有待后续试验核实。"
    core = q.rstrip("? ").strip()
    core = re.sub(r"^(whether|if)\s+", "", core, flags=re.I)
    return (f"It remains an open question whether {core[0].lower() + core[1:]}, as the materials "
            "do not record this and it awaits follow-up testing.")


def _future_sentence(text: str, lang: str) -> str:
    text = _strip_end(text)
    if lang == "zh":
        if re.match(r"^(后续|今后|未来|下一步|建议|进一步|展望)", text):
            return _end(text, "zh")
        return _end(f"后续工作可{text}", "zh")
    text = re.sub(r"^(future work|next step|we recommend|recommendation)[:：]\s*", "", text, flags=re.I)
    if re.match(r"^(follow-up|future|next|further)", text, re.I):
        return _end(text, "en")
    if re.match(r"^to\s+", text, re.I):
        return _end(f"Follow-up work could {text[0].lower() + text[1:]}", "en")
    if re.match(r"^[A-Za-z]+ing\b", text):
        return _end(f"Follow-up work could involve {text[0].lower() + text[1:]}", "en")
    return _end(f"Follow-up work could {text[0].lower() + text[1:]}", "en")


KEY_BOUNDARY_TERMS = re.compile(
    r"随机|设盲|盲法|对照|单中心|单厂|单批次|单臂|仅|成人|受试者|样本量|"
    r"non-random|randomi[sz]|blind|controlled|single[- ]centre|single[- ]site|"
    r"adults?|sample size", re.I)


BOUNDARY_SYNONYMS = (
    ("非随机", "未随机化"), ("未随机化", "非随机"), ("未设盲", "未设盲"),
    ("not randomised", "non-random"), ("not randomized", "non-random"),
    ("single-centre", "single centre"), ("single-center", "single center"),
)


def _canonical(text: str) -> str:
    low = text.lower()
    for a, b in BOUNDARY_SYNONYMS:
        low = low.replace(a, b)
    return low


def _is_covered(unit_text: str, haystack: str) -> bool:
    """True when the design layer already states this boundary's substance."""
    needle = sig_tokens(unit_text)
    if not needle:
        return False
    hay = sig_tokens(haystack)
    overlap = len(needle & hay) / len(needle)
    canonical_hay = _canonical(haystack)
    canonical_unit = _canonical(unit_text)
    markers = {m.group(0).lower() for m in KEY_BOUNDARY_TERMS.finditer(canonical_unit)}
    markers_ok = True
    for marker in markers:
        singular = marker[:-1] if marker.endswith("s") and len(marker) > 3 else marker
        if not (marker in canonical_hay or singular in canonical_hay):
            markers_ok = False
            break
    # Short boundary statements share few bigrams; key-marker congruence plus
    # some lexical overlap is enough to call them already stated.
    if markers and markers_ok and overlap >= 0.30 and len(needle & hay) >= 2:
        return True
    if overlap < 0.55:
        return False
    if not markers_ok:
        return False
    nums = number_values(unit_text)
    if nums and not nums <= number_values(haystack):
        return False
    return True


def _unit_clause(unit: dict[str, Any], lang: str, verbatim: bool) -> str:
    role = unit["role"]
    text = unit["text"]
    if not verbatim:
        text = _naturalize_zh(role, text) if lang == "zh" else _naturalize_en(role, text)
    return _strip_end(text)


def _join_findings(units: list[dict[str, Any]], lang: str, verbatim: bool) -> str:
    if not units:
        return ""
    parts: list[str] = []
    for i, unit in enumerate(units):
        text = _unit_clause(unit, lang, verbatim)
        if lang == "zh":
            if i == 0:
                lead = "研究结果显示，"
            elif unit["role"] == "negative":
                lead = "进一步比较可见，"
            elif unit["role"] == "mechanism":
                lead = "机制上，"
            else:
                lead = ("此外，", "另外，", "同时，")[(i - 1) % 3]
            parts.append(f"{lead}{text}。")
        else:
            if i == 0:
                parts.append(_end(f"The results report the following findings: {text}", "en"))
            elif unit["role"] == "negative":
                parts.append(_end(f"At the same time, {text[0].lower() + text[1:]}", "en"))
            elif unit["role"] == "mechanism":
                parts.append(_end(f"Mechanistically, {text[0].lower() + text[1:]}", "en"))
            else:
                lead = ("In addition, ", "Moreover, ", "Further, ")[(i - 1) % 3]
                parts.append(_end(f"{lead}{text[0].lower() + text[1:]}", "en"))
    return ("".join(parts) if lang == "zh" else " ".join(parts)).strip()


def _compose_findings_layer(primaries: list[dict[str, Any]], negatives: list[dict[str, Any]],
                            mechanisms: list[dict[str, Any]], lang: str, verbatim: bool,
                            extras: list[dict[str, Any]] | None = None) -> str:
    extra_prim = [u for u in (extras or []) if u["role"] in {"primary", "stage"}]
    extra_neg = [u for u in (extras or []) if u["role"] == "negative"]
    extra_mech = [u for u in (extras or []) if u["role"] == "mechanism"]
    findings: list[dict[str, Any]] = list(primaries) + extra_prim + list(negatives) + extra_neg
    text = _join_findings(findings, lang, verbatim)
    all_mech = list(mechanisms) + extra_mech
    if all_mech:
        pieces: list[str] = []
        for i, mech in enumerate(all_mech):
            body = _unit_clause(mech, lang, verbatim)
            if lang == "zh":
                lead = "机制上，" if i == 0 else "此外，"
                pieces.append(_end(f"{lead}{body}", "zh"))
            else:
                lead = "Mechanistically, " if i == 0 else "In addition, "
                pieces.append(_end(f"{lead}{body[0].lower() + body[1:]}", "en"))
        text = (text + "".join(pieces)) if lang == "zh" else (text + " " + " ".join(pieces))
    return text.strip()


METHOD_LEAD_ZH = (
    ("culture", "在培养条件方面，"),
    ("incubat", "在培养条件方面，"),
    ("培养", "在培养条件方面，"),
    ("assay", "在检测方法方面，"),
    ("测定", "在检测方法方面，"),
    ("sampling", "在取样安排方面，"),
    ("取样", "在取样安排方面，"),
    ("statistics", "在统计分析方面，"),
    ("检验", "在统计分析方面，"),
    ("qc", "在质量控制方面，"),
    ("quality_control", "在质量控制方面，"),
    ("质控", "在质量控制方面，"),
)


def _method_lead_zh(unit: dict[str, Any], index: int) -> str:
    probe = ((unit.get("label") or "") + " " + unit.get("text", "")[:24]).lower()
    for key, lead in METHOD_LEAD_ZH:
        if key in probe:
            return lead
    return ("此外，", "同时，", "另外，")[index % 3]


def _compose_design_layer(designs: list[dict[str, Any]], methods: list[dict[str, Any]],
                          supports: list[dict[str, Any]], lang: str, verbatim: bool,
                          extras: list[dict[str, Any]] | None = None,
                          expanded: bool = False) -> str:
    extras = list(extras or [])
    extra_design = [u for u in extras if u["role"] in {"design"} or u.get("_layer") == "design"]
    extra_method = [u for u in extras if u["role"] in {"method", "support"} and u not in extra_design]
    design_units = list(designs) + extra_design
    method_units = list(methods) + list(supports) + extra_method
    design_clauses = [_unit_clause(u, lang, verbatim) for u in design_units]
    method_clauses = [_unit_clause(u, lang, verbatim) for u in method_units]
    design_clauses = [c for c in design_clauses if c]
    method_clauses = [c for c in method_clauses if c]
    if not design_clauses and not method_clauses:
        return ""
    if lang == "zh":
        sentences: list[str] = []
        if expanded:
            # Each grounded unit becomes its own sentence with a thematic lead:
            # less run-on density, same facts, no added claims.
            for i, clause in enumerate(design_clauses):
                lead = "在研究设计与分组方面，" if i == 0 else ("此外，", "同时，", "另外，")[(i - 1) % 3]
                sentences.append(f"{lead}{clause}。")
            filtered_methods = [u for u, c in zip(method_units, method_clauses) if c]
            for i, (unit, clause) in enumerate(zip(filtered_methods, method_clauses)):
                sentences.append(f"{_method_lead_zh(unit, i)}{clause}。")
        else:
            if design_clauses:
                sentences.append("研究设计与分组方面，" + "；".join(design_clauses) + "。")
            if method_clauses:
                sentences.append("检测与统计方面，" + "；".join(method_clauses) + "。")
        return "".join(sentences)
    sentences = []
    if design_clauses:
        sentences.append("The study design was as follows: " + "; ".join(
            c[0].lower() + c[1:] for c in design_clauses) + ".")
    if method_clauses:
        sentences.append("For measurements and statistics, " + "; ".join(
            c[0].lower() + c[1:] for c in method_clauses) + ".")
    return " ".join(sentences)


def _compose_scope_layer(boundaries: list[dict[str, Any]], powers: list[dict[str, Any]],
                         scales: list[dict[str, Any]], opens: list[dict[str, Any]],
                         futures: list[dict[str, Any]], lang: str, verbatim: bool,
                         extras: list[dict[str, Any]] | None = None) -> str:
    boundaries = list(boundaries) + [u for u in (extras or []) if u["role"] == "boundary" and u not in boundaries]
    powers = list(powers) + [u for u in (extras or []) if u["role"] == "power"]
    scales = list(scales) + [u for u in (extras or []) if u["role"] == "scale"]
    sentences: list[str] = []
    if lang == "zh":
        for i, u in enumerate(boundaries):
            lead = "在结论的适用边界方面，" if i == 0 else "此外，"
            sentences.append(f"{lead}{_unit_clause(u, lang, verbatim)}。")
        for u in powers:
            sentences.append(f"在统计功效方面，{_unit_clause(u, lang, verbatim)}。")
        for u in scales:
            body = _unit_clause(u, lang, verbatim)
            if "放大" in body[:24]:
                sentences.append(_end(f"在验证范围上，{body}", "zh"))
            else:
                sentences.append(f"在放大验证方面，{body}。")
        for u in opens:
            sentences.append(_open_sentence(_unit_clause(u, lang, verbatim), "zh"))
        for u in futures:
            sentences.append(_future_sentence(u["text"], "zh"))
        return "".join(sentences).strip()
    for i, u in enumerate(boundaries):
        lead = "Regarding the scope of the conclusions, " if i == 0 else "In addition, "
        sentences.append(_end(f"{lead}{_unit_clause(u, lang, verbatim)[0].lower() + _unit_clause(u, lang, verbatim)[1:]}", "en"))
    for u in powers:
        sentence = _unit_clause(u, lang, verbatim)
        sentences.append(_end(f"Regarding statistical power, {sentence[0].lower() + sentence[1:]}", "en"))
    for u in scales:
        sentence = _unit_clause(u, lang, verbatim)
        sentences.append(_end(f"Regarding scale-up validation, {sentence[0].lower() + sentence[1:]}", "en"))
    for u in opens:
        sentences.append(_open_sentence(_unit_clause(u, lang, verbatim), "en"))
    for u in futures:
        sentences.append(_future_sentence(u["text"], "en"))
    return " ".join(sentences).strip()


def compose(spine_obj: dict[str, Any], lang: str, minimum: int | None = None,
            maximum: int | None = None, verbatim: bool = False) -> dict[str, Any]:
    """Compose the discussion from the spine. Returns paragraphs and layer map."""
    units = spine_obj.get("units", [])
    by_role: dict[str, list[dict[str, Any]]] = {}
    for u in units:
        by_role.setdefault(u["role"], []).append(u)

    def _mandatory(role: str) -> list[dict[str, Any]]:
        return [u for u in by_role.get(role, []) if u.get("mandatory")]

    primaries = _mandatory("primary") + _mandatory("stage")
    negatives = _mandatory("negative")
    mechanisms = _mandatory("mechanism")
    designs = _mandatory("design")
    methods = _mandatory("method")
    material = _mandatory("support")
    boundaries = _mandatory("boundary")
    powers = _mandatory("power")
    scales = _mandatory("scale")
    opens = _mandatory("open")
    futures = _mandatory("future")

    # A boundary is redundant when the design layer already states it verbatim.
    design_text = " ".join(u["text"] for u in designs + methods)
    effective_boundaries = [u for u in boundaries if not _is_covered(u["text"], design_text)]

    used_optionals: list[str] = []

    def build_layers(add_findings: list[dict[str, Any]] | None = None,
                     add_design: list[dict[str, Any]] | None = None,
                     add_scope: list[dict[str, Any]] | None = None) -> list[str]:
        extras = list(add_scope or [])
        extra_bound = [u for u in extras if u["role"] == "boundary" and not _is_covered(u["text"], design_text)]
        extra_power = [u for u in extras if u["role"] == "power"]
        extra_scale = [u for u in extras if u["role"] == "scale"]
        scope = _compose_scope_layer(effective_boundaries + extra_bound, powers + extra_power,
                                     scales + extra_scale, [], [], lang, verbatim)
        outlook = _compose_scope_layer([], [], [], opens, futures, lang, verbatim,
                                       [u for u in extras if u["role"] in {"open", "future"}])
        l1 = _compose_findings_layer(primaries, negatives, mechanisms, lang, verbatim, add_findings)
        l2 = _compose_design_layer(designs, methods, material, lang, verbatim, add_design)
        return [p for p in (l1, l2, scope, outlook) if p]

    paragraphs = build_layers()
    layer1, layer2, layer3 = paragraphs[0] if len(paragraphs) > 0 else "", \
        paragraphs[1] if len(paragraphs) > 1 else "", paragraphs[2] if len(paragraphs) > 2 else ""

    def total() -> int:
        return count_words("\n\n".join(paragraphs), lang)

    # Top up to the minimum with optional units woven into their own layer,
    # never by tacking raw key-value lines after the discussion. Each optional
    # unit keeps its role's layer and receives its own connective.
    if minimum is not None and total() < minimum:
        add_design: list[dict[str, Any]] = []
        add_findings: list[dict[str, Any]] = []
        add_scope: list[dict[str, Any]] = []
        pools = (
            ("design", [u for u in by_role.get("design", []) if not u.get("mandatory")]),
            ("method", [u for u in by_role.get("method", []) if not u.get("mandatory")]),
            ("support", [u for u in by_role.get("support", []) if not u.get("mandatory")]),
            ("primary", [u for u in by_role.get("primary", []) if not u.get("mandatory")]),
            ("mechanism", [u for u in by_role.get("mechanism", []) if not u.get("mandatory")]),
            ("negative", [u for u in by_role.get("negative", []) if not u.get("mandatory")]),
            ("boundary", [u for u in by_role.get("boundary", []) if not u.get("mandatory")]),
            ("scale", [u for u in by_role.get("scale", []) if not u.get("mandatory")]),
            ("power", [u for u in by_role.get("power", []) if not u.get("mandatory")]),
        )
        for bucket_name, extra in pools:
            for u in extra:
                if total() >= minimum:
                    break
                if u["id"] in used_optionals:
                    continue
                if not _unit_clause(u, lang, verbatim):
                    continue
                if bucket_name in {"design", "method", "support"}:
                    add_design.append(u)
                elif bucket_name in {"primary", "negative", "mechanism"}:
                    add_findings.append(u)
                else:
                    add_scope.append(u)
                used_optionals.append(u["id"])
                paragraphs = build_layers(add_findings, add_design, add_scope)

    # Grounded expansion when mandatory units are all present but still short:
    # re-synthesize layer 2 with one sentence per grounded unit (same facts, no
    # added claims or caveats) and keep it only if it lands inside the range.
    if minimum is not None and total() < minimum and lang == "zh":
        expanded_l2 = _compose_design_layer(designs, methods, material, lang, verbatim,
                                            add_design, expanded=True)
        candidate = list(paragraphs)
        if len(candidate) > 1 and expanded_l2:
            candidate[1] = expanded_l2
            new_total = count_words("\n\n".join(candidate), lang)
            if maximum is None or new_total <= maximum:
                paragraphs = candidate
                used_optionals.append("expand:design")

    # If still short, add scope linkage that restates only existing boundaries:
    # what the design limits the conclusions to, and what scale-up has not yet
    # covered. No new facts, numbers, caveats or defect claims are introduced.
    def linkage_sentences() -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        has_design = bool(designs or by_role.get("design"))
        has_scale = bool(scales or by_role.get("scale"))
        has_power = bool(powers or by_role.get("power"))
        if lang == "zh":
            if has_design:
                out.append(("scope", "据此，上述结论限定在本次比较的批次、分组方式以及相应的培养与检测条件之内。"))
            if has_power:
                out.append(("scope", "因此，统计功效所能支持的结论仅限于该效应范围所覆盖的差异。"))
            if has_scale:
                out.append(("outlook", "放大验证目前仅覆盖已完成的规模与批次，向更大规模或其他厂推广仍需后续独立批次验证。"))
        else:
            if has_design:
                out.append(("scope", "Accordingly, these conclusions are limited to the batches, allocation and culture and measurement conditions of the present comparison."))
            if has_power:
                out.append(("scope", "Statistical power therefore supports conclusions only for differences covered by that effect range."))
            if has_scale:
                out.append(("outlook", "Scale-up validation currently covers only the completed scale and batches, and broader or cross-site use still awaits independent batch validation."))
        return out

    if minimum is not None and total() < minimum:
        for layer_name, sentence in linkage_sentences():
            if total() >= minimum:
                break
            candidate = list(paragraphs)
            idx = {"findings": 0, "design": 1, "scope": 2, "outlook": 3}[layer_name]
            if len(candidate) > idx:
                candidate[idx] = _end(candidate[idx] + sentence, lang) if lang == "zh" else candidate[idx] + " " + sentence
            else:
                candidate.append(sentence)
            new_total = count_words("\n\n".join(candidate), lang)
            if maximum is not None and new_total > maximum:
                continue
            paragraphs = candidate
            used_optionals.append("linkage:" + layer_name)

    # A long draft can exceed the maximum: drop non-mandatory top-up units first.
    if maximum is not None and total() > maximum and used_optionals:
        paragraphs = build_layers()
        used_optionals = []

    text = "\n\n".join(paragraphs)
    return {
        "text": text,
        "paragraphs": paragraphs,
        "layers": {
            "findings": paragraphs[0] if len(paragraphs) > 0 else "",
            "design": paragraphs[1] if len(paragraphs) > 1 else "",
            "scope": paragraphs[2] if len(paragraphs) > 2 else "",
            "outlook": paragraphs[3] if len(paragraphs) > 3 else "",
        },
        "optional_used": used_optionals,
        "word_count": count_words(text, lang),
    }
