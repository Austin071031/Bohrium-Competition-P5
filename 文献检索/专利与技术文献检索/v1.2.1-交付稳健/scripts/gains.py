#!/usr/bin/env python3
"""Gains orchestration for v1.2.0-结论核验.

Called by run.py before result.json is written. Keeps the v1.1.0 entry point
(apply_gains) and field names, but the judgement logic is rewritten:
  entity.py   record -> document -> family, one number_type per core
  claims.py   claim versions, layout risk, OCR boundaries, claim_diff
  answer.py   facts / coverage / grades / guards
  this file   legal status classes + term estimate, action-level review queue,
              efficiency counts, accounted[] omission audit, risk flags,
              evidence records and method boundary.
No HTTP, no model requests. On any exception run.py keeps the parent shape,
status stays partial, exit code 0, status_notes records gains_failed.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import entity
import claims as claims_mod
import answer as answer_mod

# rule ids (stable)
QUERY_CLASS = "QUERY-CLASS"
STATUS_OFFICIAL = "STATUS-OFFICIAL"
STATUS_REPRINT = "STATUS-REPRINT"
STATUS_ABSENT = "STATUS-ABSENT"
STATUS_CONFLICT = "STATUS-CONFLICT"
TERM_PRE1995 = "TERM-PRE1995-TRANSITION"
TERM_POST1995 = "TERM-POST1995-20Y"
AUTH_RED_DEGRADE = "AUTH-RED-DEGRADE"
REVIEW_QUEUE = "HUMAN-REVIEW"

RED_KEYWORDS = ("restricted", "paywall", "confidential", "login")
RED_KEEP_FIELDS = [
    "doc_id", "title", "numbers", "source", "document_type", "literature_class",
    "rank", "query_id",
]
CANDIDATE_FIELDS = [
    "rank", "query_id", "doc_id", "record_ids", "document_type", "title",
    "numbers", "doi", "inventors", "applicants", "ipc_cpc", "year", "source",
    "relevance_reasons", "score", "features", "observed_legal_status",
    "official_legal_status_verified", "license", "family_id", "literature_class",
]

GENERIC_WORDS = {
    "system", "systems", "method", "methods", "device", "devices",
    "apparatus", "use", "uses", "using", "composition", "compositions",
}
STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "are", "was", "were",
    "use", "used", "using", "into", "onto", "than", "then", "such", "have",
    "has", "had", "not", "but", "its", "their", "them", "only", "also",
    "local", "example", "official", "contest", "case", "materials",
}

SCORE_WEIGHTS = {
    "number_exact": 1.0, "number_core": 0.9, "ipc_exact": 0.5,
    "ipc_prefix": 0.35, "title_term": 0.3, "claims_term": 0.25,
    "abstract_term": 0.2, "applicant": 0.2, "observed_link": 0.1,
}

DATE_RE = re.compile(
    r"\b(?:19|20)\d{2}[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01])\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+(?:19|20)\d{2}\b"
)
STATUS_WORD_RE = re.compile(
    r"(?i)\b(in\s+force|granted|active|pending|withdrawn|lapsed|revoked|"
    r"expired|abandoned|审中|有效|失效|授权|撤回|驳回)"
)
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

FIELD_MAP = [
    {"source_key": "patent_number", "output_field": "numbers[number_type=grant]"},
    {"source_key": "publication_number", "output_field": "numbers[number_type=publication]"},
    {"source_key": "application_number", "output_field": "numbers[number_type=application]"},
    {"source_key": "priority_number", "output_field": "numbers[number_type=provisional|application, document_role=priority_claimed]"},
    {"source_key": "ipc", "output_field": "ipc_cpc"},
    {"source_key": "cpc", "output_field": "ipc_cpc"},
    {"source_key": "family_id", "output_field": "family_id_local（仅本地键，不作为同族依据）"},
    {"source_key": "observed_legal_status", "output_field": "legal_status.current_official_status（仅 official_extract）"},
    {"source_key": "legal_status_source", "output_field": "legal_status.register_class"},
    {"source_key": "filed", "output_field": "term_estimate.inputs.filing_date"},
    {"source_key": "grant_date", "output_field": "term_estimate.inputs.grant_date"},
    {"source_key": "priority_date", "output_field": "term_estimate.inputs.priority_date"},
    {"source_key": "pta_days", "output_field": "term_estimate.inputs.pta_days"},
    {"source_key": "license", "output_field": "authorization.grade"},
    {"source_key": "title", "output_field": "documents.title（第一个非空）"},
    {"source_key": "abstract", "output_field": "documents.abstract"},
    {"source_key": "doi", "output_field": "documents.doi"},
    {"source_key": "applicants/assignees", "output_field": "documents.applicants"},
    {"source_key": "authors", "output_field": "documents.authors"},
    {"source_key": "claims_excerpt", "output_field": "claims[].quote（结构化权项字段）"},
]


def _terms(text: Any) -> list[str]:
    return sorted({
        t for t in re.split(r"[^a-z0-9]+", str(text or "").lower())
        if len(t) >= 3 and not t.isdigit() and t not in STOPWORDS and t not in GENERIC_WORDS
    })


def _tokens(text: Any) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if len(t) >= 2}


def _token_hit(token: str, pool: set[str]) -> bool:
    if token in pool:
        return True
    return any(min(len(token), len(p)) >= 3 and (token.startswith(p) or p.startswith(token))
               for p in pool)


def _read_text(path: Any) -> str:
    if not path:
        return ""
    try:
        raw = Path(str(path)).read_bytes()
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _is_red(license_note: Any) -> bool:
    return bool(license_note) and any(k in str(license_note).lower() for k in RED_KEYWORDS)


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    text = str(value).strip()
    m = re.match(r"^((?:19|20)\d{2})[-/.](\d{1,2})[-/.](\d{1,2})$", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.match(r"^([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+((?:19|20)\d{2})$", text)
    if m and m.group(1).lower() in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
        except ValueError:
            return None
    return None


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # Feb 29 -> Feb 28
        return d.replace(year=d.year + years, day=28)


def term_estimate(doc: dict[str, Any]) -> dict[str, Any]:
    filing = _parse_date(doc.get("filing_date"))
    grant = _parse_date(doc.get("grant_date"))
    priority = _parse_date(doc.get("priority_date"))
    try:
        pta = int(doc.get("pta_days") or 0)
    except (TypeError, ValueError):
        pta = 0
    inputs = {
        "filing_date": filing.isoformat() if filing else None,
        "grant_date": grant.isoformat() if grant else None,
        "priority_date": priority.isoformat() if priority else None,
        "pta_days": pta,
    }
    note = "计算值（computed_estimate）；未计 PTE 与材料未载明的调整，非法律意见"
    if not filing or not grant:
        missing = [k for k, v in (("filing_date", filing), ("grant_date", grant)) if not v]
        return {"inputs": inputs, "formula": None, "computed": None,
                "label": "computed_estimate",
                "basis": "缺 " + "/".join(missing) + "，不猜",
                "note": note, "rule_id": None}
    if filing < date(1995, 6, 8):
        computed = max(_add_years(grant, 17), _add_years(filing, 20))
        return {"inputs": inputs,
                "formula": "max(grant_date+17y, filing_date+20y)",
                "computed": computed.isoformat(), "label": "computed_estimate",
                "basis": "filing_date < 1995-06-08", "note": note,
                "rule_id": TERM_PRE1995}
    computed = _add_years(filing, 20) + timedelta(days=pta)
    return {"inputs": inputs, "formula": "filing_date+20y+PTA",
            "computed": computed.isoformat(), "label": "computed_estimate",
            "basis": "filing_date >= 1995-06-08", "note": note,
            "rule_id": TERM_POST1995}


def _status_events(rec: dict[str, Any]) -> list[dict[str, Any]]:
    events = []
    seen: set[tuple[str, str]] = set()
    text = rec.get("text_full") or ""
    for i, line in enumerate(text.splitlines(), start=1):
        dm = DATE_RE.search(line)
        if dm and STATUS_WORD_RE.search(line):
            d = _parse_date(dm.group(0))
            key = (d.isoformat() if d else dm.group(0), line.strip())
            if key not in seen:
                seen.add(key)
                events.append({
                    "date": key[0], "quote": line.strip(),
                    "locator": f"{rec.get('source_file')}:{i}",
                    "source": rec.get("source"),
                })
    if rec.get("observed_legal_status") and rec.get("status_date"):
        d = _parse_date(rec.get("status_date"))
        if d:
            quote = str(rec["observed_legal_status"])
            key = (d.isoformat(), quote)
            if key not in seen:
                seen.add(key)
                events.append({
                    "date": d.isoformat(), "quote": quote,
                    "locator": entity._find_line(rec.get("source_file"), quote) or rec.get("source"),
                    "source": rec.get("source"),
                })
    return events


def build_legal_status(documents: list[dict[str, Any]],
                       records: list[dict[str, Any]],
                       run_at: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rec_by_id = {r.get("record_id"): r for r in records}
    out: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for doc in documents:
        if doc["document_type"] != "patent":
            continue  # papers never enter legal_status
        recs = [rec_by_id[rid] for rid in doc["record_ids"] if rid in rec_by_id]
        claims_status = []
        for rec in recs:
            if rec.get("observed_legal_status"):
                claims_status.append({
                    "status": str(rec["observed_legal_status"]),
                    "source_note": rec.get("legal_status_source") or "",
                    "locator": rec.get("source"),
                    "date": (_parse_date(rec.get("status_date")) or
                             _parse_date(rec.get("legal_status_date"))),
                })
        official = [c for c in claims_status if "official" in c["source_note"].lower()]
        distinct = {c["status"].strip().lower() for c in claims_status}
        events: list[dict[str, Any]] = []
        for rec in recs:
            events.extend(_status_events(rec))
        conflict = len(distinct) > 1
        if conflict:
            conflicts.append({
                "doc_id": doc["doc_id"],
                "claims": [
                    {"status": c["status"], "source": c["source_note"],
                     "date": c["date"].isoformat() if c["date"] else None,
                     "locator": c["locator"]}
                    for c in claims_status
                ],
                "rule_id": STATUS_CONFLICT,
            })
        if official and not conflict:
            register_class = "official_extract"
            current = official[0]["status"]  # verbatim, no rewriting
            rule_id = STATUS_OFFICIAL
            lag_note = "摘录日期与本地运行时间之间可能存在登记滞后"
            status_source = official[0]["source_note"]
        elif claims_status:
            register_class = "reprint" if not official else "official_extract"
            current = None
            rule_id = STATUS_CONFLICT if conflict else STATUS_REPRINT
            lag_note = ("来源说法冲突，现势状态保持 null" if conflict
                        else "来源非官方登记摘录；转载/聚合状态不作为现势状态")
            status_source = claims_status[0]["source_note"]
        else:
            register_class = "absent"
            current = None
            rule_id = STATUS_ABSENT
            lag_note = "官方登记簿未核验；现势状态未知"
            status_source = None
        out.append({
            "doc_id": doc["doc_id"],
            "title": doc.get("title"),
            "numbers": doc.get("numbers"),
            "register_class": register_class,
            "current_official_status": current,
            "as_of": run_at if register_class != "absent" else None,
            "lag_note": lag_note,
            "events": events,
            "status_source": status_source,
            "rule_id": rule_id,
            "term_estimate": term_estimate(doc),
            "source": (doc.get("sources") or [None])[0],
        })
    return out, conflicts


def _ipc_features(q_ipc: list[str], doc_ipc: list[str]) -> list[str]:
    feats = []
    exact = any(q == r for q in q_ipc for r in doc_ipc)
    prefix = any(
        q.endswith("/00") and r.startswith(q[:-2]) and q != r
        for q in q_ipc for r in doc_ipc
    )
    if exact:
        feats.append("ipc_exact")
    if prefix:
        feats.append("ipc_prefix")
    return feats


def match_queries(queries: list[dict[str, Any]],
                  documents: list[dict[str, Any]],
                  claims: list[dict[str, Any]],
                  observed_links: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    claims_text: dict[str, str] = {}
    for c in claims:
        claims_text[c["doc_id"]] = claims_text.get(c["doc_id"], "") + " " + c["quote"]
    hits_by_query: dict[str, list[dict[str, Any]]] = {}
    evidence: list[dict[str, Any]] = []
    link_cores = {str(l.get("number")) for l in observed_links}
    for q in queries:
        q_terms = _terms(q.get("query"))
        q_ipc = q.get("ipc") or []
        q_nums = q.get("numbers") or []
        q_applicant = str(q.get("applicant") or q.get("assignee") or "").lower()
        is_number = q.get("type") == "number" or bool(q_nums)
        rows = []
        for doc in documents:
            features: list[str] = []
            if is_number:
                exact = any(qn["normalized"] == rn["normalized"]
                            for qn in q_nums for rn in doc.get("numbers") or [])
                core = any(qn.get("core") and qn["core"] == rn.get("core")
                           for qn in q_nums for rn in doc.get("numbers") or [])
                if exact:
                    features.append("number_exact")
                elif core:
                    features.append("number_core")
                if any(qn.get("core") in link_cores or qn.get("normalized") in link_cores
                       for qn in q_nums):
                    features.append("observed_link")
            if not is_number or q_terms:
                title_t = _tokens(doc.get("title"))
                abstract_t = _tokens(doc.get("abstract"))
                claims_t = _tokens(claims_text.get(doc["doc_id"]))
                if any(_token_hit(t, title_t) for t in q_terms):
                    features.append("title_term")
                if any(_token_hit(t, abstract_t) for t in q_terms):
                    features.append("abstract_term")
                if any(_token_hit(t, claims_t) for t in q_terms):
                    features.append("claims_term")
                features.extend(_ipc_features(q_ipc, doc.get("ipc_cpc") or []))
                if q_applicant and any(q_applicant in a.lower() for a in doc.get("applicants") or []):
                    features.append("applicant")
            if not features:
                continue
            if is_number and not any(f.startswith("number_") for f in features):
                continue  # number queries hit on numbers only
            score = round(sum(SCORE_WEIGHTS[f] for f in features), 4)
            rows.append({"doc_id": doc["doc_id"], "score": score, "features": features})
        rows.sort(key=lambda r: (-r["score"], r["doc_id"]))
        hits = []
        for rank, row in enumerate(rows, start=1):
            hits.append({**row, "rank": rank})
            evidence.append({
                "kind": "query_match",
                "query_id": q["id"],
                "query": q.get("query"),
                "doc_id": row["doc_id"],
                "features": row["features"],
                "score": row["score"],
                "rule_id": "NUMBER-MATCH" if any(f.startswith("number_") for f in row["features"]) else "TOPIC-MATCH",
                "source": next((d["sources"][0] for d in documents if d["doc_id"] == row["doc_id"]), None),
            })
        hits_by_query[q["id"]] = hits
    return hits_by_query, evidence


def build_expressions(queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for q in queries:
        q2 = dict(q)
        numbers = q.get("numbers") or []
        ipc = q.get("ipc") or []
        terms = _terms(q.get("query"))
        applicant = q.get("applicant") or q.get("assignee") or None
        fields = ["title", "abstract", "claims"]
        if q.get("type") == "number" or numbers:
            q2["expression"] = [{
                "literature_class": "patent", "numbers": numbers, "terms": terms,
                "ipc_cpc": ipc, "applicant": applicant,
                "fields": ["numbers"] + fields, "rule_id": QUERY_CLASS,
            }]
        else:
            q2["expression"] = [
                {"literature_class": "patent", "numbers": [], "terms": terms,
                 "ipc_cpc": ipc, "applicant": applicant,
                 "fields": fields + ["ipc_cpc", "applicant"], "rule_id": QUERY_CLASS},
                {"literature_class": "technical", "numbers": [], "terms": terms,
                 "ipc_cpc": [], "applicant": None,
                 "fields": ["title", "abstract", "doi"], "rule_id": QUERY_CLASS},
            ]
        out.append(q2)
    return out


def build_candidates(hits_by_query: dict[str, list[dict[str, Any]]],
                     documents: list[dict[str, Any]],
                     records: list[dict[str, Any]],
                     legal_status: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    doc_by_id = {d["doc_id"]: d for d in documents}
    ls_by_doc = {ls["doc_id"]: ls for ls in legal_status}
    rec_by_id = {r.get("record_id"): r for r in records}
    candidates = []
    degrade_info: dict[str, Any] = {}
    for qid, hits in hits_by_query.items():
        for h in hits:
            doc = doc_by_id[h["doc_id"]]
            ls = ls_by_doc.get(doc["doc_id"]) or {}
            recs = [rec_by_id[rid] for rid in doc["record_ids"] if rid in rec_by_id]
            red = any(_is_red(r.get("license")) for r in recs)
            cand = {
                "rank": h["rank"],
                "query_id": qid,
                "doc_id": doc["doc_id"],
                "record_ids": doc["record_ids"],
                "document_type": doc["document_type"],
                "literature_class": "patent" if doc["document_type"] == "patent" else "technical",
                "title": doc.get("title"),
                "numbers": doc.get("numbers"),
                "doi": doc.get("doi"),
                "inventors": doc.get("inventors") or doc.get("authors"),
                "applicants": doc.get("applicants"),
                "ipc_cpc": doc.get("ipc_cpc"),
                "year": doc.get("grant_date") or doc.get("publication_date") or doc.get("filing_date"),
                "source": (doc.get("sources") or [None])[0],
                "relevance_reasons": [f"{f}:{SCORE_WEIGHTS[f]}" for f in h["features"]],
                "score": h["score"],
                "features": h["features"],
                "observed_legal_status": ls.get("current_official_status"),
                "official_legal_status_verified": ls.get("register_class") == "official_extract",
                "license": doc.get("license"),
                "family_id": doc.get("family_id_local"),
            }
            if red:
                kept = [k for k in RED_KEEP_FIELDS if k in cand]
                removed = [k for k in CANDIDATE_FIELDS if k not in RED_KEEP_FIELDS]
                cand = {k: cand[k] for k in kept}
                cand["degraded"] = True
                degrade_info[doc["doc_id"]] = (kept, removed)
            candidates.append(cand)
    return candidates, degrade_info


def build_review_queue(documents: list[dict[str, Any]],
                       hits_by_query: dict[str, list[dict[str, Any]]],
                       legal_status: list[dict[str, Any]],
                       families: list[dict[str, Any]],
                       records: list[dict[str, Any]],
                       claims: list[dict[str, Any]],
                       status_conflicts: list[dict[str, Any]],
                       queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    queue: list[dict[str, Any]] = []
    ls_by_doc = {ls["doc_id"]: ls for ls in legal_status}
    claims_docs = {c["doc_id"] for c in claims}
    hit_docs = {h["doc_id"] for hits in hits_by_query.values() for h in hits}
    conflict_docs = {c["doc_id"] for c in status_conflicts}
    doc_by_id = {d["doc_id"]: d for d in documents}
    item_no = 0

    def add(action: str, what: str, where: str, covers: list[str], priority: str, rule_id: str) -> None:
        nonlocal item_no
        item_no += 1
        queue.append({
            "item_id": f"RQ-{item_no:03d}",
            "action": action, "what": what, "where": where,
            "covers": covers, "priority": priority, "rule_id": rule_id,
        })

    for doc in documents:
        if doc["document_type"] != "patent":
            continue
        ls = ls_by_doc.get(doc["doc_id"]) or {}
        if ls.get("register_class") != "official_extract" or not ls.get("current_official_status"):
            cls = ls.get("register_class", "absent")
            extra = "；两来源说法冲突" if doc["doc_id"] in conflict_docs else ""
            add("verify_status",
                f"打开 USPTO Patent Center / EPO Register 核对 {doc.get('primary_number') or doc['doc_id']} 的现势登记状态；本地为 {cls}{extra}",
                doc["doc_id"], [f"{doc['doc_id']}:status"], "high", REVIEW_QUEUE)
        if doc["doc_id"] in hit_docs and doc["doc_id"] not in claims_docs:
            add("obtain_claims",
                f"打开 {doc.get('sources', [None])[0] or doc['doc_id']} 索取授权公告全文权利要求书；本地未见可定位权项文本",
                doc["doc_id"], [f"{doc['doc_id']}:claims"], "medium", REVIEW_QUEUE)
        for num in doc.get("numbers") or []:
            if num.get("number_type") == "grant_or_publication" or num.get("type_confidence") == "low":
                add("resolve_number_type",
                    f"确认 {num['raw']} 是授权号还是公开号（查 kind code 与公告日）",
                    doc["doc_id"], [f"{doc['doc_id']}:number:{num['normalized']}"], "medium", REVIEW_QUEUE)
    for fam in families:
        members = [m["doc_id"] for m in fam["members"]]
        add("confirm_family",
            f"在官方登记簿/INPADOC 核对 {fam['family_id']} 的共享优先权 {fam['basis'][:80]}，确认族成员与扩展族边界",
            members[0], [f"{m}:family" for m in members], "medium", REVIEW_QUEUE)
    for q in queries:
        for num in q.get("numbers") or []:
            if num.get("number_type") == "grant_or_publication" or num.get("type_confidence") == "low":
                add("resolve_number_type",
                    f"确认查询号码 {num['raw']} 是授权号还是公开号（查 kind code 与公告日）",
                    q["id"], [f"{q['id']}:number"], "medium", REVIEW_QUEUE)
    for rec in records:
        if _is_red(rec.get("license")):
            doc_id = next((d["doc_id"] for d in documents if rec.get("record_id") in d["record_ids"]), rec.get("record_id"))
            add("review_restricted",
                f"红标来源 {rec.get('source')}：确认授权范围后再决定是否展示原文；当前仅保留降级字段",
                rec.get("source") or doc_id, [f"{doc_id}:license"], "high", REVIEW_QUEUE)
    for qid, hits in hits_by_query.items():
        for h in hits:
            if h["score"] < 0.5 and not any(f.startswith("number_") for f in h["features"]):
                add("confirm_hit",
                    f"打开 {h['doc_id']} 的题名/摘要核对与查询「{next((q.get('query') for q in queries if q['id'] == qid), qid)}」的相关性（弱命中 {h['score']}）",
                    h["doc_id"], [f"{h['doc_id']}:relevance"], "low", REVIEW_QUEUE)
    return queue


def build_accounted(records: list[dict[str, Any]],
                    documents: list[dict[str, Any]],
                    hits_by_query: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    rec_doc = {}
    for d in documents:
        for rid in d["record_ids"]:
            rec_doc[rid] = d["doc_id"]
    doc_queries: dict[str, list[str]] = {}
    for qid, hits in hits_by_query.items():
        for h in hits:
            doc_queries.setdefault(h["doc_id"], []).append(qid)
    out = []
    for rec in records:
        rid = rec.get("record_id")
        doc_id = rec_doc.get(rid)
        hit_qs = sorted(doc_queries.get(doc_id, [])) if doc_id else []
        if hit_qs:
            reason = None
        elif rec.get("record_kind") == "unreadable":
            reason = "unreadable"
        elif _is_red(rec.get("license")):
            reason = "restricted"
        elif rec.get("record_kind") == "query":
            reason = "outside_scope"
        else:
            reason = "not_relevant"
        out.append({
            "record_id": rid,
            "doc_id": doc_id,
            "hit_query_ids": hit_qs,
            "excluded_reason": reason,
        })
    return out


def build_efficiency(records: list[dict[str, Any]],
                     documents: list[dict[str, Any]],
                     queue: list[dict[str, Any]]) -> dict[str, Any]:
    doc_type_by_rec = {}
    for d in documents:
        for rid in d["record_ids"]:
            doc_type_by_rec[rid] = d["document_type"]
    checks = 0
    for rec in records:
        dt = doc_type_by_rec.get(rec.get("record_id"))
        if dt == "patent":
            checks += 6   # 号码、类型、同族、状态、权项、授权
        elif dt == "technical":
            checks += 2   # 题名/DOI、授权
    actions = len(queue)
    covered = sum(len(q.get("covers") or []) for q in queue)
    return {
        "record_field_checks": checks,
        "actions": actions,
        "covered_checks": covered,
        "consolidation": round(actions / checks, 3) if checks else None,
        "basis": "条目数，不是工时；专利每记录 6 项检查、技术文献每记录 2 项",
    }


def build_risk_flags(documents: list[dict[str, Any]],
                     legal_status: list[dict[str, Any]],
                     families: list[dict[str, Any]],
                     claims: list[dict[str, Any]],
                     number_conflicts: list[dict[str, Any]],
                     records: list[dict[str, Any]],
                     status_conflicts: list[dict[str, Any]],
                     claim_extraction: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flags = []
    no_official = [ls["doc_id"] for ls in legal_status if ls.get("register_class") != "official_extract"]
    if no_official:
        flags.append({"flag": "official_status_absent",
                      "detail": f"{len(no_official)} 件专利无官方登记摘录，现势状态为 null",
                      "doc_ids": no_official})
    if families:
        flags.append({"flag": "family_local_only",
                      "detail": "同族仅由本地共享优先权证据归并，非穷尽扩展族，不等同权利要求范围",
                      "family_ids": [f["family_id"] for f in families]})
    claims_docs = {c["doc_id"] for c in claims}
    no_claims = [d["doc_id"] for d in documents
                 if d["document_type"] == "patent" and d["doc_id"] not in claims_docs]
    if no_claims:
        flags.append({"flag": "claims_missing",
                      "detail": f"{len(no_claims)} 件专利未见可定位权项文本",
                      "doc_ids": no_claims})
    ambiguous = sorted({n["normalized"] for d in documents for n in d.get("numbers") or []
                        if n.get("number_type") == "grant_or_publication" or n.get("type_confidence") == "low"})
    if ambiguous:
        flags.append({"flag": "number_type_ambiguous",
                      "detail": "以下号码需人工确认授权/公开类型", "numbers": ambiguous})
    red = [r.get("source") for r in records if _is_red(r.get("license"))]
    if red:
        flags.append({"flag": "restricted_sources",
                      "detail": "红标来源已降级，仅保留标识字段，不展示原文", "sources": red})
    if status_conflicts:
        flags.append({"flag": "status_conflict",
                      "detail": "来源状态说法冲突，现势状态保持 null",
                      "doc_ids": [c["doc_id"] for c in status_conflicts]})
    if any(m.get("layout_risk") for m in claim_extraction):
        flags.append({"flag": "two_column_layout_risk",
                      "detail": "疑似双栏排版，已按 -raw 重抽或标注风险",
                      "doc_ids": [m["doc_id"] for m in claim_extraction if m.get("layout_risk")]})
    if any(c.get("quote_integrity") == "includes_boundary_marker" for c in claims):
        flags.append({"flag": "ocr_boundary_retained",
                      "detail": "OCR/粘连边界标记按原文保留在引文中，未切开或拼接"})
    if number_conflicts:
        flags.append({"flag": "number_type_resolved",
                      "detail": f"{len(number_conflicts)} 处号码类型按规则统一，明细见 number_conflicts[]"})
    return flags


def enrich_sources(sources: list[dict[str, Any]], run_at: str) -> list[dict[str, Any]]:
    out = []
    for s in sources:
        s2 = dict(s)
        s2["queried_at"] = run_at
        s2["queried_at_kind"] = "local_run"
        s2["source_version"] = _source_version(s.get("path"))
        out.append(s2)
    return out


def _source_version(path: Any) -> str | None:
    if not path:
        return None
    p = str(path)
    if ":" in p:
        p = p.rsplit(":", 1)[0]
    try:
        import json
        data = json.loads(_read_text(p))
    except Exception:
        return None
    if isinstance(data, dict):
        for key in ("source_version", "version", "database", "library", "source_name"):
            v = data.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return None


METHOD_BOUNDARY = {
    "comparison_objects": [
        {
            "object": "commercial patent database",
            "mechanism_difference": "商用库直接给官方状态与扩展族，但需授权与付费；本技能只在本地授权语料上做可复算的实体解析与核验，证据不足时显式降级为 null/线索级，不冒充登记结论",
        },
        {
            "object": "generic retrieval agent",
            "mechanism_difference": "通用 Agent 把主题词丢进搜索再拼网页摘要，公开号/授权号混用、互引当同族；本技能按记录→文献→同族三级解析，号码核心全篇单一类型，同族只认共享优先权，结论分 A/B/C 级并带守卫",
        },
        {
            "object": "manual search",
            "mechanism_difference": "人工查新逐条回官方库核对、口径因人而异；本技能把检查合并成动作级 review_queue（带 where/covers），并用 recheck.py 让第二个人仅凭 result.json 与输入重算全部结论",
        },
    ],
    "not": ["商用专利数据库替代", "在线登记簿实时核验", "自由实施意见", "侵权意见", "价值评估"],
    "limits": [
        "没有官方登记摘录时现势状态保持 null",
        "看到的链接不是穷尽同族，也不是权利要求范围等同",
        "WO/OCR 粘连边界按原文保留",
        "期限推算是计算值，未计 PTE 与未载明调整，非法律意见",
    ],
}


def apply_gains(ctx: dict[str, Any]) -> dict[str, Any]:
    records: list[dict[str, Any]] = ctx["records"]
    queries: list[dict[str, Any]] = ctx["queries"]
    sources: list[dict[str, Any]] = ctx.get("sources", [])
    run_at: str = ctx.get("run_at") or ""

    # 1. retype every record number with v1.2.0 rules
    number_conflicts: list[dict[str, Any]] = []
    for rec in records:
        nums, conf = entity.retype_record_numbers(rec)
        rec["numbers"] = nums
        number_conflicts.extend(conf)

    # 2. retype query numbers with the same rules
    for q in queries:
        seen: set[str] = set()
        nums = []
        for n in q.get("numbers") or []:
            parsed = entity.parse_number(n.get("raw"), n.get("field"))
            if parsed and parsed["normalized"] not in seen:
                seen.add(parsed["normalized"])
                nums.append(parsed)
        q["numbers"] = nums

    # 3. records -> documents -> families
    documents, _ = entity.build_documents(records)
    core_conflicts = entity.apply_core_consistency(documents, queries, records)
    number_conflicts.extend(core_conflicts)
    fam = entity.build_families(documents, records)

    # 4. claims (versions, layout, OCR)
    cl = claims_mod.extract_claims(documents, records)

    # 5. matching: hits per query on doc_id
    hits_by_query, evidence = match_queries(queries, documents, cl["claims"], fam["observed_links"])

    # 6. legal status + term (patents only)
    legal_status, status_conflicts = build_legal_status(documents, records, run_at)

    # 7. expressions + candidates
    new_queries = build_expressions(queries)
    candidates, degrade_info = build_candidates(hits_by_query, documents, records, legal_status)

    # 8. authorization (per record, parent shape + degrade)
    rec_doc = {}
    for d in documents:
        for rid in d["record_ids"]:
            rec_doc[rid] = d["doc_id"]
    authorization = []
    for rec in records:
        grade = "green" if rec.get("license") else "yellow"
        if _is_red(rec.get("license")):
            grade = "red"
        a = {
            "source": rec.get("source"),
            "doc_id": rec_doc.get(rec.get("record_id")),
            "license": rec.get("license") or "not stated in local file",
            "grade": grade,
            "display_policy": "only locally provided fields; no paywall bypass",
        }
        if grade == "red":
            kept, removed = degrade_info.get(a["doc_id"], (list(RED_KEEP_FIELDS), []))
            a["degraded_capabilities"] = removed
            a["displayed_fields"] = kept
            a["rule_id"] = AUTH_RED_DEGRADE
        authorization.append(a)

    # 9. action-level review queue + efficiency + omission audit
    queue = build_review_queue(documents, hits_by_query, legal_status, fam["families"],
                               records, cl["claims"], status_conflicts, new_queries)
    efficiency = build_efficiency(records, documents, queue)
    accounted = build_accounted(records, documents, hits_by_query)

    # 10. answers / coverage / guards
    red_sources = {r.get("source") for r in records if _is_red(r.get("license"))}
    red_sources |= {r.get("source_file") for r in records if _is_red(r.get("license"))}
    ans = answer_mod.build_answers(
        new_queries, hits_by_query, documents, records, fam["families"],
        legal_status, cl["claims"], cl["claim_diff"], queue, number_conflicts, red_sources)

    # 11. attach hits + answer to queries
    answer_by_q = {a["query_id"]: a for a in ans["answers"]}
    for q in new_queries:
        q["hits"] = hits_by_query.get(q["id"], [])
        a = answer_by_q.get(q["id"])
        q["answer"] = {"conclusion_grade": a["conclusion_grade"], "conclusion": a["conclusion"]} if a else None

    # 12. evidence records + method boundary
    evidence_records = {
        "entries": evidence,
        "claims": cl["claims"],
        "claim_diff": cl["claim_diff"],
        "claim_extraction": cl["claim_extraction"],
        "field_map": FIELD_MAP,
        "score_weights": SCORE_WEIGHTS,
        "method": {
            "name": "local-patent-tech-v1.2",
            "entity_model": "record->document->family",
            "boundary": METHOD_BOUNDARY,
        },
    }

    # 13. risk flags computed from this case
    risk_flags = build_risk_flags(documents, legal_status, fam["families"], cl["claims"],
                                  number_conflicts, records, status_conflicts, cl["claim_extraction"])

    # 14. status notes: six exception classes + claim notes
    notes: list[dict[str, Any]] = list(cl["notes"])
    notes.append({"kind": "remote_not_used",
                  "detail": "本地-only 运行：不发起 HTTP，限流/鉴权异常不适用；如接官方库需另行授权"})
    if not any(hits_by_query.values()):
        notes.append({"kind": "empty_result",
                      "detail": "no local documents matched the extracted queries; no records were invented"})
    for rec in records:
        if rec.get("record_kind") == "unreadable":
            notes.append({"kind": "unreadable", "detail": rec.get("parse_note") or "unreadable record",
                          "source": rec.get("source")})
        if not rec.get("title") and rec.get("record_kind") == "bibliographic":
            notes.append({"kind": "field_missing", "detail": "record lacks title",
                          "source": rec.get("source")})
    for c in status_conflicts:
        notes.append({"kind": "status_conflict",
                      "detail": f"{c['doc_id']}: 来源状态说法冲突，现势状态保持 null",
                      "source": (c["claims"][0] or {}).get("locator")})
    for a in authorization:
        if a["grade"] == "red":
            notes.append({"kind": "authorization",
                          "detail": "restricted source noted; original restricted text is not displayed",
                          "source": a.get("source")})

    return {
        "records": records,
        "documents": documents,
        "queries": new_queries,
        "hits": candidates,
        "hits_by_query": hits_by_query,
        "families": fam["families"],
        "priority_links": fam["priority_links"],
        "observed_links": fam["observed_links"],
        "near_misses": fam["near_misses"],
        "number_conflicts": number_conflicts,
        "legal_status": legal_status,
        "status_conflict": status_conflicts,
        "authorization": authorization,
        "evidence_records": evidence_records,
        "review_queue": queue,
        "human_review_item_count": len(queue),
        "efficiency": efficiency,
        "accounted": accounted,
        "answers": ans["answers"],
        "coverage_matrix": ans["coverage_matrix"],
        "guards": ans["guards"],
        "claims": cl["claims"],
        "claim_diff": cl["claim_diff"],
        "claim_extraction": cl["claim_extraction"],
        "risk_flags": risk_flags,
        "entity_model": {
            "model": "record->document->family",
            "records": len(records),
            "documents": len(documents),
            "families": len(fam["families"]),
        },
        "status_notes": notes,
        "sources": enrich_sources(sources, run_at),
    }
