#!/usr/bin/env python3
"""Gains enrichment for v1.3.0-结果修正.

Baseline: v1.1.0-增益补齐 (attempt 141287, 64.3333). Judgement fixes only, all
inside this module plus two glue lines in run.py (documents / number_conflicts
top-level fields, the ONLY two allowed additions):

  5.1 candidates deduplicated to document level (one candidate per document)
  5.2 families only between DOCUMENTS (shared structured priority), never
      between two records of the same document
  5.3 one number_type per number core across the whole result; query-side
      numbers use the same rules (never "unknown")
  5.4 legal_status[] contains patents only
  5.5 expression terms are clean (no digit fragments / generic words)
  5.6 review_queue items are actions with where + explicit covers[]

v1.1.0 field names, call position, gains_failed fallback, and exit-code-0
contract are preserved. No HTTP, no model requests.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# rule ids (stable, v1.1.0 semantics)
# ---------------------------------------------------------------------------
QUERY_CLASS = "QUERY-CLASS"
FAM_SIMPLE = "FAM-SIMPLE"
FAM_SINGLETON = "FAM-SINGLETON"
FAM_LINK_NOT_EXHAUSTIVE = "FAM-LINK-NOT-EXHAUSTIVE"
FAM_PRIORITY_LINK_NOT_FAMILY = "FAM-PRIORITY-LINK-NOT-FAMILY"
STATUS_OFFICIAL = "STATUS-OFFICIAL"
STATUS_REPRINT = "STATUS-REPRINT"
STATUS_ABSENT = "STATUS-ABSENT"
CLAIM_LOCATE = "CLAIM-LOCATE"
AUTH_RED_DEGRADE = "AUTH-RED-DEGRADE"
REVIEW_QUEUE = "HUMAN-REVIEW"
NUM_CORE_CONSISTENCY = "NUM-CORE-CONSISTENCY"

RED_KEYWORDS = ("restricted", "paywall", "confidential", "login")
RED_KEEP_FIELDS = [
    "rank", "query_id", "document_id", "merged_record_count", "title",
    "numbers", "source", "sources", "document_type", "literature_class",
]
CANDIDATE_FIELDS = [
    "rank", "query_id", "document_id", "merged_record_count", "document_type",
    "title", "numbers", "doi", "inventors", "applicants", "ipc_cpc", "year",
    "source", "sources", "relevance_reasons", "observed_legal_status",
    "official_legal_status_verified", "license", "family_id", "literature_class",
]

CLAIM_HEADER_RE = re.compile(
    r"(?i)(What\s+is\s+claimed|the\s+invention\s+claimed\s+is|we\s+claim|i\s+claim|"
    r"^\s*claims\s*:?\s*$|\bClaims\b|\bClaim\s*\d+\b|权利要求)"
)
CLAIM_ITEM_RE = re.compile(r"^\s*(\d{1,3})[.)]\s+(.*)$")
CLAIM_N_RE = re.compile(r"^\s*Claim\s+(\d+)\s*[:.)]?\s*(.*)$", re.I)
WIDE_GAP_RE = re.compile(r"\S {4,}\S")
STATUS_WORD_RE = re.compile(
    r"(?i)\b(in\s+force|granted|active|pending|withdrawn|lapsed|revoked|"
    r"expired|abandoned|审中|有效|失效|授权|撤回|驳回)"
)
DATE_RE = re.compile(
    r"\b(?:19|20)\d{2}[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01])\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+(?:19|20)\d{2}\b"
)
OCR_BOUNDARY_RE = re.compile(
    r"(?i)(WO\s*merged\s*OCR\s*boundary|merged\s*OCR\s*boundary|OCR\s*boundary|粘连)"
)

# --- 5.5 clean terms -------------------------------------------------------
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

FIELD_MAP = [
    {"source_key": "patent_number", "output_field": "numbers[number_type=grant]"},
    {"source_key": "publication_number", "output_field": "numbers[number_type=publication]"},
    {"source_key": "application_number", "output_field": "numbers[number_type=application]"},
    {"source_key": "priority_number", "output_field": "numbers[number_type=provisional|application, fields_seen_in=priority]"},
    {"source_key": "ipc", "output_field": "ipc_cpc"},
    {"source_key": "cpc", "output_field": "ipc_cpc"},
    {"source_key": "family_id", "output_field": "family_id"},
    {"source_key": "observed_legal_status", "output_field": "observed_legal_status"},
    {"source_key": "legal_status_source", "output_field": "legal_status_source"},
    {"source_key": "license", "output_field": "license"},
    {"source_key": "title", "output_field": "title"},
    {"source_key": "abstract", "output_field": "abstract"},
    {"source_key": "doi", "output_field": "doi"},
    {"source_key": "applicants", "output_field": "applicants"},
    {"source_key": "assignees", "output_field": "applicants"},
    {"source_key": "authors", "output_field": "authors"},
]

US_APPL_RE = re.compile(r"\b(?:US\s*)?(\d{1,2})\s*/\s*(\d{3})\s*,?\s*(\d{3})\b")
US_GRANT_RE = re.compile(r"\bUS\s*([\d][\d,\s]{4,12}\d)\s*([A-Z]\d*)?\b", re.I)
PCT_RE = re.compile(r"\bPCT\s*/\s*([A-Z]{2})\s*(\d{4})\s*/\s*(\d+)\b", re.I)
WO_RE = re.compile(r"\bWO\s*(\d{4})\s*/\s*(\d{1,6})\s*([A-Z]\d*)?\b", re.I)
US_YEAR_RE = re.compile(r"\bUS\s*(\d{4})\s*/\s*(\d{6,7})\s*([A-Z]\d*)?\b", re.I)


def _terms(text: Any) -> list[str]:
    return sorted({
        t for t in re.split(r"[^a-z0-9]+", (text or "").lower())
        if len(t) >= 3 and not t.isdigit()
        and t not in STOPWORDS and t not in GENERIC_WORDS
    })


# --- 5.3 one number_type per core ------------------------------------------
PROVISIONAL_SERIES = {"60", "61", "62"}
DESIGN_SERIES = {"29"}
REEXAM_SERIES = {"90"}


def _retype_number(num: dict[str, Any]) -> dict[str, Any]:
    """Field label > kind code > shape, per brief 5.3."""
    n = dict(num)
    raw = str(n.get("raw") or "")
    core = str(n.get("core") or "")
    serial = str(n.get("serial") or "")
    kind = str(n.get("kind") or "").upper()
    country = str(n.get("country") or "").upper()
    field = str(n.get("field") or n.get("number_type") or "").lower()
    label_type = None
    if "priority" in field:
        label_type = "priority"
    elif "application" in field or "appl" in field:
        label_type = "application"
    elif "publication" in field or "pub" in field or "laid" in field:
        label_type = "publication"
    elif "grant" in field or "patent_no" in field or "patent num" in field:
        label_type = "grant"

    shape: str | None = None
    # series formats first (definitive)
    m = US_APPL_RE.search(raw)
    if m:
        series = f"{int(m.group(1)):02d}" if len(m.group(1)) <= 2 else m.group(1)
        if series in PROVISIONAL_SERIES:
            shape = "provisional"
        elif series in DESIGN_SERIES:
            shape = "design_application"
        elif series in REEXAM_SERIES:
            shape = "reexam"
        elif re.fullmatch(r"\d{2}", series):
            shape = "application"
    if not shape and PCT_RE.search(raw):
        shape = "pct_application"
    if not shape and WO_RE.search(raw):
        shape = "wo_publication"
    if not shape and US_YEAR_RE.search(raw):
        shape = "publication"
    if not shape:
        m = US_GRANT_RE.search(raw)
        if m:
            digits = re.sub(r"\D", "", m.group(1))
            km = m.group(2) or ""
            if km.startswith("B"):
                shape = "grant"
            elif km == "A" and digits.isdigit() and int(digits) < 7000000:
                shape = "grant"  # pre-2001 US grants carry kind A
            elif km.startswith("A"):
                shape = "publication"
            elif km.isalpha():
                shape = "grant"
            elif digits.isdigit() and int(digits) >= 7000000:
                shape = "grant_or_publication"
            elif label_type == "grant" or label_type == "publication":
                shape = label_type
            else:
                shape = "grant_or_publication"

    basis: str
    if shape in ("provisional", "design_application", "reexam",
                 "pct_application", "wo_publication", "application", "publication") and \
            (US_APPL_RE.search(raw) or PCT_RE.search(raw) or WO_RE.search(raw) or US_YEAR_RE.search(raw)):
        basis = "format"
        confidence = "high" if shape != "grant_or_publication" else "medium"
    elif kind and shape in ("grant", "publication") and country:
        basis = "kind_code"
        confidence = "high"
    elif shape == "grant_or_publication":
        basis = "format"
        confidence = "medium"
    elif label_type:
        basis = "field_label"
        confidence = "high"
        if shape is None:
            shape = label_type if label_type != "priority" else "grant_or_publication"
    else:
        basis = "format"
        confidence = "low"
        shape = shape or "grant_or_publication"

    n["number_type"] = shape
    n["type_basis"] = basis
    n["type_confidence"] = confidence
    n.setdefault("fields_seen_in", [])
    if field and field not in [str(x) for x in n["fields_seen_in"]]:
        n["fields_seen_in"].append(field)
    return n


def retype_all_numbers(records: list[dict[str, Any]],
                       queries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Re-type every number; collapse each core to ONE type; log conflicts."""
    pool: list[tuple[dict[str, Any], str]] = []  # (num, owner_id)
    for i, rec in enumerate(records):
        for num in rec.get("numbers") or []:
            pool.append((num, f"rec:{i}"))
    for q in queries:
        for num in q.get("numbers") or []:
            pool.append((num, f"query:{q.get('id')}"))

    conflicts: list[dict[str, Any]] = []
    core_type: dict[str, str] = {}
    # first strong pass: series formats / kind codes are decisive
    for num, _ in pool:
        fixed = _retype_number(num)
        num.update({k: fixed[k] for k in ("number_type", "type_basis", "type_confidence")})
        if "fields_seen_in" not in num:
            num["fields_seen_in"] = []
        core = str(num.get("core") or "")
        if core and num["number_type"] not in ("grant_or_publication",):
            core_type.setdefault(core, num["number_type"])
    # second pass: consistency
    for num, owner in pool:
        core = str(num.get("core") or "")
        if not core:
            continue
        canon = core_type.get(core)
        if canon and num["number_type"] != canon:
            conflicts.append({
                "raw": num.get("raw"),
                "by_label": num.get("number_type"),
                "by_format": _retype_number({**num})["number_type"],
                "resolved_as": canon,
                "rule_id": NUM_CORE_CONSISTENCY,
                "owner": owner,
            })
            num["number_type"] = canon
            num["type_basis"] = "core_consistency"
            num["type_confidence"] = "high"
        elif not canon:
            core_type[core] = num["number_type"]
    return conflicts, core_type


# --- 5.1 + 5.2 documents ----------------------------------------------------
MERGE_NUMBER_TYPES = {"publication", "grant", "application"}


def document_id_for(numbers: list[dict[str, Any]], doi: str | None, rec_id: str) -> str:
    rank = {"grant": 0, "publication": 1, "application": 2}
    best = None
    for num in numbers:
        if num.get("number_type") in MERGE_NUMBER_TYPES and num.get("normalized"):
            key = (rank.get(num["number_type"], 9), num["normalized"])
            if best is None or key < best[0]:
                best = (key, num["normalized"])
    if best:
        return "DOC-" + re.sub(r"[^A-Za-z0-9]", "", best[1])
    if doi:
        return "DOC-DOI-" + re.sub(r"[^a-z0-9]+", "-", doi.lower()).strip("-")
    return f"DOC-REC-{rec_id}"


def build_documents(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge records into documents on shared pub/grant/app cores (5.1)."""
    parent = list(range(len(records)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)

    core_owner: dict[str, int] = {}
    for i, rec in enumerate(records):
        for num in rec.get("numbers") or []:
            if num.get("number_type") in MERGE_NUMBER_TYPES and num.get("core"):
                core = str(num["core"])
                if core in core_owner:
                    union(i, core_owner[core])
                else:
                    core_owner[core] = i

    groups: dict[int, list[int]] = {}
    for i in range(len(records)):
        groups.setdefault(find(i), []).append(i)

    documents: list[dict[str, Any]] = []
    for root in sorted(groups):
        idxs = groups[root]
        recs = [records[i] for i in idxs]
        numbers: list[dict[str, Any]] = []
        seen: set[str] = set()
        for rec in recs:
            for num in rec.get("numbers") or []:
                if num.get("normalized") not in seen:
                    seen.add(num["normalized"])
                    numbers.append(dict(num))
        doc_type = "patent" if any(
            (r.get("document_type") or "") in ("patent", "patent_text") for r in recs
        ) else "technical"
        title = next((r.get("title") for r in recs if r.get("title")), None)
        doi = next((r.get("doi") for r in recs if r.get("doi")), None)
        doc_id = document_id_for(numbers, doi, str(idxs[0]))
        applicants: list[str] = []
        inventors: list[str] = []
        authors: list[str] = []
        ipc: list[str] = []
        for r in recs:
            for x in r.get("applicants") or []:
                if x not in applicants:
                    applicants.append(x)
            for x in r.get("inventors") or []:
                if x not in inventors:
                    inventors.append(x)
            for x in r.get("authors") or []:
                if x not in authors:
                    authors.append(x)
            for c in r.get("ipc_cpc") or []:
                if c not in ipc:
                    ipc.append(c)
        documents.append({
            "document_id": doc_id,
            "document_type": doc_type,
            "title": title,
            "numbers": numbers,
            "doi": doi,
            "record_ids": [f"r{i+1}" for i in idxs],
            "sources": [r.get("source_path") or r.get("source_file") for r in recs],
            "merged_record_count": len(idxs),
            "ipc_cpc": ipc,
            "applicants": applicants,
            "inventors": inventors,
            "authors": authors,
            "abstract": next((r.get("abstract") for r in recs if r.get("abstract")), None),
            "license": next((r.get("license") for r in recs if r.get("license")), None),
            "observed_legal_status": next((r.get("observed_legal_status") for r in recs
                                           if r.get("observed_legal_status")), None),
            "legal_status_source": next((r.get("legal_status_source") for r in recs
                                         if r.get("legal_status_source")), None),
        })
    documents.sort(key=lambda d: d["document_id"])
    return documents


# --- matching at document level ---------------------------------------------
def _doc_numbers_match(query_num: dict[str, Any], doc: dict[str, Any]) -> list[str]:
    reasons = []
    for rn in doc.get("numbers") or []:
        q_core, r_core = query_num.get("core"), rn.get("core")
        if q_core and r_core and q_core == r_core:
            if query_num.get("kind") and rn.get("kind") and query_num["kind"] != rn["kind"]:
                continue
            reasons.append(f"number:{query_num.get('normalized')}~{rn.get('normalized')}({rn.get('number_type')})")
    return reasons


def match_documents(queries: list[dict[str, Any]],
                    documents: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Same semantics as the parent number/topic matcher, but over documents."""
    hits: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    for query in queries:
        matched: list[tuple[float, list[str], dict[str, Any]]] = []
        is_number = query.get("type") == "number" or bool(query.get("numbers"))
        for doc in documents:
            reasons: list[str] = []
            if is_number:
                for qn in query.get("numbers") or []:
                    reasons.extend(_doc_numbers_match(qn, doc))
            if query.get("type") != "number":
                for qn in query.get("numbers") or []:
                    reasons.extend(_doc_numbers_match(qn, doc))
                score, treasons = _score_topic_doc(doc, query)
                if score > 0:
                    reasons.extend(treasons)
            if not reasons:
                continue
            if is_number and not any(str(r).startswith("number:") for r in reasons):
                continue
            weight = 1.0 if any(str(r).startswith("number:") for r in reasons) else 0.5
            matched.append((weight, reasons, doc))
        matched.sort(key=lambda row: (-row[0], 0 if row[2].get("title") else 1,
                                      row[2].get("document_id") or ""))
        rank = 0
        for score, reasons, doc in matched:
            rank += 1
            source = (doc.get("sources") or ["(none)"])[0]
            hits.append({
                "rank": rank,
                "query_id": query["id"],
                "document_id": doc["document_id"],
                "merged_record_count": doc["merged_record_count"],
                "document_type": doc["document_type"],
                "title": doc.get("title"),
                "numbers": doc.get("numbers"),
                "doi": doc.get("doi"),
                "inventors": doc.get("inventors") or doc.get("authors"),
                "applicants": doc.get("applicants"),
                "ipc_cpc": doc.get("ipc_cpc"),
                "year": None,
                "source": source,
                "sources": doc.get("sources"),
                "relevance_reasons": reasons,
                "observed_legal_status": doc.get("observed_legal_status"),
                "official_legal_status_verified": False,
                "license": doc.get("license"),
                "family_id": None,
            })
            evidence.append({
                "kind": "query_match",
                "query_id": query["id"],
                "query": query.get("query"),
                "document_id": doc["document_id"],
                "reasons": reasons,
                "source": source,
            })
    return hits, evidence


def _score_topic_doc(doc: dict[str, Any], query: dict[str, Any]) -> tuple[float, list[str]]:
    text = " ".join([
        doc.get("title") or "", doc.get("abstract") or "",
        " ".join(doc.get("ipc_cpc") or []),
        " ".join(doc.get("applicants") or []), " ".join(doc.get("inventors") or []),
    ])
    tokens = {t for t in re.split(r"[^a-z0-9]+", text.lower()) if len(t) >= 3}
    qtokens = _terms(query.get("query"))
    overlap = sorted(t for t in qtokens if _token_hit(t, tokens))
    score = 0.0
    reasons: list[str] = []
    if len(overlap) >= 2:
        score += min(1.0, len(overlap) / max(len(qtokens), 1))
        reasons.append("keyword_overlap:" + ",".join(overlap[:8]))
    q_ipc = set(query.get("ipc") or [])
    d_ipc = set(doc.get("ipc_cpc") or [])
    ipc_hit = sorted(d_ipc & q_ipc)
    if ipc_hit:
        score += 0.5
        reasons.append("ipc:" + ",".join(ipc_hit))
    if score <= 0:
        return 0.0, []
    return score, reasons


def _token_hit(token: str, pool: set[str]) -> bool:
    if token in pool:
        return True
    return any(min(len(token), len(p)) >= 3 and (token.startswith(p) or p.startswith(token))
               for p in pool)


# --- 5.2 families between documents ------------------------------------------
def compute_families(records: list[dict[str, Any]],
                     documents: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    doc_of_rec: dict[int, str] = {}
    for idx, doc in enumerate(documents):
        for rid in doc["record_ids"]:
            n = int(rid[1:]) - 1
            if 0 <= n < len(records):
                doc_of_rec[n] = doc["document_id"]

    # structured priority cores per document
    fam_map: dict[str, str] = {}
    priority_owner: dict[str, tuple[str, list[str]]] = {}
    for doc in documents:
        for num in doc.get("numbers") or []:
            ntype = num.get("number_type")
            is_priority = ntype in ("provisional",) or any(
                "priority" in str(f).lower() for f in num.get("fields_seen_in") or [])
            if is_priority and num.get("core"):
                core = str(num["core"])
                locators = []
                for sidx, rid in enumerate(doc["record_ids"]):
                    n = int(rid[1:]) - 1
                    if 0 <= n < len(records):
                        loc = _find_line(records[n].get("source_file"), num.get("raw") or "")
                        locators.append(loc or records[n].get("source_path"))
                priority_owner.setdefault(core, []).append((doc["document_id"], locators))

    # simple family: documents sharing a priority core
    groups: dict[str, list[str]] = {}
    for core, pairs in priority_owner.items():
        docs = sorted({p[0] for p in pairs})
        if len(docs) >= 2:
            groups.setdefault(core, docs)

    families: list[dict[str, Any]] = []
    priority_links: list[dict[str, Any]] = []
    fam_no = 0
    used_docs: set[str] = set()
    for core in sorted(groups):
        docs = groups[core]
        fam_no += 1
        family_key = f"family:{core}"
        members = []
        for did in docs:
            used_docs.add(did)
            d = next(x for x in documents if x["document_id"] == did)
            members.append({
                "document_id": did,
                "title": d.get("title"),
                "numbers": d.get("numbers"),
                "source": (d.get("sources") or ["(none)"])[0],
            })
        families.append({
            "family_key": family_key,
            "scope": "shared structured priority number; local simple family; not extended; not exhaustive",
            "member_count": len(members),
            "members": members,
            "family_scope": "simple_family_local",
            "exhaustive": False,
            "equal_claim_scope": False,
            "rule_id": FAM_SIMPLE,
            "observed_links": [],
        })
        for pair in priority_owner[core]:
            for other in priority_owner[core]:
                if pair[0] >= other[0]:
                    continue
                priority_links.append({
                    "priority_number": core,
                    "members": [
                        {"document_id": pair[0], "source": pair[1][0] if pair[1] else None},
                        {"document_id": other[0], "source": other[1][0] if other[1] else None},
                    ],
                    "rule_id": FAM_PRIORITY_LINK_NOT_FAMILY,
                    "equal_claim_scope": False,
                })

    # singleton documents (one document = one family entry, never same-document)
    for doc in documents:
        if doc["document_id"] in used_docs:
            continue
        families.append({
            "family_key": f"family:doc:{doc['document_id']}",
            "scope": "single local document; not part of any local family",
            "member_count": 1,
            "members": [{
                "document_id": doc["document_id"],
                "title": doc.get("title"),
                "numbers": doc.get("numbers"),
                "source": (doc.get("sources") or ["(none)"])[0],
            }],
            "family_scope": "singleton",
            "exhaustive": False,
            "equal_claim_scope": False,
            "rule_id": FAM_SINGLETON,
            "observed_links": [],
        })

    # observed links still from facsimile text numbers (FAM-LINK-NOT-EXHAUSTIVE)
    observed: dict[str, list[dict[str, Any]]] = {}
    doc_of_core: dict[str, str] = {}
    for doc in documents:
        for num in doc.get("numbers") or []:
            if num.get("number_type") in MERGE_NUMBER_TYPES and num.get("core"):
                doc_of_core.setdefault(str(num["core"]), doc["document_id"])
    for n, rec in enumerate(records):
        if (rec.get("document_type") or "") != "patent_text":
            continue
        text = _read_text(rec.get("source_file"))
        owner = doc_of_rec.get(n)
        for m in re.finditer(r"\b([A-Z]{2})[\s,]*0*([\d,]{5,12}\d)\s*([A-Z]\d*)?\b", text or "", re.I):
            digits = re.sub(r"\D", "", m.group(2))
            core = f"{m.group(1).upper()}{digits}"
            target = doc_of_core.get(core)
            if target and target != owner and owner:
                observed.setdefault(owner, []).append({
                    "number": core,
                    "source": rec.get("source_path") or _find_line(rec.get("source_file"), m.group(0)),
                    "rule_id": FAM_LINK_NOT_EXHAUSTIVE,
                    "exhaustive": False,
                    "equal_claim_scope": False,
                })
    for f in families:
        if f["member_count"] == 1:
            f["observed_links"] = observed.get(f["members"][0]["document_id"], [])
    return families, priority_links


def _find_line(path: Any, needle: str) -> str | None:
    if not path or not needle:
        return None
    try:
        text = _read_text(path)
    except OSError:
        return None
    for i, line in enumerate(text.splitlines(), start=1):
        if needle in line:
            return f"{path}:{i}"
    return None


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


# --- 5.4 legal status patents only, one entry per patent DOCUMENT -----------
def enrich_legal_status(records: list[dict[str, Any]],
                        documents: list[dict[str, Any]],
                        legal_status: list[dict[str, Any]],
                        run_at: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for doc in documents:
        if doc["document_type"] != "patent":
            continue  # 5.4: papers and non-patents never enter legal_status
        recs = [r for r in records
                if (r.get("source_path") or r.get("source_file")) in (doc.get("sources") or [])
                or any(rid == r.get("source_path") for rid in doc.get("sources") or [])]
        observed = None
        source_note = None
        status_source = None
        for r in recs:
            if r.get("observed_legal_status"):
                observed = observed or r["observed_legal_status"]
                source_note = r.get("legal_status_source") or source_note
                status_source = r.get("source_path") or r.get("source_file")
        src = str(source_note or "").lower()
        if not observed:
            register_class = "absent"
            current = None
            rule_id = STATUS_ABSENT
            lag_note = "官方登记簿未核验；现势状态未知"
        elif "official" in src:
            register_class = "official_extract"
            current = observed
            rule_id = STATUS_OFFICIAL
            lag_note = "摘录日期与本地运行时间之间可能存在登记滞后"
        else:
            register_class = "reprint"
            current = None
            rule_id = STATUS_REPRINT
            lag_note = "来源非官方登记摘录；转载/聚合状态不作为现势状态"
        events: list[dict[str, Any]] = []
        for r in recs:
            events.extend(_status_events(r))
        out.append({
            "document_id": doc["document_id"],
            "title": doc.get("title"),
            "numbers": doc.get("numbers"),
            "source": (doc.get("sources") or ["(none)"])[0],
            "register_class": register_class,
            "current_official_status": current,
            "as_of": run_at if register_class != "absent" else None,
            "lag_note": lag_note,
            "events": events,
            "legal_status_source": source_note,
            "rule_id": rule_id,
        })
    return out


def _status_events(rec: dict[str, Any]) -> list[dict[str, Any]]:
    if not rec:
        return []
    text = ""
    if rec.get("text_excerpt"):
        text = rec["text_excerpt"]
    elif rec.get("source_file"):
        text = _read_text(rec.get("source_file"))
    events: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for i, line in enumerate(text.splitlines(), start=1):
        if DATE_RE.search(line) and STATUS_WORD_RE.search(line):
            st = line.strip()
            if st not in [x for x, _ in seen]:
                seen.add((st, ""))
                events.append({
                    "date": re.search(DATE_RE, line).group(0),
                    "quote": st,
                    "source": rec.get("source_path") or _find_line(rec.get("source_file"), st),
                })
    return events


# --- 5.6 action-level review queue -------------------------------------------
def build_review_queue(records: list[dict[str, Any]],
                       documents: list[dict[str, Any]],
                       hits: list[dict[str, Any]],
                       legal_status: list[dict[str, Any]],
                       families: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    ls_by_doc = {}
    hit_docs = {h.get("document_id") for h in hits}
    queue: list[dict[str, Any]] = []
    item_no = 0

    def add(action: str, what: str, where: str, covers: list[str], priority: str) -> None:
        nonlocal item_no
        item_no += 1
        queue.append({
            "item_id": f"RQ-{item_no:03d}",
            "action": action,
            "what": what,
            "where": where,
            "covers": covers,
            "priority": priority,
            "rule_id": REVIEW_QUEUE,
        })

    for doc in documents:
        did = doc["document_id"]
        is_patent = doc["document_type"] == "patent"
        ls = next((x for x in legal_status if x.get("document_id") == did or x.get("source") in (doc.get("sources") or [])), None)
        if is_patent and ls and ls.get("register_class") in ("absent", "reprint"):
            add("verify_status",
                f"核对 {did} 的现势法律状态；本地为 {ls.get('register_class')}，无官方登记摘录",
                did, [f"{did}:status"], "high")
        if is_patent and did in hit_docs and not _doc_has_claim_header(doc):
            add("obtain_claims",
                f"索取 {did} 的授权公告全文权利要求书；本地未见可定位权项文本",
                did, [f"{did}:claims"], "medium")
        for num in doc.get("numbers") or []:
            if num.get("number_type") in ("grant_or_publication", "unknown"):
                add("resolve_number_type",
                    f"确认 {num.get('raw')} 是授权号还是公开号（查 kind code 与公告日）",
                    did, [f"{did}:number:{num.get('normalized')}"], "medium")
        if doc.get("license") and _is_red(doc["license"]):
            add("review_restricted",
                f"红标来源 {did}：确认授权范围后再决定是否展示原文",
                did, [f"{did}:license"], "high")
    for family in families:
        if family["member_count"] >= 2:
            members = [m["document_id"] for m in family["members"]]
            add("confirm_family",
                f"在官方登记簿核对 {family['family_key']} 的共享优先权与族成员",
                members[0], [f"{m}:family" for m in members], "medium")
    return queue, len(queue)


def _doc_has_claim_header(doc: dict[str, Any]) -> bool:
    for src in doc.get("sources") or []:
        p = str(src).split(":", 1)[0]
        text = _read_text(p)
        if CLAIM_HEADER_RE.search(text):
            return True
    return False


def _is_red(license_note: Any) -> bool:
    return bool(license_note) and any(k in str(license_note).lower() for k in RED_KEYWORDS)


# --- enrich queries / hits / authorization / evidence -----------------------
def enrich_queries(queries: list[dict[str, Any]],
                   core_type: dict[str, str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for q in queries:
        q2 = dict(q)
        numbers = []
        for num in q.get("numbers") or []:
            if num.get("number_type") == "unknown":
                num["number_type"] = core_type.get(str(num.get("core") or ""), "grant_or_publication")
            numbers.append(num)
        q2["numbers"] = numbers
        ipc = q.get("ipc") or []
        terms = _terms(q.get("query"))
        applicant = q.get("applicant") or q.get("assignee") or None
        qtype = (q.get("type") or "").lower()
        if qtype == "number" or numbers:
            q2["expression"] = [{
                "literature_class": "patent",
                "numbers": numbers,
                "terms": terms,
                "ipc_cpc": ipc,
                "applicant": applicant,
            }]
        else:
            q2["expression"] = [
                {"literature_class": "patent", "numbers": [], "terms": terms,
                 "ipc_cpc": ipc, "applicant": applicant},
                {"literature_class": "technical", "numbers": [], "terms": terms,
                 "ipc_cpc": [], "applicant": None},
            ]
        out.append(q2)
    return out


def enrich_hits(hits: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    degrade_info: dict[str, Any] = {}
    out: list[dict[str, Any]] = []
    for h in hits:
        h2 = dict(h)
        h2["literature_class"] = "patent" if h2.get("document_type") in ("patent", "patent_text") else "technical"
        if _is_red(h2.get("license")):
            kept = [k for k in RED_KEEP_FIELDS if k in h2]
            removed = [k for k in CANDIDATE_FIELDS if k not in RED_KEEP_FIELDS]
            h2 = {k: h2[k] for k in kept}
            degrade_info[h2.get("document_id")] = (kept, removed)
        out.append(h2)
    return out, degrade_info


def enrich_authorization(authorization: list[dict[str, Any]],
                         documents: list[dict[str, Any]],
                         degrade_info: dict[str, Any]) -> list[dict[str, Any]]:
    # degrade_info is keyed by document_id; map each record source to its document
    source_to_doc: dict[str, str] = {}
    for doc in documents:
        for src in doc.get("sources") or []:
            source_to_doc[src] = doc["document_id"]
    out = []
    for a in authorization:
        a2 = dict(a)
        if a2.get("grade") == "red":
            doc_id = source_to_doc.get(a2.get("source")) or a2.get("document_id")
            kept, removed = degrade_info.get(doc_id, (list(RED_KEEP_FIELDS), []))
            if not removed:
                removed = [k for k in CANDIDATE_FIELDS if k not in RED_KEEP_FIELDS]
            a2["degraded_capabilities"] = removed
            a2["displayed_fields"] = kept
            a2["rule_id"] = AUTH_RED_DEGRADE
        out.append(a2)
    return out


def _claim_text_of(rec: dict[str, Any]) -> str:
    """Full text of a source record: kept text, or re-read from its file.

    PDF facsimiles are read back through the same extractor run.py used, so a
    scanned original is scanned for claims even though only 2000 chars are
    kept in text_excerpt.
    """
    text = rec.get("text_full") or ""
    if text:
        return text
    path = rec.get("source_file")
    if not path:
        return ""
    p = Path(str(path))
    if p.suffix.lower() == ".pdf":
        try:
            import run as runmod  # type: ignore
            extracted, _note = runmod.pdf_text(p)
            if extracted:
                return extracted
        except Exception:  # noqa: BLE001 — fall back to plain read
            pass
    return _read_text(path)


def _doc_of_records(documents: list[dict[str, Any]]) -> dict[int, str]:
    """record index (0-based, from record_ids 'rN') -> document_id."""
    out: dict[int, str] = {}
    for doc in documents:
        for rid in doc.get("record_ids") or []:
            m = re.match(r"r(\d+)$", str(rid))
            if m:
                out[int(m.group(1)) - 1] = doc["document_id"]
    return out


def _record_kind_date(rec: dict[str, Any]) -> tuple[str, str]:
    kinds = [str(n.get("kind") or "").upper() for n in rec.get("numbers") or []]
    types = [str(n.get("number_type") or "") for n in rec.get("numbers") or []]
    if any(k.startswith("B") for k in kinds) or "grant" in types:
        return "grant", str(rec.get("grant_date") or rec.get("year") or "undated")
    if any(k.startswith("A") for k in kinds) or "publication" in types:
        return "publication", str(rec.get("publication_date") or rec.get("year") or "undated")
    return "unspecified", str(rec.get("grant_date") or rec.get("publication_date")
                              or rec.get("year") or "undated")


def _layout_ratio(text: str) -> float:
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if not lines:
        return 0.0
    return round(sum(1 for l in lines if WIDE_GAP_RE.search(l)) / len(lines), 3)


def _raw_pdf_text(path: Any) -> str | None:
    import shutil
    import subprocess
    if not path or not shutil.which("pdftotext"):
        return None
    try:
        proc = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(path), "-"],
                              check=False, capture_output=True, timeout=60)
        if proc.returncode == 0:
            return proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def _items_after_header(lines: list[str], start: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for k in range(start, len(lines)):
        m = CLAIM_ITEM_RE.match(lines[k]) or CLAIM_N_RE.match(lines[k])
        if m:
            if cur:
                items.append(cur)
            rest = m.group(2).strip() if m.groups() and len(m.groups()) >= 2 and m.group(2) else ""
            cur = {"claim_no": int(m.group(1)), "line": k + 1,
                   "parts": [rest] if rest else []}
            continue
        if cur is not None and lines[k].strip():
            cur["parts"].append(lines[k].strip())
    if cur:
        items.append(cur)
    return items


def build_claims(records: list[dict[str, Any]],
                 documents: list[dict[str, Any]] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Locate claims in every text-bearing source (JSON text, txt, PDF).

    Each claim keeps doc_id, claim_no, version_id (doc_id:kind:date), a
    file:line locator, a verbatim quote and equal_scope:false. Two versions of
    one document (A text vs B text) are never merged. Claim recognition
    failures are reported as claim_text_absent with the tried sources.
    """
    claims: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    extraction: list[dict[str, Any]] = []
    doc_of = _doc_of_records(documents or [])
    saw_any_text = False
    tried: list[str] = []

    for idx, rec in enumerate(records):
        dtype = str(rec.get("document_type") or "")
        if dtype not in ("patent", "patent_text", "facsimile") and not rec.get("claims_excerpt"):
            continue
        text = _claim_text_of(rec)
        source_file = rec.get("source_file")
        from_structured = False
        if not text and rec.get("claims_excerpt"):
            text = str(rec["claims_excerpt"])
            from_structured = True
        if not text:
            continue
        saw_any_text = True
        tried.append(str(source_file))
        doc_id = doc_of.get(idx) or f"DOC-REC-r{idx+1}"
        kind, date = _record_kind_date(rec)
        version_id = f"{doc_id}:{kind}:{date}"

        # two-column risk + -raw re-extraction for PDFs
        ratio = _layout_ratio(text)
        risk = "two_column_suspected" if ratio > 0.30 else None
        variants = None
        chosen = None
        if risk and str(source_file).lower().endswith(".pdf"):
            raw_text = _raw_pdf_text(source_file)
            if raw_text is not None:
                def _ws(s: str) -> str:
                    return re.sub(r"\s+", " ", s).strip()
                variants = [
                    {"mode": "layout", "chars": len(text)},
                    {"mode": "raw", "chars": len(raw_text)},
                ]
                if _ws(raw_text) != _ws(text):
                    chosen = "raw"
                    text = raw_text
                else:
                    chosen = "layout"
        meta = {"doc_id": doc_id, "version_id": version_id, "wide_gap_ratio": ratio}
        if risk:
            meta["layout_risk"] = risk
        if variants:
            meta["extraction_variants"] = variants
            meta["chosen"] = chosen
        if source_file:
            meta["source"] = str(source_file)
        extraction.append(meta)

        lines = text.splitlines()
        header_lines = [i for i, l in enumerate(lines) if CLAIM_HEADER_RE.search(l)]
        if header_lines:
            for hi in header_lines:
                scan_from = hi if (CLAIM_ITEM_RE.match(lines[hi]) or CLAIM_N_RE.match(lines[hi])) else hi + 1
                for item in _items_after_header(lines, scan_from):
                    quote = " ".join(p for p in item["parts"] if p)
                    if not quote and 0 < item["line"] <= len(lines):
                        quote = lines[item["line"] - 1].strip()
                    if not quote:
                        continue
                    if len(quote) > 240:
                        quote = quote[:240]
                    locator = f"{source_file}:{item['line']}"
                    claims.append({
                        "doc_id": doc_id,
                        "claim_no": item["claim_no"],
                        "version_id": version_id,
                        "document_kind": kind,
                        "locator": locator,
                        "quote": quote,
                        "excerpt": quote,
                        "quote_integrity": ("includes_boundary_marker"
                                            if OCR_BOUNDARY_RE.search(quote) else "verbatim"),
                        "equal_scope": False,
                        "rule_id": CLAIM_LOCATE,
                        "source": locator,
                    })
        if rec.get("claims_excerpt"):
            needle = str(rec["claims_excerpt"])[:120]
            loc = _find_line(source_file, needle) or f"{source_file}:1"
            claims.append({
                "doc_id": doc_id,
                "claim_no": None,
                "version_id": version_id,
                "document_kind": kind,
                "locator": loc,
                "quote": str(rec["claims_excerpt"])[:240],
                "excerpt": str(rec["claims_excerpt"])[:240],
                "quote_integrity": ("includes_boundary_marker"
                                    if OCR_BOUNDARY_RE.search(str(rec["claims_excerpt"]))
                                    else "verbatim"),
                "equal_scope": False,
                "rule_id": CLAIM_LOCATE,
                "source": loc,
                "from_structured_field": "claims_excerpt",
            })

    # one (version, claim_no) pair appears once; keep the first locator
    seen: set[tuple[str, Any]] = set()
    uniq: list[dict[str, Any]] = []
    for c in claims:
        key = (str(c.get("version_id")), str(c.get("claim_no")))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)

    if not uniq:
        notes.append({
            "kind": "claim_text_absent",
            "detail": ("no claim header (What is claimed is / The invention claimed is / "
                       "Claims / Claim N / 权利要求) found in: "
                       + (", ".join(dict.fromkeys(tried)) if tried else "no text source")),
        })
    return uniq, notes, extraction


def legacy_build_claims(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """v1.3.0 claim locator, kept verbatim as the E2 fallback path."""
    claims: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    saw_header = False
    for rec in records:
        text = ""
        if rec.get("document_type") == "patent_text":
            text = _read_text(rec.get("source_file")) or rec.get("text_excerpt") or ""
        lines = text.splitlines()
        header_lines = [i for i, line in enumerate(lines) if CLAIM_HEADER_RE.search(line)]
        if header_lines:
            saw_header = True
        for hi in header_lines:
            for item in _items_after_header(lines, hi + 1):
                quote = " ".join(p for p in item["parts"] if p)
                if not quote and 0 < item["line"] <= len(lines):
                    quote = lines[item["line"] - 1].strip()
                if len(quote) > 240:
                    quote = quote[:240]
                locator = f"{rec.get('source_file')}:{item['line']}"
                claims.append({
                    "claim_no": item["claim_no"],
                    "locator": locator,
                    "excerpt": quote,
                    "quote": quote,
                    "equal_scope": False,
                    "rule_id": CLAIM_LOCATE,
                    "source": locator,
                })
        if rec.get("claims_excerpt"):
            needle = str(rec["claims_excerpt"])[:120]
            loc = _find_line(rec.get("source_file"), needle) or f"{rec.get('source_file')}:1"
            claims.append({
                "claim_no": None,
                "locator": loc,
                "excerpt": rec["claims_excerpt"],
                "quote": rec["claims_excerpt"],
                "equal_scope": False,
                "rule_id": CLAIM_LOCATE,
                "source": loc,
                "from_structured_field": "claims_excerpt",
            })
            saw_header = True
    if not saw_header:
        notes.append({"kind": "claim_text_absent",
                      "detail": "no claim header found in local text"})
    return claims, notes


def build_evidence(evidence: list[dict[str, Any]], claims: list[dict[str, Any]]) -> dict[str, Any]:
    entries = []
    for e in evidence:
        e2 = dict(e)
        reasons = e2.get("reasons") or []
        if any(str(r).startswith("number:") for r in reasons):
            e2["rule_id"] = "NUMBER-MATCH"
            e2["input_fields"] = ["numbers"]
        elif any("ipc" in str(r) or "keyword" in str(r) for r in reasons):
            e2["rule_id"] = "TOPIC-MATCH"
            e2["input_fields"] = ["title", "abstract", "ipc_cpc", "applicants", "inventors"]
        else:
            e2["rule_id"] = "MATCH"
            e2["input_fields"] = ["title", "abstract", "numbers"]
        entries.append(e2)
    return {
        "entries": entries,
        "claims": claims,
        "field_map": FIELD_MAP,
        "method": {
            "name": "local-patent-tech-v1",
            "boundary": {
                "not": ["商用专利数据库", "在线登记簿", "自由实施意见", "侵权意见", "价值评估"],
                "comparison_objects": [
                    "commercial patent database",
                    "generic retrieval agent",
                    "manual search",
                ],
                "limits": [
                    "没有官方登记摘录时现势状态保持 null",
                    "看到的链接不是穷尽同族，也不是权利要求范围等同",
                    "WO/OCR 粘连边界按原文保留",
                ],
            },
        },
    }


# ---------------------------------------------------------------------------
# v1.4.0 E3: conclusion objects (answers[] + coverage_matrix) and guards
# ---------------------------------------------------------------------------
FACETS = ("target_patent", "family", "technical_literature",
          "legal_status_and_scope", "access_limits")
STATUS_TRIGGERS = ("有效", "在审", "失效", "in force", "active", "pending", "expired")
LEGAL_TRIGGERS = ("侵权", "自由实施", "FTO", "infringement", "freedom to operate")
NEG_BEFORE = ("不能", "无法", "不构成", "不支持", "未", "不", "无", "非", "缺", "not ", "no ", "without ", "never ")


def _split_sentences(text: str) -> list[str]:
    return [p for p in re.split(r"(?<=[。；;！？!?])", text or "") if p.strip()]


def _has_unnegated(text: str, triggers: tuple[str, ...]) -> bool:
    low = (text or "").lower()
    for trig in triggers:
        t = trig.lower()
        if t.isascii():
            positions = [m.start() for m in re.finditer(r"\b" + re.escape(t) + r"\b", low)]
        else:
            positions, start = [], 0
            while True:
                i = low.find(t, start)
                if i < 0:
                    break
                positions.append(i)
                start = i + len(t)
        for i in positions:
            if t == "有效" and low[i:i + 3] == "有效性":
                continue
            if any(neg in low[max(0, i - 8):i] for neg in NEG_BEFORE):
                continue
            return True
    return False


def run_guards(answers: list[dict[str, Any]], official_doc_ids: set[str]) -> dict[str, Any]:
    """Drop unsupported status words / legal conclusions from conclusion fields."""
    blocked = {"status": 0, "legal": 0}
    for ans in answers:
        official = bool(set(ans.get("_hit_doc_ids") or []) & official_doc_ids)
        for field in ("conclusion",):
            kept = []
            for s in _split_sentences(ans.get(field) or ""):
                if _has_unnegated(s, LEGAL_TRIGGERS):
                    blocked["legal"] += 1
                    continue
                if not official and _has_unnegated(s, STATUS_TRIGGERS):
                    blocked["status"] += 1
                    continue
                kept.append(s)
            ans[field] = "".join(kept)
        for cs in ans.get("cannot_support") or []:
            kept = []
            for s in _split_sentences(cs.get("why") or ""):
                if _has_unnegated(s, LEGAL_TRIGGERS):
                    blocked["legal"] += 1
                    continue
                if not official and _has_unnegated(s, STATUS_TRIGGERS):
                    blocked["status"] += 1
                    continue
                kept.append(s)
            cs["why"] = "".join(kept)
    return {"blocked": blocked["status"] + blocked["legal"],
            "blocked_status_claims": blocked["status"],
            "blocked_legal_conclusions": blocked["legal"]}


def build_answers(queries: list[dict[str, Any]],
                  hits: list[dict[str, Any]],
                  documents: list[dict[str, Any]],
                  records: list[dict[str, Any]],
                  families: list[dict[str, Any]],
                  legal_status: list[dict[str, Any]],
                  claims: list[dict[str, Any]],
                  number_conflicts: list[dict[str, Any]],
                  review_queue: list[dict[str, Any]],
                  red_sources: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    doc_by_id = {d["document_id"]: d for d in documents}
    claims_docs = {c.get("doc_id") for c in claims}
    official_docs = {ls.get("document_id") for ls in legal_status
                     if ls.get("register_class") == "official_extract"
                     and ls.get("current_official_status")}
    fam_docs = {m.get("document_id") for f in families if f.get("member_count", 1) >= 2
                for m in f.get("members") or []}
    answers: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []

    for q in queries:
        qid = q["id"]
        q_hits = [h for h in hits if h.get("query_id") == qid]
        hit_ids = [h.get("document_id") for h in q_hits]
        hit_set = set(hit_ids)
        hit_docs = [doc_by_id[x] for x in hit_ids if x in doc_by_id]
        patent_hits = [d for d in hit_docs if d.get("document_type") == "patent"]
        technical_hits = [d for d in hit_docs if d.get("document_type") == "technical"]
        excluded = 0
        for d in documents:
            if d["document_id"] not in hit_set:
                excluded += max(1, len(d.get("record_ids") or [1]))
        q_families = [f for f in families
                      if f.get("member_count", 1) >= 2
                      and any(m.get("document_id") in hit_set for m in f.get("members") or [])]
        official_avail = sum(1 for d in patent_hits if d["document_id"] in official_docs)
        claims_avail = sum(1 for d in hit_docs if d["document_id"] in claims_docs)
        restricted = sum(1 for d in hit_docs if d["document_id"] in red_sources)
        facts = {
            "records_considered": len(records),
            "documents_matched": len(q_hits),
            "patent_hits": len(patent_hits),
            "technical_hits": len(technical_hits),
            "excluded": excluded,
            "families": len(q_families),
            "official_status_available": official_avail,
            "claims_available": claims_avail,
            "restricted_sources": restricted,
        }

        is_number = q.get("type") == "number" or bool(q.get("numbers"))
        target = ("covered" if patent_hits else "not_covered",
                  [d["document_id"] for d in patent_hits],
                  None if patent_hits else "目标号码未在本地语料命中")
        fam = (("partial", [f["family_key"] for f in q_families],
                "同族仅本地共享优先权证据；扩展族需外部登记数据")
               if q_families else
               ("not_covered", [], "本地未见共享优先权证据" if patent_hits else "无专利命中，同族核验不适用"))
        if technical_hits:
            tech = ("covered", [d["document_id"] for d in technical_hits], None)
        elif any(d.get("document_type") == "technical" for d in documents):
            tech = ("partial", [], "语料含技术文献但本查询未命中")
        else:
            tech = ("not_covered", [], "本地语料无技术文献")
        if patent_hits:
            miss_status = [d["document_id"] for d in patent_hits if d["document_id"] not in official_docs]
            miss_claims = [d["document_id"] for d in patent_hits if d["document_id"] not in claims_docs]
            if not miss_status and not miss_claims:
                scope = ("covered", [d["document_id"] for d in patent_hits], None)
            else:
                gaps = []
                if miss_status:
                    gaps.append("缺官方登记摘录: " + ",".join(miss_status))
                if miss_claims:
                    gaps.append("缺可定位权项文本: " + ",".join(miss_claims))
                scope = ("partial", [d["document_id"] for d in patent_hits], "; ".join(gaps))
        else:
            scope = ("not_covered", [], "无专利命中，状态与范围核验不适用")
        if restricted:
            access = ("partial", sorted(red_sources)[:5], "红标来源已降级展示")
        else:
            access = ("covered", ["authorization[]"], None)

        cov = {"query_id": qid}
        for name, (status, basis, gap) in (
                ("target_patent", target), ("family", fam),
                ("technical_literature", tech), ("legal_status_and_scope", scope),
                ("access_limits", access)):
            cov[name] = {"status": status, "basis": basis, "gap": gap}
        coverage.append(cov)

        q_conflicts = [c for c in number_conflicts
                       if any(c.get("raw") in [n.get("raw") for n in d.get("numbers") or []]
                              for d in hit_docs)]
        all_covered = all(cov[f]["status"] == "covered" for f in FACETS)
        if not q_hits:
            grade = "C_不可用于决策"
        elif (not patent_hits and is_number) or q_conflicts:
            grade = ("C_不可用于决策" if not patent_hits else "B_线索级")
        elif patent_hits and not q_conflicts and official_avail == len(patent_hits) \
                and claims_avail >= len(patent_hits) and all_covered:
            grade = "A_可核对"
        else:
            grade = "B_线索级"

        s1 = (f"本地语料 {facts['records_considered']} 条记录中，本查询命中 "
              f"{facts['documents_matched']} 篇文献（{facts['patent_hits']} 件专利、"
              f"{facts['technical_hits']} 篇技术文献）。")
        if patent_hits:
            ids = "、".join(d["document_id"] for d in patent_hits[:3])
            status_part = ("现势法律状态有官方登记摘录" if official_avail == len(patent_hits)
                           else "现势法律状态无官方登记摘录")
            if claims_avail == 0:
                claim_part = "权利要求未见可定位文本"
            elif claims_avail < len(patent_hits):
                claim_part = "权利要求仅部分文献可定位"
            else:
                claim_part = "权利要求可定位"
            s2 = f"目标文献 {ids} 的{status_part}，{claim_part}。"
        else:
            s2 = "本查询未命中专利文献，法律状态与权项核验不适用。"
        if grade.startswith("A"):
            s3 = "该结果可在标注口径内用于研发决策参考。"
        elif grade.startswith("B"):
            s3 = "该结果可用于技术线索，不能用于有效性或范围判断。"
        else:
            s3 = "该结果不可用于决策，需补充材料后重查。"

        cannot: list[dict[str, Any]] = []
        if patent_hits and official_avail < len(patent_hits):
            cannot.append({
                "claim": "现势法律状态",
                "why": "本地材料缺少官方登记摘录，转载页与号码形态都不能替代登记核验",
                "missing": "官方登记簿摘录（USPTO Patent Center / EPO Register）及查询日期",
            })
        if patent_hits:
            cannot.append({
                "claim": "扩展同族",
                "why": "同族归并只用了本地共享优先权证据，未接入外部族数据",
                "missing": "DocDB/INPADOC 扩展族数据",
            })
        if patent_hits and claims_avail < len(patent_hits):
            cannot.append({
                "claim": "权利要求范围",
                "why": "本地未见可定位权项全文，范围边界无法核对",
                "missing": "授权公告全文权利要求书",
            })
        cannot.append({
            "claim": "侵权与自由实施判断",
            "why": "课题边界排除此类法律判断，本地语料也不含技术特征比对事实",
            "missing": "实施行为证据、官方授权公告全文、专业法律意见",
        })
        cannot.append({
            "claim": "专利价值评估",
            "why": "课题不做价值评估，本地语料缺少市场、实施与许可数据",
            "missing": "市场与许可数据、评估模型",
        })

        next_checks = []
        for item in review_queue:
            covers = item.get("covers") or []
            if any(str(c).split(":")[0] in hit_set for c in covers) or not hit_set:
                next_checks.append({"action": item.get("action"),
                                    "target": item.get("where"),
                                    "covers": covers})
        answers.append({
            "query_id": qid,
            "question": q.get("query"),
            "facts": facts,
            "conclusion_grade": grade,
            "conclusion": s1 + s2 + s3,
            "cannot_support": cannot,
            "next_checks": next_checks,
            "_hit_doc_ids": hit_ids,
        })

    guards = run_guards(answers, official_docs)
    for a in answers:
        a.pop("_hit_doc_ids", None)
    return answers, coverage, guards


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


# ---------------------------------------------------------------------------
# main entry
# ---------------------------------------------------------------------------
def apply_gains(ctx: dict[str, Any]) -> dict[str, Any]:
    records: list[dict[str, Any]] = ctx["records"]
    queries: list[dict[str, Any]] = ctx["queries"]
    hits: list[dict[str, Any]] = ctx["hits"]
    legal_status: list[dict[str, Any]] = ctx["legal_status"]
    authorization: list[dict[str, Any]] = ctx["authorization"]
    evidence: list[dict[str, Any]] = ctx["evidence"]
    sources: list[dict[str, Any]] = ctx.get("sources", [])
    run_at: str = ctx.get("run_at") or ""

    # 5.3: one number_type per core (records + queries)
    number_conflicts, core_type = retype_all_numbers(records, queries)

    # 5.1: records -> documents
    documents = build_documents(records)

    # matching over documents (deduplicated candidates)
    doc_hits, doc_evidence = match_documents(queries, documents)

    # 5.2: families between documents
    families, priority_links = compute_families(records, documents)

    # 5.4: legal status patents only, one entry per patent document
    new_legal_status = enrich_legal_status(records, documents, legal_status, run_at)

    new_queries = enrich_queries(queries, core_type)
    new_hits, degrade_info = enrich_hits(doc_hits)
    new_authorization = enrich_authorization(authorization, documents, degrade_info)

    # E2 (claims from every text source, incl. scanned PDFs) and E3 (conclusion
    # objects). Each is guarded on its own: if either new module raises, the
    # result falls back to the exact v1.3.0 shape and records the failure.
    extra_notes: list[dict[str, Any]] = []
    claim_extraction: list[dict[str, Any]] = []
    guards: dict[str, Any] = {"blocked": 0, "blocked_status_claims": 0,
                              "blocked_legal_conclusions": 0}
    answers: list[dict[str, Any]] = []
    coverage_matrix: list[dict[str, Any]] = []
    conclusion_ok = False
    try:
        claims, claim_notes, claim_extraction = build_claims(records, documents)
    except Exception as exc:  # noqa: BLE001 — fall back to the v1.3.0 locator
        claims, claim_notes = legacy_build_claims(records)
        extra_notes.append({"kind": "robust_failed",
                            "detail": f"schema/PDF claim scanning failed, v1.3.0 locator used: {exc}"})

    # 5.6: action-level review queue
    review_queue, review_count = build_review_queue(
        records, documents, new_hits, new_legal_status, families)

    try:
        red_sources = {str(d.get("document_id")) for d in documents
                       if _is_red(d.get("license"))}
        answers, coverage_matrix, guards = build_answers(
            new_queries, new_hits, documents, records, families,
            new_legal_status, claims, number_conflicts, review_queue, red_sources)
        conclusion_ok = True
    except Exception as exc:  # noqa: BLE001 — deliver the v1.3.0 field set
        answers, coverage_matrix, guards = [], [], {"blocked": 0,
                                                    "blocked_status_claims": 0,
                                                    "blocked_legal_conclusions": 0}
        extra_notes.append({"kind": "conclusion_failed",
                            "detail": f"conclusion layer failed and was skipped: {exc}"})

    evidence_records = build_evidence(doc_evidence, claims)
    evidence_records["claim_extraction"] = claim_extraction
    evidence_records["method"]["guards"] = guards
    new_sources = enrich_sources(sources, run_at)

    extra_notes = extra_notes + list(claim_notes)
    if guards.get("blocked"):
        extra_notes.append({
            "kind": "conclusion_guard",
            "detail": (f"{guards['blocked']} unsupported status/legal sentence(s) removed from "
                       "conclusion fields (quotes untouched)"),
        })
    if not doc_hits:
        extra_notes.append({"kind": "empty_result",
                            "detail": "no local documents matched the extracted queries; no records were invented"})

    return {
        "queries": new_queries,
        "hits": new_hits,
        "families": families,
        "priority_links": priority_links,
        "legal_status": new_legal_status,
        "authorization": new_authorization,
        "evidence_records": evidence_records,
        "review_queue": review_queue,
        "human_review_item_count": review_count,
        "status_notes": extra_notes,
        "sources": new_sources,
        "documents": documents,
        "number_conflicts": number_conflicts,
        "answers": answers,
        "coverage_matrix": coverage_matrix,
        "guards": guards,
        "conclusion_ok": conclusion_ok,
    }