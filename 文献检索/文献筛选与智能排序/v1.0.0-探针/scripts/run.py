#!/usr/bin/env python3
"""Screen and rank local candidate literature; write /app/output/result.json.

Five duties, one command: classify inputs, bounded mechanical repair,
delivery verification, contract prefill, write the result. No live search,
no invented papers, no direction-specific checkers.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
RECORD_LIST_KEYS = (
    "candidates",
    "candidate_set",
    "records",
    "papers",
    "articles",
    "items",
    "documents",
    "search_results",
    "screening_set",
    "hits",
    "候选",
    "候选文献",
    "文献",
    "检索结果",
)
ANSWER_KEYS = {
    "gold_label",
    "gold_decision",
    "expected_decision",
    "expected_rank",
    "official_rank",
    "whiteboard",
    "answer",
    "gold",
}
STOP = {
    "a", "an", "the", "and", "or", "of", "in", "on", "for", "to", "with",
    "from", "by", "at", "as", "is", "are", "was", "were", "be", "been",
    "this", "that", "these", "those", "into", "about", "over", "under",
    "than", "then", "its", "their", "his", "her", "our", "your", "vs",
    "via", "using", "used", "use", "study", "studies", "paper", "article",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def norm_doi(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text)
    text = re.sub(r"^doi:\s*", "", text)
    return text.strip()


def title_key(value: Any) -> str:
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", str(value or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> set[str]:
    parts = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?|[\u4e00-\u9fff]+", (text or "").lower())
    out = {p for p in parts if p not in STOP and len(p) > 1}
    return out


def locator(path: Path, line: int | None = None) -> str:
    if line is None:
        return str(path)
    return f"{path}:{line}"


def looks_like_path(s: str) -> bool:
    if not s or len(s) > 512 or "\n" in s:
        return False
    lower = s.lower()
    if lower.endswith((".json", ".jsonl", ".md", ".txt", ".csv", ".tsv", ".pdf", ".xml", ".html")):
        return True
    return "/" in s or s.startswith("./")


def iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)


def resolve(raw: str, roots: list[Path]) -> Path | None:
    cand = Path(raw)
    if cand.is_absolute() and cand.is_file():
        return cand.resolve()
    for root in roots:
        found = (root / raw).resolve()
        if found.is_file():
            return found
    return None


def year_of(rec: dict[str, Any]) -> int | None:
    for key in ("year", "publication_year", "pub_year", "published_year", "date"):
        raw = rec.get(key)
        if raw is None or raw == "":
            continue
        match = re.search(r"(19|20)\d{2}", str(raw))
        if match:
            return int(match.group(0))
    return None


def parse_year_window(scope: Any) -> tuple[int | None, int | None]:
    if not scope:
        return None, None
    blob = scope if isinstance(scope, str) else json.dumps(scope, ensure_ascii=False)
    years = [int(y) for y in re.findall(r"(?:19|20)\d{2}", blob)]
    if not years:
        return None, None
    return min(years), max(years)


def first_author_key(rec: dict[str, Any]) -> str:
    authors = rec.get("authors") or rec.get("author") or rec.get("first_author") or ""
    if isinstance(authors, list):
        first = authors[0] if authors else ""
        if isinstance(first, dict):
            first = first.get("name") or first.get("family") or ""
        authors = first
    text = str(authors).split(",")[0].split(";")[0]
    return title_key(text)


def record_id(rec: dict[str, Any], index: int) -> str:
    for key in ("id", "record_id", "uid", "local_id", "paper_id", "citation_id"):
        val = rec.get(key)
        if val not in (None, ""):
            return str(val)
    doi = norm_doi(rec.get("doi") or rec.get("DOI"))
    if doi:
        return doi
    title = title_key(rec.get("title") or rec.get("名称") or "")
    return title or f"record-{index}"


def strip_answers(rec: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in rec.items() if k not in ANSWER_KEYS}


def is_labelled_fixture(rec: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    blob = json.dumps(rec, ensure_ascii=False).lower()
    mapping = {
        "synthetic_duplicate": "synthetic_duplicate",
        "synthetic duplicate": "synthetic_duplicate",
        "duplicate_export": "synthetic_duplicate",
        "conflicting_opinion": "conflicting_opinion",
        "conflicting opinions": "conflicting_opinion",
        "conflict_opinions": "conflicting_opinion",
        "input_fixture": "input_fixture",
        "input fixture": "input_fixture",
    }
    for needle, flag in mapping.items():
        if needle in blob and flag not in flags:
            flags.append(flag)
    if rec.get("is_fixture") or rec.get("fixture"):
        if "input_fixture" not in flags:
            flags.append("input_fixture")
    return flags


def conflicting_opinions(rec: dict[str, Any]) -> list[Any]:
    for key in ("opinions", "conflicting_opinions", "conflict_opinions", "reviewer_opinions", "标注分歧"):
        val = rec.get(key)
        if isinstance(val, list) and len(val) >= 2:
            return val
        if isinstance(val, dict) and len(val) >= 2:
            return [{"reviewer": k, "opinion": v} for k, v in val.items()]
    return []


def empty_content() -> dict[str, Any]:
    return {
        "检索结果": {
            "candidates": [],
            "ranked": [],
            "clusters": [],
            "counts": {"total": 0, "unique": 0, "keep": 0, "pending": 0, "exclude": 0},
        },
        "证据记录": {"criteria": {}, "rules": "", "decisions": []},
        "状态说明": {
            "empty_results": True,
            "conflicts": [],
            "missing_metadata": [],
            "permission_or_interface": [],
            "completed": [],
            "not_completed": [],
        },
    }


def discover_json_files(case: dict[str, Any], case_path: Path, input_root: Path) -> list[Path]:
    roots = [input_root, case_path.parent, Path.cwd()]
    found: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path | None) -> None:
        if path is None or not path.is_file():
            return
        path = path.resolve()
        if path in seen or path.name in {"case.json", "task.md"}:
            return
        seen.add(path)
        found.append(path)

    for raw in iter_strings(case):
        if looks_like_path(raw):
            add(resolve(raw, roots))
    if not found:
        for pattern in ("*.json", "*.jsonl"):
            for path in sorted(input_root.rglob(pattern)):
                if path.name == "case.json":
                    continue
                add(path)
    return found


def locate_record_line(lines: list[str], rec: dict[str, Any]) -> int | None:
    # Prefer a unique id so duplicate titles/DOIs do not inherit an earlier row's line.
    for key in ("id", "record_id", "uid", "local_id", "paper_id"):
        val = rec.get(key)
        if val not in (None, ""):
            needle = str(val)
            for i, line in enumerate(lines, start=1):
                if needle in line:
                    return i
            break
    for key in ("doi", "title", "名称"):
        val = rec.get(key) or rec.get(key.upper() if key != "名称" else key)
        if val in (None, ""):
            continue
        needle = str(val)
        for i, line in enumerate(lines, start=1):
            if needle in line:
                return i
    return None


def records_from_obj(obj: Any, source: Path, line_hint: int | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict) and (item.get("title") or item.get("doi") or item.get("name") or item.get("名称")):
                rec = strip_answers(item)
                rec["_source_path"] = str(source)
                rec["_source_line"] = line_hint
                out.append(rec)
        return out
    if isinstance(obj, dict):
        for key in RECORD_LIST_KEYS:
            if key in obj:
                out.extend(records_from_obj(obj[key], source, line_hint))
                if out:
                    return out
        if obj.get("title") or obj.get("doi") or obj.get("名称"):
            rec = strip_answers(obj)
            rec["_source_path"] = str(source)
            rec["_source_line"] = line_hint
            out.append(rec)
    return out


def load_records(files: list[Path], case: dict[str, Any], case_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    for path in files:
        try:
            text = read_text(path)
        except OSError as exc:
            sources.append({"path": str(path), "error": str(exc)})
            continue
        if path.suffix.lower() == ".jsonl":
            for i, line in enumerate(text.splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                recs = records_from_obj(obj, path, i)
                records.extend(recs)
            sources.append({"path": str(path), "locator": locator(path, 1), "kind": "jsonl"})
            continue
        if path.suffix.lower() != ".json":
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            sources.append({"path": str(path), "error": f"invalid json: {exc}"})
            continue
        recs = records_from_obj(obj, path, 1)
        lines = text.splitlines()
        for rec in recs:
            rec["_source_line"] = locate_record_line(lines, rec) or rec.get("_source_line") or 1
        records.extend(recs)
        sources.append({"path": str(path), "locator": locator(path, 1), "n": len(recs)})

    # Also accept records embedded in case.json
    embedded = records_from_obj(case, case_path, 1)
    if embedded and not records:
        for rec in embedded:
            rec["_source_path"] = str(case_path)
        records.extend(embedded)
        sources.append({"path": str(case_path), "locator": locator(case_path, 1), "n": len(embedded), "note": "embedded in case.json"})
    return records, sources


def criteria_from(case: dict[str, Any], task_text: str) -> dict[str, Any]:
    question = (
        case.get("research_question")
        or case.get("question")
        or case.get("研究问题")
        or ""
    )
    scope = case.get("retrieval_scope") or case.get("scope") or case.get("检索范围") or {}
    inclusion = case.get("inclusion") or case.get("inclusion_criteria") or case.get("纳排") or case.get("纳入") or []
    exclusion = case.get("exclusion") or case.get("exclusion_criteria") or case.get("排除") or []
    queries = case.get("queries") or case.get("query") or []
    if isinstance(inclusion, str):
        inclusion = [inclusion]
    if isinstance(exclusion, str):
        exclusion = [exclusion]
    if isinstance(queries, str):
        queries = [queries]
    # Pull a short question line from task.md if case is empty.
    if not question and task_text:
        for line in task_text.splitlines():
            s = re.sub(r"^#+\s*", "", line).strip()
            if s:
                question = s
                break
    inc_text = " ".join(str(x) for x in inclusion)
    exc_text = " ".join(str(x) for x in exclusion)
    q_tokens = tokens(str(question) + " " + json.dumps(scope, ensure_ascii=False) + " " + inc_text)
    e_tokens = tokens(exc_text)
    y0, y1 = parse_year_window(scope) if scope else (None, None)
    if y0 is None and y1 is None:
        y0, y1 = parse_year_window(str(question) + " " + task_text)
    return {
        "research_question": question,
        "retrieval_scope": scope,
        "inclusion": inclusion,
        "exclusion": exclusion,
        "queries": queries,
        "question_tokens": sorted(q_tokens),
        "exclusion_tokens": sorted(e_tokens),
        "year_from": y0,
        "year_to": y1,
    }


def text_of(rec: dict[str, Any], *keys: str) -> str:
    parts: list[str] = []
    for key in keys:
        val = rec.get(key)
        if val is None or val == "":
            continue
        if isinstance(val, list):
            parts.extend(str(x) for x in val)
        else:
            parts.append(str(val))
    return " ".join(parts)


def score_record(rec: dict[str, Any], criteria: dict[str, Any]) -> dict[str, Any]:
    title = text_of(rec, "title", "名称", "article_title")
    abstract = text_of(rec, "abstract", "summary", "摘要")
    extra = text_of(rec, "keywords", "mesh", "topics", "subject")
    title_toks = tokens(title)
    abs_toks = tokens(abstract)
    extra_toks = tokens(extra)
    q = set(criteria["question_tokens"])
    e = set(criteria["exclusion_tokens"])
    blob = (title + " " + abstract + " " + extra).lower()
    title_hits = sorted(q & title_toks)
    abs_hits = sorted(q & abs_toks)
    extra_hits = sorted(q & extra_toks)
    excl_hits = sorted(e & (title_toks | abs_toks | extra_toks))
    excl_phrases = []
    for phrase in criteria.get("exclusion") or []:
        p = str(phrase).strip().lower()
        if p and p in blob and p not in excl_phrases:
            excl_phrases.append(p)
    score = 3 * len(title_hits) + len(abs_hits) + 2 * len(extra_hits) - 4 * (len(excl_hits) + len(excl_phrases))
    year = year_of(rec)
    y0, y1 = criteria.get("year_from"), criteria.get("year_to")
    year_out = False
    if year is not None and y0 is not None and y1 is not None and not (y0 <= year <= y1):
        year_out = True
        score -= 3
    return {
        "score": score,
        "title_hits": title_hits,
        "abstract_hits": abs_hits,
        "keyword_hits": extra_hits,
        "exclusion_hits": excl_hits,
        "exclusion_phrases": excl_phrases,
        "year": year,
        "year_out_of_window": year_out,
        "has_abstract": bool(abstract.strip()),
        "has_title": bool(title.strip()),
        "has_year": year is not None,
    }


def decide(rec: dict[str, Any], scored: dict[str, Any], conflicts: list[Any], flags: list[str]) -> tuple[str, str]:
    """Return (decision, reason). Decisions: keep, pending, exclude."""
    if conflicts or "conflicting_opinion" in flags:
        return "pending", "input carries conflicting opinions or a labelled conflict fixture; left pending for human review, not resolved as a fabricated review"
    if not scored["has_title"] and not scored["has_abstract"]:
        return "pending", "title and abstract are both missing"
    if scored["exclusion_hits"] or scored.get("exclusion_phrases"):
        hits = list(scored["exclusion_hits"]) + list(scored.get("exclusion_phrases") or [])
        return "exclude", "stated exclusion criteria matched the record: " + ", ".join(hits[:8])
    if scored["year_out_of_window"]:
        return "exclude", "publication year is outside the stated window"
    if not scored["has_abstract"]:
        return "pending", "abstract is missing; title overlap alone is not treated as sufficient evidence"
    if scored["score"] >= 5:
        return "keep", "question-term overlap in title/abstract supports inclusion"
    if scored["score"] <= 0:
        return "exclude", "little or no overlap with the research question or inclusion terms"
    return "pending", "borderline term overlap or incomplete metadata; not forced into keep or exclude"


def cluster_key(rec: dict[str, Any]) -> str:
    doi = norm_doi(rec.get("doi") or rec.get("DOI"))
    if doi:
        return "doi:" + doi
    tk = title_key(rec.get("title") or rec.get("名称") or "")
    ak = first_author_key(rec)
    year = year_of(rec)
    if tk and ak and year:
        return f"tay:{tk}|{ak}|{year}"
    if tk and year:
        return f"ty:{tk}|{year}"
    return "singleton:" + record_id(rec, 0)


def prefer_published(recs: list[dict[str, Any]]) -> str:
    def typ(rec: dict[str, Any]) -> str:
        return str(rec.get("document_type") or rec.get("type") or rec.get("venue_type") or rec.get("source_type") or "").lower()
    for rec in recs:
        t = typ(rec)
        if "preprint" in t or "arxiv" in t or "biorxiv" in t or "medrxiv" in t:
            continue
        if rec.get("is_preprint") is True:
            continue
        return rec["_id"]
    return recs[0]["_id"]


def build_payload(
    case_id: str,
    case: dict[str, Any],
    task_path: Path | None,
    records: list[dict[str, Any]],
    file_sources: list[dict[str, Any]],
    change_records: list[dict[str, Any]],
    limits: list[str],
    uncertainty: list[dict[str, Any]],
    status_base: str,
    reason_base: str,
    missing_inputs: list[str],
) -> dict[str, Any]:
    task_text = read_text(task_path) if task_path and task_path.is_file() else ""
    criteria = criteria_from(case, task_text)
    content = empty_content()

    prepared: list[dict[str, Any]] = []
    for i, raw in enumerate(records, start=1):
        rec = dict(raw)
        rec["_id"] = record_id(rec, i)
        rec["_index"] = i
        rec["_flags"] = is_labelled_fixture(rec)
        rec["_conflicts"] = conflicting_opinions(rec)
        rec["_scored"] = score_record(rec, criteria)
        rec["_key"] = cluster_key(rec)
        if rec["_flags"]:
            change_records.append(
                {
                    "action": "noted_input_fixture",
                    "record_id": rec["_id"],
                    "flags": rec["_flags"],
                    "locator": locator(Path(rec["_source_path"]), rec.get("_source_line")),
                    "note": "labelled fixture is treated as input, not as a gold answer",
                }
            )
        prepared.append(rec)

    groups: dict[str, list[dict[str, Any]]] = {}
    for rec in prepared:
        key = rec["_key"]
        if key.startswith("singleton:"):
            groups[f"singleton:{rec['_id']}"] = [rec]
        else:
            groups.setdefault(key, []).append(rec)

    clusters = []
    for key, members in groups.items():
        ids = [m["_id"] for m in members]
        representative = prefer_published(members) if len(members) > 1 else members[0]["_id"]
        if len(members) > 1:
            change_records.append(
                {
                    "action": "clustered_duplicates",
                    "cluster_key": key,
                    "members": ids,
                    "representative": representative,
                    "locator": locator(Path(members[0]["_source_path"]), members[0].get("_source_line")),
                }
            )
        clusters.append(
            {
                "cluster_key": key,
                "members": ids,
                "representative": representative,
                "size": len(members),
            }
        )
    cluster_rep = {c["cluster_key"]: c["representative"] for c in clusters}

    candidates_out = []
    decisions = []
    missing_meta = []
    conflicts_out = []
    for rec in prepared:
        scored = rec["_scored"]
        decision, why = decide(rec, scored, rec["_conflicts"], rec["_flags"])
        rec["_decision"] = decision
        rec["_reason"] = why
        ev = []
        src = Path(rec["_source_path"])
        line = rec.get("_source_line")
        title = text_of(rec, "title", "名称", "article_title")
        if title:
            ev.append({"locator": locator(src, line), "field": "title", "quote": title[:240]})
        if scored["title_hits"] or scored["abstract_hits"]:
            ev.append(
                {
                    "locator": locator(src, line),
                    "field": "term_overlap",
                    "quote": "title_hits=" + ",".join(scored["title_hits"][:8]) + "; abstract_hits=" + ",".join(scored["abstract_hits"][:8]),
                }
            )
        if rec["_conflicts"]:
            conflicts_out.append({"record_id": rec["_id"], "opinions": rec["_conflicts"], "locator": locator(src, line)})
        if not scored["has_abstract"] or not scored["has_year"] or not scored["has_title"]:
            missing_meta.append(
                {
                    "record_id": rec["_id"],
                    "missing": [n for n, ok in (("title", scored["has_title"]), ("abstract", scored["has_abstract"]), ("year", scored["has_year"])) if not ok],
                    "locator": locator(src, line),
                }
            )
        item = {
            "id": rec["_id"],
            "title": title,
            "authors": rec.get("authors") or rec.get("author") or [],
            "year": scored["year"],
            "doi": rec.get("doi") or rec.get("DOI") or "",
            "pmid": rec.get("pmid") or rec.get("PMID") or "",
            "venue": rec.get("venue") or rec.get("journal") or rec.get("source") or "",
            "document_type": rec.get("document_type") or rec.get("type") or "",
            "decision": decision,
            "relevance_score": scored["score"],
            "cluster": rec["_key"],
            "cluster_representative": cluster_rep.get(rec["_key"] if not rec["_key"].startswith("singleton:") else f"singleton:{rec['_id']}", rec["_id"]),
            "source": {"path": str(src), "locator": locator(src, line)},
            "flags": rec["_flags"],
        }
        candidates_out.append(item)
        decisions.append(
            {
                "id": rec["_id"],
                "decision": decision,
                "reason": why,
                "score": scored["score"],
                "title_hits": scored["title_hits"],
                "abstract_hits": scored["abstract_hits"],
                "exclusion_hits": scored["exclusion_hits"],
                "exclusion_phrases": scored.get("exclusion_phrases") or [],
                "year_out_of_window": scored["year_out_of_window"],
                "evidence": ev,
            }
        )

    rank_order = sorted(
        candidates_out,
        key=lambda c: ({"keep": 0, "pending": 1, "exclude": 2}[c["decision"]], -c["relevance_score"], c["id"]),
    )
    for i, item in enumerate(rank_order, start=1):
        item["rank"] = i
    id_to_rank = {c["id"]: c["rank"] for c in rank_order}
    for item in candidates_out:
        item["rank"] = id_to_rank[item["id"]]

    counts = {
        "total": len(candidates_out),
        "unique": len(clusters),
        "keep": sum(1 for c in candidates_out if c["decision"] == "keep"),
        "pending": sum(1 for c in candidates_out if c["decision"] == "pending"),
        "exclude": sum(1 for c in candidates_out if c["decision"] == "exclude"),
    }
    content["检索结果"] = {
        "research_question": criteria["research_question"],
        "retrieval_scope": criteria["retrieval_scope"],
        "candidates": candidates_out,
        "ranked": [c["id"] for c in rank_order],
        "clusters": clusters,
        "counts": counts,
    }
    content["证据记录"] = {
        "criteria": {
            "research_question": criteria["research_question"],
            "inclusion": criteria["inclusion"],
            "exclusion": criteria["exclusion"],
            "queries": criteria["queries"],
            "year_from": criteria["year_from"],
            "year_to": criteria["year_to"],
            "question_tokens": criteria["question_tokens"],
        },
        "rules": "All local records are screened. Score = 3*title term hits + abstract hits + 2*keyword hits - 2*exclusion hits, with a year-window penalty. keep if score>=5 with an abstract or strong title; exclude if residual score<=0; otherwise pending. Conflicting input opinions and missing abstracts stay pending. Duplicate DOI or title+author+year clusters are recorded; labelled fixtures are input, not answers.",
        "decisions": decisions,
    }
    completed = ["all-record screening of local candidates", "duplicate clustering", "ranked list with per-item reasons"]
    not_completed = list(missing_inputs)
    if not records:
        not_completed.append("no local candidate records were found; no papers were invented")
    content["状态说明"] = {
        "empty_results": len(candidates_out) == 0,
        "conflicts": conflicts_out,
        "missing_metadata": missing_meta,
        "permission_or_interface": [s for s in file_sources if s.get("error")],
        "completed": completed if records else [],
        "not_completed": not_completed,
    }

    # Delivery verification
    problems: list[str] = []
    if records and counts["keep"] + counts["pending"] + counts["exclude"] != counts["total"]:
        problems.append("decision counts do not sum to the candidate total")
    if records and len({c["id"] for c in candidates_out}) != counts["total"]:
        # still screen all rows even if ids collide; record it
        problems.append("candidate ids are not unique; every input row was still screened")
    if records and any("rank" not in c for c in candidates_out):
        problems.append("a screened record is missing a rank")
    if problems:
        limits.extend(problems)

    status = status_base
    reason = reason_base
    if status != "refused":
        if not records or problems or missing_inputs or conflicts_out or missing_meta:
            status = "partial"
        else:
            status = "success"
        if not records:
            reason = "local inputs were read but no candidate records were found; nothing was invented"
        elif problems:
            reason = "screening finished with verification issues: " + "; ".join(problems)
        elif missing_meta or conflicts_out:
            reason = "all local records were screened; some items are pending because of missing metadata or input conflicts"
        else:
            reason = "all local records were screened and ranked from files present on disk"

    known = dict(content)
    raw_contract = case.get("output_contract") if isinstance(case, dict) else None
    contract_keys = list(CONTENT_FIELDS)
    if isinstance(raw_contract, dict):
        if isinstance(raw_contract.get("fields"), list):
            for key in raw_contract["fields"]:
                if isinstance(key, str) and key not in contract_keys and key != "case_id":
                    contract_keys.append(key)
        for key in raw_contract:
            if key in {"fields", "case_id"}:
                continue
            if key not in contract_keys:
                contract_keys.append(key)
    elif isinstance(raw_contract, list):
        for key in raw_contract:
            if isinstance(key, str) and key not in contract_keys and key != "case_id":
                contract_keys.append(key)

    # English aliases if the case asked for them
    aliases = {
        "retrieval_results": "检索结果",
        "search_results": "检索结果",
        "evidence_records": "证据记录",
        "evidence": "证据记录",
        "status_notes": "状态说明",
        "status_note": "状态说明",
    }
    output_contract: dict[str, Any] = {}
    for key in contract_keys:
        if key in known:
            output_contract[key] = known[key]
            continue
        alias = aliases.get(key)
        if alias and alias in known:
            output_contract[key] = known[alias]
            continue
        existing = raw_contract.get(key) if isinstance(raw_contract, dict) else None
        if existing not in (None, "", [], {}):
            output_contract[key] = existing
            uncertainty.append(
                {
                    "item": key,
                    "code": "copied_from_case_draft",
                    "reason": "value came from case.json output_contract and is marked draft; it was not independently computed",
                    "draft": True,
                }
            )
        else:
            output_contract[key] = {
                "draft": True,
                "value": None,
                "reason": "output_contract named this field; no locatable local value was computed. Not filled with invented data.",
            }
            uncertainty.append(
                {
                    "item": key,
                    "code": "unmapped_contract_field",
                    "reason": "output_contract named this field; no derived value",
                    "draft": True,
                }
            )

    if not criteria["research_question"]:
        uncertainty.append({"item": "research_question", "code": "missing_question", "reason": "no research question was found in case.json or task.md", "draft": True})
        limits.append("research question was not stated; term overlap used whatever text was present")

    sources = []
    if task_path and task_path.is_file():
        sources.append({"path": str(task_path), "locator": locator(task_path, 1), "role": "task"})
    sources.extend(file_sources)

    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": "complete" if status == "success" else ("refused" if status == "refused" else "partial"),
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits
        + [
            "Finite local snapshot only; no live database search, global recall, or fabricated human review.",
            "Labelled synthetic duplicates and conflicting opinions are treated as input fixtures, not expected answers.",
        ],
        "output_contract": output_contract,
    }
    for key, value in output_contract.items():
        payload.setdefault(key, value)
    return payload


def run(input_root: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() != ".json":
        output = output / "result.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    case_path = input_root / "case.json"
    task_path = input_root / "task.md"
    change_records: list[dict[str, Any]] = []
    limits: list[str] = []
    uncertainty: list[dict[str, Any]] = []
    missing_inputs: list[str] = []

    if not case_path.is_file():
        payload = {
            "case_id": "",
            "status": "refused",
            "status_reason": "case.json is missing",
            "outcome": "refused",
            "sources": [],
            "uncertainty": [],
            "change_records": [],
            "limits": ["case.json is missing"],
            "output_contract": empty_content(),
        }
        payload.update(empty_content())
        payload["状态说明"]["not_completed"] = ["case.json is missing"]
        write_json(output, payload)
        write_json(work / "result.preview.json", payload)
        return payload

    try:
        case = load_json(case_path)
    except Exception as exc:  # noqa: BLE001
        payload = {
            "case_id": "",
            "status": "refused",
            "status_reason": f"case.json is not valid JSON: {exc}",
            "outcome": "refused",
            "sources": [{"path": str(case_path), "error": str(exc)}],
            "uncertainty": [],
            "change_records": [],
            "limits": [f"invalid case.json: {exc}"],
            "output_contract": empty_content(),
        }
        payload.update(empty_content())
        payload["状态说明"]["permission_or_interface"] = [{"path": str(case_path), "error": str(exc)}]
        payload["状态说明"]["not_completed"] = ["case.json is not valid JSON"]
        write_json(output, payload)
        return payload

    if not isinstance(case, dict):
        case = {"_raw": case}
        limits.append("case.json root was not an object; wrapped as measured input")

    case_id = str(case.get("case_id") or case.get("id") or "")
    if not task_path.is_file():
        missing_inputs.append("task.md is missing")
        task_path = None

    files = discover_json_files(case, case_path, input_root)
    records, file_sources = load_records(files, case, case_path)
    write_json(
        work / "classify.json",
        {
            "case_id": case_id,
            "files": [str(p) for p in files],
            "n_records": len(records),
            "task_present": bool(task_path),
        },
    )

    payload = build_payload(
        case_id=case_id,
        case=case,
        task_path=task_path,
        records=records,
        file_sources=file_sources,
        change_records=change_records,
        limits=limits,
        uncertainty=uncertainty,
        status_base="partial",
        reason_base="",
        missing_inputs=missing_inputs,
    )
    write_json(output, payload)
    write_json(work / "result.preview.json", payload)
    return payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Screen and rank local candidates; write result.json.")
    p.add_argument("--input", type=Path, default=Path("/input"), help="Directory that contains case.json and task.md")
    p.add_argument("--case", type=Path, default=None, help="Override path to case.json; input root defaults to its parent")
    p.add_argument("--input-root", type=Path, default=None)
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.case is not None:
        input_root = args.input_root or args.case.parent
    else:
        input_root = args.input_root or args.input
    try:
        payload = run(input_root, args.work, args.output)
    except Exception as exc:  # noqa: BLE001 — always land a result.json
        output = args.output
        if output.suffix.lower() != ".json":
            output = output / "result.json"
        fallback = {
            "case_id": "",
            "status": "refused",
            "status_reason": f"{type(exc).__name__}: {exc}",
            "outcome": "refused",
            "sources": [],
            "uncertainty": [],
            "change_records": [],
            "limits": [f"{type(exc).__name__}: {exc}"],
            "output_contract": empty_content(),
        }
        fallback.update(empty_content())
        fallback["状态说明"]["not_completed"] = [f"{type(exc).__name__}: {exc}"]
        try:
            case_path = (args.input_root or args.input) / "case.json"
            if args.case is not None:
                case_path = args.case
            cid = load_json(case_path).get("case_id")
            if cid:
                fallback["case_id"] = cid
        except Exception:
            pass
        write_json(output, fallback)
        print(f"wrote fallback {output}: {exc}", file=sys.stderr)
        return 0
    out = args.output if args.output.suffix.lower() == ".json" else args.output / "result.json"
    print(f"wrote {out} status={payload.get('status')} case_id={payload.get('case_id')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
