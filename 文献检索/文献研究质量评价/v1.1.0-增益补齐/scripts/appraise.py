#!/usr/bin/env python3
"""Local study-quality rows: dimension, judgment, file:line quote, grade.

Grades are emitted only from a locatable sentence, or as an explicit abstention.
A missing sentence is not filled with a plausible judgment. No network calls.
"""

from __future__ import annotations

import json
import re
from typing import Any

TIER1 = frozenset({"methods", "results"})
BODY = frozenset({"body", "introduction", "discussion", "conclusion"})
ABSTRACT = frozenset({"abstract"})

HEADER = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*)?(?:\d+(?:\.\d+){0,3}[.)]\s+)?"
    r"(abstract|summary|introduction|intro|background|materials and methods|methods?|"
    r"results?|discussion|discuss|conclusions?|references|bibliography|ref|"
    r"acknowledgements?|ack|fig|title|"
    r"摘要|引言|背景|方法|材料与方法|结果|讨论|结论|参考文献)\b",
    re.I,
)

CANON = {
    "abstract": "abstract",
    "summary": "abstract",
    "摘要": "abstract",
    "introduction": "introduction",
    "intro": "introduction",
    "background": "introduction",
    "引言": "introduction",
    "背景": "introduction",
    "method": "methods",
    "methods": "methods",
    "materials and methods": "methods",
    "方法": "methods",
    "材料与方法": "methods",
    "result": "results",
    "results": "results",
    "结果": "results",
    "discussion": "discussion",
    "discuss": "discussion",
    "讨论": "discussion",
    "conclusion": "conclusion",
    "conclusions": "conclusion",
    "结论": "conclusion",
    "references": "references",
    "bibliography": "references",
    "ref": "references",
    "acknowledgement": "references",
    "acknowledgements": "references",
    "ack": "references",
    "参考文献": "references",
    "fig": "results",
    "title": "title",
}

ABSENCE = (
    r"not reported|not described|not stated|not itemized|not mentioned|"
    r"未报告|未描述|未说明|未提及|没有报告|未交代"
)

SCALE: dict[str, Any] = {
    "name": "local-study-quality-v1",
    "evidence_priority": ["methods", "results", "body", "abstract"],
    "abstract_cannot_assign": ["支持", "未见迹象", "明确存在"],
    "overall_threshold": {
        "高风险": "any applicable bias_risk grade is 明确存在",
        "中等风险": "no 明确存在, and at least one applicable bias_risk grade is 可能存在",
        "低风险": "every applicable bias_risk grade is 未见迹象",
        "证据不足": "a bias item is 证据不足, or the study type is unclear",
        "不可评价": "the document has no extractable text",
    },
    "abstain_when": "no methods/results sentence supports a grade; silence is not evidence of low risk",
    "boundary": {
        "not_a_substitute_for": [
            "peer review",
            "a full CONSORT or PRISMA checklist",
            "RoB 2 or ROBINS-I",
            "a clinical or policy decision",
        ],
        "versus_generic_summary": "a row is a dimension, a judgment, a file:line quote, and a grade",
        "versus_reporting_checklist": "已报告 needs the sentence; 未报告 needs the paper's own absence sentence; silence is 证据不足",
        "versus_editor_screen": "the overall level is computed from bias-item grades by overall_threshold",
    },
}

CHECKS: dict[str, list[str]] = {
    "rct": ["sequence_generation", "allocation_concealment", "blinding", "attrition"],
    "randomized_crossover": [
        "sequence_generation",
        "allocation_concealment",
        "blinding",
        "washout",
        "attrition",
        "paired_analysis",
    ],
    "crossover": ["allocation_sequence", "blinding", "washout", "paired_analysis"],
    "cohort": ["selection", "confounding", "follow_up"],
    "case_control": ["control_selection", "confounding"],
    "cross_sectional": ["sampling_frame", "temporality"],
    "systematic_review": ["sources_named", "eligibility", "rob_tool", "synthesis"],
    "case_report": ["diagnostic_basis"],
    "unclear": [],
}

# risk / partial / protect / absence. Same-line absence beats risk.
BIAS: dict[str, dict[str, str]] = {
    "sequence_generation": {
        "risk": r"assigned by (the |an )?investigator|alternation|由研究者分配",
        "protect": r"computer|random[- ]number|随机数字表|计算机产生|计算机生成",
        "absence": r"sequence is not (described|reported)|随机序列未|未描述(分配|随机)序列",
    },
    "allocation_concealment": {
        "risk": r"unconcealed|open allocation|未隐藏分配",
        "protect": r"sealed envelopes?|central (allocation|randomi[sz]ation)|不透明信封|分配隐藏",
        "absence": r"concealment (was|is) not|allocation (sequence )?is not described|分配隐藏未|未描述分配",
    },
    "allocation_sequence": {
        "risk": r"unconcealed|open allocation",
        "protect": r"sealed envelopes?|central allocation|不透明信封",
        "absence": r"allocation sequence is not described|sequence is not described|未描述分配|分配序列未",
    },
    "blinding": {
        "risk": r"open[- ]label|unblinded|unmasked|非盲|开放标签|未设盲",
        "partial": r"single[- ]blind|单盲",
        "protect": r"double[- ]blind|triple[- ]blind|双盲|三盲",
        "absence": r"blinding (was|is) not (described|reported)|盲法未",
    },
    "washout": {
        "risk": r"without a washout|未设洗脱",
        "protect": r"washout period of|洗脱期",
        "absence": r"no washout period is stated|washout (period )?is not stated|洗脱.{0,6}未",
    },
    "attrition": {
        "risk": r"per-protocol analysis only|大量失访",
        "partial": r"\d+ of \d+|lost to follow",
        "protect": r"intention[- ]to[- ]treat|all \d+ participants (were )?(included|completed)|no loss to follow|意向性治疗|无失访",
        "absence": r"attrition (was|is) not reported|失访未报告",
    },
    "paired_analysis": {
        "protect": r"paired t|paired test|period effect|配对",
        "absence": r"paired analysis (was|is) not|未做配对",
    },
    "selection": {
        "risk": r"convenience sample|便利抽样",
        "protect": r"consecutive|population-based|连续纳入|全人群",
        "absence": r"selection (was|is) not described|抽样未描述",
    },
    "confounding": {
        "risk": r"unadjusted|未校正|未调整",
        "protect": r"adjusted for|multivariable|multi-variable|多因素|校正了|调整了",
        "absence": r"confounders? (were|are) not|混杂未",
    },
    "follow_up": {
        "protect": r"follow[- ]up of|median follow|随访",
        "absence": r"follow[- ]up (was|is) not reported|随访未报告",
    },
    "control_selection": {
        "risk": r"unmatched volunteers|未匹配的志愿者",
        "protect": r"matched controls?|controls were|对照组",
        "absence": r"controls? (were|are) not described|对照未描述",
    },
    "sampling_frame": {
        "risk": r"convenience sample|便利抽样",
        "protect": r"sampling frame|response rate|抽样框|应答率",
        "absence": r"sampling frame (was|is) not|抽样框未",
    },
    "temporality": {
        "partial": r"cannot (infer|establish) caus|temporality|不能推断因果|横断面",
        "protect": r"longitudinal follow|纵向随访",
        "absence": r"temporality (was|is) not discussed|时序未讨论",
    },
    "sources_named": {
        "protect": r"MEDLINE|PubMed|Embase|Cochrane Library|检索了|数据库",
        "absence": r"search (strategy )?(was|is) not reported|检索策略未报告",
    },
    "eligibility": {
        "protect": r"inclusion criteria|exclusion criteria|纳入标准|排除标准",
        "absence": r"eligibility (was|is) not reported|纳入标准未",
    },
    "rob_tool": {
        "protect": r"risk of bias|RoB 2|ROBINS|Newcastle-Ottawa|偏倚风险(评估)?工具",
        "absence": r"risk of bias (was|is) not assessed|未评估偏倚",
    },
    "synthesis": {
        "protect": r"random-effects|fixed-effect|meta-analysis|定性综合|合并效应",
        "absence": r"synthesis (was|is) not reported|未进行综合",
    },
    "diagnostic_basis": {
        "protect": r"histopatholog|diagnosed by|病理证实|诊断依据",
        "absence": r"diagnosis (was|is) not described|诊断依据未",
    },
}

TYPE_PATTERNS: list[tuple[str, str]] = [
    ("systematic_review", r"systematic review|meta-analysis|meta analysis|PRISMA|系统综述|荟萃分析|元分析"),
    ("crossover", r"crossover|cross-over|交叉设计|交叉试验"),
    ("rct", r"randomi[sz]ed|randomly assigned|随机对照|随机分组|随机分配|\bRCT\b"),
    ("cohort", r"\bcohort\b|队列研究|前瞻性队列"),
    ("case_control", r"case-control|case control|病例对照"),
    ("cross_sectional", r"cross-sectional|cross sectional|横断面"),
    ("case_report", r"case report|病例报告"),
]


def header_section(line: str) -> str | None:
    raw = line.strip()
    if not raw or len(raw) > 80:
        return None
    match = HEADER.match(raw)
    if not match:
        return None
    rest = raw[match.end() :].strip(" :：.-—")
    if len(rest) > 40:
        return None
    return CANON.get(match.group(1).lower(), CANON.get(match.group(1)))


def index_lines(text: str) -> tuple[list[tuple[int, str, str]], set[str]]:
    section = "body"
    rows: list[tuple[int, str, str]] = []
    seen: set[str] = set()
    for lineno, line in enumerate(text.splitlines(), start=1):
        header = header_section(line)
        if header:
            section = header
            seen.add(header)
            continue
        if section == "references" or not line.strip():
            continue
        rows.append((lineno, section, line.strip()))
    return rows, seen


def _clauses(line: str) -> list[str]:
    parts = re.split(r"[;；.。]", line)
    return [part.strip() for part in parts if part.strip()] or [line.strip()]


def _hit(
    rows: list[tuple[int, str, str]],
    pattern: str,
    allowed: frozenset[str] | set[str],
    *,
    positive: bool = False,
) -> dict[str, Any] | None:
    rx = re.compile(pattern, re.I)
    for lineno, section, line in rows:
        if section not in allowed:
            continue
        units = _clauses(line) if positive else [line]
        for unit in units:
            if not rx.search(unit):
                continue
            if positive and _line_is_absence(unit):
                continue
            return {"line": lineno, "section": section, "quote": line[:500]}
    return None


def _search(rows: list[tuple[int, str, str]], pattern: str, sections: set[str]) -> dict[str, Any] | None:
    pool = [row for row in rows if row[1] in sections]
    if not pool:
        return None
    return _hit(pool, pattern, sections, positive=True)


def detect_type(rows: list[tuple[int, str, str]]) -> tuple[str, dict[str, Any] | None, str]:
    def find(pattern: str, sections: set[str]) -> dict[str, Any] | None:
        return _search(rows, pattern, sections)

    def first(pattern: str) -> dict[str, Any] | None:
        return find(pattern, set(TIER1)) or find(pattern, set(BODY))

    cross = first(TYPE_PATTERNS[1][1])
    rand = first(TYPE_PATTERNS[2][1])
    review = first(TYPE_PATTERNS[0][1])
    if review:
        return "systematic_review", review, "methods_or_body"
    if cross and rand:
        hit = cross if cross["line"] <= rand["line"] else rand
        return "randomized_crossover", hit, "methods_or_body"
    if cross:
        return "crossover", cross, "methods_or_body"
    if rand:
        return "rct", rand, "methods_or_body"
    for label, pattern in TYPE_PATTERNS[3:]:
        hit = first(pattern)
        if hit:
            return label, hit, "methods_or_body"
    for label, pattern in TYPE_PATTERNS:
        if label == "crossover":
            continue
        hit = find(pattern, set(ABSTRACT))
        if hit and label == "rct" and find(TYPE_PATTERNS[1][1], set(ABSTRACT)):
            return "randomized_crossover", hit, "abstract_only"
        if hit:
            return label, hit, "abstract_only"
    hit = find(TYPE_PATTERNS[1][1], set(ABSTRACT))
    if hit:
        return "crossover", hit, "abstract_only"
    return "unclear", None, "none"


def _line_is_absence(quote: str) -> bool:
    return re.search(ABSENCE, quote, re.I) is not None


def _choose_bias(rows: list[tuple[int, str, str]], spec: dict[str, str]) -> tuple[str, str, dict[str, Any] | None, str, bool]:
    """Return judgment, grade, hit, reason, abstain."""
    scopes = (TIER1, BODY)
    found: dict[str, dict[str, Any] | None] = {}
    for kind in ("risk", "partial", "protect", "absence"):
        pattern = spec.get(kind)
        found[kind] = None
        if not pattern:
            continue
        for scope in scopes:
            hit = _hit(rows, pattern, scope, positive=kind != "absence")
            if hit:
                found[kind] = hit
                break
    if found["risk"] and found["protect"]:
        return (
            "风险信号",
            "明确存在",
            found["risk"],
            "methods/results contain both a risk sentence and a protection sentence; the risk sentence is kept",
            False,
        )
    if found["risk"]:
        return "风险信号", "明确存在", found["risk"], "explicit risk sentence in methods or results", False
    if found["partial"]:
        return "部分迹象", "可能存在", found["partial"], "partial signal in methods or results; a reviewer still checks it", False
    if found["protect"]:
        return "未见该风险迹象", "未见迹象", found["protect"], "protection sentence in methods or results", False
    if found["absence"]:
        return "未报告", "证据不足", found["absence"], "the paper states this item is not reported", False
    return "证据不足", "证据不足", None, "no methods/results sentence; not graded from silence", True


def _choose_report(rows: list[tuple[int, str, str]], present: str, absence: str) -> tuple[str, str, dict[str, Any] | None, str, bool]:
    for scope in (TIER1, BODY, ABSTRACT):
        hit = _hit(rows, absence, scope) if absence else None
        if hit:
            return "未报告", "证据不足", hit, "the paper states this item is not reported", False
        hit = _hit(rows, present, scope, positive=True) if present else None
        if hit:
            return "已报告", "已报告", hit, "locatable reporting sentence", False
    return "证据不足", "证据不足", None, "no locatable reporting sentence", True


def _row(
    doc_name: str,
    item_id: str,
    family: str,
    applicable: bool,
    judgment: str,
    grade: str,
    hit: dict[str, Any] | None,
    reason: str,
    abstain: bool,
    threshold: str,
    conflict: bool = False,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "family": family,
        "rule_id": f"{family}.{item_id}.v1",
        "applicable": applicable,
        "judgment": judgment,
        "grade": grade,
        "locator": f"{doc_name}:{hit['line']}" if hit else "",
        "quote": hit["quote"] if hit else "",
        "section": hit["section"] if hit else "",
        "abstain": abstain,
        "reason": reason,
        "threshold": threshold,
        "conflict": conflict,
    }


def _empty_table(doc_name: str, reason: str) -> list[dict[str, Any]]:
    cores = [
        ("design_statement", "study_design"),
        ("sample_size", "evidence_sufficiency"),
        ("outcome_defined", "evidence_sufficiency"),
        ("effect_estimate", "reporting_completeness"),
        ("uncertainty", "reporting_completeness"),
        ("harms_or_limitations", "reporting_completeness"),
        ("study_type_checkpoint", "bias_risk"),
    ]
    rows = []
    for item_id, family in cores:
        rows.append(
            _row(
                doc_name,
                item_id,
                family,
                True,
                "不可评价",
                "不可评价",
                None,
                reason,
                True,
                "no extractable text, so no grade is assigned",
            )
        )
    return rows


def _overall(rows: list[dict[str, Any]], no_text: bool) -> dict[str, Any]:
    if no_text:
        level = "不可评价"
    else:
        bias = [row for row in rows if row["applicable"] and row["family"] == "bias_risk"]
        if any(row["grade"] == "明确存在" for row in bias):
            level = "高风险"
        elif any(row["grade"] == "可能存在" for row in bias):
            level = "中等风险"
        elif bias and all(row["grade"] == "未见迹象" for row in bias):
            level = "低风险"
        else:
            level = "证据不足"
    return {
        "level": level,
        "threshold": SCALE["overall_threshold"][level],
        "from_items": [row["item_id"] for row in rows if row["applicable"] and row["family"] == "bias_risk"],
    }


def _queue(rows: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    review: list[str] = []
    resolved: list[str] = []
    for row in rows:
        if not row["applicable"]:
            continue
        quoted_absence = row["judgment"] == "未报告" and bool(row["quote"])
        needs_person = row["grade"] in {"证据不足", "可能存在", "不可评价"} or not row["quote"]
        if quoted_absence:
            needs_person = False
        if needs_person:
            review.append(row["item_id"])
        else:
            resolved.append(row["item_id"])
    return review, resolved


def appraise_text(doc_name: str, text: str) -> dict[str, Any]:
    raw = text or ""
    if not raw.strip():
        rows = _empty_table(doc_name, "no extractable text; no grade was invented")
        review, resolved = _queue(rows)
        return {
            "doc_id": doc_name,
            "study_type": "unclear",
            "study_type_confidence": "none",
            "study_type_locator": "",
            "study_type_quote": "",
            "overall": _overall(rows, True),
            "rows": rows,
            "review_queue": review,
            "resolved_without_review": resolved,
            "human_review_item_count": len(review),
            "exceptions": {
                "full_text_unavailable": True,
                "abstract_only": False,
                "figure_or_table_unparsed": False,
                "preprint": False,
                "missing_key_evidence": [row["item_id"] for row in rows],
            },
            "conflicts": [],
        }

    rows_src, seen = index_lines(raw)
    study_type, type_hit, confidence = detect_type(rows_src)
    abstract_only = "methods" not in seen and "results" not in seen and ("abstract" in seen or len(raw) < 1200)
    if abstract_only and confidence == "methods_or_body":
        confidence = "abstract_only"
    preprint = bool(re.search(r"preprint|medrxiv|biorxiv|预印本", raw, re.I))
    mentions_table = bool(re.search(r"\b(table|figure)\s+\d+|表\s*\d+|图\s*\d+", raw, re.I))
    has_numeric_line = any(len(re.findall(r"\d+(?:\.\d+)?", line)) >= 3 for _, _, line in rows_src)
    figure_unparsed = mentions_table and not has_numeric_line

    built: list[dict[str, Any]] = []
    conflicts: list[dict[str, str]] = []

    if confidence == "methods_or_body" and study_type != "unclear" and not abstract_only:
        built.append(
            _row(
                doc_name,
                "design_statement",
                "study_design",
                True,
                "支持",
                "支持",
                type_hit,
                "study type is named in methods, results, or body text",
                False,
                "a methods/results sentence must name the design; the abstract cannot",
            )
        )
    elif type_hit and (abstract_only or confidence == "abstract_only"):
        built.append(
            _row(
                doc_name,
                "design_statement",
                "study_design",
                True,
                "证据不足",
                "证据不足",
                type_hit,
                "design is named only in the abstract, which cannot support the grade",
                True,
                "a methods/results sentence must name the design; the abstract cannot",
            )
        )
    else:
        built.append(
            _row(
                doc_name,
                "design_statement",
                "study_design",
                True,
                "不可评价",
                "不可评价",
                None,
                "study type is unclear, so the design claim is not graded",
                True,
                "unclear study type abstains instead of borrowing a clinical label",
            )
        )

    reports = [
        (
            "sample_size",
            "evidence_sufficiency",
            r"\b[nN]\s*=\s*\d+|\b\d+\s+(adults|participants|patients|subjects)\b|\d+\s*例|\d+\s*名",
            r"sample size (was|is) not reported|样本量未",
        ),
        (
            "sample_size_calculation",
            "evidence_sufficiency",
            r"sample size calculation|powered to|样本量(计算|估算)|功效分析",
            r"sample size calculation is not reported|no .{0,48}sample size|样本量.{0,8}未",
        ),
        (
            "outcome_defined",
            "evidence_sufficiency",
            r"primary outcome|outcome was|outcome:|endpoint|主要结局|主要终点|终点为",
            r"outcome (was|is) not defined|结局未定义",
        ),
        (
            "effect_estimate",
            "reporting_completeness",
            r"mean difference|odds ratio|hazard ratio|risk ratio|均值差|风险比|比值比|mmHg",
            r"effect estimate (was|is) not reported|效应值未报告",
        ),
        (
            "uncertainty",
            "reporting_completeness",
            r"95%\s*CI|confidence interval|置信区间|p\s*[=<>]\s*0?\.\d+",
            r"confidence interval (was|is) not|置信区间未",
        ),
        (
            "harms_or_limitations",
            "reporting_completeness",
            r"adverse events?|side effects?|limitations include|局限性|不良事件|不良反应",
            r"adverse events are not reported|harms? (were|are) not reported|limitations are not|不良事件未|未报告不良|局限性未",
        ),
    ]
    for item_id, family, present, absence in reports:
        judgment, grade, hit, reason, abstain = _choose_report(rows_src, present, absence)
        built.append(
            _row(
                doc_name,
                item_id,
                family,
                True,
                judgment,
                grade,
                hit,
                reason,
                abstain,
                "reporting uses a locatable sentence; an absence sentence stays 证据不足 and does not become a risk grade",
            )
        )

    for item_id in CHECKS.get(study_type, []):
        spec = BIAS[item_id]
        judgment, grade, hit, reason, abstain = _choose_bias(rows_src, spec)
        conflict = "both a risk sentence" in reason
        if conflict and hit:
            conflicts.append({"item_id": item_id, "locator": f"{doc_name}:{hit['line']}", "kept_grade": grade})
        if abstract_only and grade in {"未见迹象", "明确存在", "可能存在"}:
            judgment, grade, abstain = "证据不足", "证据不足", True
            reason = "abstract-only text cannot clear or assign a bias grade"
        built.append(
            _row(
                doc_name,
                item_id,
                "bias_risk",
                True,
                judgment,
                grade,
                hit,
                reason,
                abstain,
                "bias grades require a methods/results sentence; silence is 证据不足",
                conflict,
            )
        )
    if study_type == "unclear":
        built.append(
            _row(
                doc_name,
                "study_type_checkpoint",
                "bias_risk",
                True,
                "不可评价",
                "不可评价",
                None,
                "no study-type checkpoint applies until the design is identified",
                True,
                "unclear design does not inherit an RCT or cohort checklist",
            )
        )

    review, resolved = _queue(built)
    missing = [row["item_id"] for row in built if row["applicable"] and not row["quote"]]
    return {
        "doc_id": doc_name,
        "study_type": study_type,
        "study_type_confidence": "abstract_only" if abstract_only else confidence,
        "study_type_locator": f"{doc_name}:{type_hit['line']}" if type_hit else "",
        "study_type_quote": type_hit["quote"] if type_hit else "",
        "overall": _overall(built, False),
        "rows": built,
        "review_queue": review,
        "resolved_without_review": resolved,
        "human_review_item_count": len(review),
        "exceptions": {
            "full_text_unavailable": False,
            "abstract_only": abstract_only or confidence == "abstract_only",
            "figure_or_table_unparsed": figure_unparsed,
            "preprint": preprint,
            "missing_key_evidence": missing,
        },
        "conflicts": conflicts,
    }


def records_from_json(obj: Any) -> list[dict[str, Any]] | None:
    seq = obj if isinstance(obj, list) else None
    if isinstance(obj, dict):
        for key in ("papers", "records", "documents", "items", "candidates"):
            if isinstance(obj.get(key), list):
                seq = obj[key]
                break
    if not seq or not all(isinstance(item, dict) for item in seq):
        return None
    keys = ("title", "abstract", "full_text", "fulltext", "body", "text")
    if not any(any(isinstance(item.get(key), str) and item.get(key).strip() for key in keys) for item in seq):
        return None
    return seq


def record_text(record: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("title", "abstract", "methods", "results", "full_text", "fulltext", "body", "text"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
    return "\n\n".join(parts)


def _grade(doc: dict[str, Any], item_id: str) -> str:
    for row in doc["rows"]:
        if row["item_id"] == item_id:
            return row["grade"]
    raise AssertionError(item_id)


def _self_check() -> None:
    crossover = """
## Abstract
We report a two-arm crossover trial of Compound X versus placebo in 24 adults.

## Methods
Design: open-label two-period crossover; no washout period is stated.
Participants: 24 adults were enrolled; the allocation sequence is not described.
Outcome: the primary outcome was 6-minute walk distance.
Statistics: paired t-test; no protocol-specified sample size calculation is reported.

## Results
All 24 participants completed both periods. Mean difference 18 m (95% CI 2 to 34; p = 0.03). Adverse events are not reported.

## Discussion
Limitations are not itemized.
"""
    doc = appraise_text("paper.md", crossover)
    assert doc["study_type"] == "crossover", doc["study_type"]
    assert _grade(doc, "blinding") == "明确存在"
    assert doc["overall"]["level"] == "高风险"
    assert _grade(doc, "washout") == "证据不足"
    assert _grade(doc, "sample_size") == "已报告"
    assert "blinding" in doc["resolved_without_review"]
    assert "blinding" not in doc["review_queue"]

    abstract_only = """
## Abstract
This randomized double-blind trial was rigorous and the risk of bias was low. Mean difference 5 (95% CI 1 to 9).
"""
    doc = appraise_text("abstract.md", abstract_only)
    assert doc["exceptions"]["abstract_only"] is True
    assert _grade(doc, "blinding") != "未见迹象"
    assert _grade(doc, "design_statement") == "证据不足"
    assert doc["overall"]["level"] != "低风险"

    empty = appraise_text("missing.pdf", "")
    assert empty["overall"]["level"] == "不可评价"
    assert empty["exceptions"]["full_text_unavailable"] is True

    low = """
## Methods
This was a randomized controlled trial. The allocation sequence was generated by a computer.
Allocation was concealed with sealed envelopes. Participants and outcome assessors were double-blind.
80 adults were enrolled. A sample size calculation targeted 80 participants.
The primary outcome was systolic blood pressure.

## Results
All 80 participants were included in the intention-to-treat analysis.
The mean difference was 5 mmHg (95% CI 1 to 9; p = 0.02).
Adverse events were headache in two participants. Limitations include the short follow-up.
"""
    doc = appraise_text("rct.md", low)
    assert doc["study_type"] == "rct", doc["study_type"]
    assert doc["overall"]["level"] == "低风险", [(r["item_id"], r["grade"]) for r in doc["rows"] if r["family"] == "bias_risk"]

    both = """
## Methods
This was a randomized controlled trial. Participants were double-blind. The study was open-label.
"""
    doc = appraise_text("conflict.md", both)
    assert _grade(doc, "blinding") == "明确存在"
    assert doc["conflicts"]

    chinese = """
## 方法
本研究为随机对照试验。计算机产生随机序列。分配隐藏使用不透明信封。采用双盲。
纳入80例患者。进行了样本量计算。主要结局为血压。

## 结果
全部80例患者纳入意向性治疗分析。均值差5 mmHg（95% CI 1 to 9）。
不良事件为头痛。局限性包括随访较短。
"""
    doc = appraise_text("zh.md", chinese)
    assert doc["study_type"] == "rct", doc["study_type"]
    assert doc["overall"]["level"] == "低风险", [(r["item_id"], r["grade"], r["quote"]) for r in doc["rows"] if r["family"] == "bias_risk"]

    payload = json.dumps(SCALE)
    assert "FILL" not in payload


if __name__ == "__main__":
    _self_check()
    print("appraise self-check ok")
