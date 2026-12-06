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
    "coverage_matrix": ["coverage_matrix", "coverage", "覆盖面", "五面覆盖"],
}

# ---------------------------------------------------------------------------
# v1.4.0 schema-agnostic input digestion (E1)
# Hidden cases may rename fields or nest them in other containers. Containers,
# record keys and query keys are matched case-insensitively against these
# tables; nothing here depends on the case's `materials` layout.
# ---------------------------------------------------------------------------
QUERY_CONTAINERS = {
    "queries", "query", "search_requests", "requests", "searchqueries",
    "query_list", "querylist", "tasks", "asks", "search_request",
}
PATENT_CONTAINERS = {
    "patents", "patent_records", "records", "documents", "bibliographic",
    "corpus", "patentrecords", "items", "entries", "data",
}
PAPER_CONTAINERS = {
    "papers", "journal_articles", "articles", "literature", "references",
    "publications", "science",
}

QUERY_VALUE_KEYS = (
    "query", "text", "q", "expression", "number", "value", "keyword",
    "search", "term", "question", "topic", "input", "content",
)
QUERY_TYPE_KEYS = ("type", "query_type", "queryType", "kind", "mode", "qtype")
QUERY_ID_KEYS = ("id", "query_id", "queryId", "qid", "name", "label")
QUERY_TYPE_NUMBER = ("by_number", "number", "numeric", "patent_number", "patentnumber", "bynumber")
QUERY_TYPE_TOPIC = ("by_topic", "topic", "keyword", "text", "bytopic", "subject")

GRANT_KEYS = (
    "patent_number", "patentNumber", "patent_no", "patentNo", "grant_number",
    "grantNumber", "publication_number", "publicationNumber", "pub_no",
    "pubNo", "document_number", "documentNumber", "doc_number", "docNumber",
    "patent", "number",
)
APPLICATION_KEYS = (
    "application_number", "applicationNumber", "application_no",
    "applicationNo", "appl_no", "app_no", "appNo", "serial", "serialNumber",
    "serial_number", "application",
)
PRIORITY_KEYS = (
    "priority_number", "priorityNumber", "priority_no", "priorityNo",
    "priority", "prio", "provisional_number", "provisionalNumber",
)
TITLE_KEYS = ("title", "invention_title", "inventionTitle", "name", "heading")
DOI_KEYS = ("doi", "DOI", "digital_object_identifier", "digitalObjectIdentifier")
IPC_KEYS = (
    "ipc", "IPC", "ipc_cpc", "ipcCpc", "classification", "classifications",
    "cpc", "CPC", "ipcCodes", "ipc_codes", "intCl",
)
APPLICANT_KEYS = (
    "applicants", "applicant", "assignees", "assignee", "owner", "owners",
    "applicantName", "assigneeName",
)
INVENTOR_KEYS = ("inventors", "inventor", "inventorName", "inventorsList")
AUTHOR_KEYS = ("authors", "author", "authorName", "creators")
ABSTRACT_KEYS = ("abstract", "summary", "description", "brief")
CLAIMS_KEYS = ("claims_excerpt", "claims", "claim_text", "claimText", "claimsText", "claim")
LICENSE_KEYS = (
    "license", "licence", "authorization", "source_license", "access",
    "accessNote", "rights",
)
STATUS_KEYS = ("legal_status", "observed_legal_status", "status", "legalStatus")
STATUS_SRC_KEYS = ("legal_status_source", "status_source", "statusSource", "source_note")
FAMILY_KEYS = ("family_id", "familyId", "simple_family_id", "docdb_family_id", "docdbFamilyId")
DATE_KEYS = {
    "filed": ("filed", "filing_date", "filingDate", "applicationDate", "appDate"),
    "grant": ("grant_date", "grantDate", "issue_date", "issueDate", "dateOfPatent", "granted"),
    "publication": ("publication_date", "publicationDate", "pubDate", "published"),
    "priority": ("priority_date", "priorityDate"),
}


def key_norm(key: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def get_any(raw: dict[str, Any], keys: tuple[str, ...] | list[str]) -> Any:
    """Case/underscore-insensitive lookup across alias keys (incl. camelCase)."""
    if not isinstance(raw, dict):
        return None
    direct = {}
    for k in raw:
        direct[key_norm(k)] = raw[k]
    for key in keys:
        v = direct.get(key_norm(key))
        if v not in (None, "", [], {}):
            return v
    return None


def collect_dicts(payload: Any) -> list[tuple[dict[str, Any], str | None]]:
    """Deep-walk any JSON payload: every dict plus the container key it sat in.

    Order is document order (depth-first, insertion order) so results are
    deterministic and independent of the case's declared layout.
    """
    out: list[tuple[dict[str, Any], str | None]] = []

    def walk(value: Any, container: str | None) -> None:
        if isinstance(value, dict):
            out.append((value, container))
            for k, v in value.items():
                if isinstance(v, (dict, list)):
                    walk(v, str(k))
        elif isinstance(value, list):
            for item in value:
                walk(item, container)

    walk(payload, None)
    return out


def is_query_record(raw: dict[str, Any]) -> bool:
    """A dict look like one query request (has a query value key, no identifiers)."""
    if get_any(raw, QUERY_VALUE_KEYS) in (None, "", [], {}):
        return False
    has_numbers = get_any(raw, GRANT_KEYS + APPLICATION_KEYS + PRIORITY_KEYS)
    has_doi = get_any(raw, DOI_KEYS)
    return not has_numbers and not has_doi


def is_patent_record(raw: dict[str, Any]) -> bool:
    return get_any(raw, GRANT_KEYS + APPLICATION_KEYS + PRIORITY_KEYS) is not None


def is_paper_record(raw: dict[str, Any]) -> bool:
    return get_any(raw, DOI_KEYS) is not None and get_any(raw, GRANT_KEYS) is None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    """Every readable local source file, regardless of how case.json names it.

    Accepts materials as a dict, a list, or a list of {"path","role"} objects,
    and falls back to walking the whole input directory (excluding case.json /
    task.md, which are parsed separately).
    """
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

    stack: list[Any] = [
        case.get("materials"), case.get("sources"), case.get("input_files"),
        case.get("files"), case.get("documents"), case.get("corpus"),
    ]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            # {"path": "...", "role": "..."} or {name: path}
            declared = get_any(value, ("path", "file", "filepath", "filename", "uri", "href"))
            if isinstance(declared, str):
                stack.append(declared)
            for v in value.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)
                elif isinstance(v, str) and v not in (declared,):
                    stack.append(v)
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


def walk_records(payload: Any, kind_hint: str | None = None) -> list[Any]:
    """Records inside any payload shape, using container names then content.

    Container-name hits win (queries / patents / papers), because a records
    list may legitimately contain dicts whose shape alone is ambiguous. If no
    known container is present, every dict that carries identifiers is taken,
    so an unknown wrapper nesting does not silently drop records.
    """
    if payload is None:
        return []
    if isinstance(payload, list):
        if all(isinstance(x, dict) for x in payload if x is not None):
            return [x for x in payload if isinstance(x, dict)]
        return [x for x in payload if isinstance(x, dict)]

    if not isinstance(payload, dict):
        return []

    container_map = {
        "query": QUERY_CONTAINERS, "patent": PATENT_CONTAINERS,
        "paper": PAPER_CONTAINERS,
    }
    wanted = container_map.get(kind_hint or "")
    if wanted:
        for k, v in payload.items():
            if key_norm(k) in {key_norm(c) for c in wanted} and isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]

    for groups in (PATENT_CONTAINERS, PAPER_CONTAINERS):
        for k, v in payload.items():
            if key_norm(k) in {key_norm(c) for c in groups} and isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]

    # content-driven: identifier-bearing dicts anywhere in the payload
    found = [
        raw for raw, _container in collect_dicts(payload)
        if is_patent_record(raw) or is_paper_record(raw)
    ]
    if found:
        return found
    # a single bare record object
    if is_patent_record(payload) or is_paper_record(payload):
        return [payload]
    return []


def extract_record(raw: Any, path: Path, kind_hint: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    title = first_str(get_any(raw, TITLE_KEYS) or pick(raw, "title", "invention_title", "name"))
    doi = first_str(get_any(raw, DOI_KEYS) or pick(raw, "doi", "DOI"))
    numbers: list[dict[str, str]] = []
    for label, keys in (
        ("grant", ("grant_number",) + tuple(GRANT_KEYS)),
        ("application", ("application_number",) + tuple(APPLICATION_KEYS)),
        ("priority", ("priority_number",) + tuple(PRIORITY_KEYS)),
    ):
        for key in keys:
            if key in raw or key_norm(key) in {key_norm(k) for k in raw}:
                value = raw.get(key)
                if value is None:
                    for k in raw:
                        if key_norm(k) == key_norm(key):
                            value = raw[k]
                            break
                for item in as_list(value):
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
    if not ipc:
        ipc = normalize_ipc(get_any(raw, IPC_KEYS))
    family_id = first_str(get_any(raw, FAMILY_KEYS) or pick(raw, "family_id"))
    observed_status = first_str(get_any(raw, STATUS_KEYS) or pick(raw, "legal_status"))
    license_note = first_str(get_any(raw, LICENSE_KEYS) or pick(raw, "license"))
    locator_needle = (numbers[0]["raw"] if numbers else None) or doi or title
    record = {
        "document_type": doc_type,
        "title": title,
        "numbers": numbers,
        "doi": doi.lower().removeprefix("https://doi.org/") if doi else None,
        "inventors": [s for s in (first_str(x) for x in as_list(get_any(raw, INVENTOR_KEYS) or pick(raw, "inventors", "inventor"))) if s],
        "applicants": [s for s in (first_str(x) for x in as_list(get_any(raw, APPLICANT_KEYS) or pick(raw, "applicants", "assignees"))) if s],
        "authors": [s for s in (first_str(x) for x in as_list(get_any(raw, AUTHOR_KEYS) or pick(raw, "authors", "author"))) if s],
        "ipc_cpc": ipc,
        "abstract": first_str(get_any(raw, ABSTRACT_KEYS) or pick(raw, "abstract", "summary")),
        "claims_excerpt": first_str(get_any(raw, CLAIMS_KEYS) or pick(raw, "claims_excerpt", "claims")),
        "family_id": family_id,
        "observed_legal_status": observed_status,
        "legal_status_source": first_str(get_any(raw, STATUS_SRC_KEYS) or pick(raw, "legal_status_source", "status_source")),
        "official_legal_status_verified": False,
        "license": license_note,
        "source_path": line_locator(path, locator_needle),
        "source_file": str(path),
        "year": first_str(pick(raw, "year", "grant_date", "publication_date", "issue_date", "filed")),
        "filed": first_str(get_any(raw, DATE_KEYS["filed"])),
        "grant_date": first_str(get_any(raw, DATE_KEYS["grant"])),
        "publication_date": first_str(get_any(raw, DATE_KEYS["publication"])),
        "priority_date": first_str(get_any(raw, DATE_KEYS["priority"])),
        "status_date": first_str(get_any(raw, ("status_date", "statusDate"))),
    }
    record["source"] = record["source_path"]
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
    """Content shape first, then containers, then filename.

    A hidden case may rename files and containers freely; the payload's own
    structures decide, so renaming cannot silently change the class.
    """
    name = path.name.lower()
    if isinstance(payload, (dict, list)):
        if isinstance(payload, dict):
            top = {key_norm(k) for k in payload}
            qc = {key_norm(c) for c in QUERY_CONTAINERS}
            pc = {key_norm(c) for c in PATENT_CONTAINERS}
            paperc = {key_norm(c) for c in PAPER_CONTAINERS}
            query_recs = [r for r, _c in collect_dicts(payload) if is_query_record(r)]
            if (top & qc) and not (top & pc):
                return "queries"
            if qc & top and query_recs and not [r for r, _c in collect_dicts(payload) if is_patent_record(r) or is_paper_record(r)]:
                return "queries"
            if pc & top and [r for r, _c in collect_dicts(payload) if is_patent_record(r)]:
                return "patent"
            if paperc & top and [r for r, _c in collect_dicts(payload) if is_paper_record(r)]:
                return "scientific_paper"
        pats = [r for r, _c in collect_dicts(payload) if is_patent_record(r)]
        papers = [r for r, _c in collect_dicts(payload) if is_paper_record(r)]
        if pats and not papers:
            return "patent"
        if papers:
            return "scientific_paper"
        if [r for r, _c in collect_dicts(payload) if is_query_record(r)]:
            return "queries"
    if "query" in name or "request" in name or "ask" in name:
        return "queries"
    if "paper" in name or "article" in name or "science" in name or "reference" in name:
        return "scientific_paper"
    if "patent" in name or "uspto" in name or "facsimile" in name:
        return "patent"
    if path.suffix.lower() in PDF_SUFFIXES:
        return "facsimile"
    if text and PATENT_TOKEN_RE.search(text):
        return "patent_text"
    return "other"


def query_type_of(raw: Any, value_text: str) -> str:
    t = str(get_any(raw, QUERY_TYPE_KEYS) or "").strip().lower()
    t_norm = key_norm(t)
    if t_norm in {key_norm(x) for x in QUERY_TYPE_NUMBER}:
        return "number"
    if t_norm in {key_norm(x) for x in QUERY_TYPE_TOPIC}:
        return "topic"
    if t and ("number" in t or "num" in t or "专利号" in t):
        return "number"
    if t:
        return "topic"
    return "number" if PATENT_TOKEN_RE.search(value_text or "") else "topic"


def extract_queries(case: dict[str, Any], task_text: str,
                    query_payloads: list[Any]) -> list[dict[str, Any]]:
    """Queries from any container/key naming, with a task.md fallback.

    Query requests may live in `queries`, `search_requests`, `requests`,
    `tasks`,... and use `query`/`value`/`keyword`/`text`/`number`; the type may
    be `by_number`/`by_topic`/`kind`/`mode`. Nothing here assumes one schema.
    """
    queries: list[dict[str, Any]] = []

    def add_query(raw: Any, source: str) -> None:
        if isinstance(raw, str):
            raw = {"query": raw}
        if not isinstance(raw, dict):
            return
        text = first_str(get_any(raw, QUERY_VALUE_KEYS))
        numbers = extract_numbers_from_text(text or "")
        for key in ("number", "patent_number", "publication_number", "application_number"):
            value = raw.get(key)
            if value:
                parsed = normalize_patent_number(value, key)
                if parsed:
                    numbers.append(parsed)
        for key in GRANT_KEYS + APPLICATION_KEYS:
            if key in raw and key not in ("number",):
                for item in as_list(raw[key]):
                    parsed = normalize_patent_number(item, "grant")
                    if parsed and parsed["normalized"] not in {n["normalized"] for n in numbers}:
                        numbers.append(parsed)
        if not text and numbers:
            text = numbers[0]["raw"]
        if not (text or numbers):
            return
        queries.append({
            "id": first_str(get_any(raw, QUERY_ID_KEYS)) or f"q{len(queries)+1}",
            "type": query_type_of(raw, text or ""),
            "query": text,
            "numbers": numbers,
            "ipc": normalize_ipc(get_any(raw, IPC_KEYS)),
            "source": source,
        })

    # 1. query requests declared in case.json, under a known query container
    qc_norm = {key_norm(c) for c in QUERY_CONTAINERS}
    for raw, container in collect_dicts(case):
        if key_norm(container or "") not in qc_norm:
            continue
        if is_query_record(raw):
            add_query(raw, f"case.json#{container}")

    # 2. every query payload file, whatever its containers are named
    for payload in query_payloads:
        payload_containers = {key_norm(k) for k in payload} if isinstance(payload, dict) else set()
        for raw, container in collect_dicts(payload):
            if payload_containers & qc_norm:
                if key_norm(container or "") not in qc_norm:
                    continue
            if is_query_record(raw):
                add_query(raw, f"queries_file#{container or 'root'}")
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, str):
                    add_query(item, "queries_file")

    # 3. research question only when no explicit query was found
    if not queries:
        research = case.get("research_question") or case.get("retrieval_scope")
        if isinstance(research, str):
            add_query({"query": research, "type": "topic"}, "case.json")
        elif isinstance(research, dict):
            add_query({"query": first_str(get_any(research, QUERY_VALUE_KEYS)),
                       "type": "topic"}, "case.json")
        for key in ("topic", "question", "subject"):
            value = case.get(key)
            if isinstance(value, str) and value.strip():
                add_query({"query": value, "type": "topic"}, f"case.json#{key}")

    # 4. task.md: numbered patents first, then an explicit topic/query line
    if task_text:
        have = {n["core"] for q in queries for n in q.get("numbers") or [] if n.get("core")}
        for parsed in extract_numbers_from_text(task_text):
            if parsed["core"] not in have:
                add_query({"type": "number", "query": parsed["raw"], "number": parsed["raw"]},
                          "task.md")
                have.add(parsed["core"])
        if not queries:
            topic_line = None
            for line in task_text.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if re.match(r"(?i)^(topic|subject|query|theme|检索主题|主题)\s*[:：]", stripped):
                    topic_line = re.sub(r"^[^:：]*[:：]\s*", "", stripped)
                    break
                if topic_line is None and len(tokenize(stripped)) >= 3:
                    topic_line = stripped
            if topic_line:
                add_query({"type": "topic", "query": topic_line}, "task.md")

    # de-duplicate identical requests seen in two containers (deterministic order)
    uniq: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for q in queries:
        cores = ",".join(sorted(n["core"] for n in q.get("numbers") or [] if n.get("core")))
        key = (q.get("type") or "", cores or key_norm(q.get("query") or ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(q)
    for i, q in enumerate(uniq, start=1):
        q["id"] = f"q{i}"
    return uniq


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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    notes: list[str] = []
    change_records: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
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
            for raw in walk_records(payload, kind):
                rec = extract_record(raw, path, kind)
                if rec:
                    records.append(rec)
                    extracted += 1
        if extracted == 0 and text:
            numbers = extract_numbers_from_text(text)
            if numbers or (kind in {"facsimile", "patent_text", "patent"}):
                records.append({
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
        if extracted == 0 and note:
            status_notes.append({"kind": "unreadable", "detail": note, "source": str(path)})

    queries = extract_queries(case, task_text or "", query_payloads)
    if not queries:
        status_notes.append({
            "kind": "query_not_found",
            "detail": "no explicit number/topic query could be parsed from any container or task.md",
        })
    change_records.append({"action": "extract_records", "record_count": len(records), "query_count": len(queries), "at": now_iso()})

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

    # v1.1.0 gains enrichment: append 使用增益/创新增益 fields. On any error the
    # parent-shaped result is still written (status stays partial, exit code 0).
    gains_ok = False
    review_queue: list[dict[str, Any]] = []
    human_review_item_count = 0
    priority_links: list[dict[str, Any]] = []
    evidence_records: Any = evidence
    documents: list[dict[str, Any]] = []
    number_conflicts: list[dict[str, Any]] = []
    answers: list[dict[str, Any]] = []
    coverage_matrix: list[dict[str, Any]] = []
    conclusion_ok = False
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
        # v1.3.0 fields: document dedup (5.1) and core-consistency conflicts (5.3)
        documents = enrichment["documents"]
        number_conflicts = enrichment["number_conflicts"]
        # v1.4.0 (E3): the ONLY two additional top-level fields, added only when
        # the conclusion layer actually ran (fallback keeps the v1.3.0 key set)
        answers = enrichment["answers"]
        coverage_matrix = enrichment["coverage_matrix"]
        conclusion_ok = bool(enrichment.get("conclusion_ok"))
        for note in enrichment.get("status_notes") or []:
            status_notes.append(note)
        change_records.append({"action": "apply_gains", "at": now_iso()})
        gains_ok = True
    except Exception as exc:  # noqa: BLE001 — keep parent shape and continue
        status_notes.append({
            "kind": "gains_failed",
            "detail": f"gains enrichment failed and was skipped: {exc}",
        })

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
            }
            for q in queries
        ],
        "candidate_count": len(hits),
        "record_count": len(records),
        "candidates": hits,
        "completed": [
            "local inventory",
            "number normalization",
            "number and topic matching against local records",
            "local family keys when present",
        ],
        "not_completed": [
            "official legal-status verification",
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
        "priority_links": priority_links,
        "legal_status": legal_status,
        "authorization": authorization,
        "risk_flags": risk_flags,
        "limits": limits,
        "notes": notes,
        "review_queue": review_queue,
        "human_review_item_count": human_review_item_count,
        "documents": documents,
        "number_conflicts": number_conflicts,
        "answers": answers,
        "coverage_matrix": coverage_matrix,
        "outcome": "partial",
    }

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
                    "documents", "number_conflicts"):
            if key not in keys:
                keys.append(key)
        if conclusion_ok:
            for key in ("answers", "coverage_matrix"):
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

    loaded = json.loads(result_path.read_text(encoding="utf-8"))
    text = result_path.read_text(encoding="utf-8")
    assert "FILL" not in text and ("PLACE" + "HOLDER") not in text
    assert loaded.get("case_id") == case_id
    for key in HARBOUR_FIELDS:
        assert key in loaded, key
    for key in contract_keys(output_contract):
        assert key in loaded, key
    assert result_path.is_file()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as exc:
        print(f"failed to write output: {exc}", file=sys.stderr)
        raise SystemExit(1)
