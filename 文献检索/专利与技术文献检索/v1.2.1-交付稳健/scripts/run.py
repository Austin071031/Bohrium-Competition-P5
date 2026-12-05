#!/usr/bin/env python3
"""One command: classify local patent/tech-lit inputs, repair numbers, prefill contract, write result.json."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import entity

HARBOUR_FIELDS = ("case_id", "status", "sources", "uncertainty", "change_records")
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
TEXT_SUFFIXES = {
    ".json", ".jsonl", ".txt", ".md", ".csv", ".tsv", ".xml",
    ".yaml", ".yml", ".ris", ".bib",
}
PDF_SUFFIXES = {".pdf"}
COUNTRY_RE = r"(?:WO|EP|US|CN|JP|KR|DE|FR|GB|CA|AU|IN|TW|RU|EA|IB)"
KIND_RE = r"(?:A\d|B\d|C\d|U\d|S\d|E\d|P\d|H\d|F\d|A|B|C|U|S|E|P|H|F)"
PATENT_TOKEN_RE = re.compile(
    rf"\b{COUNTRY_RE}\s*0*\s*[\d,\s/]{{4,12}}\d\s*(?:{KIND_RE})?\b",
    re.I,
)
US_APPL_RE = re.compile(r"\b(?:US\s*)?(\d{1,2})\s*/\s*(\d{3})\s*,?\s*(\d{3})\b", re.I)
IPC_RE = re.compile(r"\b([A-HY])\s*(\d{1,2})\s*([A-Z])\s*(\d{1,4})\s*/\s*(\d{1,4})\b", re.I)

ALIASES = {
    "case_id": ["case_id", "caseId", "id"],
    "status": ["status", "状态说明", "run_status"],
    "sources": ["sources", "source", "来源"],
    "uncertainty": ["uncertainty", "uncertainties", "不确定性"],
    "change_records": ["change_records", "changes", "change_log"],
    "retrieval_results": [
        "retrieval_results", "search_results", "检索结果", "records", "results",
    ],
    "evidence_records": ["evidence_records", "evidence", "证据记录"],
    "status_notes": ["status_notes", "状态说明", "status_explanation"],
    "patent_families": ["patent_families", "families", "family_groups", "同族"],
    "legal_status": ["legal_status", "法律状态"],
    "authorization": ["authorization", "authorization_scope", "licence", "license", "授权边界"],
    "risk_flags": ["risk_flags", "risks", "风险分级"],
    "answers": ["answers", "结论", "检索结论", "answer", "conclusions"],
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def placeholder_free(text: str) -> bool:
    """True when no JSON field VALUE is exactly a FILL/PLACEHOLDER token.

    Substring checks on the whole document are wrong: legitimate patent text
    contains words like FULFILLING/FILLING. Only a standalone placeholder
    value (": \\"FILL\\"") counts as an unfilled contract slot.
    """
    return re.search(r':\s*"(?:FILL|PLACEHOLDER)"\s*[,}\]]', text) is None


def load_text(path: Path) -> tuple[str | None, str | None]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), f"decoded {path} with replacement"


def load_json_file(path: Path) -> tuple[Any, str | None]:
    text, note = load_text(path)
    if text is None:
        return None, note or f"unreadable {path}"
    text = text.strip()
    if not text:
        return None, f"empty file {path}"
    try:
        return json.loads(text), note
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON {path}: {exc}"


def first_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, (list, tuple)):
        for item in value:
            text = first_str(item)
            if text:
                return text
        return None
    if isinstance(value, dict):
        for key in ("title", "name", "value", "text", "id"):
            if key in value:
                text = first_str(value.get(key))
                if text:
                    return text
    return str(value).strip() or None


def as_list(value: Any) -> list[Any]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


def line_locator(path: Path, needle: str | None) -> str:
    if needle:
        try:
            text, _ = load_text(path)
            if text:
                for i, line in enumerate(text.splitlines(), start=1):
                    if needle in line:
                        return f"{path}:{i}"
        except OSError:
            pass
    return f"{path}:1"


def normalize_ipc(value: Any) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in as_list(value):
        text = first_str(item)
        if not text:
            continue
        for match in IPC_RE.finditer(text):
            compact = (
                f"{match.group(1).upper()}{int(match.group(2)):02d}"
                f"{match.group(3).upper()}{int(match.group(4))}/{match.group(5)}"
            )
            if compact not in seen:
                seen.add(compact)
                out.append(compact)
        cleaned = re.sub(r"\s+", "", text).upper()
        if re.fullmatch(r"[A-HY]\d{1,2}[A-Z]\d{1,4}/\d{1,4}", cleaned) and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def classify_kind(kind: str | None, label: str | None) -> str:
    lab = (label or "").lower()
    if any(x in lab for x in ("priority", "prior.", "优先权")):
        return "priority"
    if any(x in lab for x in ("appl", "application", "ser. no", "申请号")):
        return "application"
    if any(x in lab for x in ("grant", "patent no", "patent number", "授权号", "patent n")):
        return "grant"
    if any(x in lab for x in ("publication", "pub. no", "公开号", "laid-open")):
        return "publication"
    if kind and re.fullmatch(r"B\d?", kind, re.I):
        return "grant"
    return "unknown"


def normalize_patent_number(value: Any, label: str | None = None) -> dict[str, str] | None:
    raw = first_str(value)
    if not raw:
        return None
    text = re.sub(r"\s+", " ", raw).strip()
    text = re.sub(
        r"(?i)\b(patent\s*(no\.?|number)?|pub(lication)?\s*(no\.?|number)?|"
        r"appl(ication)?\.?\s*(no\.?|number)?|priority\s*(no\.?|data)?)\s*:?\s*",
        "",
        text,
    ).strip()
    if not text:
        return None

    appl = US_APPL_RE.search(text)
    country_present = re.match(rf"^{COUNTRY_RE}\b", text, re.I)
    if appl and (country_present or "appl" in (label or "").lower() or "/" in text):
        series, a, b = appl.group(1), appl.group(2), appl.group(3)
        serial = f"{int(series):02d}/{a}{b}"
        country = "US"
        if country_present:
            country = country_present.group(1).upper()
        core = f"{country}{serial}"
        return {
            "raw": raw,
            "normalized": core,
            "core": core,
            "country": country,
            "serial": serial,
            "kind": "",
            "number_type": classify_kind(None, label or "application"),
        }

    token = PATENT_TOKEN_RE.search(text)
    if not token:
        digits = re.sub(r"\D", "", text)
        if len(digits) >= 5:
            kind = ""
            km = re.search(rf"{KIND_RE}\s*$", text, re.I)
            if km:
                kind = km.group(1).upper()
            core = digits
            normalized = core + kind
            return {
                "raw": raw,
                "normalized": normalized,
                "core": core,
                "country": "",
                "serial": digits.lstrip("0") or digits,
                "kind": kind,
                "number_type": classify_kind(kind, label),
            }
        return None

    blob = re.sub(r"[\s,/]", "", token.group(0)).upper()
    cm = re.match(rf"(?P<cc>{COUNTRY_RE})(?P<serial>\d+)(?P<kind>{KIND_RE})?$", blob, re.I)
    if not cm:
        return None
    country = cm.group("cc").upper()
    serial = cm.group("serial").lstrip("0") or "0"
    kind = (cm.group("kind") or "").upper()
    core = f"{country}{serial}"
    return {
        "raw": raw,
        "normalized": core + kind,
        "core": core,
        "country": country,
        "serial": serial,
        "kind": kind,
        "number_type": classify_kind(kind, label),
    }


def extract_numbers_from_text(text: str, label: str | None = None) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in PATENT_TOKEN_RE.finditer(text or ""):
        parsed = normalize_patent_number(match.group(0), label)
        if parsed and parsed["normalized"] not in seen:
            seen.add(parsed["normalized"])
            found.append(parsed)
    for match in US_APPL_RE.finditer(text or ""):
        parsed = normalize_patent_number(match.group(0), label or "application")
        if parsed and parsed["normalized"] not in seen:
            seen.add(parsed["normalized"])
            found.append(parsed)
    return found


def pdf_text(path: Path) -> tuple[str | None, str | None]:
    if shutil.which("pdftotext"):
        try:
            proc = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
                check=False,
                capture_output=True,
                timeout=60,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", errors="replace"), None
            return None, f"pdftotext failed on {path} with code {proc.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, f"pdftotext error on {path}: {exc}"
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            return None, f"no PDF text tool available for {path}"
    try:
        reader = PdfReader(str(path))
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        return "\n".join(pages), None
    except Exception as exc:  # noqa: BLE001 — keep going with a note
        return None, f"PDF parse failed for {path}: {exc}"


def contract_keys(output_contract: Any) -> list[str]:
    if output_contract is None:
        return []
    if isinstance(output_contract, list):
        return [str(x) for x in output_contract]
    if isinstance(output_contract, str):
        return [output_contract]
    if isinstance(output_contract, dict):
        fields = output_contract.get("fields")
        if isinstance(fields, list):
            return [str(x) for x in fields]
        return [str(k) for k in output_contract.keys() if k != "fields"]
    return []


def empty_for(key: str, spec: Any = None) -> Any:
    typ = None
    if isinstance(spec, dict):
        typ = str(spec.get("type") or "").lower()
    if typ == "array" or key.endswith("s") or key in {
        "uncertainty", "sources", "evidence", "limits", "change_records",
        "legal_status", "authorization",
    }:
        return []
    if typ == "object" or key in {"search_results", "result", "retrieval_results"}:
        return {}
    if typ == "string" or key in {"status", "case_id"}:
        return ""
    return None


def alias_get(values: dict[str, Any], key: str) -> Any:
    if key in values and values[key] not in (None, "", [], {}):
        return values[key]
    for group in ALIASES.values():
        if key in group:
            for name in group:
                if name in values and values[name] not in (None, "", [], {}):
                    return values[name]
    return values.get(key)


def pick(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in record and record[key] not in (None, "", [], {}):
            return record[key]
    return None


def iter_source_files(input_dir: Path, case: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved in seen or not path.exists() or not path.is_file():
            return
        if any(part in SKIP_DIRS for part in path.parts):
            return
        seen.add(resolved)
        paths.append(path)

    materials = case.get("materials") if isinstance(case.get("materials"), dict) else {}
    stack: list[Any] = [materials, case.get("sources"), case.get("input_files")]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
        elif isinstance(value, str):
            candidate = Path(value)
            if not candidate.is_absolute():
                candidate = input_dir / value
            if candidate.is_dir():
                for child in sorted(candidate.rglob("*")):
                    add(child)
            else:
                add(candidate)

    for child in sorted(input_dir.rglob("*")):
        if child.name in {"case.json", "task.md"}:
            continue
        add(child)
    return paths


def walk_records(payload: Any) -> list[Any]:
    if payload is None:
        return []
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in (
            "patents", "records", "documents", "papers", "articles",
            "queries", "items", "data", "corpus",
        ):
            if isinstance(payload.get(key), list):
                return payload[key]
        if any(k in payload for k in ("title", "patent_number", "publication_number", "doi", "query")):
            return [payload]
        # one object wrapping several lists
        out: list[Any] = []
        for value in payload.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                out.extend(value)
        return out
    return []


def extract_record(raw: Any, path: Path, kind_hint: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    title = first_str(pick(raw, "title", "invention_title", "name"))
    doi = first_str(pick(raw, "doi", "DOI"))
    numbers: list[dict[str, str]] = []
    for label, keys in (
        ("grant", ("grant_number", "patent_number", "patent_no", "patentNumber")),
        ("publication", ("publication_number", "publication_no", "pub_no", "document_number")),
        ("application", ("application_number", "application_no", "appl_no", "app_no")),
        ("priority", ("priority_number", "priority_no", "priority")),
    ):
        for key in keys:
            if key in raw:
                for item in as_list(raw[key]):
                    parsed = normalize_patent_number(item, label)
                    if parsed:
                        parsed["field"] = label
                        numbers.append(parsed)

    doc_type = first_str(pick(raw, "document_type", "type", "kind")) or kind_hint
    if doi and not numbers:
        doc_type = "scientific_paper"
    elif numbers and doc_type in {"", "record", "document", "other"}:
        doc_type = "patent"

    if not title and not numbers and not doi:
        return None

    ipc = normalize_ipc(pick(raw, "ipc", "IPC", "international_classification"))
    ipc += [c for c in normalize_ipc(pick(raw, "cpc", "CPC")) if c not in ipc]
    family_id = first_str(pick(raw, "family_id", "simple_family_id", "docdb_family_id"))
    observed_status = first_str(pick(raw, "legal_status", "observed_legal_status", "status"))
    license_note = first_str(pick(raw, "license", "licence", "authorization", "source_license"))
    locator_needle = (numbers[0]["raw"] if numbers else None) or doi or title
    record_kind = "paper" if (doi and not numbers) or kind_hint == "scientific_paper" else "bibliographic"
    record = {
        "record_kind": record_kind,
        "document_type": doc_type,
        "title": title,
        "numbers": numbers,
        "doi": doi.lower().removeprefix("https://doi.org/") if doi else None,
        "inventors": [s for s in (first_str(x) for x in as_list(pick(raw, "inventors", "inventor"))) if s],
        "applicants": [s for s in (first_str(x) for x in as_list(pick(raw, "applicants", "applicant", "assignees", "assignee"))) if s],
        "authors": [s for s in (first_str(x) for x in as_list(pick(raw, "authors", "author"))) if s],
        "ipc_cpc": ipc,
        "abstract": first_str(pick(raw, "abstract", "summary")),
        "claims_excerpt": first_str(pick(raw, "claims_excerpt", "claims", "claim_text")),
        "family_id": family_id,
        "observed_legal_status": observed_status,
        "legal_status_source": first_str(pick(raw, "legal_status_source", "status_source")),
        "official_legal_status_verified": False,
        "license": license_note,
        "source_path": line_locator(path, locator_needle),
        "source_file": str(path),
        "year": first_str(pick(raw, "year", "grant_date", "publication_date", "issue_date", "filed")),
        "filed": first_str(pick(raw, "filed", "filing_date", "application_date")),
        "grant_date": first_str(pick(raw, "grant_date", "issue_date", "patent_date")),
        "publication_date": first_str(pick(raw, "publication_date", "pub_date")),
        "priority_date": first_str(pick(raw, "priority_date")),
        "pta_days": pick(raw, "pta_days", "pta"),
        "status_date": first_str(pick(raw, "status_date", "legal_status_date")),
    }
    return record


STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "are", "was", "were",
    "use", "used", "using", "into", "onto", "than", "then", "such", "have",
    "has", "had", "not", "but", "its", "their", "them", "only", "also",
    "local", "example", "official", "contest", "case", "materials",
}


def tokenize(text: str) -> set[str]:
    return {
        t for t in re.split(r"[^a-z0-9]+", (text or "").lower())
        if len(t) >= 3 and t not in STOPWORDS
    }


def record_text(record: dict[str, Any]) -> str:
    parts = [
        record.get("title") or "",
        record.get("abstract") or "",
        record.get("claims_excerpt") or "",
        " ".join(record.get("ipc_cpc") or []),
        " ".join(record.get("inventors") or []),
        " ".join(record.get("applicants") or []),
        " ".join(record.get("authors") or []),
    ]
    return " ".join(parts)


def numbers_match(query_num: dict[str, str], rec_num: dict[str, str]) -> bool:
    if query_num["core"] and query_num["core"] == rec_num["core"]:
        if query_num["kind"] and rec_num["kind"] and query_num["kind"] != rec_num["kind"]:
            return False
        return True
    q_digits = re.sub(r"\D", "", query_num["core"] or query_num["normalized"])
    r_digits = re.sub(r"\D", "", rec_num["core"] or rec_num["normalized"])
    return bool(q_digits) and q_digits == r_digits and (not query_num["country"] or query_num["country"] == rec_num["country"])


def classify_file(path: Path, payload: Any, text: str | None) -> str:
    name = path.name.lower()
    if "query" in name:
        return "queries"
    if "paper" in name or "article" in name or "science" in name:
        return "scientific_paper"
    if "patent" in name or "uspto" in name or "facsimile" in name:
        return "patent"
    if path.suffix.lower() in PDF_SUFFIXES:
        return "facsimile"
    if isinstance(payload, dict) and any(k in payload for k in ("queries", "query")):
        return "queries"
    sample = walk_records(payload)
    if sample and isinstance(sample[0], dict) and any(
        k in sample[0] for k in ("patent_number", "publication_number", "grant_number", "application_number")
    ):
        return "patent"
    if sample and isinstance(sample[0], dict) and "doi" in sample[0] and "patent_number" not in sample[0]:
        return "scientific_paper"
    if text and PATENT_TOKEN_RE.search(text):
        return "patent_text"
    return "other"


def extract_queries(case: dict[str, Any], task_text: str, query_payloads: list[Any]) -> list[dict[str, Any]]:
    queries: list[dict[str, Any]] = []

    def add_query(raw: Any, source: str) -> None:
        if isinstance(raw, str):
            raw = {"query": raw}
        if not isinstance(raw, dict):
            return
        text = first_str(pick(raw, "query", "text", "q", "expression", "number"))
        qtype = (first_str(pick(raw, "type", "query_type", "kind")) or "").lower()
        numbers = entity.extract_numbers_from_text(text or "")
        for key in ("number", "patent_number", "publication_number", "application_number"):
            if raw.get(key):
                parsed = entity.parse_number(raw.get(key), key)
                if parsed:
                    numbers.append(parsed)
        if not qtype:
            qtype = "number" if numbers else "topic"
        queries.append({
            "id": first_str(pick(raw, "id", "query_id")) or f"q{len(queries)+1}",
            "type": qtype,
            "query": text,
            "numbers": numbers,
            "ipc": normalize_ipc(pick(raw, "ipc", "IPC", "cpc")),
            "source": source,
        })

    for key in ("queries", "query", "number_query", "topic_query"):
        for item in as_list(case.get(key)):
            add_query(item, "case.json")

    for payload in query_payloads:
        for item in walk_records(payload) or as_list(payload):
            add_query(item, "queries_file")

    explicit = any(q.get("source") in {"case.json", "queries_file"} for q in queries)
    if not explicit:
        research = case.get("research_question") or case.get("retrieval_scope")
        if isinstance(research, str):
            add_query({"query": research, "type": "topic"}, "case.json")
        elif isinstance(research, dict):
            add_query({"query": first_str(pick(research, "topic", "question", "query")), "type": "topic"}, "case.json")
        if task_text:
            for line in task_text.splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and len(tokenize(stripped)) >= 3:
                    add_query({"type": "topic", "query": stripped}, "task.md")
                    break
    if task_text:
        have = {n["core"] for q in queries for n in q.get("numbers") or [] if n.get("core")}
        for parsed in entity.extract_numbers_from_text(task_text):
            if parsed["core"] not in have:
                add_query({"type": "number", "query": parsed["raw"], "number": parsed["raw"]}, "task.md")
                have.add(parsed["core"])
    return queries


def _token_hit(token: str, rec_tokens: set[str]) -> bool:
    if token in rec_tokens:
        return True
    for rec in rec_tokens:
        if min(len(token), len(rec)) >= 3 and (token.startswith(rec) or rec.startswith(token)):
            return True
    return False


def score_topic(record: dict[str, Any], query: dict[str, Any]) -> tuple[float, list[str]]:
    reasons: list[str] = []
    text_tokens = tokenize(record_text(record))
    query_tokens = tokenize(query.get("query") or "")
    overlap = sorted(t for t in query_tokens if _token_hit(t, text_tokens))
    score = 0.0
    if len(overlap) >= 2:
        score += min(1.0, len(overlap) / max(len(query_tokens), 1))
        reasons.append("keyword_overlap:" + ",".join(overlap[:8]))
    rec_ipc = set(record.get("ipc_cpc") or [])
    q_ipc = set(query.get("ipc") or [])
    ipc_hit = sorted(rec_ipc & q_ipc)
    if ipc_hit:
        score += 0.5
        reasons.append("ipc:" + ",".join(ipc_hit))
    if score <= 0:
        return 0.0, []
    return score, reasons


def group_families(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[int]] = {}
    for i, rec in enumerate(records):
        keys: set[str] = set()
        if rec.get("family_id"):
            keys.add("family:" + str(rec["family_id"]))
        for num in rec.get("numbers") or []:
            if num.get("core"):
                keys.add("number:" + num["core"])
        if not keys:
            keys.add(f"singleton:{i}")
        # merge into the first key; later union via parent map
        for key in keys:
            groups.setdefault(key, []).append(i)

    # Union keys that share a record index
    parent: dict[str, str] = {k: k for k in groups}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    index_keys: dict[int, list[str]] = {}
    for key, idxs in groups.items():
        for i in idxs:
            index_keys.setdefault(i, []).append(key)
    for idxs in index_keys.values():
        root = find(idxs[0])
        for key in idxs[1:]:
            parent[find(key)] = root

    merged: dict[str, list[int]] = {}
    for key, idxs in groups.items():
        merged.setdefault(find(key), []).extend(idxs)
    families = []
    for fid, idxs in merged.items():
        uniq = sorted(set(idxs))
        members = []
        for i in uniq:
            rec = records[i]
            members.append({
                "title": rec.get("title"),
                "numbers": rec.get("numbers"),
                "source": rec.get("source_path"),
            })
        families.append({
            "family_key": fid,
            "scope": "local-shared-number-core-or-family-id-only; not extended family; not exhaustive",
            "member_count": len(uniq),
            "members": members,
        })
    return families


def summarize(record: dict[str, Any], reasons: list[str], query_id: str, rank: int) -> dict[str, Any]:
    return {
        "rank": rank,
        "query_id": query_id,
        "document_type": record.get("document_type"),
        "title": record.get("title"),
        "numbers": record.get("numbers"),
        "doi": record.get("doi"),
        "inventors": record.get("inventors") or record.get("authors"),
        "applicants": record.get("applicants"),
        "ipc_cpc": record.get("ipc_cpc"),
        "year": record.get("year"),
        "source": record.get("source_path"),
        "relevance_reasons": reasons,
        "observed_legal_status": record.get("observed_legal_status"),
        "official_legal_status_verified": False,
        "license": record.get("license"),
        "family_id": record.get("family_id"),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Run patent-tech-literature-search probe")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p


def load_inputs(input_dir: Path) -> dict[str, Any]:
    notes: list[str] = []
    change_records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    status_notes: list[dict[str, Any]] = []

    case_path = input_dir / "case.json"
    task_path = input_dir / "task.md"
    case: dict[str, Any] = {}
    case_id = ""
    if case_path.is_file():
        payload, note = load_json_file(case_path)
        if note:
            notes.append(note)
        if isinstance(payload, dict):
            case = payload
            case_id = first_str(payload.get("case_id") or payload.get("caseId")) or ""
            change_records.append({"action": "load_case", "source": f"{case_path}:1", "at": now_iso()})
            sources.append({"role": "case", "path": f"{case_path}:1"})
        else:
            notes.append("case.json did not parse as an object")
            uncertainty.append({"kind": "input", "detail": "case.json is not a JSON object", "source": f"{case_path}:1"})
    else:
        notes.append("case.json missing")
        uncertainty.append({"kind": "input", "detail": "case.json not found under the input directory"})
        status_notes.append({"kind": "missing_input", "detail": "case.json missing"})

    task_text = ""
    if task_path.is_file():
        task_text, note = load_text(task_path)
        if note:
            notes.append(note)
        sources.append({"role": "task", "path": f"{task_path}:1"})
        change_records.append({"action": "load_task", "source": f"{task_path}:1", "at": now_iso()})
    else:
        uncertainty.append({"kind": "input", "detail": "task.md not found under the input directory"})
        status_notes.append({"kind": "missing_input", "detail": "task.md missing"})

    inventory: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    query_payloads: list[Any] = []

    for path in iter_source_files(input_dir, case):
        suffix = path.suffix.lower()
        payload: Any = None
        text: str | None = None
        note: str | None = None
        if suffix in PDF_SUFFIXES:
            text, note = pdf_text(path)
            kind = "facsimile"
        elif suffix == ".json" or suffix == ".jsonl":
            if suffix == ".jsonl":
                text, note = load_text(path)
                payload = []
                if text:
                    for line in text.splitlines():
                        if line.strip():
                            try:
                                payload.append(json.loads(line))
                            except json.JSONDecodeError as exc:
                                notes.append(f"invalid JSONL line in {path}: {exc}")
                kind = classify_file(path, payload, text)
            else:
                payload, note = load_json_file(path)
                text, _ = load_text(path)
                kind = classify_file(path, payload, text)
        elif suffix in TEXT_SUFFIXES:
            text, note = load_text(path)
            kind = classify_file(path, None, text)
        else:
            uncertainty.append({
                "kind": "unsupported_file",
                "detail": f"skipped non-text file {path}",
                "source": str(path),
            })
            inventory.append({"path": str(path), "kind": "skipped_binary"})
            continue
        if note:
            notes.append(note)
            uncertainty.append({"kind": "parse", "detail": note, "source": str(path)})
        inventory.append({"path": str(path), "kind": kind})
        sources.append({"role": kind, "path": f"{path}:1"})
        change_records.append({"action": "classify_source", "source": f"{path}:1", "kind": kind, "at": now_iso()})

        if kind == "queries":
            query_payloads.append(payload if payload is not None else text)
            continue

        extracted = 0
        if payload is not None:
            for raw in walk_records(payload):
                rec = extract_record(raw, path, kind)
                if rec:
                    rec["source"] = rec["source_path"]
                    records.append(rec)
                    extracted += 1
        if extracted == 0 and text:
            numbers = extract_numbers_from_text(text)
            if numbers or (kind in {"facsimile", "patent_text", "patent"}):
                records.append({
                    "record_kind": "facsimile_text",
                    "document_type": "patent_text",
                    "title": None,
                    "numbers": numbers,
                    "doi": None,
                    "inventors": [],
                    "applicants": [],
                    "authors": [],
                    "ipc_cpc": normalize_ipc(text),
                    "abstract": None,
                    "claims_excerpt": None,
                    "family_id": None,
                    "observed_legal_status": None,
                    "legal_status_source": None,
                    "official_legal_status_verified": False,
                    "license": None,
                    "source_path": line_locator(path, numbers[0]["raw"] if numbers else None),
                    "source_file": str(path),
                    "year": None,
                    "text_excerpt": text[:2000],
                    "text_full": text,
                })
                records[-1]["source"] = records[-1]["source_path"]
                extracted += 1
            elif kind == "scientific_paper":
                records.append({
                    "record_kind": "paper",
                    "document_type": "scientific_paper",
                    "title": None, "numbers": [], "doi": None,
                    "inventors": [], "applicants": [], "authors": [],
                    "ipc_cpc": [], "abstract": text[:2000], "claims_excerpt": None,
                    "family_id": None, "observed_legal_status": None,
                    "legal_status_source": None, "official_legal_status_verified": False,
                    "license": None,
                    "source_path": f"{path}:1", "source_file": str(path),
                    "year": None, "text_excerpt": text[:2000], "text_full": text,
                })
                records[-1]["source"] = records[-1]["source_path"]
                extracted += 1
        if extracted == 0 and note:
            status_notes.append({"kind": "unreadable", "detail": note, "source": str(path)})
            records.append({
                "record_kind": "unreadable",
                "document_type": "unreadable",
                "title": None, "numbers": [], "doi": None,
                "inventors": [], "applicants": [], "authors": [],
                "ipc_cpc": [], "abstract": None, "claims_excerpt": None,
                "family_id": None, "observed_legal_status": None,
                "legal_status_source": None, "official_legal_status_verified": False,
                "license": None,
                "source_path": f"{path}:1", "source_file": str(path),
                "source": f"{path}:1",
                "year": None, "parse_note": note,
            })

    for i, rec in enumerate(records, start=1):
        rec.setdefault("record_id", f"r{i}")
        rec.setdefault("source", rec.get("source_path") or f"{rec.get('source_file')}:1")
    queries = extract_queries(case, task_text or "", query_payloads)
    change_records.append({"action": "extract_records", "record_count": len(records), "query_count": len(queries), "at": now_iso()})
    return {
        "case": case, "case_id": case_id, "task_text": task_text,
        "records": records, "queries": queries, "sources": sources,
        "notes": notes, "uncertainty": uncertainty,
        "change_records": change_records, "status_notes": status_notes,
        "inventory": inventory,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    loaded = load_inputs(input_dir)
    case = loaded["case"]
    case_id = loaded["case_id"]
    task_text = loaded["task_text"]
    records = loaded["records"]
    queries = loaded["queries"]
    sources = loaded["sources"]
    notes = loaded["notes"]
    uncertainty = loaded["uncertainty"]
    change_records = loaded["change_records"]
    status_notes = loaded["status_notes"]
    inventory = loaded["inventory"]
    evidence: list[dict[str, Any]] = []

    hits: list[dict[str, Any]] = []
    seen_hit: set[tuple[str, str]] = set()
    for query in queries:
        matched: list[tuple[float, list[str], dict[str, Any]]] = []
        if query["type"] == "number" or query.get("numbers"):
            for rec in records:
                reasons: list[str] = []
                for qn in query.get("numbers") or []:
                    for rn in rec.get("numbers") or []:
                        if numbers_match(qn, rn):
                            reasons.append(f"number:{qn['normalized']}~{rn['normalized']}({rn['number_type']})")
                if reasons:
                    # Keep publication vs grant distinct in the reason; still a hit on the same document.
                    matched.append((1.0, reasons, rec))
        if query["type"] != "number":
            for rec in records:
                score, reasons = score_topic(rec, query)
                if score > 0:
                    matched.append((score, reasons, rec))
        matched.sort(key=lambda row: (-row[0], 0 if row[2].get("title") else 1, row[2].get("title") or ""))
        rank = 0
        for score, reasons, rec in matched:
            key = (query["id"], rec.get("source_path") or rec.get("title") or "")
            if key in seen_hit:
                continue
            seen_hit.add(key)
            rank += 1
            hits.append(summarize(rec, reasons, query["id"], rank))
            evidence.append({
                "kind": "query_match",
                "query_id": query["id"],
                "query": query.get("query"),
                "reasons": reasons,
                "source": rec.get("source_path"),
            })

    status_notes.append({
        "kind": "legal_status",
        "detail": "official legal status was not checked against a patent-office register",
    })
    if queries and not hits:
        status_notes.append({
            "kind": "empty_result",
            "detail": "no local records matched the extracted queries; no records were invented",
        })
    if not queries:
        status_notes.append({
            "kind": "empty_query",
            "detail": "no number or topic query could be extracted from case.json, task.md, or query files",
        })
        # still list inventory as unranked candidates so a main file is useful
        for i, rec in enumerate(records, start=1):
            hits.append(summarize(rec, ["unranked_inventory"], "none", i))

    families = group_families(records)
    legal_status = []
    for rec in records:
        legal_status.append({
            "title": rec.get("title"),
            "numbers": rec.get("numbers"),
            "observed_legal_status": rec.get("observed_legal_status"),
            "legal_status_source": rec.get("legal_status_source"),
            "official_legal_status_verified": False,
            "source": rec.get("source_path"),
            "note": "official legal status is unknown unless an official register extract is present; observed local fields are not treated as a register check",
        })
        if not rec.get("observed_legal_status"):
            uncertainty.append({
                "kind": "legal_status_unknown",
                "detail": "no official legal status in local materials",
                "source": rec.get("source_path"),
            })
        elif rec.get("legal_status_source") and "official" not in str(rec.get("legal_status_source")).lower():
            uncertainty.append({
                "kind": "legal_status_unofficial",
                "detail": "observed status is not from an official register extract",
                "source": rec.get("source_path"),
            })

    authorization = []
    for rec in records:
        grade = "green" if rec.get("license") else "yellow"
        if rec.get("license") and any(x in rec["license"].lower() for x in ("restricted", "paywall", "confidential", "login")):
            grade = "red"
            status_notes.append({
                "kind": "authorization",
                "detail": "restricted source noted; original restricted text is not displayed",
                "source": rec.get("source_path"),
            })
        authorization.append({
            "source": rec.get("source_path"),
            "license": rec.get("license") or "not stated in local file",
            "grade": grade,
            "display_policy": "only locally provided fields; no paywall bypass",
        })
        if grade != "green":
            uncertainty.append({
                "kind": "authorization",
                "detail": f"source license grade {grade}",
                "source": rec.get("source_path"),
            })

    risk_flags = [
        {"flag": "official_legal_status_unknown", "detail": "current official legal status was not verified against a register"},
        {"flag": "family_scope_limited", "detail": "family grouping uses only local family_id or shared number cores; links are not exhaustive and do not claim equal claim scope"},
        {"flag": "no_live_register", "detail": "this probe reads local files only and does not call remote patent offices or commercial databases"},
    ]
    if any(rec.get("document_type") == "patent_text" and not rec.get("title") for rec in records):
        risk_flags.append({
            "flag": "ocr_or_text_boundary_retained",
            "detail": "text extracted from a facsimile or text file is kept as observed; OCR or merged-document boundaries are not silently corrected",
        })

    # v1.2.0 gains: rewritten judgement logic (entity/claims/answer/recheck).
    # On any error the parent-shaped result is still written (status partial,
    # exit code 0) and status_notes records gains_failed.
    gains_ok = False
    review_queue: list[dict[str, Any]] = []
    human_review_item_count = 0
    priority_links: list[dict[str, Any]] = []
    evidence_records: Any = evidence
    extra: dict[str, Any] = {}
    try:
        from gains import apply_gains  # type: ignore

        enrichment = apply_gains({
            "records": records,
            "queries": queries,
            "hits": hits,
            "families": families,
            "legal_status": legal_status,
            "authorization": authorization,
            "evidence": evidence,
            "sources": sources,
            "run_at": now_iso(),
        })
        queries = enrichment["queries"]
        hits = enrichment["hits"]
        families = enrichment["families"]
        priority_links = enrichment["priority_links"]
        legal_status = enrichment["legal_status"]
        authorization = enrichment["authorization"]
        evidence_records = enrichment["evidence_records"]
        review_queue = enrichment["review_queue"]
        human_review_item_count = enrichment["human_review_item_count"]
        sources = enrichment["sources"]
        risk_flags = enrichment["risk_flags"]
        records = enrichment["records"]
        for key in ("documents", "observed_links", "near_misses", "number_conflicts",
                    "status_conflict", "efficiency", "accounted", "answers",
                    "coverage_matrix", "guards", "claims", "claim_diff",
                    "claim_extraction", "entity_model"):
            extra[key] = enrichment[key]
        for note in enrichment.get("status_notes") or []:
            status_notes.append(note)
        change_records.append({"action": "apply_gains", "at": now_iso()})
        gains_ok = True
    except Exception as exc:  # noqa: BLE001 — keep parent shape and continue
        status_notes.append({
            "kind": "gains_failed",
            "detail": f"gains enrichment failed and was skipped: {exc}",
        })

    # Delivered records keep text_excerpt, not text_full: full facsimile text
    # belongs to /app/work inventory, not result.json (size and robustness).
    # Always set extra["records"]: without it the contract alias map would
    # resolve the top-level "records" key to retrieval_results (wrong shape).
    records = [{k: v for k, v in rec.items() if k != "text_full"} for rec in records]
    extra["records"] = records

    limits = [
        "Local files only; no live USPTO/EPO/WIPO or commercial-database requests.",
        "Publication, application, grant and priority numbers are normalized but kept as distinct number types; they are not treated as interchangeable.",
        "Family grouping is not an extended-family or equal-claim-scope conclusion.",
        "Official legal status is unknown unless an official register extract is present in the case materials.",
    ]

    retrieval_results = {
        "queries": [
            {
                "id": q["id"],
                "type": q["type"],
                "query": q.get("query"),
                "numbers": q.get("numbers"),
                "ipc": q.get("ipc"),
                **({"expression": q["expression"]} if q.get("expression") is not None else {}),
                **({"hits": q["hits"]} if q.get("hits") is not None else {}),
                **({"answer": q["answer"]} if q.get("answer") is not None else {}),
            }
            for q in queries
        ],
        "candidate_count": len(hits),
        "record_count": len(records),
        "document_count": len(extra.get("documents") or []),
        "candidates": hits,
        "completed": [
            "local inventory",
            "number normalization with one type per number core",
            "record->document->family entity resolution",
            "number and topic matching against deduplicated documents",
            "claim versions and locators where text is present",
            "legal-status register classes and computed term estimates",
            "per-query conclusions with grades and guards",
        ],
        "not_completed": [
            "official legal-status verification beyond local extracts",
            "extended family / exhaustive family construction",
            "live remote search",
        ],
    }

    values: dict[str, Any] = {
        "case_id": case_id,
        "status": "partial",
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "retrieval_results": retrieval_results,
        "search_results": retrieval_results,
        "evidence_records": evidence_records,
        "evidence": evidence,
        "status_notes": status_notes,
        "patent_families": families,
        "families": families,
        "priority_links": priority_links,
        "legal_status": legal_status,
        "authorization": authorization,
        "risk_flags": risk_flags,
        "limits": limits,
        "notes": notes,
        "review_queue": review_queue,
        "human_review_item_count": human_review_item_count,
        "outcome": "partial",
    }
    values.update(extra)

    output_contract = case.get("output_contract")
    result: dict[str, Any] = {
        "case_id": case_id,
        "status": "partial",
        "status_reason": (
            "local number/topic search written; official legal status and exhaustive families were not verified"
        ),
        "output_contract": {},
        "sources": sources,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits,
        "outcome": "partial",
        "pipeline": {
            "classify": "case.json, task.md, local patent records, facsimiles, papers, and query files",
            "repair": "UTF-8 loading, patent-number and IPC normalization; unreadable files skipped; facsimile/OCR text kept as observed",
            "prefill": "all output_contract fields plus Harbor status/sources/uncertainty/change_records",
            "verify": "result.json written under the output directory",
            "command": "python3 scripts/run.py --input ... --work ... --output ...",
        },
    }
    if case.get("label"):
        result["example_fixture"] = True

    keys = list(HARBOUR_FIELDS)
    for key in contract_keys(output_contract):
        if key not in keys:
            keys.append(key)
    # also expose the main topic fields so a case without output_contract still has them
    for key in ("retrieval_results", "evidence_records", "status_notes"):
        if key not in keys:
            keys.append(key)
    if gains_ok:
        for key in ("review_queue", "human_review_item_count", "priority_links",
                    "records", "documents", "families", "answers", "coverage_matrix",
                    "accounted", "entity_model", "claims", "claim_diff",
                    "number_conflicts", "status_conflict", "near_misses",
                    "observed_links", "guards", "efficiency", "claim_extraction"):
            if key not in keys:
                keys.append(key)

    contract_spec = output_contract if isinstance(output_contract, dict) else {}
    field_specs = contract_spec.get("fields") if isinstance(contract_spec.get("fields"), dict) else contract_spec

    for key in keys:
        filled = alias_get(values, key)
        if filled is None and key not in HARBOUR_FIELDS and key not in values:
            spec = field_specs.get(key) if isinstance(field_specs, dict) else None
            result["output_contract"][key] = {
                "draft": True,
                "note": "contract field not determined from local materials",
                "observed": empty_for(key, spec),
            }
            result[key] = result["output_contract"][key]
            continue
        if filled is None:
            filled = empty_for(key)
        result[key] = filled
        result["output_contract"][key] = filled

    (work_dir / "inventory.json").write_text(
        json.dumps({"files": inventory, "records": records, "queries": queries}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    result_path = output_dir / "result.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # self-check: recompute from input, write recheck.json, embed verification.
    verification: dict[str, Any] = {"status": "not_run"}
    try:
        import recheck
        report = recheck.run_recheck(result_path, input_dir, output_dir)
        verification = report["summary"]
        failed_ids = [c["id"] for c in report["checks"] if c["status"] == "FAIL"]
        if failed_ids:
            status_notes.append({"kind": "self_check",
                                 "detail": "recheck FAIL: " + ", ".join(failed_ids)})
    except Exception as exc:  # noqa: BLE001 — self-check must not break exit 0
        verification = {"status": "error", "detail": str(exc)}
        status_notes.append({"kind": "self_check", "detail": f"recheck could not run: {exc}"})
    result["verification"] = verification
    result["status_notes"] = status_notes
    if "status_notes" in result.get("output_contract", {}):
        result["output_contract"]["status_notes"] = status_notes
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    reloaded = json.loads(result_path.read_text(encoding="utf-8"))
    text = result_path.read_text(encoding="utf-8")
    # Delivery checks are non-fatal: a defect is recorded in status_notes and
    # verification, never raised as a crash (exit code stays 0 by contract).
    delivery_issues: list[str] = []
    if not placeholder_free(text):
        delivery_issues.append("placeholder_value_present")
    if reloaded.get("case_id") != case_id:
        delivery_issues.append("case_id_mismatch")
    for key in HARBOUR_FIELDS:
        if key not in reloaded:
            delivery_issues.append(f"missing_harbour_field:{key}")
    for key in contract_keys(output_contract):
        if key not in reloaded:
            delivery_issues.append(f"missing_contract_field:{key}")
    if not result_path.is_file():
        delivery_issues.append("result_file_missing")
    if delivery_issues:
        status_notes.append({"kind": "delivery_check", "detail": "; ".join(delivery_issues)})
        result["status_notes"] = status_notes
        if "status_notes" in result.get("output_contract", {}):
            result["output_contract"]["status_notes"] = status_notes
        result["verification"] = {**(result.get("verification") or {}),
                                  "delivery_issues": delivery_issues}
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except OSError as exc:
        print(f"failed to write output: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:  # noqa: BLE001 — last-resort honest partial delivery
        try:
            args = build_parser().parse_args()
            input_dir = Path(args.input)
            output_dir = Path(args.output)
            output_dir.mkdir(parents=True, exist_ok=True)
            case_id = ""
            case_path = input_dir / "case.json"
            if case_path.is_file():
                payload, _ = load_json_file(case_path)
                if isinstance(payload, dict):
                    case_id = first_str(payload.get("case_id") or payload.get("caseId")) or ""
            minimal = {
                "case_id": case_id,
                "status": "partial",
                "outcome": "partial",
                "status_reason": f"execution error before full delivery: {exc}",
                "output_contract": {},
                "sources": [],
                "uncertainty": [{"kind": "execution", "detail": str(exc)}],
                "change_records": [],
                "status_notes": [{"kind": "execution_error", "detail": str(exc)}],
                "limits": ["execution failed; retrieval results are incomplete or absent"],
            }
            (output_dir / "result.json").write_text(
                json.dumps(minimal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001 — nothing more can be done
            pass
        print(f"execution error: {exc}", file=sys.stderr)
        raise SystemExit(0)
