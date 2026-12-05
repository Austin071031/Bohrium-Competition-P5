#!/usr/bin/env python3
"""Deliberately naive "generic summary" strategy used only for the local
contrast table (scripts/contrast.py, docs/GAIN.md).

It simulates the behaviour the challenge brief attributes to generic
summarising agents: abstracts only, one overall-level verdict per document,
no quote existence checks, no type checkpoints, grades chosen from loose
keywords without locatable evidence rules. Nothing here is used to build the
real result.json; run.py --policy generic routes to this module so contrast.py
can compare the two strategies on the same input.
"""

from __future__ import annotations

import re
from typing import Any

from extract import Document  # noqa: E402 (structure only, no grading reuse)

_KEYWORD_LEVELS: list[tuple[str, re.Pattern]] = [
    ("高风险", re.compile(r"open[- ]label|unblinded|not blinded|no washout|unadjusted|no control", re.I)),
    ("中等风险", re.compile(r"single[- ]blind|high attrition|self[- ]reported", re.I)),
    ("低风险", re.compile(r"double[- ]blind|randomi[sz]ed|intention[- ]to[- ]treat|registered", re.I)),
]


def generic_grade_document(doc: Document) -> dict[str, Any]:
    """One verdict per document, abstract-sourced, quotes unverified."""
    abstract_lines = [ln.text for ln in doc.lines if ln.section in ("abstract", "title")]
    abstract_text = "\n".join(abstract_lines) or doc.text[:1500]
    level = "不可评价"
    if abstract_text.strip():
        for candidate_level, rx in _KEYWORD_LEVELS:
            if rx.search(abstract_text):
                level = candidate_level
                break
        if level == "不可评价":
            level = "证据不足"
    return {
        "doc_id": doc.doc_id,
        "overall_level": level,
        "rows": [
            {
                "row_id": f"generic:{doc.doc_id}:overall",
                "family": "bias_risk",
                "item_id": "overall_impression",
                "judgment": "泛化摘要口径：仅按摘要关键词给出整体印象",
                "grade": level,
                "locator": {"file": doc.doc_id, "page": None, "line": None, "section": "abstract"},
                "quote": abstract_text[:200],
                "rule_id": "generic.summary_keywords.v1.3",
                "threshold": "abstract 关键词命中即给等级；引文未做存在性校验；无类型检查点",
                "absence": False,
                "abstain": False,
                "conflict": False,
                "source": "generic",
            }
        ],
    }


def generic_report(docs: list[Document]) -> dict[str, Any]:
    """The generic baseline's contract-shaped record for the contrast table."""
    appraisals = [generic_grade_document(d) for d in docs]
    rows = [r for a in appraisals for r in a["rows"]]
    decisive = [r for r in rows if r.get("grade") not in ("证据不足", "不可评价")]
    return {
        "strategy": "generic",
        "documents": len(appraisals),
        "appraisals": appraisals,
        "rows_total": len(rows),
        "rows_with_verified_quote": 0,
        "decisive_ratio": round(len(decisive) / len(rows), 3) if rows else None,
        "type_checkpoints_covered": 0,
        "calc_findings": 0,
        "queue_total": 0,
        "label_traced_to_threshold": 0,
        "note": "通用方案摘要基线：只读摘要、只给整体等级、引文不做校验、不识别类型检查点。"
                "仅用于本地对照（docs/GAIN.md），不代表平台白板，也不参加评审结论。",
    }