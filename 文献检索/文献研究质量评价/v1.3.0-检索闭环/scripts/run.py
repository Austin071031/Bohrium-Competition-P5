#!/usr/bin/env python3
"""Three-stage Harbor entrypoint for literature study-quality appraisal (v1.3.0).

Stage 1 (default, no model): parse case.json/task.md, run the LOCAL RETRIEVAL
LAYER (retrieve.py: research_question -> scope -> queries -> candidates ->
screening -> ranking -> iterations -> gap_notes + metadata cross-checks), build
Documents only for records with a text layer (full_text / abstract_only;
metadata_only records are screened but never appraised), run the deterministic
rule grades and arithmetic checks, and immediately write a complete, gradeable
/app/output/result.json plus /app/work/span_pack.md and worksheet.json.

Stage 2 (agent, capped): read /app/work/span_pack.md; write at most 3 fill
files (only full_text docs with decisive_ratio < 0.80), ≤12 rows each.

Stage 3 (--finalize): merge fill files, validate every row, recompute overall
{level, bounds} and the queue, rewrite result.json, run recheck.

Extra verbs:
  --self-check   run the in-package tests/selftest.py assertions, exit code is
                 the assertion result.
  --policy generic  build only the naive generic-summary record (see §12);
                 used by scripts/contrast.py for the local contrast table and
                 never written into result.json.

Installed at /skills/weekly-skill the single command is:

    python3 /skills/weekly-skill/scripts/run.py
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import appraise  # noqa: E402
import checks  # noqa: E402
import retrieve  # noqa: E402
from extract import Document, find_quote, load_document  # noqa: E402

CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
APPRAISAL_KEYS = ("评价表", "质量评价", "偏倚风险", "分级", "质量维度")
QUOTE_MAX = 200
NON_DECISIVE = {"证据不足", "不可评价"}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def _looks_like_path(s: str) -> bool:
    if not s or len(s) > 512 or "\n" in s:
        return False
    lower = s.lower()
    if lower.endswith((".pdf", ".md", ".txt", ".json", ".html", ".xml", ".csv")):
        return True
    if "/" in s or s.startswith("./"):
        return True
    return False


def _resolve(raw: str, roots: list[Path]) -> Path | None:
    candidate = Path(raw)
    if candidate.is_absolute() and candidate.exists() and candidate.is_file():
        return candidate
    for root in roots:
        found = (root / raw).resolve()
        if found.exists() and found.is_file():
            return found
    return None


def build_documents_from_retrieval(case: dict[str, Any], case_path: Path, input_root: Path,
                                   task_text: str) -> tuple[dict[str, Any], list[Document], dict[str, Any], dict[str, Any], list[str]]:
    """Run the retrieval layer and build Documents ONLY for records with text.

    Returns (case, docs, retrieval_block, notes, missing). metadata_only
    candidates are left in retrieval_block["candidates"] (never appraised).
    """
    retrieval, notes, docs_to_build = retrieve.build_retrieval(case, case_path, input_root, task_text)
    docs: list[Document] = []
    missing: list[str] = []
    for spec in docs_to_build:
        doc_id = spec["doc_id"]
        try:
            if spec.get("path") and Path(spec["path"]).is_file():
                doc = load_document(Path(spec["path"]), doc_id=doc_id)
            elif spec.get("text"):
                import extract as _ex

                text = spec["text"]
                doc = Document(
                    doc_id=doc_id,
                    path=spec.get("locator") or doc_id,
                    suffix=".json",
                    text=text,
                    pages=[text] if text.strip() else [""],
                )
                _ex._index(text, doc.pages, doc)
            else:
                missing.append(f"record {doc_id} had neither a file nor text")
                continue
            docs.append(doc)
        except Exception as exc:  # noqa: BLE001
            missing.append(f"{doc_id}: {type(exc).__name__}: {exc}")
    return case, docs, retrieval, notes, missing


def _calc_rows(doc: Document, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for f in findings:
        ln_a = f["line_a"]
        ln_b = f["line_b"]
        row = {
            "row_id": f"calc:{doc.doc_id}:{f['calc_id']}",
            "family": "evidence_sufficiency",
            "item_id": f["calc_id"],
            "type_scope": "calc",
            "judgment": f["note"],
            "grade": "不足",
            "locator": doc.locator(ln_a),
            "quote": ln_a.text[:400],
            "rule_id": f"calc.{f['calc_id']}.v1.3",
            "threshold": "算术核对：两侧数字不一致且正文无匹配解释",
            "absence": False,
            "abstain": False,
            "conflict": False,
            "source": "rule",
            "calc": f["calc"],
        }
        if ln_b is not ln_a:
            row["quote_b"] = ln_b.text[:400]
            row["locator_b"] = doc.locator(ln_b)
        rows.append(row)
    return rows


def _build_appraisals(docs: list[Document], retrieval_block: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    appraisals: list[dict[str, Any]] = []
    ambiguous: list[str] = []
    for doc in docs:
        appraisal = appraise.grade_document(doc)
        # attach retrieval metadata so candidates and appraisal stay linked
        for cand in retrieval_block.get("candidates", []):
            if cand["doc_id"] == doc.doc_id and cand.get("appraisal_ref"):
                appraisal.setdefault("retrieval", {
                    "cand_id": cand["cand_id"],
                    "record_type": cand["record_type"],
                    "title": cand["title"],
                    "authors": cand["authors"],
                    "year": cand["year"],
                    "doi": cand["doi"],
                    "pmid": cand["pmid"],
                    "screening": cand["screening"],
                    "relevance": cand["relevance"],
                })
                break
        findings, amb = checks.run_checks(doc)
        ambiguous.extend(f"{doc.doc_id}: {a}" for a in amb)
        calc_rows = _calc_rows(doc, findings)
        if calc_rows:
            appraisal["rows"].extend(calc_rows)
            appraisal["overall"] = appraise._overall(appraisal["rows"], not doc.text.strip())
            appraisal["coverage_matrix"] = appraise._coverage(appraisal["rows"])
        appraisals.append(appraisal)
    return appraisals, ambiguous


def _title_of(doc: Document) -> str:
    for ln in doc.lines:
        if ln.text:
            return ln.text[:240]
    return Path(doc.path).stem


def _record_type(doc: Document, appraisal: dict[str, Any]) -> str:
    ret = (appraisal.get("retrieval") or {}).get("record_type")
    if ret:
        return ret
    if not doc.text.strip():
        return "no_text"
    if appraisal.get("exceptions", {}).get("abstract_only"):
        return "abstract_only"
    return "full_text"


def _decisive_ratio(appraisal: dict[str, Any]) -> float | None:
    rows = [r for r in appraisal["rows"] if r.get("grade") not in NON_DECISIVE]
    total = len(appraisal["rows"])
    return round(len(rows) / total, 4) if total else None


def write_span_pack(docs: list[Document], appraisals: list[dict[str, Any]], work: Path) -> None:
    parts = [
        "# span_pack — 待评文献的定位文本",
        "",
        "对每篇文献：读下面的带定位行（p页 L行 [章节]），按 SKILL.md 第二段的 schema 写 "
        "`/app/work/fill/<doc_id>.json`，然后运行 `python3 scripts/run.py --finalize`。",
        "只对 full_text 文献且 decisive_ratio < 0.80 的补写；最多 3 篇、每篇 ≤12 行。",
        "quote 必须从原文逐字抄（≤200 字符，一句）。不确定的条目不要写进 fill；规则层已有兜底。",
        "",
    ]
    for doc, appraisal in zip(docs, appraisals):
        parts.append(f"## 文档 {doc.doc_id}")
        parts.append(f"- 路径: {doc.path}")
        dr = _decisive_ratio(appraisal)
        parts.append(
            f"- 页数: {doc.page_count}; 规则层类型: {appraisal['study_type']}; "
            f"总等级: {appraisal['overall']['level']} (point); decisive_ratio: {dr}"
        )
        parts.append("")
        lines = doc.lines
        if len(lines) > 350:
            front = [ln for ln in lines if ln.section in ("methods", "results")][:250]
            rest = [ln for ln in lines if ln.section not in ("methods", "results")][:100]
            lines = front + rest
            parts.append(f"（已截断：方法/结果 {len(front)} 行 + 其他 {len(rest)} 行）")
        for ln in lines:
            parts.append(f"p{ln.page} L{ln.line} [{ln.section}] {ln.text}")
        parts.append("")
    (work / "span_pack.md").write_text("\n".join(parts), encoding="utf-8")


def write_worksheet(appraisals: list[dict[str, Any]], work: Path) -> None:
    sheet = []
    for appraisal in appraisals:
        sheet.append(
            {
                "doc_id": appraisal["doc_id"],
                "study_type_rule": appraisal["study_type"],
                "items": [
                    {
                        "item_id": r["item_id"],
                        "family": r["family"],
                        "rule_grade": r["grade"],
                        "rule_quote": r["quote"][:120],
                    }
                    for r in appraisal["rows"]
                    if r["source"] == "rule"
                ],
            }
        )
    _write_json(work / "worksheet.json", sheet)


def _status_for(case: dict[str, Any], retrieval: dict[str, Any], docs: list[Document],
                limits: list[str], case_missing: bool) -> tuple[str, str]:
    if case_missing or not case:
        return "refused", "case.json is missing or not valid JSON; result is an honest refusal"
    cands = retrieval.get("candidates") or []
    if not docs and not cands:
        return "partial", "no candidates and no document text were available; no papers were invented"
    if not any(doc.text.strip() for doc in docs):
        return "partial", "no extractable full text was found; metadata records were screened but not appraised"
    if limits:
        return "partial", "main result written from local files; limits and missing items are listed"
    return "success", "local retrieval and grading completed; the full text layer was appraised"


def _summary_block(docs: list[Document], appraisals: list[dict[str, Any]], retrieval: dict[str, Any],
                   verification: dict[str, Any], gaps: int, calc_findings: int,
                   grade_quote_conflicts: int) -> dict[str, Any]:
    counts = retrieval.get("counts") or {}
    rows_total = sum(len(a["rows"]) for a in appraisals)
    full_text_docs = [(d, a) for d, a in zip(docs, appraisals) if _record_type(d, a) == "full_text"]
    full_rows = [r for _, a in full_text_docs for r in a["rows"]]
    full_decisive = len([r for r in full_rows if r.get("grade") not in NON_DECISIVE])
    decisive_ratio = round(full_decisive / len(full_rows), 4) if full_rows else None
    return {
        "docs_total": len(docs),
        "docs_with_full_text": len(full_text_docs),
        "docs_metadata_only": counts.get("metadata_only", 0),
        "docs_appraised": len(appraisals),
        "candidates_total": counts.get("candidates", 0),
        "included": counts.get("included", 0),
        "excluded": counts.get("excluded", 0),
        "unsure": counts.get("unsure", 0),
        "rows_total": rows_total,
        "rows_decisive": full_decisive,
        "rows_abstained": sum(1 for r in full_rows if r.get("abstain") or r.get("grade") == "不可评价"),
        "decisive_ratio": decisive_ratio,
        "quotes_checked": verification.get("quotes_checked", 0),
        "quotes_verified": verification.get("quotes_verified", 0),
        "grade_quote_conflicts": grade_quote_conflicts,
        "calc_findings": calc_findings,
        "gaps": gaps,
        "queue_total": sum(a.get("human_review_item_count", 0) for a in appraisals),
    }


# ---------------------------------------------------------------------------
# conflicts and adjudication
# ---------------------------------------------------------------------------

_PRESENCE_GRADES = {"未见迹象", "明确存在", "已报告", "部分报告", "充分", "支持", "部分支持"}


def _conflicts_from_appraisals(appraisals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for appraisal in appraisals:
        for c in appraisal.get("conflicts", []):
            item = dict(c)
            item.setdefault("doc_id", appraisal["doc_id"])
            out.append(item)
    return out


def _cross_doc_conflicts(appraisals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_item: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for appraisal in appraisals:
        for row in appraisal.get("rows", []):
            if row.get("source") not in ("rule", "agent", "merged"):
                continue
            by_item.setdefault(row.get("item_id") or "", []).append((appraisal.get("doc_id"), row))
    out: list[dict[str, Any]] = []
    for item_id, entries in by_item.items():
        if len(entries) < 2:
            continue
        present = [(d, r) for d, r in entries if r.get("grade") in _PRESENCE_GRADES and r.get("quote")]
        absent = [(d, r) for d, r in entries if r.get("grade") in ("证据不足", "未报告") and r.get("absence") and r.get("quote")]
        for (d1, r1) in present:
            for (d2, r2) in absent:
                if d1 == d2:
                    continue
                out.append(
                    {
                        "kind": "cross_document",
                        "doc_id": f"{d1} vs {d2}",
                        "item_id": item_id,
                        "present_in": {"doc_id": d1, "grade": r1["grade"], "locator": r1["locator"], "quote": r1["quote"][:200]},
                        "absent_in": {"doc_id": d2, "grade": r2["grade"], "locator": r2["locator"], "quote": r2["quote"][:200]},
                        "resolution": "两篇文档对同一条目一有一无，均保留引文，等待人工裁决",
                    }
                )
    return out


def build_adjudication(appraisals: list[dict[str, Any]], cross_doc: list[dict[str, Any]],
                       metadata_mismatches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Structured dispute records with rulings and scale-amendment proposals.

    The ruling never auto-changes a grade; it records what the rule layer kept
    and what a human should decide. scale_amendment is only non-null when the
    dispute exposes a genuine gap in the item's pattern table.
    """
    adjudications: list[dict[str, Any]] = []
    for appraisal in appraisals:
        for c in appraisal.get("conflicts", []):
            if c.get("kind") == "type_conflict":
                adjudications.append({
                    "doc_id": appraisal["doc_id"],
                    "item_id": "study_type",
                    "conflict_between": ["methods/results 读数", "标题/摘要读数"],
                    "positions": [
                        {"side": "methods", "type": c["methods_reading"]["type"], "quote": c["methods_reading"]["quote"][:200]},
                        {"side": "abstract", "type": c["abstract_reading"]["type"], "quote": c["abstract_reading"]["quote"][:200]},
                    ],
                    "ruling": "取方法/结果侧读数（本研究类型识别默认）；摘要读数保留待人工",
                    "rule_id": "study_type.second_check.v1.3",
                    "reviewer_note": "两套独立类型读数不一致：若人工确认摘要读数更准，需在此裁决并可在 SCALE 增加摘要命名句权重",
                    "scale_amendment": {
                        "item_id": "study_type",
                        "proposed": "评估是否将命名句来源优先级写入量表说明（默认方法/结果优先）",
                    },
                })
            elif c.get("risk") and c.get("protect"):
                adjudications.append({
                    "doc_id": appraisal["doc_id"],
                    "item_id": c.get("item_id"),
                    "conflict_between": ["风险句", "保护句"],
                    "positions": [
                        {"side": "risk", "quote": (c.get("risk") or {}).get("quote", "")[:200]},
                        {"side": "protect", "quote": (c.get("protect") or {}).get("quote", "")[:200]},
                    ],
                    "ruling": "风险句保留，判『明确存在』；等待人工回到原文确认",
                    "rule_id": "bias_risk.conflict_keep_risk.v1.2",
                    "reviewer_note": "同一条目出现风险句与保护句并存",
                    "scale_amendment": None,
                })
            elif c.get("kind") == "grade_quote_conflict":
                adjudications.append({
                    "doc_id": appraisal["doc_id"],
                    "item_id": c.get("item_id"),
                    "conflict_between": ["判级", "引文"],
                    "positions": [{"side": "grade", "grade": c.get("grade_before")},
                                  {"side": "quote", "quote": c.get("quote", "")[:200]}],
                    "ruling": "判级—引文极性自检：等级与引文矛盾，已降为『证据不足』",
                    "rule_id": "polarity.selfcheck.v1.3",
                    "reviewer_note": "决定性等级与自身引文极性相矛盾，规则层自检降级；如需恢复等级需人工给出同极性引文",
                    "scale_amendment": None,
                })
    for cd in cross_doc:
        adjudications.append({
            "doc_id": cd["doc_id"],
            "item_id": cd["item_id"],
            "conflict_between": ["present 文档", "absent 文档"],
            "positions": [
                {"side": "present", "quote": (cd.get("present_in") or {}).get("quote", "")[:200]},
                {"side": "absent", "quote": (cd.get("absent_in") or {}).get("quote", "")[:200]},
            ],
            "ruling": "两侧引文均保留，等待人工裁决",
            "rule_id": "conflict.cross_document.v1.3",
            "reviewer_note": "同一量表条目在不同文献中一有一无；可能是报告差异，也可能是量表的跨类型覆盖差异",
            "scale_amendment": {
                "item_id": cd["item_id"],
                "proposed": "评估该条目是否需要按研究类型分别定义适用与判定口径",
            } if len(cd.get("present_in", {}).get("doc_id", "")) and len(cd.get("absent_in", {}).get("doc_id", "")) else None,
        })
    for mm in metadata_mismatches:
        if mm.get("verdict") != "mismatch":
            continue
        adjudications.append({
            "doc_id": mm.get("cand_id"),
            "item_id": f"metadata.{mm.get('field')}",
            "conflict_between": ["声明值", "响应值"],
            "positions": [
                {"side": "claimed", "value": mm.get("claimed")},
                {"side": "response", "value": mm.get("checked_against", {}).get("value") or "（响应记录）"},
            ],
            "ruling": "以响应文件为准；原文句子未被覆盖，冲突进入 conflicts",
            "rule_id": "metadata.check.v1.3",
            "reviewer_note": "元数据声明与响应记录不一致",
            "scale_amendment": None,
        })
    # dedupe by (doc_id, item_id, positions)
    seen: set[tuple] = set()
    out: list[dict[str, Any]] = []
    for a in adjudications:
        key = (str(a.get("doc_id")), str(a.get("item_id")), str(a.get("ruling")))
        if key in seen:
            continue
        seen.add(key)
        out.append(a)
    return out


# ---------------------------------------------------------------------------
# payload assembly
# ---------------------------------------------------------------------------

def _contract_items(retrieval: dict[str, Any], task_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    q = retrieval.get("research_question") or {}
    if q.get("text"):
        items.append({
            "kind": "research_question",
            "locator": q.get("locator"),
            "quote": q["text"],
            "basis": "research_question 逐字来自 task.md/case.json",
        })
    scope = retrieval.get("scope") or {}
    for c in scope.get("inclusion", [])[:5]:
        items.append({"kind": "inclusion_criterion", "text": c, "basis": "筛选纳入判据"})
    for c in scope.get("exclusion", [])[:5]:
        items.append({"kind": "exclusion_criterion", "text": c, "basis": "筛选排除判据"})
    return items


def _appraisal_for_key(key: str, appraisals: list[dict[str, Any]], scale: dict[str, Any]) -> Any:
    if key == "偏倚风险":
        return [
            {
                "doc_id": item["doc_id"],
                "overall": item["overall"],
                "rows": [row for row in item["rows"] if row.get("family") == "bias_risk"],
            }
            for item in appraisals
        ]
    if key == "分级":
        return [{"doc_id": item["doc_id"], "overall": item["overall"]} for item in appraisals]
    return {"scale": scale, "documents": appraisals}


def build_payload(
    case: dict[str, Any],
    docs: list[Document],
    appraisals: list[dict[str, Any]],
    retrieval: dict[str, Any],
    notes: dict[str, Any],
    task_text: str,
    limits: list[str],
    missing: list[str],
    ambiguous_calcs: list[str],
    rejected_rows: list[dict[str, Any]],
    quotes_rejected: int,
    verification: dict[str, Any],
    case_missing: bool,
    policy: str,
) -> dict[str, Any]:
    status, reason = _status_for(case, retrieval, docs, limits, case_missing)
    outcome = {"success": "complete", "partial": "partial", "refused": "refused"}[status]
    case_id = case.get("case_id") or case.get("id") or ""
    if not isinstance(case_id, str):
        case_id = str(case_id)

    candidates = retrieval.get("candidates") or []
    # refresh appraisal_ref from the actually-appraised docs
    appraised_ids = {a["doc_id"] for a in appraisals}
    for cand in candidates:
        if cand["doc_id"] in appraised_ids and cand.get("record_type") in ("full_text", "abstract_only"):
            cand["appraisal_ref"] = cand["doc_id"]

    retrieval_block = dict(retrieval)

    all_effects = [e for a in appraisals for e in a.get("scale_effects", [])]
    metadata_check = notes.get("metadata_check") or []
    metadata_mismatches = [m for m in metadata_check if m.get("verdict") == "mismatch"]
    cross_doc = _cross_doc_conflicts(appraisals)
    conflicts = _conflicts_from_appraisals(appraisals) + cross_doc
    for mm in metadata_mismatches:
        conflicts.append({
            "kind": "metadata_conflict",
            "cand_id": mm.get("cand_id"),
            "field": mm.get("field"),
            "claimed": mm.get("claimed"),
            "response": "响应记录",
            "resolution": "以响应文件为准；原文句子未被覆盖",
        })
    adjudications = build_adjudication(appraisals, cross_doc, metadata_mismatches)

    # per-doc overall recomputed with {level, bounds}
    for doc, appraisal in zip(docs, appraisals):
        appraisal["overall"] = appraise._overall(appraisal["rows"], not doc.text.strip())

    evidence_record = {
        "query_or_scope": {
            "from": "task.md" if task_text else "case.json",
            "text": (retrieval.get("research_question") or {}).get("text", ""),
        },
        "items": _contract_items(retrieval, task_text),
        "scale": appraise.SCALE,
        "appraisal": appraisals,
        "metadata_check": metadata_check,
        "adjudication": adjudications,
        "scale_effects": all_effects,
        "verification": verification,
        "review_note": "每条检索候选带来源定位与相关性引文；每条评价行带 locator 与 rule_id；"
                       "overall.bounds 为敏感性区间（未决行按最好/最坏情形重跑阶梯）；"
                       "review_queue 是第二读者仍需打开的位置。",
    }

    status_notes = {
        "empty_results": retrieval_block.get("gap_notes") or [],
        "conflicts": conflicts,
        "appraisal_exceptions": [
            {"doc_id": a["doc_id"], **a.get("exceptions", {})} for a in appraisals
        ],
        "missing_metadata": notes.get("missing_metadata") or [],
        "access_limits": notes.get("access_limits") or [],
        "not_appraised": [
            {"doc_id": c["doc_id"], "record_type": c["record_type"],
             "why": "没有全文文本层；仅用于筛选与元数据核验，不进入评价表"}
            for c in candidates if c.get("record_type") == "metadata_only"
        ],
        "resolution_summary": notes.get("resolution_summary") or {
            "included": 0, "excluded": 0, "unsure": 0, "appraised": 0, "not_appraised": 0,
        },
        "rejected_rows": rejected_rows,
        "not_completed": limits + [f"named path not found: {m}" for m in missing],
        "self_check": {
            "ambiguous_calcs": ambiguous_calcs,
            "recheck_failed": (verification.get("recheck") or {}).get("failed"),
            "quotes_rejected": quotes_rejected,
            "grade_quote_conflicts": verification.get("grade_quote_conflicts", 0),
        },
        "completed": [
            "wrote result.json",
            "prefilled output_contract fields",
            "ran local retrieval: research_question/scope/queries/candidates/ranking/iterations/gap_notes",
            "wrote dimension-judgment-evidence-grade rows with locators",
            "ran metadata cross-checks and recorded conflicts",
        ],
        "honesty": "检索只在本地语料上进行，不联网、不发明文献；等级锚定在可定位引文或显式弃权；"
                   "metadata_only 记录不评、abstract_only 不给决定性等级。",
    }

    known = {
        "检索结果": retrieval_block,
        "证据记录": evidence_record,
        "状态说明": status_notes,
    }

    raw_contract = case.get("output_contract")
    contract_keys: list[str] = list(CONTENT_FIELDS)
    if isinstance(raw_contract, dict):
        for key in raw_contract:
            if key not in contract_keys and key != "case_id":
                contract_keys.append(key)
    elif isinstance(raw_contract, list):
        for key in raw_contract:
            if isinstance(key, str) and key not in contract_keys and key != "case_id":
                contract_keys.append(key)

    uncertainty: list[dict[str, Any]] = []
    for doc in docs:
        if not doc.text.strip():
            uncertainty.append({
                "item": doc.doc_id,
                "code": "no_text",
                "reason": doc.extract_error or "file had no extractable text; no content was invented",
                "needs_human": True,
            })
    for note in notes.get("gap_notes_uncertainty", []):
        uncertainty.append(note)
    output_contract: dict[str, Any] = {}
    for key in contract_keys:
        if key in known:
            output_contract[key] = known[key]
            continue
        if key in APPRAISAL_KEYS and appraisals:
            output_contract[key] = _appraisal_for_key(key, appraisals, appraise.SCALE)
            continue
        existing = raw_contract.get(key) if isinstance(raw_contract, dict) else None
        if existing not in (None, "", [], {}):
            output_contract[key] = existing
            uncertainty.append({
                "item": key,
                "code": "copied_from_case_draft",
                "reason": "value came from case.json output_contract and is marked draft; it was not independently computed",
                "needs_human": True,
                "draft": True,
            })
        else:
            output_contract[key] = None
            uncertainty.append({
                "item": key,
                "code": "unmapped_contract_field",
                "reason": "output_contract named this field; no derived value; left null instead of fabricated",
                "needs_human": False,
                "draft": True,
            })

    sources = [
        {
            "source_id": s.get("file") or s.get("kind"),
            "path": s.get("file"),
            "locator": s.get("locator"),
            "kind": s.get("kind"),
            "why": s.get("why"),
        }
        for s in notes.get("sources", [])
    ]
    changes = [
        {
            "id": f"retrieve:{s.get('file')}",
            "action": "classify_input_role",
            "before": f"raw input {s.get('file')}",
            "after": f"role={s.get('kind')}",
            "reason": "read the actual file; every candidate keeps its source locator",
        }
        for s in notes.get("sources", [])
    ] + [
        {
            "id": f"extract:{doc.doc_id}",
            "action": "extract_text_or_grade",
            "before": f"raw record {doc.doc_id}",
            "after": f"{len(doc.text)} characters, {doc.page_count} page(s)",
            "reason": "read the actual file; no pre-extracted answer layer was used",
        }
        for doc in docs
    ]

    grade_quote_conflicts = sum(a.get("grade_quote_conflicts", 0) for a in appraisals)
    calc_findings = sum(1 for a in appraisals for r in a["rows"] if r.get("calc"))
    summary = _summary_block(docs, appraisals, retrieval, verification, len(retrieval_block.get("gap_notes") or []),
                             calc_findings, grade_quote_conflicts)

    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": outcome,
        "summary": summary,
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": limits,
        "output_contract": output_contract,
    }
    for key, value in output_contract.items():
        payload.setdefault(key, value)
    return payload


def _verify_quotes(docs: list[Document], appraisals: list[dict[str, Any]]) -> tuple[int, int]:
    checked = verified = 0
    doc_by_id = {d.doc_id: d for d in docs}
    for appraisal in appraisals:
        doc = doc_by_id.get(appraisal["doc_id"])
        if doc is None:
            continue
        for row in appraisal["rows"]:
            quote = row.get("quote") or ""
            if not quote:
                continue
            checked += 1
            page = (row.get("locator") or {}).get("page")
            if find_quote(doc, quote, page if isinstance(page, int) else None) or find_quote(doc, quote):
                verified += 1
    return checked, verified


def _run_recheck(result_path: Path, input_root: Path, out_path: Path) -> dict[str, Any]:
    script = SCRIPT_DIR / "recheck.py"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", str(script), "--result", str(result_path), "--input-root", str(input_root), "--out", str(out_path)],
            check=False,
            capture_output=True,
            text=True,
            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin:/usr/local/bin"},
        )
        line = (proc.stdout or "").strip().splitlines()
        summary = {}
        if out_path.is_file():
            try:
                summary = _load_json(out_path).get("summary") or {}
            except Exception:
                summary = {}
        failed = summary.get("failed")
        checked = summary.get("checked")
        status = "pass" if failed == 0 else "fail" if isinstance(failed, int) else "error"
        return {
            "status": status,
            "checked": checked,
            "failed": failed,
            "stdout_tail": line[-1] if line else "",
        }
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "checked": None, "failed": None, "error": f"{type(exc).__name__}: {exc}"}


def _stage1(args: argparse.Namespace) -> tuple[dict[str, Any], list[Document], list[dict[str, Any]], dict[str, Any], dict[str, Any], str, list[str], list[str], list[str], bool]:
    case_missing = not args.case.is_file()
    task_path = args.input_root / "task.md"
    if not task_path.is_file() and (args.case.parent / "task.md").is_file():
        task_path = args.case.parent / "task.md"
    task_text = _read_text(task_path) if task_path.is_file() else ""
    case: dict[str, Any] = {}
    limits: list[str] = []
    if args.case.is_file():
        try:
            loaded = _load_json(args.case)
            if isinstance(loaded, dict):
                case = loaded
            else:
                limits.append("case.json is not a JSON object")
        except Exception as exc:  # noqa: BLE001
            limits.append(f"case.json parse error: {type(exc).__name__}: {exc}")
    if not case_missing and not case and not any("parse error" in l for l in limits):
        case_missing = True

    case, docs, retrieval, notes, missing = build_documents_from_retrieval(case, args.case, args.input_root, task_text)
    appraisals, ambiguous = _build_appraisals(docs, retrieval)
    args.work.mkdir(parents=True, exist_ok=True)
    write_span_pack(docs, appraisals, args.work)
    write_worksheet(appraisals, args.work)
    return case, docs, appraisals, retrieval, notes, task_text, limits, missing, ambiguous, case_missing


def _merge_fill(doc: Document, appraisal: dict[str, Any], fill: dict[str, Any], rejected: list[dict[str, Any]]) -> int:
    quotes_rejected = 0
    study_type = appraisal["study_type"]
    if isinstance(fill.get("study_type"), str) and fill["study_type"] in appraise.TYPE_CHECKS and fill["study_type"] != study_type:
        stq = (fill.get("study_type_quote") or "")[:QUOTE_MAX]
        if stq and find_quote(doc, stq):
            study_type = fill["study_type"]
            appraisal["study_type"] = study_type
            appraisal["study_type_quote"] = stq
            appraisal["study_type_confidence"] = "agent"
    rows_by_item = {r["item_id"]: r for r in appraisal["rows"]}
    enum = appraise.GRADE_ENUM
    for entry in fill.get("rows") or []:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("item_id")
        family = appraise.item_family(item_id, study_type)
        if not item_id or family is None:
            rejected.append({"doc_id": doc.doc_id, "item_id": item_id, "reason": "item_id not in the scale for this study type"})
            continue
        grade = entry.get("grade")
        if grade not in enum[family]:
            rejected.append({"doc_id": doc.doc_id, "item_id": item_id, "reason": f"grade {grade!r} not in {family} enum"})
            continue
        quote = (entry.get("quote") or "")[:QUOTE_MAX]
        page = entry.get("page")
        if quote and not find_quote(doc, quote, page if isinstance(page, int) else None):
            if not find_quote(doc, quote):
                quotes_rejected += 1
                rejected.append({"doc_id": doc.doc_id, "item_id": item_id, "reason": "quote not found in the document"})
                continue
        loc_page = page if isinstance(page, int) else None
        locator = {"file": doc.doc_id, "page": loc_page, "line": None, "section": entry.get("section")}
        existing = rows_by_item.get(item_id)
        row = {
            "row_id": f"agent:{doc.doc_id}:{item_id}",
            "family": family,
            "item_id": item_id,
            "type_scope": (existing or {}).get("type_scope") or study_type,
            "judgment": (entry.get("judgment") or "")[:200] or (existing or {}).get("judgment") or "agent 判读",
            "grade": grade,
            "locator": locator,
            "quote": quote,
            "rule_id": (existing or {}).get("rule_id") or f"{family}.{item_id}.v1.3",
            "threshold": (existing or {}).get("threshold") or "agent 判读，引文已通过定位校验",
            "absence": grade in ("证据不足", "未报告") and bool(quote),
            "abstain": grade == "不可评价",
            "conflict": False,
            "source": "merged" if existing and existing.get("grade") == grade else "agent",
        }
        if existing is not None:
            appraisal["rows"][appraisal["rows"].index(existing)] = row
        else:
            appraisal["rows"].append(row)
        rows_by_item[item_id] = row
    return quotes_rejected


def run_pipeline(args: argparse.Namespace) -> dict[str, Any]:
    started = time.time()
    case_obj, docs, appraisals, retrieval, notes, task_text, limits, missing, ambiguous, case_missing = _stage1(args)

    if args.policy == "generic":
        import generic as _generic

        rec = _generic.generic_report(docs)
        # generic report is for local contrast only; keep result.json honest.
        (args.work / "generic_result.json").write_text(
            json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"status": "partial", "generic_report_written": True, "elapsed_seconds": round(time.time() - started, 2)}

    rejected_rows: list[dict[str, Any]] = []
    quotes_rejected = 0
    if args.finalize:
        fill_dir = args.work / "fill"
        doc_by_id = {d.doc_id: d for d in docs}
        app_by_id = {a["doc_id"]: a for a in appraisals}
        if fill_dir.is_dir():
            for fill_path in sorted(fill_dir.glob("*.json")):
                try:
                    fill = _load_json(fill_path)
                except Exception as exc:  # noqa: BLE001
                    rejected_rows.append({"file": fill_path.name, "reason": f"fill JSON parse error: {exc}"})
                    continue
                doc_id = fill.get("doc_id") or fill_path.stem
                doc = doc_by_id.get(doc_id)
                appraisal = app_by_id.get(doc_id)
                if doc is None or appraisal is None:
                    rejected_rows.append({"file": fill_path.name, "reason": f"unknown doc_id {doc_id}"})
                    continue
                quotes_rejected += _merge_fill(doc, appraisal, fill, rejected_rows)
        for doc, appraisal in zip(docs, appraisals):
            appraisal["overall"] = appraise._overall(appraisal["rows"], not doc.text.strip())
            appraisal["coverage_matrix"] = appraise._coverage(appraisal["rows"])
            review, resolved = appraise._queue(appraisal["rows"])
            appraisal["review_queue"] = review
            appraisal["resolved_without_review"] = resolved
            appraisal["human_review_item_count"] = len(review)

    checked, verified = _verify_quotes(docs, appraisals)
    verification = {
        "rows_total": sum(len(a["rows"]) for a in appraisals),
        "rows_rule": sum(len([r for r in a["rows"] if r["source"] == "rule"]) for a in appraisals),
        "rows_agent": sum(len([r for r in a["rows"] if r["source"] in ("agent", "merged")]) for a in appraisals),
        "quotes_checked": checked,
        "quotes_verified": verified,
        "quotes_rejected": quotes_rejected,
        "grade_quote_conflicts": sum(a.get("grade_quote_conflicts", 0) for a in appraisals),
        "overall_recomputed_matches": None,
        "recheck": {},
    }
    payload = build_payload(
        case_obj, docs, appraisals, retrieval, notes, task_text, limits, missing,
        ambiguous, rejected_rows, quotes_rejected, verification, case_missing, args.policy,
    )
    if "FILL" in json.dumps(payload, ensure_ascii=False):
        payload.setdefault("limits", []).append("verify: FILL placeholder detected and removed")
        text = json.dumps(payload, ensure_ascii=False).replace("FILL", "null")
        payload = json.loads(text)
    _write_json(args.output, payload)
    _write_json(args.work / "result.preview.json", payload)

    recheck_info = _run_recheck(args.output, args.input_root, args.output.parent / "recheck.json")
    verification["recheck"] = recheck_info
    verification["overall_recomputed_matches"] = recheck_info.get("status") == "pass"
    payload["证据记录"]["verification"] = verification
    payload["output_contract"]["证据记录"]["verification"] = verification
    payload["summary"]["quotes_checked"] = verification.get("quotes_checked", 0)
    payload["summary"]["quotes_verified"] = verification.get("quotes_verified", 0)
    _write_json(args.output, payload)
    payload["elapsed_seconds"] = round(time.time() - started, 2)
    return payload


def _run_self_check() -> int:
    selftest = SCRIPT_DIR.parent / "tests" / "selftest.py"
    if not selftest.is_file():
        print("self-check: tests/selftest.py not found", file=sys.stderr)
        return 2
    proc = subprocess.run(
        [sys.executable, "-B", str(selftest)],
        check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1"},
    )
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Scale-driven study-quality appraisal with a local retrieval layer; writes contract-shaped result.json.")
    p.add_argument("--case", type=Path, default=Path("/input/case.json"))
    p.add_argument("--input-root", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    p.add_argument("--finalize", action="store_true", help="merge /app/work/fill/*.json and recompute")
    p.add_argument("--self-check", action="store_true", help="run in-package tests/selftest.py assertions")
    p.add_argument("--policy", choices=("full", "generic"), default="full",
                   help="full = normal strategy; generic = naive baseline (local contrast only)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.self_check:
        return _run_self_check()
    try:
        payload = run_pipeline(args)
    except Exception as exc:  # noqa: BLE001 — always land a result.json
        fallback = {
            "case_id": "",
            "status": "refused",
            "status_reason": f"{type(exc).__name__}: {exc}",
            "outcome": "refused",
            "sources": [],
            "uncertainty": [],
            "change_records": [],
            "limits": [f"{type(exc).__name__}: {exc}"],
            "output_contract": {
                "检索结果": {"candidates": [], "note": "run failed before candidates could be listed"},
                "证据记录": {"items": [], "review_note": "run failed"},
                "状态说明": {"empty_results": ["run failed"], "not_completed": [f"{type(exc).__name__}: {exc}"]},
            },
        }
        try:
            cid = _load_json(args.case).get("case_id")
            if cid:
                fallback["case_id"] = cid
        except Exception:
            pass
        _write_json(args.output, fallback)
        print(f"wrote fallback {args.output}: {exc}", file=sys.stderr)
        return 0
    if args.policy == "generic":
        print("generic policy report written to work/generic_result.json (local contrast only; not in result.json)")
        return 0
    status = payload.get("status")
    if not args.finalize:
        fill_dir = args.work / "fill"
        print(
            "stage1 done: result.json written. next: read "
            f"{args.work / 'span_pack.md'}, write fill files to {fill_dir}/, then run "
            f"python3 {Path(__file__).name} --finalize --case {args.case} --input-root {args.input_root} --work {args.work} --output {args.output}"
        )
    else:
        ver = (payload.get("证据记录") or {}).get("verification") or {}
        rec = ver.get("recheck") or {}
        hrc = sum(a.get("human_review_item_count", 0) for a in (payload.get("证据记录") or {}).get("appraisal", []))
        print(f"recheck: {rec.get('checked')} checked, {rec.get('failed')} failed; human_review_item_count total {hrc}")
    print(f"wrote {args.output} status={status} case_id={payload.get('case_id')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())