#!/usr/bin/env python3
"""Local retrieval layer for literature study-quality appraisal (v1.3.0).

Builds the 检索结果 contract block from the actual local input:
research_question -> scope -> queries -> candidates -> screening -> ranking
-> iterations -> gap_notes, plus metadata cross-checks. It never goes online
and never invents papers: every candidate is anchored to a local file with a
locator, and every screening/relevance statement carries a verbatim quote.

The one hard boundary from the brief: only records with a full text layer are
later appraised; abstract-only records get abstract-level rows at most, and
metadata-only records (Crossref/EuropePMC style responses) are screened and
verified but never graded as full papers.

retrieve.py is the ONLY place that decides what counts as input. run.py
consumes ``docs_to_build`` from here instead of re-enumerating files, so a
file can never be listed twice or graded without a classified role.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# File role classification (§8.1)
# ---------------------------------------------------------------------------

_QUERY_KEYS = ("query", "search_term", "searchTerm", "query_string", "q")
_HIT_KEYS = ("hits", "results", "total_results", "numFound", "hit_count", "total")
_META_KEYS = ("doi", "pmid", "pmcid", "title", "authors", "year", "journal", "container-title", "issued")
_FULLTEXT_KEYS = ("methods", "results", "full_text", "fulltext", "body", "abstract_and_fulltext")
_GRAPH_KEYS = ("references", "cited_by", "edges", "nodes", "ref_list")
_TEXT_FILES = (".pdf", ".md", ".txt", ".html", ".xml", ".tsv", ".csv")
# package/example housekeeping files are never input documents
_NON_DOC_NAMES = {
    "expected_notes.md", "README.md", "CHANGELOG.md", "SUBMISSION.md",
    "SKILL.md", "example_result.json", "worksheet.json", "span_pack.md",
    "task.md", "case.json", "notes.md",
}


def _has_any(obj: Any, keys: tuple[str, ...]) -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and v not in (None, "", [], {}):
                return True
            if _has_any(v, keys):
                return True
    elif isinstance(obj, list):
        return any(_has_any(x, keys) for x in obj)
    return False


def _collect_values(obj: Any, keys: tuple[str, ...], out: list[Any] | None = None) -> list[Any]:
    out = [] if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and v not in (None, ""):
                out.append(v)
            _collect_values(v, keys, out)
    elif isinstance(obj, list):
        for x in obj:
            _collect_values(x, keys, out)
    return out


def classify_json_role(path: Path, parsed: Any) -> str:
    """Return 'query_log' | 'reference_graph' | 'full_text' | 'response' | 'other'."""
    if isinstance(parsed, list) or (isinstance(parsed, dict) and any(isinstance(v, list) and v for v in parsed.values())):
        if _has_any(parsed, _QUERY_KEYS) and _has_any(parsed, _HIT_KEYS):
            return "query_log"
        if _has_any(parsed, _GRAPH_KEYS) and not _has_any(parsed, _FULLTEXT_KEYS):
            return "reference_graph"
        if _has_any(parsed, _FULLTEXT_KEYS):
            if any(_record_has_fulltext(r) for r in _records_from(parsed)):
                return "full_text"
        if _has_any(parsed, _META_KEYS):
            return "response"
    return "other"


def _records_from(parsed: Any) -> list[dict[str, Any]]:
    """Flatten any JSON shape (list, {'papers': [...]}, {'results': [...]}) into records."""
    if isinstance(parsed, dict):
        for key in ("papers", "records", "documents", "items", "responses", "results", "hits", "data"):
            v = parsed.get(key)
            if isinstance(v, list):
                items = [x for x in v if isinstance(x, dict)]
                if items:
                    return items
            elif isinstance(v, dict):
                inner = [x for x in v.values() if isinstance(x, dict)]
                if inner and all(any(k in x for k in ("title", "query", "doi")) for x in inner):
                    return inner
        if all(isinstance(v, dict) for v in parsed.values()):
            return list(parsed.values())
        return [parsed]
    if isinstance(parsed, list):
        return [x for x in parsed if isinstance(x, dict)]
    return []


# ---------------------------------------------------------------------------
# Field pickers over heterogeneous records
# ---------------------------------------------------------------------------

def _first_str(record: dict[str, Any], keys: tuple[str, ...]) -> str:
    for k in keys:
        v = record.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], str) and v[0].strip():
            return v[0].strip()
        if isinstance(v, dict):
            for sub in ("title", "name", "family", "given", "value", "text", "date-parts"):
                if isinstance(v.get(sub), str) and v[sub].strip():
                    return v[sub].strip()
                if isinstance(v.get(sub), list) and v[sub] and isinstance(v[sub][0], list) and v[sub][0]:
                    first = v[sub][0][0]
                    if isinstance(first, (int, str)):
                        return str(first)
    return ""


def _year_of(record: dict[str, Any]) -> str:
    candidates = [record.get("year"), record.get("publication_year"), record.get("date")]
    issued = record.get("issued") or record.get("published") or {}
    if isinstance(issued, dict):
        dp = issued.get("date-parts") or issued.get("date_parts")
        if dp and isinstance(dp, list) and dp[0]:
            candidates.append(str(dp[0][0]))
    for c in candidates:
        m = re.search(r"(18|19|20)\d{2}", str(c))
        if m:
            return m.group(0)
    return ""


def _authors_of(record: dict[str, Any]) -> list[str]:
    raw = record.get("authors") or record.get("author") or record.get("creators") or []
    out: list[str] = []
    for a in raw if isinstance(raw, list) else []:
        if isinstance(a, str):
            out.append(a)
        elif isinstance(a, dict):
            name = " ".join(x for x in (a.get("family"), a.get("given") or a.get("initials")) if isinstance(x, str) and x).strip()
            if not name and isinstance(a.get("name"), str):
                name = a["name"]
            if name:
                out.append(name)
    return out


def _doi_pmid_of(record: dict[str, Any]) -> tuple[str, str]:
    return _first_str(record, ("doi", "DOI")), _first_str(record, ("pmid", "PMID"))


def _record_has_fulltext(record: dict[str, Any]) -> bool:
    for key in ("full_text", "fulltext", "methods", "results", "body"):
        v = record.get(key)
        if isinstance(v, str) and len(v.strip()) >= 120:
            return True
        if isinstance(v, dict) and v.get("__text") and len(str(v["__text"]).strip()) >= 120:
            return True
    return False


def _fulltext_text(record: dict[str, Any]) -> str:
    parts = []
    for key in ("full_text", "fulltext", "methods", "results", "body", "text"):
        v = record.get(key)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())
        elif isinstance(v, dict) and v.get("__text"):
            parts.append(str(v["__text"]).strip())
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Scope and criteria (§8.2, §8.3)
# ---------------------------------------------------------------------------

def _criteria_from(case: dict[str, Any], task_text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Extract inclusion/exclusion criterion sentences. Returns (criteria, warnings)."""
    criteria: list[dict[str, Any]] = []
    warnings: list[str] = []
    text_pool = [task_text, json.dumps(case, ensure_ascii=False)]
    scope = case.get("scope") if isinstance(case.get("scope"), dict) else {}

    seen: set[str] = set()

    # explicit lists first (authoritative)
    for key, kind in (("inclusion", "inclusion"), ("exclusion", "exclusion")):
        lst = case.get(key) or scope.get(key) or case.get(f"{key}_criteria")
        if isinstance(lst, list):
            for item in lst:
                if isinstance(item, dict):
                    txt = item.get("text") or item.get("criterion") or ""
                    cid = item.get("criterion_id") or item.get("id") or ""
                else:
                    txt = str(item)
                    cid = ""
                if not txt.strip():
                    continue
                if not cid:
                    cid = re.sub(r"[^a-z0-9]+", "_", re.sub(r"\s+", " ", txt).lower())[:40] or f"criterion_{kind}_{len(criteria) + 1}"
                if cid not in seen:
                    seen.add(cid)
                    criteria.append({"criterion_id": cid, "kind": kind, "text": re.sub(r"\s+", " ", txt)[:160]})

    if not criteria:
        # then free text: lines that declare inclusion/exclusion
        for src_text in text_pool:
            for line in src_text.splitlines():
                line = line.strip(" \t-*•·#")
                if len(line) < 8 or line.startswith(("!", "|")):
                    continue
                low = line.lower()
                incl = re.search(r"(inclusion|纳入|符合)\s*(标准|条件)?", low)
                excl = re.search(r"(exclusion|排除)\s*(标准|条件)?", low)
                if incl and "not " not in low[:12].lower():
                    short = re.sub(r"\s+", " ", line)[:160]
                    cid = re.sub(r"[^a-z0-9]+", "_", short.lower())[:40] or f"criterion_{len(criteria) + 1}"
                    if cid not in seen:
                        seen.add(cid)
                        criteria.append({"criterion_id": cid, "kind": "inclusion", "text": short})
                if excl:
                    short = re.sub(r"\s+", " ", line)[:160]
                    cid = re.sub(r"[^a-z0-9]+", "_", short.lower())[:40] or f"criterion_{len(criteria) + 1}"
                    if cid not in seen:
                        seen.add(cid)
                        criteria.append({"criterion_id": cid, "kind": "exclusion", "text": short})

    if not criteria:
        criteria.append({"criterion_id": "criterion_relevance", "kind": "inclusion",
                         "text": "与科研问题直接相关的文献"})
        warnings.append("任务未给出显式纳入/排除标准，使用默认相关性判据")
    return criteria, warnings


def _research_question(case: dict[str, Any], task_text: str, case_path: Path) -> dict[str, Any]:
    for key in ("research_question", "question", "task_prompt", "prompt"):
        v = case.get(key)
        if isinstance(v, str) and v.strip():
            return {"text": v.strip()[:400], "locator": f"{case_path.name}:research_question"}
    first = next((ln.strip() for ln in task_text.splitlines() if ln.strip()), "")
    return {"text": first[:400] or "（任务未给出研究问题）", "locator": "task.md:1"}


def _scope_block(case: dict[str, Any], task_text: str, case_path: Path, criteria: list[dict[str, Any]]) -> dict[str, Any]:
    scope = case.get("scope") if isinstance(case.get("scope"), dict) else {}
    return {
        "inclusion": [c["text"] for c in criteria if c["kind"] == "inclusion"],
        "exclusion": [c["text"] for c in criteria if c["kind"] == "exclusion"],
        "date_range": scope.get("date_range") or case.get("date_range") or "未限定",
        "languages": scope.get("languages") or case.get("languages") or "未限定",
        "doc_types": scope.get("doc_types") or case.get("doc_types") or "未限定",
        "locator": f"{case_path.name}:scope" if isinstance(case.get("scope"), dict) else "task.md:1",
    }


# ---------------------------------------------------------------------------
# Query reconstruction (§8.2, §8.5)
# ---------------------------------------------------------------------------

_STOP = {"the", "a", "an", "of", "and", "or", "in", "for", "with", "to", "is", "are", "was",
         "at", "on", "by", "as", "that", "this", "these", "from", "how", "what", "whether",
         "effect", "efficacy", "quality", "risk", "bias", "study", "using", "use", "review",
         "如何", "是否", "与", "和", "在", "的", "研究", "评价", "评估", "文献", "影响"}


def _concept_blocks(question: str) -> list[str]:
    clean = re.sub(r"[?？。.!！;；,，、]", " ", question)
    tokens = [t for t in re.split(r"\s+", clean) if t.strip() and not re.match(r"^\d+$", t)]
    terms: list[str] = []
    for t in tokens:
        low = t.lower().strip("()[]{}:：/\\-–—")
        if low and low not in _STOP and not re.match(r"^(18|19|20)\d{2}$", low):
            terms.append(low)
    return terms[:4] or ["literature"]


def build_queries(case: dict[str, Any], question: dict[str, Any], query_logs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Use the input's query log when present; otherwise synthesize one.

    Returns (queries, used_synthetic)."""
    queries: list[dict[str, Any]] = []
    for i, q in enumerate(query_logs, 1):
        text = _first_str(q, ("query", "search_term", "searchTerm", "query_string", "q", "text"))
        if not text:
            continue
        qid = str(q.get("query_id") or q.get("id") or f"query_{i}")
        hits = q.get("hits")
        if isinstance(hits, list):
            hits = len(hits)
        elif isinstance(hits, dict):
            hits = hits.get("total") or hits.get("numFound")
        queries.append({
            "query_id": qid,
            "text": text[:300],
            "source": "input_query_log",
            "fields": q.get("fields") or ["title", "abstract"],
            "run_date": q.get("run_date") or q.get("date") or q.get("queried_at"),
            "hits": hits,
            "locator": f"{q.get('_file')}:{q.get('_line')}" if q.get("_file") else None,
        })
    if not queries:
        blocks = _concept_blocks(question.get("text", ""))
        text = " AND ".join(blocks[:2]) + " AND (quality OR bias OR design OR validity)" if len(blocks) >= 2 \
            else f"{blocks[0]}* AND (quality OR bias OR validity)"
        queries.append({
            "query_id": "local_synthetic_query",
            "text": text,
            "source": "local_synthetic",
            "fields": ["title", "abstract"],
            "run_date": None,
            "hits": None,
            "locator": None,
            "rule_id": "retrieve.local_synthetic.v1.3",
            "note": "本地合成检索式，未联网执行；用于把给定语料筛为候选集",
        })
        return queries, True
    return queries, False


# ---------------------------------------------------------------------------
# Candidate model (§8.3)
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _decision_for(probe: str, title: str, criteria: list[dict[str, Any]],
                  exclusion_rx: re.Pattern | None, record_type: str) -> tuple[str, list[str], str]:
    """Return (decision, matched_criterion_ids, reason)."""
    hay = _norm(probe)
    if exclusion_rx and exclusion_rx.search(hay):
        return "exclude", ["exclude_scope"], "命中排除判据（主题/年份/类型不符）"
    if record_type == "metadata_only" and not title.strip():
        return "unsure", ["criterion_relevance"], "只有题录且题名缺失，相关性无法判定"
    if len(hay) < 60:
        return "unsure", ["criterion_relevance"], "可用文本过短，相关性证据不足"
    return "include", ["criterion_relevance"], "题名/摘要与科研问题相关"


def _relevance_basis(question_text: str, title: str, record_text: str) -> tuple[list[str], str]:
    qwords = _concept_blocks(question_text)
    title_n = _norm(title)
    text_n = _norm(record_text[:3000])
    basis: list[str] = []
    hits = [w for w in qwords if w and w in title_n]
    if hits:
        basis.append(f"题名命中概念块 {len(hits)} 个（{', '.join(hits[:3])}）")
    else:
        text_hits = [w for w in qwords if w and w in text_n]
        if text_hits:
            basis.append(f"摘要/正文命中概念块 {len(text_hits)} 个（{', '.join(text_hits[:3])}）")
    if not basis:
        basis.append("未命中科研问题概念块")
    quote = title if title.strip() else (record_text[:160] if record_text.strip() else "")
    return basis, quote


def _exclusion_pattern(criteria: list[dict[str, Any]]) -> re.Pattern | None:
    needles: list[str] = []
    for c in criteria:
        if c["kind"] != "exclusion":
            continue
        for phrase in re.split(r"[;,，。]", c["text"]):
            phrase = phrase.strip().lower()
            phrase = re.sub(r"^(exclusion[:\s]*|exclude\s+[a-z]*\s+)", "", phrase)
            if 3 <= len(phrase) <= 90:
                needles.append(re.escape(phrase))
    if not needles:
        return None
    return re.compile("|".join(needles))


# ---------------------------------------------------------------------------
# Top-level build
# ---------------------------------------------------------------------------

def build_retrieval(
    case: dict[str, Any],
    case_path: Path,
    input_root: Path,
    task_text: str,
    existing_docs: list[Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Build (retrieval_block, notes, docs_to_build).

    notes carries sources/missing_metadata/access_limits/resolution/metadata_check
    for run.py to merge into 状态说明. docs_to_build tells run.py which records
    become Documents for appraisal (full_text / abstract_only only) and how.
    """
    question = _research_question(case, task_text, case_path)
    criteria, crit_warnings = _criteria_from(case, task_text)
    scope_block = _scope_block(case, task_text, case_path, criteria)
    exclusion_rx = _exclusion_pattern(criteria)

    query_logs: list[dict[str, Any]] = []
    reference_graph: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    missing_metadata: list[dict[str, Any]] = []
    access_limits: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    docs_to_build: list[dict[str, Any]] = []
    seq = 0

    def add_candidate(record: dict[str, Any], file: Path, line_no: int, record_type: str, record_idx: int) -> None:
        nonlocal seq
        seq += 1
        raw_title = _first_str(record, ("title", "article-title", "name"))
        title = raw_title or f"{file.stem}#{record_idx}"
        authors = _authors_of(record)
        year = _year_of(record)
        doi, pmid = _doi_pmid_of(record)
        fulltext = _fulltext_text(record)
        abstract = _first_str(record, ("abstract", "summary"))
        probe = fulltext or abstract or title
        decision, cids, reason = _decision_for(probe, title, criteria, exclusion_rx, record_type)
        basis, rel_quote = _relevance_basis(question["text"], title, probe)
        loc = f"{file.name}:{line_no}" if line_no else f"{file.name}:1"
        cand_id = f"cand_{seq}"

        if not (fulltext or abstract or raw_title):
            missing_metadata.append({"cand_id": cand_id, "fields": ["title", "abstract", "doi"], "why": "记录没有任何题录/文本字段"})
        elif record_type in ("metadata_only", "abstract_only") and not doi and not pmid:
            missing_metadata.append({
                "cand_id": cand_id,
                "fields": ["doi", "pmid"],
                "why": "记录缺少稳定的文献标识符（无 DOI/PMID）",
            })
        if not fulltext:
            access_limits.append({
                "cand_id": cand_id,
                "limit": "abstract_only" if abstract else "metadata_only",
                "effect": "该记录不能支撑方法级/结果级判断",
                "what_would_resolve": "获得全文文本层",
            })

        if record_type == "full_text":
            doc_id = record.get("doc_id") or file.name
        else:
            doc_id = record.get("doc_id") or f"{file.stem}#{record_idx}"

        candidates.append({
            "cand_id": cand_id,
            "doc_id": doc_id,
            "title": title[:240],
            "authors": authors,
            "year": year,
            "doi": doi,
            "pmid": pmid,
            "source": {"name": file.name, "file": file.name, "locator": loc},
            "record_type": record_type,
            "screening": {"decision": decision, "criteria": cids, "reason": reason,
                          "quote": (fulltext or abstract or title)[:200], "locator": loc},
            "relevance": {"basis": basis, "quote": rel_quote[:200], "locator": loc},
            "appraisal_ref": doc_id if record_type in ("full_text", "abstract_only") else None,
        })

        if record_type in ("full_text", "abstract_only") and not any(d["doc_id"] == doc_id for d in docs_to_build):
            docs_to_build.append({
                "doc_id": doc_id,
                "path": str(file) if file.is_file() and not fulltext else None,
                "text": fulltext or abstract,
                "record_type": record_type,
                "title": title,
                "authors": authors,
                "year": year,
                "doi": doi,
                "pmid": pmid,
                "locator": loc,
            })

    # --- 1. named files in case.json (explicit) ------------------------------
    named = case.get("files") or case.get("materials") or []
    if isinstance(named, str):
        named = [named]
    json_roots = [input_root, case_path.parent]

    def _resolve(raw: str) -> Path | None:
        p = Path(raw)
        if p.is_file():
            return p
        for root in json_roots:
            cand = (root / raw).resolve()
            if cand.is_file():
                return cand
        return None

    json_files: list[Path] = []
    for raw in named:
        p = _resolve(raw)
        if p and p.suffix.lower() == ".json":
            json_files.append(p)

    # --- 2. scan input for any other *.json (query logs / responses / graphs) -
    if not json_files:
        for p in sorted(input_root.rglob("*.json")):
            if p.name in ("case.json", "task.md"):
                continue
            json_files.append(p)

    for p in json_files:
        try:
            parsed = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            sources.append({"file": p.name, "kind": "other", "locator": f"{p.name}:1",
                            "why": f"JSON 解析失败：{type(exc).__name__}"})
            continue
        role = classify_json_role(p, parsed)
        records = _records_from(parsed)
        if role == "query_log":
            for i, rec in enumerate(records, 1):
                rec["_file"] = p.name
                rec["_line"] = i
                query_logs.append(rec)
                sources.append({"file": p.name, "kind": "query_log", "locator": f"{p.name}:{i}",
                                "why": "带 query/hits 字段的查询日志"})
        elif role == "reference_graph":
            reference_graph.append(parsed)
            for i, rec in enumerate(records, 1):
                sources.append({"file": p.name, "kind": "reference_graph", "locator": f"{p.name}:{i}",
                                "why": "保留的引用图/参考文献记录（只用于遗漏说明，不评价）"})
        elif role in ("full_text", "response"):
            for i, rec in enumerate(records, 1):
                if _record_has_fulltext(rec):
                    rec_type = "full_text"
                elif _first_str(rec, ("abstract", "summary")):
                    rec_type = "abstract_only"
                else:
                    rec_type = "metadata_only"
                add_candidate(rec, p, i, rec_type, i)
                sources.append({"file": p.name, "kind": role, "locator": f"{p.name}:{i}",
                                "why": "Crossref/EuropePMC 风格元数据或全文记录"})
        elif not records and parsed:
            sources.append({"file": p.name, "kind": "other", "locator": f"{p.name}:1",
                            "why": "JSON 无识别字段"})

    # --- 3. full text files (PDF/MD/TXT/HTML/XML) ------------------------------
    for p in sorted(input_root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in _TEXT_FILES:
            continue
        if p.name in _NON_DOC_NAMES or p.suffix.lower() == ".json":
            continue
        if any(c["source"]["file"] == p.name for c in candidates):
            continue
        seq += 1
        doc_id = p.name
        title = p.stem[:240]
        candidates.append({
            "cand_id": f"cand_{seq}",
            "doc_id": doc_id,
            "title": title,
            "authors": [], "year": "", "doi": "", "pmid": "",
            "source": {"name": p.name, "file": p.name, "locator": f"{p.name}:1"},
            "record_type": "full_text",
            "screening": {"decision": "include", "criteria": ["criterion_relevance"],
                          "reason": "本地全文文献，可按全文评价", "quote": title[:200], "locator": f"{p.name}:1"},
            "relevance": {"basis": _relevance_basis(question["text"], title, title)[0],
                          "quote": title[:200], "locator": f"{p.name}:1"},
            "appraisal_ref": doc_id,
        })
        docs_to_build.append({
            "doc_id": doc_id, "path": str(p), "text": None, "record_type": "full_text",
            "title": title, "authors": [], "year": "", "doi": "", "pmid": "", "locator": f"{p.name}:1",
        })
        sources.append({"file": p.name, "kind": "full_text", "locator": f"{p.name}:1",
                        "why": "本地全文文件（PDF/MD/TXT/XML）"})

    queries, used_synthetic = build_queries(case, question, query_logs)

    # --- iterations (§8.5) -----------------------------------------------------
    iterations: list[dict[str, Any]] = []
    if query_logs:
        for i, q in enumerate(query_logs, 1):
            iterations.append({
                "iter": i,
                "action": "使用输入查询日志中的检索式",
                "query_id": q.get("query_id") or q.get("id") or f"query_{i}",
                "before_hits": len(q["hits"]) if isinstance(q.get("hits"), list) else q.get("hits"),
                "after_hits": None,
                "why": "保留输入来源的检索式与命中数，未重新执行",
                "locator": f"{q.get('_file')}:{q.get('_line')}" if q.get("_file") else None,
            })
    else:
        iterations.append({
            "iter": 1,
            "action": "合成检索式 → 本地候选集",
            "query_id": "local_synthetic_query",
            "before_hits": None,
            "after_hits": len(candidates),
            "why": "输入没有查询日志，按科研问题概念块在本地语料上筛出候选集；未联网",
            "locator": None,
        })
    # --- gap notes (§8.5) -----------------------------------------------------
    gap_notes: list[dict[str, Any]] = []
    if not candidates:
        gap_notes.append({
            "kind": "no_result",
            "target": "全部查询",
            "why": "本地语料中没有任何与科研问题相关的候选",
            "what_would_resolve": "补充全文文献或扩大检索范围",
        })
    unsure = [c for c in candidates if c["screening"]["decision"] == "unsure"]
    if unsure:
        gap_notes.append({
            "kind": "metadata_missing",
            "target": "、".join(c["cand_id"] for c in unsure[:3]),
            "why": "题录信息不足或可用文本过短，相关性无法定案",
            "what_would_resolve": "获得完整题录或全文摘要",
        })
    if reference_graph:
        refs: list[str] = []
        for g in reference_graph:
            for key in ("cited", "references", "refs", "nodes"):
                v = g.get(key)
                if isinstance(v, list):
                    for item in v:
                        if isinstance(item, str) and len(item) > 3:
                            refs.append(item)
                        elif isinstance(item, dict):
                            for k2 in ("doi", "pmid", "title", "id", "ref"):
                                val = item.get(k2)
                                if isinstance(val, str) and val.strip():
                                    refs.append(val)
                                    break
            for edge in g.get("edges") or []:
                if isinstance(edge, dict):
                    for key in ("from", "to", "source", "target"):
                        val = edge.get(key)
                        if isinstance(val, str) and len(val) > 3:
                            refs.append(val)
        refs = sorted(set(refs))
        if refs:
            gap_notes.append({
                "kind": "unreachable",
                "target": f"引用图内的 {len(refs)} 条被引条目",
                "why": "引用图记录了被引文献，但本地没有这些文献的全文（前列：" + "、".join(refs[:3]) + "）",
                "what_would_resolve": "获取被引文献的全文或摘要",
            })
    if any(c["record_type"] == "metadata_only" for c in candidates):
        gap_notes.append({
            "kind": "access_limited",
            "target": "metadata_only 候选",
            "why": "只有题录，没有方法或结果文本层",
            "what_would_resolve": "获取全文",
        })
    if any(c["record_type"] == "abstract_only" for c in candidates):
        gap_notes.append({
            "kind": "access_limited",
            "target": "abstract_only 候选",
            "why": "只有摘要，不能给出决定性等级",
            "what_would_resolve": "获取方法/结果全文",
        })
    if len(candidates) != len({c["doc_id"] for c in candidates}):
        gap_notes.append({
            "kind": "duplicate",
            "target": "候选中的重复 doc_id",
            "why": "同一文献出现在多个来源文件（如题录+全文）",
            "what_would_resolve": "按 doc_id 合并候选",
        })
    if used_synthetic and not query_logs and not any(
        g["kind"] in ("off_scope", "metadata_missing", "no_result") for g in gap_notes
    ):
        gap_notes.append({
            "kind": "off_scope",
            "target": "无查询日志的语料筛选",
            "why": "输入只有全文、没有查询日志/题录/响应记录：检索降级为本地语料筛选，"
                   "没有可独立纳入或排除的题录层；这里明确不做联网检索",
            "what_would_resolve": "提供查询日志或题录/响应记录，才能做真正的检索-筛选迭代",
        })

    # --- metadata cross-checks (§9): claimed (case.json) vs response -------------
    metadata_check: list[dict[str, Any]] = []
    claims = case.get("metadata") or case.get("claimed") or case.get("expected")
    if isinstance(claims, list) and claims:
        for cidx, claim in enumerate(claims, 1):
            if not isinstance(claim, dict):
                continue
            c_title = _first_str(claim, ("title",))
            c_doi, c_pmid = _doi_pmid_of(claim)
            c_year = _year_of(claim)
            # find the response record this claim refers to
            resp = None
            for cand in candidates:
                if c_doi and c_doi.lower() == cand["doi"].lower():
                    resp = cand
                    break
                if c_pmid and c_pmid == cand["pmid"]:
                    resp = cand
                    break
                if c_title and c_title.lower() == cand["title"].lower():
                    resp = cand
                    break
            if resp is None:
                continue
            for field, claimed_val, resp_val in (
                ("title", c_title, resp["title"]),
                ("year", c_year, resp["year"]),
                ("doi", c_doi, resp["doi"]),
            ):
                if not claimed_val:
                    continue
                if resp_val and _norm(str(claimed_val)) == _norm(str(resp_val)):
                    verdict, action = "match", "声明与响应一致"
                elif resp_val:
                    verdict, action = "mismatch", "以响应为准；冲突已写入状态说明.conflicts"
                else:
                    verdict, action = "not_available", "响应未提供该字段"
                metadata_check.append({
                    "cand_id": resp["cand_id"],
                    "field": field,
                    "claimed": str(claimed_val),
                    "checked_against": {"source": resp["source"]["name"],
                                        "file": resp["source"]["file"],
                                        "locator": resp["source"]["locator"]},
                    "verdict": verdict,
                    "action": action,
                })
    if not metadata_check:
        # no claimed list: verify self-consistency of candidates' own fields
        for cand in candidates:
            if cand["doi"] and "10." in cand["doi"].lower() and not re.match(r"^10\.\d{4,9}/", cand["doi"]):
                metadata_check.append({
                    "cand_id": cand["cand_id"], "field": "doi", "claimed": cand["doi"],
                    "checked_against": {"source": cand["source"]["name"], "file": cand["source"]["file"],
                                        "locator": cand["source"]["locator"]},
                    "verdict": "mismatch", "action": "DOI 格式存疑，保留待人工",
                })

    # --- ranking (§8.4) ---------------------------------------------------------
    criterion_order = [
        {"step": 1, "name": "与科研问题的直接性", "rule_id": "rank.directness.v1.3",
         "basis": "题名/摘要命中概念块数（relevance.basis 计数），多者优先"},
        {"step": 2, "name": "证据等级", "rule_id": "rank.evidence_level.v1.3",
         "basis": "full_text > abstract_only > metadata_only"},
        {"step": 3, "name": "发表年份", "rule_id": "rank.year.v1.3",
         "basis": "新者优先；无年份者最后"},
        {"step": 4, "name": "来源可核验性", "rule_id": "rank.verifiability.v1.3",
         "basis": "有 DOI/PMID 元数据者优先"},
    ]

    def _rank_key(c: dict[str, Any]) -> tuple:
        hits = len([b for b in c["relevance"]["basis"] if "命中" in b])
        ev = {"full_text": 0, "abstract_only": 1, "metadata_only": 2}.get(c["record_type"], 3)
        yr = int(c["year"]) if c["year"].isdigit() and 1900 <= int(c["year"]) <= 2100 else 0
        ver = 0 if (c["doi"] or c["pmid"]) else 1
        return (-hits, ev, -yr, ver)

    ordered = sorted(candidates, key=_rank_key) if candidates else []

    counts = {
        "queries": len(queries),
        "candidates": len(candidates),
        "included": len([c for c in candidates if c["screening"]["decision"] == "include"]),
        "excluded": len([c for c in candidates if c["screening"]["decision"] == "exclude"]),
        "unsure": len([c for c in candidates if c["screening"]["decision"] == "unsure"]),
        "full_text": len([c for c in candidates if c["record_type"] == "full_text"]),
        "abstract_only": len([c for c in candidates if c["record_type"] == "abstract_only"]),
        "metadata_only": len([c for c in candidates if c["record_type"] == "metadata_only"]),
        "gaps": len(gap_notes),
    }

    retrieval = {
        "research_question": question,
        "scope": scope_block,
        "queries": queries,
        "candidates": candidates,
        "ranking_or_filter": {
            "criterion_order": criterion_order,
            "order": [c["cand_id"] for c in ordered],
            "rationale": "①与科研问题的直接性（题名/摘要命中概念块数）②证据等级（全文>摘要>题录）"
                         "③发表年份（新者优先）④来源可核验性（有DOI/PMID优先）。"
                         "本顺序保证评价主文本排前，供人工复核优先打开。",
            "rule_id": "rank.composite.v1.3",
        },
        "iterations": iterations,
        "gap_notes": gap_notes,
        "counts": counts,
        "note": "本地语料检索：没有联网查询，没有发明任何文献；每条候选都有来源文件与定位。",
    }

    notes = {
        "sources": sources,
        "missing_metadata": missing_metadata,
        "access_limits": access_limits,
        "resolution_summary": {
            "included": counts["included"],
            "excluded": counts["excluded"],
            "unsure": counts["unsure"],
            "appraised": counts["full_text"] + counts["abstract_only"],
            "not_appraised": counts["metadata_only"],
        },
        "metadata_check": metadata_check,
        "criteria_warnings": crit_warnings,
        "reference_graph_count": len(reference_graph),
        "used_synthetic_query": used_synthetic and not query_logs,
    }
    return retrieval, notes, docs_to_build