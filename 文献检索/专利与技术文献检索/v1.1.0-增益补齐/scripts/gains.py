#!/usr/bin/env python3
"""Gains enrichment for v1.1.0.

Called by run.py after the parent probe has built records / queries / hits /
families / legal_status / authorization / evidence, and before result.json is
written. This module only adds the 使用增益 and 创新增益 fields required by the
second-round brief. It performs no model requests and no outbound HTTP.

The parent shape is preserved; every addition is keyed off fields the parent
already computed, so a failure here lets run.py fall back to the parent result.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# rule ids (stable)
# ---------------------------------------------------------------------------
QUERY_CLASS = "QUERY-CLASS"
FAM_SIMPLE = "FAM-SIMPLE"
FAM_SAME_DOC = "FAM-SAME-DOC"
FAM_SINGLETON = "FAM-SINGLETON"
FAM_LINK_NOT_EXHAUSTIVE = "FAM-LINK-NOT-EXHAUSTIVE"
FAM_PRIORITY_LINK_NOT_FAMILY = "FAM-PRIORITY-LINK-NOT-FAMILY"
STATUS_OFFICIAL = "STATUS-OFFICIAL"
STATUS_REPRINT = "STATUS-REPRINT"
STATUS_ABSENT = "STATUS-ABSENT"
CLAIM_LOCATE = "CLAIM-LOCATE"
AUTH_RED_DEGRADE = "AUTH-RED-DEGRADE"
REVIEW_QUEUE = "HUMAN-REVIEW"

RED_KEYWORDS = ("restricted", "paywall", "confidential", "login")
RED_KEEP_FIELDS = [
    "title", "numbers", "source", "document_type", "literature_class",
    "rank", "query_id",
]
CANDIDATE_FIELDS = [
    "rank", "query_id", "document_type", "title", "numbers", "doi",
    "inventors", "applicants", "ipc_cpc", "year", "source",
    "relevance_reasons", "observed_legal_status",
    "official_legal_status_verified", "license", "family_id",
    "literature_class",
]

CLAIM_HEADER_RE = re.compile(
    r"(?i)(What\s+is\s+claimed|\bClaims\b|\bClaim\s*\d+\b|权利要求)"
)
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
    {"source_key": "priority_number", "output_field": "numbers[number_type=priority]"},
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


def _terms(text: Any) -> list[str]:
    return sorted({
        t for t in re.split(r"[^a-z0-9]+", (text or "").lower())
        if len(t) >= 3 and t not in STOPWORDS
    })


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


def _find_line(path: Any, needle: str) -> str:
    locator = f"{path}:1"
    if needle and path:
        text = _read_text(path)
        for i, line in enumerate(text.splitlines(), start=1):
            if needle in line:
                locator = f"{path}:{i}"
                break
    return locator


def _literature_class(document_type: Any) -> str:
    dt = (document_type or "").lower()
    return "patent" if dt in ("patent", "patent_text") else "technical"


def _is_red(license_note: Any) -> bool:
    return bool(license_note) and any(
        k in str(license_note).lower() for k in RED_KEYWORDS
    )


# ---------------------------------------------------------------------------
# 1. query expressions
# ---------------------------------------------------------------------------
def enrich_queries(queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for q in queries:
        q2 = dict(q)
        numbers = q.get("numbers") or []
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
                {
                    "literature_class": "patent",
                    "numbers": [],
                    "terms": terms,
                    "ipc_cpc": ipc,
                    "applicant": applicant,
                },
                {
                    "literature_class": "technical",
                    "numbers": [],
                    "terms": terms,
                    "ipc_cpc": [],
                    "applicant": None,
                },
            ]
        out.append(q2)
    return out


# ---------------------------------------------------------------------------
# 2. candidate literature_class + red degrade
# ---------------------------------------------------------------------------
def enrich_hits(hits: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Returns (enriched_hits, degrade_info) where degrade_info maps source -> (kept, removed)."""
    degrade_info: dict[str, Any] = {}
    out: list[dict[str, Any]] = []
    for h in hits:
        h2 = dict(h)
        h2["literature_class"] = _literature_class(h2.get("document_type"))
        if _is_red(h2.get("license")):
            kept = [k for k in RED_KEEP_FIELDS if k in h2]
            removed = [k for k in CANDIDATE_FIELDS if k not in RED_KEEP_FIELDS]
            h2 = {k: h2[k] for k in kept}
            degrade_info[h.get("source")] = (kept, removed)
        out.append(h2)
    return out, degrade_info


# ---------------------------------------------------------------------------
# 3. family scope + observed links + priority links
# ---------------------------------------------------------------------------
def compute_families(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    n = len(records)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    # rule 1: FAM-SIMPLE by structured family_id
    fam_map: dict[str, int] = {}
    for i, rec in enumerate(records):
        fid = rec.get("family_id")
        if fid:
            key = str(fid)
            if key in fam_map:
                union(i, fam_map[key])
            else:
                fam_map[key] = i

    # structured pub/grant/app cores
    structured_cores: dict[str, int] = {}
    for i, rec in enumerate(records):
        if rec.get("document_type") in ("patent", "scientific_paper"):
            for num in rec.get("numbers") or []:
                if num.get("number_type") in ("publication", "grant", "application") and num.get("core"):
                    structured_cores.setdefault(str(num["core"]), i)

    # rule 2: FAM-SAME-DOC; text records join only via their own number
    # (a core that a structured record already owns)
    core_owners: dict[str, set[int]] = {}
    for i, rec in enumerate(records):
        if rec.get("document_type") in ("patent", "scientific_paper"):
            for num in rec.get("numbers") or []:
                if num.get("number_type") in ("publication", "grant", "application") and num.get("core"):
                    core_owners.setdefault(str(num["core"]), set()).add(i)
    for i, rec in enumerate(records):
        if rec.get("document_type") == "patent_text":
            for num in rec.get("numbers") or []:
                if num.get("number_type") in ("publication", "grant", "application") and str(num.get("core")) in core_owners:
                    core_owners[str(num["core"])].add(i)
    for core, idxs in core_owners.items():
        if len(idxs) > 1:
            it = iter(idxs)
            first = next(it)
            for j in it:
                union(first, j)

    # assign families
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    fam_rule: dict[int, str] = {}
    for root, idxs in groups.items():
        ids = {str(records[i].get("family_id")) for i in idxs if records[i].get("family_id")}
        if len(ids) > 1 or (len(ids) == 1 and len(idxs) > 1):
            fam_rule[root] = FAM_SIMPLE
        elif len(idxs) > 1:
            fam_rule[root] = FAM_SAME_DOC
        else:
            fam_rule[root] = FAM_SINGLETON

    # observed links (non-own text numbers) attached to a family root
    observed: dict[int, list[dict[str, Any]]] = {}
    for i, rec in enumerate(records):
        if rec.get("document_type") != "patent_text":
            continue
        text = _read_text(rec.get("source_file"))
        for num in rec.get("numbers") or []:
            core = str(num.get("core") or "")
            own = core and core in core_owners
            if own:
                continue
            observed.setdefault(find(i), []).append({
                "number": num,
                "source": rec.get("source_path") or _find_line(rec.get("source_file"), num.get("raw") or ""),
                "rule_id": FAM_LINK_NOT_EXHAUSTIVE,
                "exhaustive": False,
                "equal_claim_scope": False,
            })

    # priority links: two different families share a structured priority core
    priority_owner: dict[str, int] = {}
    priority_links: list[dict[str, Any]] = []
    for i, rec in enumerate(records):
        for num in rec.get("numbers") or []:
            if num.get("number_type") == "priority" and num.get("core"):
                core = str(num["core"])
                if core in priority_owner:
                    other = priority_owner[core]
                    if find(i) != find(other):
                        priority_links.append({
                            "priority_number": num,
                            "members": [
                                {
                                    "title": records[other].get("title"),
                                    "numbers": records[other].get("numbers"),
                                    "source": records[other].get("source_path"),
                                },
                                {
                                    "title": rec.get("title"),
                                    "numbers": rec.get("numbers"),
                                    "source": rec.get("source_path"),
                                },
                            ],
                            "rule_id": FAM_PRIORITY_LINK_NOT_FAMILY,
                            "equal_claim_scope": False,
                        })
                else:
                    priority_owner[core] = i

    families: list[dict[str, Any]] = []
    for root, idxs in groups.items():
        members = []
        for i in sorted(idxs):
            rec = records[i]
            members.append({
                "title": rec.get("title"),
                "numbers": rec.get("numbers"),
                "source": rec.get("source_path"),
            })
        families.append({
            "family_key": f"family:{root}",
            "scope": "local-shared-number-core-or-family-id-only; not extended family; not exhaustive",
            "member_count": len(members),
            "members": members,
            "family_scope": "simple-local" if fam_rule[root] == FAM_SIMPLE
                            else "same-document" if fam_rule[root] == FAM_SAME_DOC
                            else "singleton",
            "exhaustive": False,
            "equal_claim_scope": False,
            "rule_id": fam_rule[root],
            "observed_links": observed.get(root, []),
        })
    return families, priority_links


# ---------------------------------------------------------------------------
# 4. legal status register class
# ---------------------------------------------------------------------------
def enrich_legal_status(records: list[dict[str, Any]], legal_status: list[dict[str, Any]], run_at: str) -> list[dict[str, Any]]:
    by_source = {rec.get("source_path"): rec for rec in records}
    out: list[dict[str, Any]] = []
    for ls in legal_status:
        rec = by_source.get(ls.get("source"))
        observed = (rec or {}).get("observed_legal_status") or ls.get("observed_legal_status")
        source_note = (rec or {}).get("legal_status_source") or ls.get("legal_status_source")
        src = (source_note or "").lower()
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
        events = _status_events(rec)
        out.append({
            **ls,
            "register_class": register_class,
            "as_of": run_at if register_class != "absent" else None,
            "lag_note": lag_note,
            "events": events,
            "current_official_status": current,
            "rule_id": rule_id,
        })
    return out


def _status_events(rec: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not rec:
        return []
    text = ""
    if rec.get("text_excerpt"):
        text = rec["text_excerpt"]
    elif rec.get("source_file"):
        text = _read_text(rec.get("source_file"))
    events: list[dict[str, Any]] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if DATE_RE.search(line) and STATUS_WORD_RE.search(line):
            events.append({
                "sentence": line.strip(),
                "source": rec.get("source_path") or _find_line(rec.get("source_file"), line.strip()),
            })
    return events


# ---------------------------------------------------------------------------
# 5. authorization degrade
# ---------------------------------------------------------------------------
def enrich_authorization(authorization: list[dict[str, Any]], degrade_info: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for a in authorization:
        a2 = dict(a)
        if a2.get("grade") == "red":
            kept, removed = degrade_info.get(a2.get("source"), (list(RED_KEEP_FIELDS), []))
            a2["degraded_capabilities"] = removed
            a2["displayed_fields"] = kept
            a2["rule_id"] = AUTH_RED_DEGRADE
        out.append(a2)
    return out


# ---------------------------------------------------------------------------
# 6. claims locator
# ---------------------------------------------------------------------------
def build_claims(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    claims: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    saw_header = False
    for rec in records:
        text = ""
        if rec.get("document_type") == "patent_text":
            text = _read_text(rec.get("source_file")) or rec.get("text_excerpt") or ""
        lines = text.splitlines()
        for i, line in enumerate(lines, start=1):
            m = CLAIM_HEADER_RE.search(line)
            if not m:
                continue
            saw_header = True
            claim_no = None
            nm = re.search(r"(?i)Claim\s*(\d+)", m.group(0))
            if nm:
                claim_no = nm.group(1)
            # quote the header plus a short following span, so an OCR boundary
            # marker crossed by the quote stays verbatim
            span = [line.strip()] + [
                l.strip() for l in lines[i:i + 4] if l.strip()
            ]
            quote = " ".join(span)
            if len(quote) > 240:
                quote = quote[:240]
            locator = f"{rec.get('source_file')}:{i}"
            claims.append({
                "claim_no": claim_no,
                "locator": locator,
                "excerpt": quote,
                "equal_scope": False,
                "rule_id": CLAIM_LOCATE,
                "source": locator,
            })
        # structured claims_excerpt preserved with a file:line
        if rec.get("claims_excerpt"):
            needle = str(rec["claims_excerpt"])[:120]
            loc = _find_line(rec.get("source_file"), needle)
            claims.append({
                "claim_no": None,
                "locator": loc,
                "excerpt": rec["claims_excerpt"],
                "equal_scope": False,
                "rule_id": CLAIM_LOCATE,
                "source": loc,
                "from_structured_field": "claims_excerpt",
            })
            saw_header = True
    if not saw_header:
        notes.append({
            "kind": "claim_text_absent",
            "detail": "no claim header (What is claimed / Claims / Claim N / 权利要求) found in local text",
        })
    return claims, notes


# ---------------------------------------------------------------------------
# 7. review queue
# ---------------------------------------------------------------------------
def build_review_queue(
    records: list[dict[str, Any]],
    hits: list[dict[str, Any]],
    legal_status: list[dict[str, Any]],
    authorization: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    ls_by_source = {ls.get("source"): ls for ls in legal_status}
    auth_by_source = {a.get("source"): a for a in authorization}
    hit_sources = {h.get("source") for h in hits}
    queue: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rec in records:
        src = rec.get("source_path") or rec.get("source_file")
        if not src or src in seen:
            continue
        is_patent = rec.get("document_type") in ("patent", "patent_text")
        reasons: list[str] = []
        ls = ls_by_source.get(src)
        if is_patent and ls and ls.get("register_class") in ("absent", "reprint"):
            reasons.append("official_legal_status_absent_or_reprint")
        a = auth_by_source.get(src)
        if a and a.get("grade") == "red":
            reasons.append("red_source")
        if any((n.get("number_type") == "unknown") for n in rec.get("numbers") or []):
            reasons.append("number_type_unknown")
        text = rec.get("text_excerpt") or (_read_text(rec.get("source_file")) if rec.get("document_type") == "patent_text" else "")
        if OCR_BOUNDARY_RE.search(text):
            reasons.append("ocr_boundary_marker")
        if is_patent and src in hit_sources and not _record_has_claim_header(rec):
            reasons.append("hit_without_claim_header")
        if not reasons:
            continue
        seen.add(src)
        queue.append({
            "reasons": reasons,
            "rule_id": REVIEW_QUEUE,
            "source": src,
        })
    return queue, len(queue)


def _record_has_claim_header(rec: dict[str, Any]) -> bool:
    if rec.get("claims_excerpt"):
        return True
    text = ""
    if rec.get("document_type") == "patent_text":
        text = _read_text(rec.get("source_file")) or rec.get("text_excerpt") or ""
    return bool(CLAIM_HEADER_RE.search(text))


# ---------------------------------------------------------------------------
# 8. evidence records (entries + claims + field map + method)
# ---------------------------------------------------------------------------
def build_evidence(evidence: list[dict[str, Any]], claims: list[dict[str, Any]]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for e in evidence:
        e2 = dict(e)
        reasons = e2.get("reasons") or []
        if any(str(r).startswith("number:") for r in reasons):
            e2["rule_id"] = "NUMBER-MATCH"
            e2["input_fields"] = ["numbers"]
        elif any("ipc" in str(r) or "keyword" in str(r) for r in reasons):
            e2["rule_id"] = "TOPIC-MATCH"
            e2["input_fields"] = ["title", "abstract", "claims_excerpt", "ipc_cpc", "inventors", "applicants", "authors"]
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
# 9. sources queried_at / source_version
# ---------------------------------------------------------------------------
def enrich_sources(sources: list[dict[str, Any]], run_at: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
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
    families: list[dict[str, Any]] = ctx["families"]
    legal_status: list[dict[str, Any]] = ctx["legal_status"]
    authorization: list[dict[str, Any]] = ctx["authorization"]
    evidence: list[dict[str, Any]] = ctx["evidence"]
    sources: list[dict[str, Any]] = ctx.get("sources", [])
    run_at: str = ctx.get("run_at") or ""

    new_queries = enrich_queries(queries)
    new_hits, degrade_info = enrich_hits(hits)
    new_families, priority_links = compute_families(records)
    new_legal_status = enrich_legal_status(records, legal_status, run_at)
    new_authorization = enrich_authorization(authorization, degrade_info)
    claims, claim_notes = build_claims(records)
    review_queue, review_count = build_review_queue(
        records, new_hits, new_legal_status, new_authorization
    )
    evidence_records = build_evidence(evidence, claims)
    new_sources = enrich_sources(sources, run_at)

    extra_notes = list(claim_notes)

    return {
        "queries": new_queries,
        "hits": new_hits,
        "families": new_families,
        "priority_links": priority_links,
        "legal_status": new_legal_status,
        "authorization": new_authorization,
        "evidence_records": evidence_records,
        "review_queue": review_queue,
        "human_review_item_count": review_count,
        "status_notes": extra_notes,
        "sources": new_sources,
    }
