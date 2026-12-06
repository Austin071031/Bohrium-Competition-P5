#!/usr/bin/env python3
"""Three-stage Harbor entrypoint for literature study-quality appraisal.

Stage 1 (default, no model): parse case.json/task.md, extract documents, run
deterministic rules and arithmetic checks, and immediately write a complete,
gradeable /app/output/result.json plus /app/work/span_pack.md and
/app/work/worksheet.json. This is the guaranteed fallback.

Stage 2 (agent): read /app/work/span_pack.md and write one fill file per
document to /app/work/fill/<doc_id>.json (schema in SKILL.md).

Stage 3 (--finalize): merge the fill files, validate every agent row (item id
known, grade in the family enum, quote verifiable at its locator), recompute
overall levels and the review queue, rewrite result.json, and run recheck.

Installed at /skills/weekly-skill the single command is:

    python3 /skills/weekly-skill/scripts/run.py
"""

from __future__ import annotations

import argparse
import json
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
import results as result_blocks  # noqa: E402 — v1.5.0 key_results + 证据综合
from extract import Document, find_quote, load_document  # noqa: E402

CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
# v1.5.0: the case-level synthesis is its own contract block; a case template
# that names the conclusion/answer instead of 证据综合 gets the same block there.
SYNTHESIS_FIELDS = ("证据综合",)
SYNTHESIS_ALIASES = ("结论", "综合", "答案", "回答", "证据总结")
APPRAISAL_KEYS = ("评价表", "质量评价", "偏倚风险", "分级", "质量维度")
QUOTE_MAX = 200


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


def _discover_files(case: dict[str, Any], case_path: Path, input_root: Path) -> list[Path]:
    roots = [input_root, case_path.parent, Path.cwd()]
    found: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path | None) -> None:
        if path is None:
            return
        path = path.resolve()
        if path in seen or not path.is_file():
            return
        if path.name in {"case.json", "task.md"}:
            return
        seen.add(path)
        found.append(path)

    for raw in _iter_strings(case):
        if _looks_like_path(raw):
            add(_resolve(raw, roots))
    if not found:
        for pattern in ("*.pdf", "*.md", "*.txt", "*.html"):
            for path in sorted(input_root.rglob(pattern)):
                if path.name == "task.md":
                    continue
                add(path)
    return found


def _records_from_json(obj: Any) -> list[dict[str, Any]] | None:
    seq = obj if isinstance(obj, list) else None
    if isinstance(obj, dict):
        for key in ("papers", "records", "documents", "items", "candidates"):
            if isinstance(obj.get(key), list):
                seq = obj[key]
                break
    if not seq or not all(isinstance(item, dict) for item in seq):
        return None
    keys = ("title", "abstract", "full_text", "fulltext", "body", "text")
    if not any(any(isinstance(item.get(k), str) and item.get(k).strip() for k in keys) for item in seq):
        return None
    return seq


def _record_text(record: dict[str, Any]) -> str:
    parts = []
    for key in ("title", "abstract", "methods", "results", "full_text", "fulltext", "body", "text"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
    return "\n\n".join(parts)


def collect_documents(case_path: Path, input_root: Path) -> tuple[dict[str, Any], list[Document], list[str], list[str]]:
    """Locate input files and build Documents. Returns (case, docs, limits, missing)."""
    case: dict[str, Any] = {}
    limits: list[str] = []
    missing: list[str] = []
    if case_path.is_file():
        try:
            loaded = _load_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
            else:
                limits.append("case.json is not a JSON object")
        except Exception as exc:  # noqa: BLE001
            limits.append(f"case.json parse error: {type(exc).__name__}: {exc}")
    else:
        return case, [], ["case.json not found"], missing

    roots = [input_root, case_path.parent, Path.cwd()]
    for raw in _iter_strings(case):
        if _looks_like_path(raw) and _resolve(raw, roots) is None and Path(raw).name not in {"case.json", "task.md"}:
            missing.append(raw)

    docs: list[Document] = []
    for path in _discover_files(case, case_path, input_root):
        if path.suffix.lower() == ".json":
            try:
                parsed = _load_json(path)
            except Exception:
                parsed = None
            records = _records_from_json(parsed) if parsed is not None else None
            if records:
                for index, record in enumerate(records, start=1):
                    text = _record_text(record)
                    title = record.get("title") if isinstance(record.get("title"), str) else f"{path.stem}-{index}"
                    doc = Document(
                        doc_id=f"{path.name}#{index}",
                        path=str(path),
                        suffix=".json",
                        text=text,
                        pages=[text] if text.strip() else [""],
                    )
                    import extract as _ex

                    _ex._index(text, doc.pages, doc)  # reuse the shared indexer
                    doc.doc_id = f"{path.name}#{index}"
                    docs.append(doc)
                continue
        docs.append(load_document(path))
    return case, docs, limits, missing


def _title_of(doc: Document) -> str:
    for ln in doc.lines:
        if ln.text:
            return ln.text[:240]
    return Path(doc.path).stem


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
            "rule_id": f"calc.{f['calc_id']}.v1.2",
            "threshold": "算术核对：两侧数字不一致且正文无匹配解释",
            "absence": False,
            "abstain": False,
            "conflict": False,
            "source": "rule",
            "calc": f["calc"],
        }
        if ln_b is not ln_a:
            # the second fragment makes the arithmetic verifiable without reopening the paper
            row["quote_b"] = ln_b.text[:400]
            row["locator_b"] = doc.locator(ln_b)
        rows.append(row)
    return rows


def build_appraisals(docs: list[Document]) -> tuple[list[dict[str, Any]], list[str]]:
    appraisals: list[dict[str, Any]] = []
    ambiguous: list[str] = []
    for doc in docs:
        appraisal = appraise.grade_document(doc)
        findings, amb = checks.run_checks(doc)
        ambiguous.extend(f"{doc.doc_id}: {a}" for a in amb)
        calc_rows = _calc_rows(doc, findings)
        if calc_rows:
            appraisal["rows"].extend(calc_rows)
            appraisal["overall"] = appraise._overall(
                [r for r in appraisal["rows"] if r["family"] == "bias_risk"], not doc.text.strip()
            )
            appraisal["coverage_matrix"] = appraise._coverage(appraisal["rows"])
        # v1.5.0: what the study found, anchored to the same locators as the
        # appraisal rows. The judgment blocks above are untouched.
        result_block = result_blocks.extract_key_results(doc)
        appraisal["key_results"] = result_block["key_results"]
        appraisal["not_extractable"] = result_block["not_extractable"]
        appraisal["ambiguous_extractions"] = result_block["ambiguous_extractions"]
        appraisals.append(appraisal)
    return appraisals, ambiguous


def write_span_pack(docs: list[Document], appraisals: list[dict[str, Any]], work: Path) -> None:
    parts = [
        "# span_pack — 待评文献的定位文本",
        "",
        "对每篇文献：读下面的带定位行（p页 L行 [章节]），按 SKILL.md 第二段的 schema 写 "
        "`/app/work/fill/<doc_id>.json`，然后运行 `python3 scripts/run.py --finalize`。",
        "quote 必须从原文逐字抄（≤200 字符，一句）。不确定的条目不要写进 fill；规则层已有兜底。",
        "",
    ]
    for doc, appraisal in zip(docs, appraisals):
        parts.append(f"## 文档 {doc.doc_id}")
        parts.append(f"- 路径: {doc.path}")
        parts.append(f"- 页数: {doc.page_count}; 规则层类型: {appraisal['study_type']}; 总等级: {appraisal['overall']['level']}")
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


def _status_for(case: dict[str, Any], docs: list[Document], limits: list[str], case_missing: bool) -> tuple[str, str]:
    if case_missing or not case:
        return "refused", "case.json is missing or not valid JSON; result is an honest refusal"
    if not any(doc.text.strip() for doc in docs):
        return "partial", "no local document text was available; no papers were invented"
    if limits:
        return "partial", "main result written from local files; limits and missing items are listed"
    return "success", "local documents were read and contract fields were prefilled"


def _quality_summary(appraisal: dict[str, Any]) -> dict[str, Any]:
    return {
        "doc_id": appraisal.get("doc_id"),
        "study_type": appraisal.get("study_type"),
        "overall_level": (appraisal.get("overall") or {}).get("level"),
        "threshold": (appraisal.get("overall") or {}).get("threshold"),
        "human_review_item_count": appraisal.get("human_review_item_count"),
    }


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


_PRESENCE_GRADES = {"未见迹象", "明确存在", "已报告", "部分报告", "充分", "支持", "部分支持"}


def _cross_doc_conflicts(appraisals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Same scale item asserted present in one document and absent in another."""
    by_item: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for appraisal in appraisals:
        for row in appraisal.get("rows", []):
            if row.get("source") == "rule" or row.get("source") in ("agent", "merged"):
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
                        "item_id": item_id,
                        "present_in": {"doc_id": d1, "grade": r1["grade"], "locator": r1["locator"], "quote": r1["quote"][:200]},
                        "absent_in": {"doc_id": d2, "grade": r2["grade"], "locator": r2["locator"], "quote": r2["quote"][:200]},
                        "resolution": "两篇文档对同一条目一有一无，均保留引文，等待人工裁决",
                    }
                )
    return out


def build_payload(
    case: dict[str, Any],
    docs: list[Document],
    appraisals: list[dict[str, Any]],
    task_text: str,
    limits: list[str],
    missing: list[str],
    ambiguous_calcs: list[str],
    rejected_rows: list[dict[str, Any]],
    quotes_rejected: int,
    verification: dict[str, Any],
    case_missing: bool,
    synthesis_fill: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status, reason = _status_for(case, docs, limits, case_missing)
    outcome = {"success": "complete", "partial": "partial", "refused": "refused"}[status]
    case_id = case.get("case_id") or case.get("id") or ""
    if not isinstance(case_id, str):
        case_id = str(case_id)

    candidates = []
    doc_by_id = {d.doc_id: d for d in docs}
    for doc, appraisal in zip(docs, appraisals):
        kept = bool(doc.text.strip())
        candidates.append(
            {
                "doc_id": doc.doc_id,
                "path": doc.path,
                "title": _title_of(doc),
                "kept": kept,
                "reason": "local input file with extractable text" if kept else (doc.extract_error or "no extractable text layer"),
                "metadata": {"suffix": doc.suffix, "page_count": doc.page_count, "line_count": len(doc.lines)},
                "source": {"locator": doc.doc_id, "path": doc.path},
                "quality": _quality_summary(appraisal),
            }
        )

    scope_quote = next((ln.strip() for ln in task_text.splitlines() if ln.strip()), "")[:500]
    search_results = {
        "candidates": candidates,
        "ranking_or_filter": [
            {
                "doc_id": c["doc_id"],
                "kept": c["kept"],
                "reason": c["reason"],
                "overall_level": (c.get("quality") or {}).get("overall_level"),
            }
            for c in candidates
        ],
        "scope": {
            "from": "task.md" if task_text else "case.json",
            "text": scope_quote or "no task.md scope line",
            "locator": "task.md:1" if task_text else "case.json",
        },
        "quality_by_doc": [_quality_summary(a) for a in appraisals],
        "note": "Only local input files are listed; no remote search was performed and no missing papers were invented. "
        "Grades in 证据记录.appraisal follow a page/line quote or an explicit abstention.",
    }

    all_effects = [e for a in appraisals for e in a.get("scale_effects", [])]
    evidence_record = {
        "query_or_scope": {
            "from": "task.md" if task_text else "case.json",
            "text": scope_quote or "no task.md scope line",
        },
        "items": [
            {
                "kind": "task_scope",
                "locator": "task.md:1",
                "quote": scope_quote,
                "basis": "first non-empty line of task.md; this is the stated scope, not a remote query",
            }
        ]
        if scope_quote
        else [],
        "scale": appraise.SCALE,
        "appraisal": appraisals,
        "scale_effects": all_effects,
        "verification": verification,
        "review_note": "Each appraisal row carries a page/line/table locator and a rule_id with its threshold. "
        "review_queue is what a second reader still opens; resolved_without_review rows already quote the sentence.",
    }

    status_notes = {
        "empty_results": [] if any(c["kept"] for c in candidates) else ["no document had extractable text"],
        "conflicts": [c for a in appraisals for c in a.get("conflicts", [])] + _cross_doc_conflicts(appraisals),
        "appraisal_exceptions": [
            {
                "doc_id": a["doc_id"],
                **a.get("exceptions", {}),
            }
            for a in appraisals
        ],
        "rejected_rows": rejected_rows,
        "not_completed": limits + [f"named path not found: {m}" for m in missing],
        "self_check": {
            "ambiguous_calcs": ambiguous_calcs,
            "ambiguous_extractions": [
                f"{a['doc_id']}: {x}" for a in appraisals for x in a.get("ambiguous_extractions", [])
            ],
            "key_results_total": sum(len(a.get("key_results", [])) for a in appraisals),
            "not_extractable_total": sum(len(a.get("not_extractable", [])) for a in appraisals),
            "recheck_failed": (verification.get("recheck") or {}).get("failed"),
            "quotes_rejected": quotes_rejected,
        },
        "completed": ["wrote result.json", "prefilled output_contract fields", "wrote dimension-judgment-evidence-grade rows", "wrote key_results and the case-level evidence synthesis"],
        "honesty": "A grade is tied to a page/line quote or marked 证据不足/不可评价. Silence is not graded as low risk. No remote paper was invented.",
    }

    known = {
        "检索结果": search_results,
        "证据记录": evidence_record,
        "状态说明": status_notes,
    }
    # v1.5.0: the case-level synthesis is assembled here, in the deterministic
    # pass, from the blocks above. Stage 2 may only reword answer[].claim.
    synthesis = result_blocks.build_synthesis(docs, appraisals, case, task_text)
    if synthesis_fill:
        applied, rewrites_rejected = result_blocks.merge_claims(synthesis, synthesis_fill)
        synthesis["claim_rewrites_applied"] = applied
        synthesis["claim_rewrites_rejected"] = rewrites_rejected
    known["证据综合"] = synthesis

    raw_contract = case.get("output_contract")
    contract_keys: list[str] = list(CONTENT_FIELDS) + list(SYNTHESIS_FIELDS)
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
            uncertainty.append(
                {
                    "item": doc.doc_id,
                    "code": "no_text",
                    "reason": doc.extract_error or "file had no extractable text; no content was invented",
                    "needs_human": True,
                }
            )
    output_contract: dict[str, Any] = {}
    for key in contract_keys:
        if key in known:
            output_contract[key] = known[key]
            continue
        if key in SYNTHESIS_ALIASES:
            # a template that names the conclusion/answer gets the same block,
            # so the case shape is honoured without a second, weaker summary.
            output_contract[key] = synthesis
            continue
        if key in APPRAISAL_KEYS and appraisals:
            output_contract[key] = _appraisal_for_key(key, appraisals, appraise.SCALE)
            continue
        existing = raw_contract.get(key) if isinstance(raw_contract, dict) else None
        if existing not in (None, "", [], {}):
            output_contract[key] = existing
            uncertainty.append(
                {
                    "item": key,
                    "code": "copied_from_case_draft",
                    "reason": "value came from case.json output_contract and is marked draft; it was not independently computed",
                    "needs_human": True,
                    "draft": True,
                }
            )
        else:
            output_contract[key] = None
            uncertainty.append(
                {
                    "item": key,
                    "code": "unmapped_contract_field",
                    "reason": "output_contract named this field; no derived value; left null instead of fabricated",
                    "needs_human": False,
                    "draft": True,
                }
            )

    sources = [
        {
            "source_id": doc.doc_id,
            "path": doc.path,
            "locator": doc.doc_id,
            "quote": _title_of(doc),
        }
        for doc in docs
    ]
    changes = [
        {
            "id": f"extract:{doc.doc_id}",
            "action": "extract_text",
            "before": f"raw file {doc.doc_id}",
            "after": f"{len(doc.text)} characters, {doc.page_count} page(s)",
            "reason": "read the actual file; no pre-extracted answer layer was used",
        }
        for doc in docs
    ]

    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": outcome,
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


def _stage1(case: Path, input_root: Path, work: Path) -> tuple[dict[str, Any], list[Document], list[dict[str, Any]], str, list[str], list[str], list[str], bool]:
    case_missing = not case.is_file()
    task_path = input_root / "task.md"
    if not task_path.is_file() and (case.parent / "task.md").is_file():
        task_path = case.parent / "task.md"
    task_text = _read_text(task_path) if task_path.is_file() else ""
    case_obj, docs, limits, missing = collect_documents(case, input_root)
    if not case_missing and not case_obj and not any("parse error" in l for l in limits):
        case_missing = True
    appraisals, ambiguous = build_appraisals(docs)
    work.mkdir(parents=True, exist_ok=True)
    write_span_pack(docs, appraisals, work)
    write_worksheet(appraisals, work)
    return case_obj, docs, appraisals, task_text, limits, missing, ambiguous, case_missing


def _merge_fill(
    doc: Document,
    appraisal: dict[str, Any],
    fill: dict[str, Any],
    rejected: list[dict[str, Any]],
) -> int:
    """Merge one agent fill file into the appraisal. Returns quotes_rejected."""
    quotes_rejected = 0
    study_type = appraisal["study_type"]
    if isinstance(fill.get("study_type"), str) and fill["study_type"] in appraise.TYPE_CHECKS and fill["study_type"] != study_type:
        # agent may refine the type only with a verifiable naming quote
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
            "rule_id": (existing or {}).get("rule_id") or f"{family}.{item_id}.v1.2",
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
    case_obj, docs, appraisals, task_text, limits, missing, ambiguous, case_missing = _stage1(args.case, args.input_root, args.work)

    rejected_rows: list[dict[str, Any]] = []
    quotes_rejected = 0
    synthesis_fill: dict[str, Any] | None = None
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
            # v1.5.0: the synthesis fill only rewords claims; support and every
            # number stay frozen, so a bad rewrite is rejected rather than merged.
            syn_path = fill_dir / "synthesis.json"
            if syn_path.is_file():
                try:
                    loaded_syn = _load_json(syn_path)
                    if isinstance(loaded_syn, dict):
                        synthesis_fill = loaded_syn
                    else:
                        rejected_rows.append({"file": syn_path.name, "reason": "synthesis fill is not a JSON object"})
                except Exception as exc:  # noqa: BLE001
                    rejected_rows.append({"file": syn_path.name, "reason": f"synthesis fill JSON parse error: {exc}"})
        # recompute per-doc aggregates after merge
        for doc, appraisal in zip(docs, appraisals):
            appraisal["overall"] = appraise._overall(appraisal["rows"], not doc.text.strip())
            appraisal["coverage_matrix"] = appraise._coverage(appraisal["rows"])
            review, resolved = appraise._queue(appraisal["rows"])
            appraisal["review_queue"] = review
            appraisal["resolved_without_review"] = resolved
            appraisal["human_review_item_count"] = len(review)

    checked, verified = _verify_quotes(docs, appraisals)
    kr_checked = kr_verified = 0
    for doc, appraisal in zip(docs, appraisals):
        # result entries are read from the reading-order text layer, so they are
        # verified there first; the appraisal text layer stays the fallback.
        layer_doc = doc
        if (appraisal.get("key_results") or [{}])[0].get("locator", {}).get("text_layer") == "reading_order":
            layer_doc, _used = result_blocks.reading_document(doc)
        for kr in appraisal.get("key_results", []):
            kr_checked += 1
            page = (kr.get("locator") or {}).get("page")
            quote = kr.get("quote") or ""
            if find_quote(layer_doc, quote, page if isinstance(page, int) else None) or find_quote(layer_doc, quote) \
                    or find_quote(doc, quote, page if isinstance(page, int) else None) or find_quote(doc, quote):
                kr_verified += 1
    verification = {
        "rows_total": sum(len(a["rows"]) for a in appraisals),
        "rows_rule": sum(len([r for r in a["rows"] if r["source"] == "rule"]) for a in appraisals),
        "rows_agent": sum(len([r for r in a["rows"] if r["source"] in ("agent", "merged")]) for a in appraisals),
        "quotes_checked": checked,
        "quotes_verified": verified,
        "quotes_rejected": quotes_rejected,
        "key_results_checked": kr_checked,
        "key_results_verified": kr_verified,
        "overall_recomputed_matches": None,  # filled after recheck
        "recheck": {},
    }
    payload = build_payload(
        case_obj, docs, appraisals, task_text, limits, missing, ambiguous,
        rejected_rows, quotes_rejected, verification, case_missing, synthesis_fill,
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
    _write_json(args.output, payload)
    payload["elapsed_seconds"] = round(time.time() - started, 2)
    return payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Scale-driven study-quality appraisal; writes contract-shaped result.json.")
    p.add_argument("--case", type=Path, default=Path("/input/case.json"))
    p.add_argument("--input-root", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    p.add_argument("--finalize", action="store_true", help="merge /app/work/fill/*.json and recompute")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
                "证据综合": {
                    "research_question": {"text": "", "locator": None},
                    "included": [], "excluded_count": 0, "unsure_count": 0,
                    "quality_distribution": {lv: 0 for lv in result_blocks.LEVELS},
                    "answer": [], "certainty": {"level": "极低", "rule": result_blocks.CERTAINTY_RULE, "inputs": []},
                    "conflicts": [], "not_poolable": {"reason": "run failed before any document could be read"},
                    "human_review_refs": [],
                },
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
    status = payload.get("status")
    if not args.finalize:
        fill_dir = args.work / "fill"
        print(
            "stage1 done: result.json written. next: read "
            f"{args.work / 'span_pack.md'}, write fill files to {fill_dir}/ "
            "(one <doc_id>.json per document; optionally synthesis.json to reword "
            "answer[].claim only), then run "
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
