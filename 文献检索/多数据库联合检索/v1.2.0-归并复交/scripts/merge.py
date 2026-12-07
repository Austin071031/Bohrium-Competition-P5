#!/usr/bin/env python3
"""Deterministic cross-database merge for the multi-database joint search skill.

Input  : raw local response records already walked by run.py, plus the parsed
         start-up records, the file inventory and the case's expected databases.
Output : one dictionary with the merged record set and every judgement behind it
         (dedup_decisions, dedup_review, conflicts, coverage, provenance,
         degraded_sources, review_queue, evidence_records, method).

Everything here is pure Python: no network, no model, no randomness, no clock.
The same inputs always produce the same merge, and every list is sorted by a
stable key so that repeated runs are byte-identical.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

MISSING = object()
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>]+", re.I)
CANONICAL_FIELDS = (
    "title", "authors", "year", "journal", "type",
    "volume", "issue", "page", "doi", "pmid", "pmcid",
)
BIBLIOGRAPHIC_FIELDS = ("title", "authors", "year", "journal", "type", "volume", "issue", "page")
MISSING_FIELD_SLOT = ("title", "authors", "year", "journal")
NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "phd", "md"}
IDENTITY_TITLE_SIMILARITY_THRESHOLD = 0.34

# Compact fallback so that a missing resource file degrades instead of crashing.
BUILTIN_FIELD_MAP: dict[str, Any] = {
    "schema_version": "multi-db-field-map/builtin-fallback",
    "canonical_fields": list(CANONICAL_FIELDS),
    "missing_vs_unknown": {
        "present": "mapped key exists and parses",
        "absent": "none of the mapped raw keys exists in the source record",
        "unknown": "mapped key exists but cannot be parsed",
    },
    "author_normalization": {"target_form": "\u300afamily\u300b, \u300ainitials\u300b", "shapes": {}},
    "year_semantics": {"labels": {}},
    "field_priority": {
        "default": ["crossref", "publisher", "europepmc", "other"],
        "by_field": {"pmid": ["europepmc"], "pmcid": ["europepmc"]},
    },
    "sources": {
        "crossref": {"fields": {
            "title": {"keys": ["title", "original-title"]},
            "authors": {"keys": ["author"], "shape": "family_given"},
            "year": {"keys": ["published-print", "issued", "published-online", "published"],
                     "key_priority": ["published-print", "issued", "published-online", "published"]},
            "journal": {"keys": ["container-title"]},
            "type": {"keys": ["type"]},
            "volume": {"keys": ["volume"]},
            "issue": {"keys": ["issue"]},
            "page": {"keys": ["page"]},
            "doi": {"keys": ["DOI", "doi"]},
            "pmid": {"keys": []},
            "pmcid": {"keys": []},
        }},
        "europepmc": {"fields": {
            "title": {"keys": ["title", "article_title"]},
            "authors": {"keys": ["authorString"], "shape": "author_string"},
            "year": {"keys": ["pubYear"]},
            "journal": {"keys": ["journalTitle", "journal"]},
            "type": {"keys": ["pubType"]},
            "volume": {"keys": ["journalVolume", "volume"]},
            "issue": {"keys": ["issue"]},
            "page": {"keys": ["pageInfo", "page"]},
            "doi": {"keys": ["doi", "DOI"]},
            "pmid": {"keys": ["pmid", "PMID"]},
            "pmcid": {"keys": ["pmcid", "PMCID"]},
        }},
        "publisher": {"fields": {
            "title": {"keys": ["title"]},
            "authors": {"keys": ["author", "authors", "authorString"], "shape": "mixed"},
            "year": {"keys": ["coverDate", "publishedDate", "date"]},
            "journal": {"keys": ["journalTitle", "publicationName", "journal"]},
            "type": {"keys": ["type", "articleType"]},
            "volume": {"keys": ["volume"]},
            "issue": {"keys": ["issue"]},
            "page": {"keys": ["page", "pages", "pageRange"]},
            "doi": {"keys": ["doi", "DOI"]},
            "pmid": {"keys": []},
            "pmcid": {"keys": []},
        }},
        "other": {"fields": {
            "title": {"keys": ["title", "TI"]},
            "authors": {"keys": ["author", "authors", "AU"], "shape": "mixed"},
            "year": {"keys": ["year", "issued", "pubYear", "coverDate", "PY"]},
            "journal": {"keys": ["journal", "container-title", "journalTitle", "JO"]},
            "type": {"keys": ["type", "pubType"]},
            "volume": {"keys": ["volume", "VL"]},
            "issue": {"keys": ["issue", "IS"]},
            "page": {"keys": ["page", "pages", "pageInfo"]},
            "doi": {"keys": ["doi", "DOI"]},
            "pmid": {"keys": ["pmid", "PMID"]},
            "pmcid": {"keys": ["pmcid", "PMCID"]},
        }},
    },
}


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_doi(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    text = text.strip().rstrip(").,;")
    if text.lower().startswith("10."):
        return text.lower()
    found = DOI_RE.search(text)
    return found.group(0).rstrip(").,;").lower() if found else None


def normalize_pm(value: Any, prefix: str) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"[^0-9A-Za-z]", "", text).upper()
    if not text:
        return None
    if prefix == "pmcid":
        if text.startswith("PMC"):
            text = text[3:]
        return f"PMC{text}" if text.isdigit() else None
    return text if text.isdigit() else None


def year_from(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 1000 <= value <= 2100 else None
    if isinstance(value, str):
        match = re.search(r"(1[5-9]\d{2}|20\d{2}|21\d{2})", value)
        return int(match.group(1)) if match else None
    if isinstance(value, dict):
        parts = value.get("date-parts")
        if isinstance(parts, list) and parts:
            head = parts[0]
            if isinstance(head, list) and head:
                return year_from(head[0])
            return year_from(head)
        for key in ("year", "pubYear", "publication_year", "date", "value"):
            if key in value:
                found = year_from(value.get(key))
                if found:
                    return found
        return None
    if isinstance(value, (list, tuple)) and value:
        return year_from(value[0])
    return None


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
        for key in ("title", "name", "value", "text", "family"):
            if key in value:
                text = first_str(value.get(key))
                if text:
                    return text
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return None


def clean_text(value: Any) -> str | None:
    text = first_str(value)
    if text is None:
        return None
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def norm_title(value: Any) -> str:
    text = clean_text(value)
    if not text:
        return ""
    text = _strip_accents(text).lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = text.replace("_", " ")
    return re.sub(r"\s+", " ", text).strip()


def title_tokens(title_norm: str) -> set[str]:
    return {tok for tok in title_norm.split(" ") if tok}


def title_similarity(left: str, right: str) -> float:
    a, b = title_tokens(left), title_tokens(right)
    if not a or not b:
        return 1.0
    return len(a & b) / float(len(a | b))


def titles_clearly_different(left: str, right: str) -> bool:
    if not left or not right:
        return False
    if left == right or left in right or right in left:
        return False
    return title_similarity(left, right) < IDENTITY_TITLE_SIMILARITY_THRESHOLD


def _initials(given: str) -> str:
    """Initials of a given-name string: "Jennifer A." -> JA, "JA" -> JA, "Feng" -> F."""
    text = (given or "").strip()
    if not text:
        return ""
    letters_only = re.sub(r"[^\w]", "", text, flags=re.UNICODE)
    if letters_only and len(letters_only) <= 4 and letters_only.isupper():
        return letters_only.upper()
    out: list[str] = []
    for word in re.split(r"[\s.\-]+", text):
        match = re.match(r"[^\W\d_]", word, flags=re.UNICODE)
        if match:
            out.append(match.group(0).upper())
    return "".join(out)


def _norm_person(family: str | None, given: str | None) -> str | None:
    fam = clean_text(family) or ""
    fam = fam.strip().strip(",").strip()
    fam = re.sub(r"\s+", " ", fam)
    if not fam:
        return None
    if fam.lower() in NAME_SUFFIXES:
        return None
    ini = _initials(clean_text(given) or "")
    return f"{fam}, {ini}" if ini else fam


def parse_person_token(token: str) -> str | None:
    token = clean_text(token) or ""
    token = token.strip().strip(",").strip()
    if not token:
        return None
    if token.lower() in {"et al", "et al.", "others", "and others"}:
        return None
    if "," in token:
        family, given = token.split(",", 1)
        return _norm_person(family, given)
    words = token.split()
    if len(words) == 1:
        return _norm_person(words[0], "")
    last = words[-1].strip(".")
    letters = re.sub(r"[^A-Za-z]", "", last)
    if letters and len(letters) <= 4 and re.fullmatch(r"[A-Z][A-Za-z.]*", last or ""):
        return _norm_person(" ".join(words[:-1]), last)
    return _norm_person(last, " ".join(words[:-1]))


def split_author_string(value: str) -> list[str]:
    text = clean_text(value) or ""
    if not text:
        return []
    if ";" in text:
        raw_parts = text.split(";")
    elif re.search(r"\band\b", text, flags=re.I):
        raw_parts = re.split(r"\band\b", text, flags=re.I)
    else:
        raw_parts = text.split(",")
    out: list[str] = []
    for part in raw_parts:
        person = parse_person_token(part)
        if person:
            out.append(person)
    return out


def authors_family_given(value: Any) -> list[str]:
    out: list[str] = []
    items = value if isinstance(value, list) else [value]
    for item in items:
        if isinstance(item, dict):
            family = first_str(item.get("family") or item.get("last") or item.get("surname"))
            given = first_str(item.get("given") or item.get("first"))
            person = _norm_person(family, given)
            if person:
                out.append(person)
                continue
            literal = first_str(item.get("name") or item.get("literal") or item.get("authorString"))
            if literal:
                out.extend(split_author_string(literal))
        elif isinstance(item, str):
            out.extend(split_author_string(item))
    return out


def canonical_authors(value: Any, shape: str) -> list[str]:
    if value is None:
        return []
    if shape == "family_given":
        return authors_family_given(value)
    if shape == "author_string":
        if isinstance(value, list):
            out: list[str] = []
            for item in value:
                out.extend(canonical_authors(item, "author_string"))
            return out
        return split_author_string(first_str(value) or "")
    out = authors_family_given(value)
    if out:
        return out
    if isinstance(value, str):
        return split_author_string(value)
    return []


def first_family_norm(authors: Any) -> str:
    if not authors:
        return ""
    if isinstance(authors, str):
        authors = [authors]
    head = str(authors[0])
    family = head.split(",")[0]
    return re.sub(r"[^a-z0-9]", "", _strip_accents(family).lower())


def sorted_unique(items: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    out: list[Any] = []
    for item in items:
        marker = json.dumps(item, ensure_ascii=False, sort_keys=True) if isinstance(item, (dict, list)) else item
        if marker in seen:
            continue
        seen.add(marker)
        out.append(item)
    return out


# --------------------------------------------------------------------------
# field map loading
# --------------------------------------------------------------------------

def load_field_map(resources_dir: Path | None) -> tuple[dict[str, Any], str, list[str]]:
    notes: list[str] = []
    path = (resources_dir / "field_map.json") if resources_dir else None
    if path is not None and path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and isinstance(payload.get("sources"), dict):
                return payload, f"{path.as_posix()}", notes
            notes.append(f"field_map_unusable {path.as_posix()}")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            notes.append(f"field_map_unreadable {path.as_posix()}: {type(exc).__name__}")
    else:
        notes.append("field_map_resource_missing; builtin fallback used")
    return BUILTIN_FIELD_MAP, "builtin:multi-db-field-map/v1", notes


# --------------------------------------------------------------------------
# raw key access
# --------------------------------------------------------------------------

def get_path(obj: Any, path: str) -> Any:
    current = obj
    for part in path.split("."):
        if isinstance(current, dict):
            if part not in current:
                return MISSING
            current = current[part]
        elif isinstance(current, list):
            found = MISSING
            for item in current:
                if isinstance(item, dict) and part in item:
                    found = item[part]
                    break
            if found is MISSING:
                return MISSING
            current = found
        else:
            return MISSING
    return current


def _guard_ok(raw: Any, guard: dict[str, Any]) -> bool:
    for key, allowed in (guard.get("when") or {}).items():
        value = get_path(raw, key)
        if value is MISSING:
            return False
        if not isinstance(allowed, list):
            allowed = [allowed]
        if str(value).strip().lower() not in {str(a).strip().lower() for a in allowed}:
            return False
    return True


def mapped_keys(raw: Any, spec: dict[str, Any]) -> list[str]:
    keys = [k for k in (spec.get("keys") or []) if get_path(raw, k) is not MISSING]
    for guard in spec.get("guarded_keys") or []:
        key = guard.get("key")
        if key and get_path(raw, key) is not MISSING and _guard_ok(raw, guard):
            keys.append(key)
    return keys


def parse_field(field: str, raw: Any, key: str, spec: dict[str, Any]) -> Any:
    value = get_path(raw, key)
    if value is MISSING or value is None:
        return None
    if field == "authors":
        shape = spec.get("shape") or "mixed"
        authors = canonical_authors(value, shape)
        return authors or None
    if field == "year":
        return year_from(value)
    if field == "doi":
        return normalize_doi(value)
    if field == "pmid":
        return normalize_pm(value, "pmid")
    if field == "pmcid":
        return normalize_pm(value, "pmcid")
    text = first_str(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        text = str(value)
    if field in {"title", "journal", "type"}:
        return clean_text(text)
    if field in {"volume", "issue", "page"}:
        text = clean_text(text)
        return text
    return text


# --------------------------------------------------------------------------
# mapping one source record
# --------------------------------------------------------------------------

def map_record(raw: Any, db: str, path_str: str, locator: str, fmap: dict[str, Any],
               src_id: str) -> dict[str, Any]:
    sources = fmap.get("sources") or {}
    db_spec = sources.get(db) or sources.get("other") or {}
    field_specs = db_spec.get("fields") or {}
    labels = (fmap.get("year_semantics") or {}).get("labels") or {}

    fields: dict[str, Any] = {}
    states: dict[str, str] = {}
    raw_keys: dict[str, Any] = {}
    semantics: dict[str, Any] = {}

    for field in CANONICAL_FIELDS:
        spec = dict(field_specs.get(field) or {})
        present = mapped_keys(raw, spec)
        if not present:
            fields[field] = None
            states[field] = "absent"
            raw_keys[field] = None
            continue
        order: list[str] = []
        for key in (spec.get("key_priority") or []) + present:
            if key in present and key not in order:
                order.append(key)
        value = None
        used = present[0]
        for key in order:
            parsed = parse_field(field, raw, key, spec)
            if parsed not in (None, "", []):
                value = parsed
                used = key
                break
        fields[field] = value
        states[field] = "present" if value not in (None, "", []) else "unknown"
        raw_keys[field] = used
        if field == "year":
            semantics[field] = labels.get(used, "unspecified")

    if fields["pmid"] and db != "europepmc":
        fields["pmid"] = None
        states["pmid"] = "absent"
    if fields["pmcid"] and db != "europepmc":
        fields["pmcid"] = None
        states["pmcid"] = "absent"

    for field in ("doi", "pmid", "pmcid"):
        if fields.get(field):
            states[field] = "present"

    return {
        "src_id": src_id,
        "source_db": db,
        "path": path_str,
        "locator": locator,
        "fields": fields,
        "states": states,
        "raw_keys": raw_keys,
        "semantics": semantics,
        "norm_title": norm_title(fields.get("title")),
        "first_family": first_family_norm(fields.get("authors")),
        "raw": raw,
    }


# --------------------------------------------------------------------------
# union-find with deterministic roots
# --------------------------------------------------------------------------

class DSU:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, left: int, right: int) -> bool:
        a, b = self.find(left), self.find(right)
        if a == b:
            return False
        if a < b:
            self.parent[b] = a
        else:
            self.parent[a] = b
        return True


# --------------------------------------------------------------------------
# the merge itself
# --------------------------------------------------------------------------

def _locators(members: list[dict[str, Any]]) -> list[str]:
    return [m["locator"] for m in members]


def run_merge(
    raw_records: list[dict[str, Any]],
    extracted: list[dict[str, Any]],
    inventory: list[dict[str, Any]],
    expected_databases: list[str],
    resources_dir: Path | None,
    degraded_sources: list[dict[str, Any]] | None = None,
    parent_missing_database: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    fmap, fmap_path, map_notes = load_field_map(resources_dir)
    degraded = list(degraded_sources or [])

    records: list[dict[str, Any]] = []
    for index, item in enumerate(raw_records):
        raw = item.get("raw")
        db = str(item.get("source_db") or "other")
        path_str = str(item.get("path") or "")
        locator = str(item.get("locator") or f"{path_str}:1")
        records.append(map_record(raw, db, path_str, locator, fmap, f"S-{index + 1:03d}"))

    n = len(records)
    dsu = DSU(n) if n else DSU(0)

    dedup_decisions: list[dict[str, Any]] = []
    dedup_review: list[dict[str, Any]] = []
    mapping_usage: dict[tuple[str, str, str], int] = {}

    def note_mapping(record: dict[str, Any]) -> None:
        for field in CANONICAL_FIELDS:
            if record["states"].get(field) == "present":
                key = (record["source_db"], field, str(record["raw_keys"].get(field)))
                mapping_usage[key] = mapping_usage.get(key, 0) + 1

    for record in records:
        note_mapping(record)

    def add_decision(rule_id: str, members: list[dict[str, Any]], compared: dict[str, Any],
                     merged: bool, group_key: str, extra: dict[str, Any] | None = None) -> str:
        decision_id = f"DD-{len(dedup_decisions) + 1:04d}"
        entry = {
            "decision_id": decision_id,
            "rule_id": rule_id,
            "merged": merged,
            "members": _locators(members),
            "member_records": [m["src_id"] for m in members],
            "member_dbs": [m["source_db"] for m in members],
            "compared_fields": compared,
            "group_key": group_key,
        }
        if extra:
            entry.update(extra)
        dedup_decisions.append(entry)
        return decision_id

    def add_review(rule_id: str, kind: str, members: list[dict[str, Any]], decision_id: str | None,
                   mismatched: list[dict[str, Any]], extra: dict[str, Any] | None = None) -> None:
        entry = {
            "review_id": f"DR-{len(dedup_review) + 1:04d}",
            "rule_id": rule_id,
            "kind": kind,
            "decision_id": decision_id,
            "members": _locators(members),
            "member_records": [m["src_id"] for m in members],
            "mismatched_fields": mismatched,
            "source": _locators(members)[0] if members else None,
        }
        if extra:
            entry.update(extra)
        dedup_review.append(entry)

    def add_conflict_review(conflict: dict[str, Any]) -> None:
        if conflict["resolution"] != "unresolved":
            return
        add_review(
            "CONFLICT-PRIORITY", "unresolved_field_conflict",
            [{"locator": conflict["kept_source"], "src_id": "?", "source_db": conflict["kept_db"]},
             {"locator": conflict["dropped_source"], "src_id": "?", "source_db": conflict["dropped_db"]}],
            None,
            [{"field": conflict["field"],
              "left": conflict["kept_value"], "right": conflict["dropped_value"],
              "left_locator": conflict["kept_source"], "right_locator": conflict["dropped_source"]}],
            extra={"not_merged": True, "field": conflict["field"]},
        )
        dedup_review[-1]["record_ids"] = [conflict["record_id"]]

    if n:
        order = sorted(range(n), key=lambda i: (records[i]["locator"], i))

        # ---- pass 1: DEDUP-DOI (kept from the earlier version) --------------
        doi_buckets: dict[str, list[int]] = {}
        for i in order:
            doi = records[i]["fields"].get("doi")
            if doi:
                doi_buckets.setdefault(doi, []).append(i)
        for doi in sorted(doi_buckets):
            idxs = doi_buckets[doi]
            if len(idxs) < 2:
                continue
            subclusters: list[list[int]] = []
            conflicts: list[tuple[int, int]] = []
            for i in idxs:
                placed = False
                for cluster in subclusters:
                    rep = cluster[0]
                    if titles_clearly_different(records[i]["norm_title"], records[rep]["norm_title"]):
                        conflicts.append((rep, i))
                        continue
                    cluster.append(i)
                    placed = True
                    break
                if not placed:
                    subclusters.append([i])
            for cluster in subclusters:
                for other in cluster[1:]:
                    dsu.union(cluster[0], other)
            members = [records[i] for i in idxs]
            decision_id = add_decision(
                "DEDUP-DOI", members,
                {
                    "doi": [records[i]["fields"].get("doi") for i in idxs],
                    "title": [records[i]["fields"].get("title") for i in idxs],
                    "normalized_title": [records[i]["norm_title"] for i in idxs],
                },
                merged=len(subclusters) < len(idxs),
                group_key=f"doi:{doi}",
                extra={"subcluster_count": len(subclusters)},
            )
            for left, right in conflicts:
                add_review(
                    "DEDUP-ARBITRATE", "IDENTITY-CONFLICT",
                    [records[left], records[right]], decision_id,
                    [{
                        "field": "title",
                        "left": records[left]["fields"].get("title"),
                        "right": records[right]["fields"].get("title"),
                        "left_locator": records[left]["locator"],
                        "right_locator": records[right]["locator"],
                        "shared_field": "doi",
                        "shared_value": doi,
                        "title_similarity": round(title_similarity(records[left]["norm_title"],
                                                                   records[right]["norm_title"]), 4),
                    }],
                    extra={"not_merged": True},
                )
                add_decision(
                    "DEDUP-ARBITRATE", [records[left], records[right]],
                    {"doi": [doi, doi],
                     "normalized_title": [records[left]["norm_title"], records[right]["norm_title"]]},
                    merged=False, group_key=f"doi:{doi}",
                    extra={"review_kind": "IDENTITY-CONFLICT", "review_id": dedup_review[-1]["review_id"]},
                )

        # ---- pass 2: DEDUP-EXACT-ID ----------------------------------------
        for field in ("pmid", "pmcid"):
            buckets: dict[str, list[int]] = {}
            for i in order:
                value = records[i]["fields"].get(field)
                if value:
                    buckets.setdefault(str(value), []).append(i)
            for value in sorted(buckets):
                idxs = buckets[value]
                if len(idxs) < 2:
                    continue
                for other in idxs[1:]:
                    dsu.union(idxs[0], other)
                add_decision(
                    "DEDUP-EXACT-ID", [records[i] for i in idxs],
                    {field: [records[i]["fields"].get(field) for i in idxs],
                     "doi": [records[i]["fields"].get("doi") for i in idxs]},
                    merged=True, group_key=f"{field}:{value}",
                )

        # ---- pass 3: DEDUP-TITLE-AUTHOR-YEAR + grey zone -------------------
        title_buckets: dict[str, list[int]] = {}
        for i in order:
            if records[i]["norm_title"]:
                title_buckets.setdefault(records[i]["norm_title"], []).append(i)
        for title_key in sorted(title_buckets):
            idxs = title_buckets[title_key]
            if len(idxs) < 2:
                continue
            family_buckets: dict[str, list[int]] = {}
            for i in idxs:
                family_buckets.setdefault(records[i]["first_family"], []).append(i)
            families = sorted(family_buckets)
            # cross-family: same title, different first-author family -> arbitrate only
            for left_pos, left_family in enumerate(families):
                for right_family in families[left_pos + 1:]:
                    if not left_family or not right_family:
                        continue
                    for left in family_buckets[left_family]:
                        for right in family_buckets[right_family]:
                            if dsu.find(left) == dsu.find(right):
                                continue
                            decision_id = add_decision(
                                "DEDUP-ARBITRATE", [records[left], records[right]],
                                {"normalized_title": [records[left]["norm_title"], records[right]["norm_title"]],
                                 "first_author_family": [records[left]["first_family"], records[right]["first_family"]],
                                 "year": [records[left]["fields"].get("year"), records[right]["fields"].get("year")]},
                                merged=False, group_key=f"title:{title_key}",
                                extra={"review_kind": "grey_zone_author"},
                            )
                            add_review(
                                "DEDUP-ARBITRATE", "grey_zone_author",
                                [records[left], records[right]], decision_id,
                                [{"field": "first_author_family",
                                  "left": records[left]["first_family"],
                                  "right": records[right]["first_family"],
                                  "left_locator": records[left]["locator"],
                                  "right_locator": records[right]["locator"]}],
                                extra={"not_merged": True, "shared_normalized_title": title_key},
                            )
            # within family: year comparison
            for family in families:
                if not family:
                    continue
                members = sorted(family_buckets[family],
                                 key=lambda i: (records[i]["fields"].get("year") is None,
                                                records[i]["fields"].get("year") or 0, i))
                for pos, left in enumerate(members):
                    for right in members[pos + 1:]:
                        if dsu.find(left) == dsu.find(right):
                            continue
                        left_doi = records[left]["fields"].get("doi")
                        right_doi = records[right]["fields"].get("doi")
                        compared = {
                            "normalized_title": [records[left]["norm_title"], records[right]["norm_title"]],
                            "first_author_family": [records[left]["first_family"], records[right]["first_family"]],
                            "year": [records[left]["fields"].get("year"), records[right]["fields"].get("year")],
                            "doi": [left_doi, right_doi],
                        }
                        if left_doi and right_doi and left_doi != right_doi:
                            decision_id = add_decision(
                                "DEDUP-ARBITRATE", [records[left], records[right]], compared,
                                merged=False, group_key=f"title:{title_key}",
                                extra={"review_kind": "IDENTITY-CONFLICT"},
                            )
                            add_review(
                                "DEDUP-ARBITRATE", "IDENTITY-CONFLICT",
                                [records[left], records[right]], decision_id,
                                [{"field": "doi", "left": left_doi, "right": right_doi,
                                  "left_locator": records[left]["locator"],
                                  "right_locator": records[right]["locator"]}],
                                extra={"not_merged": True, "shared_normalized_title": title_key},
                            )
                            continue
                        left_year = records[left]["fields"].get("year")
                        right_year = records[right]["fields"].get("year")
                        if left_year is not None and right_year is not None and abs(left_year - right_year) > 1:
                            decision_id = add_decision(
                                "DEDUP-ARBITRATE", [records[left], records[right]], compared,
                                merged=False, group_key=f"title:{title_key}",
                                extra={"review_kind": "grey_zone_year"},
                            )
                            add_review(
                                "DEDUP-ARBITRATE", "grey_zone_year",
                                [records[left], records[right]], decision_id,
                                [{"field": "year", "left": left_year, "right": right_year,
                                  "left_locator": records[left]["locator"],
                                  "right_locator": records[right]["locator"]}],
                                extra={"not_merged": True, "shared_normalized_title": title_key},
                            )
                            continue
                        dsu.union(left, right)
                        add_decision(
                            "DEDUP-TITLE-AUTHOR-YEAR", [records[left], records[right]], compared,
                            merged=True, group_key=f"title:{title_key}",
                            extra={"year_comparison": "within_one_year"
                                   if (left_year is not None and right_year is not None)
                                   else "one_sided_missing"},
                        )

    # ---- build clusters -----------------------------------------------------
    clusters: dict[int, list[int]] = {}
    for i in range(n):
        clusters.setdefault(dsu.find(i), []).append(i)
    ordered_clusters = sorted(clusters.values(), key=lambda members: min(members))
    cluster_of: dict[int, int] = {}
    for index, members in enumerate(ordered_clusters):
        for member in members:
            cluster_of[member] = index

    for decision in dedup_decisions:
        record_ids: list[str] = []
        for src_id in decision.get("member_records", []):
            src_index = int(str(src_id).split("-")[-1]) - 1
            record_ids.append(f"R-{cluster_of[src_index] + 1:03d}")
        decision["record_ids"] = sorted_unique(record_ids)
    for review in dedup_review:
        record_ids = []
        for src_id in review.get("member_records", []):
            src_index = int(str(src_id).split("-")[-1]) - 1
            record_ids.append(f"R-{cluster_of[src_index] + 1:03d}")
        review["record_ids"] = sorted_unique(record_ids)

    for index, members in enumerate(ordered_clusters):
        if len(members) == 1:
            add_decision(
                "DEDUP-SINGLE", [records[members[0]]],
                {
                    "doi": [records[members[0]]["fields"].get("doi")],
                    "normalized_title": [records[members[0]]["norm_title"]],
                    "first_author_family": [records[members[0]]["first_family"]],
                    "year": [records[members[0]]["fields"].get("year")],
                    "pmid": [records[members[0]]["fields"].get("pmid")],
                    "pmcid": [records[members[0]]["fields"].get("pmcid")],
                },
                merged=False, group_key=f"single:R-{index + 1:03d}",
                extra={"review_kind": None},
            )
            dedup_decisions[-1]["record_ids"] = [f"R-{index + 1:03d}"]

    # ---- resolve fields per cluster ----------------------------------------
    priority_default = list((fmap.get("field_priority") or {}).get("default")
                            or ["crossref", "publisher", "europepmc", "other"])
    priority_by_field = (fmap.get("field_priority") or {}).get("by_field") or {}

    def db_rank(db: str, field: str) -> int:
        order = list(priority_by_field.get(field) or priority_default)
        return order.index(db) if db in order else len(order)

    conflicts: list[dict[str, Any]] = []
    merged_records: list[dict[str, Any]] = []

    for index, members in enumerate(ordered_clusters):
        record_id = f"R-{index + 1:03d}"
        member_records = [records[i] for i in sorted(members, key=lambda i: (records[i]["locator"], i))]
        values: dict[str, Any] = {}
        field_sources: dict[str, Any] = {}
        field_states: dict[str, str] = {}
        field_raw_keys: dict[str, Any] = {}
        field_dbs: dict[str, Any] = {}

        for field in CANONICAL_FIELDS:
            candidates = [m for m in member_records
                          if m["states"].get(field) == "present"
                          and m["fields"].get(field) not in (None, "", [])]
            allowed = [m for m in candidates
                       if field not in {"pmid", "pmcid"} or m["source_db"] == "europepmc"]
            if allowed:
                allowed.sort(key=lambda m: (db_rank(m["source_db"], field), m["locator"]))
                kept = allowed[0]
                values[field] = kept["fields"][field]
                field_sources[field] = kept["locator"]
                field_raw_keys[field] = kept["raw_keys"].get(field)
                field_dbs[field] = kept["source_db"]
                field_states[field] = "present"
                for other in allowed[1:]:
                    kept_norm = _compare_key(field, kept["fields"][field])
                    other_norm = _compare_key(field, other["fields"][field])
                    if kept_norm == other_norm:
                        continue
                    same_db = other["source_db"] == kept["source_db"]
                    conflict: dict[str, Any] = {
                        "conflict_id": f"CF-{len(conflicts) + 1:04d}",
                        "rule_id": "CONFLICT-PRIORITY",
                        "record_id": record_id,
                        "field": field,
                        "kept_value": kept["fields"][field],
                        "kept_source": kept["locator"],
                        "kept_db": kept["source_db"],
                        "kept_raw_key": kept["raw_keys"].get(field),
                        "dropped_value": other["fields"][field],
                        "dropped_source": other["locator"],
                        "dropped_db": other["source_db"],
                        "dropped_raw_key": other["raw_keys"].get(field),
                        "resolution": "unresolved" if same_db else "priority",
                        "priority_order": list(priority_by_field.get(field) or priority_default),
                    }
                    if field == "year" and kept["fields"][field] is not None and other["fields"][field] is not None:
                        delta = abs(int(kept["fields"][field]) - int(other["fields"][field]))
                        kept_label = kept["semantics"].get("year", "unspecified")
                        dropped_label = other["semantics"].get("year", "unspecified")
                        if kept_label != dropped_label:
                            conflict["year_semantics"] = {
                                "kept": kept_label,
                                "dropped": dropped_label,
                                "delta_years": delta,
                            }
                        if delta <= 1:
                            conflict["year_semantics_within_one_year"] = True
                    conflicts.append(conflict)
                    add_conflict_review(conflict)
            else:
                states = [m["states"].get(field) for m in member_records]
                if "unknown" in states:
                    field_states[field] = "unknown"
                else:
                    field_states[field] = "absent"
                if field in {"pmid", "pmcid"} and candidates:
                    field_states[field] = "absent"
                values[field] = None

        missing_fields = [f for f in MISSING_FIELD_SLOT if not values.get(f)]
        rule_ids = sorted_unique([d["rule_id"] for d in dedup_decisions
                                  if record_id in d.get("record_ids", []) and d["merged"]])
        decision_ids = [d["decision_id"] for d in dedup_decisions if record_id in d.get("record_ids", [])]
        if not rule_ids:
            single = [d for d in dedup_decisions
                      if d["rule_id"] == "DEDUP-SINGLE" and record_id in d.get("record_ids", [])]
            rule_ids = ["DEDUP-SINGLE"] if single else []
        comparison: dict[str, Any] = {}
        for decision in dedup_decisions:
            if decision["merged"] and record_id in decision.get("record_ids", []):
                for field, items in (decision.get("compared_fields") or {}).items():
                    comparison.setdefault(field, [])
                    for item in items:
                        if item not in comparison[field]:
                            comparison[field].append(item)

        provenance = {
            "record_id": record_id,
            "source_dbs": sorted({m["source_db"] for m in member_records}),
            "members": [
                {
                    "src_id": m["src_id"],
                    "db": m["source_db"],
                    "file": m["path"],
                    "locator": m["locator"],
                    "identifiers": {
                        "doi": m["fields"].get("doi"),
                        "pmid": m["fields"].get("pmid"),
                        "pmcid": m["fields"].get("pmcid"),
                    },
                    "authors_first": (m["fields"].get("authors") or [None])[0],
                    "year": m["fields"].get("year"),
                }
                for m in member_records
            ],
            "field_sources": field_sources,
            "field_raw_keys": field_raw_keys,
            "field_dbs": field_dbs,
            "dedup_decision_ids": decision_ids,
            "dedup_rule_ids": sorted_unique([d["rule_id"] for d in dedup_decisions
                                             if record_id in d.get("record_ids", [])]),
            "merge_rule_ids": sorted_unique([c["rule_id"] for c in conflicts if c["record_id"] == record_id]),
            "trace_chain": [],
        }
        chain: list[dict[str, Any]] = []
        for member in member_records:
            chain.append({"stage": "database", "value": member["source_db"],
                          "locator": member["locator"]})
            chain.append({"stage": "file", "value": member["path"]})
            chain.append({
                "stage": "raw_record",
                "value": member["locator"],
                "identifiers": {
                    "doi": member["fields"].get("doi"),
                    "pmid": member["fields"].get("pmid"),
                    "pmcid": member["fields"].get("pmcid"),
                },
            })
        for field in CANONICAL_FIELDS:
            if field in field_sources:
                chain.append({
                    "stage": "field_map",
                    "field": field,
                    "value": f"{fmap_path}#sources.{field_dbs.get(field)}.{field}",
                    "raw_key": field_raw_keys.get(field),
                    "locator": field_sources[field],
                })
        for decision in dedup_decisions:
            if record_id in decision.get("record_ids", []):
                chain.append({"stage": "dedup", "value": decision["decision_id"],
                              "rule_id": decision["rule_id"], "merged": decision["merged"]})
        for conflict in conflicts:
            if conflict["record_id"] == record_id:
                chain.append({"stage": "merge", "value": conflict["rule_id"],
                              "field": conflict["field"], "conflict_id": conflict["conflict_id"],
                              "resolution": conflict["resolution"]})
        provenance["trace_chain"] = chain

        merged_records.append({
            "record_id": record_id,
            "doi": values.get("doi"),
            "title": values.get("title"),
            "authors": values.get("authors") or [],
            "year": values.get("year"),
            "journal": values.get("journal"),
            "type": values.get("type"),
            "volume": values.get("volume"),
            "issue": values.get("issue"),
            "page": values.get("page"),
            "pmid": values.get("pmid"),
            "pmcid": values.get("pmcid"),
            "source_dbs": sorted({m["source_db"] for m in member_records}),
            "sources": _locators(member_records),
            "field_sources": field_sources,
            "field_states": field_states,
            "missing_fields": missing_fields,
            "rule_ids": rule_ids,
            "identity_rule_ids": rule_ids,
            "dedup_decision_ids": decision_ids,
            "dedup_comparisons": comparison,
            "merged_from_count": len(member_records),
            "merged_from": [m["src_id"] for m in member_records],
            "provenance": provenance,
        })

    # ---- coverage -----------------------------------------------------------
    per_db: dict[str, dict[str, Any]] = {}
    for item in inventory:
        kind = str(item.get("kind") or "other")
        entry = per_db.setdefault(kind, {
            "db": kind, "file_count": 0, "parsed_record_count": 0,
            "parse_failure_count": 0, "failure_reasons": [],
        })
        entry["file_count"] += 1
        if not item.get("parsed") or item.get("degraded"):
            entry["parse_failure_count"] += 1
            reason = str(item.get("reason") or "file could not be parsed")
            if reason not in entry["failure_reasons"]:
                entry["failure_reasons"].append(reason)
    for record in records:
        entry = per_db.setdefault(record["source_db"], {
            "db": record["source_db"], "file_count": 0, "parsed_record_count": 0,
            "parse_failure_count": 0, "failure_reasons": [],
        })
        entry["parsed_record_count"] += 1
    for item in degraded:
        kind = str(item.get("source_db") or "other")
        entry = per_db.setdefault(kind, {
            "db": kind, "file_count": 0, "parsed_record_count": 0,
            "parse_failure_count": 0, "failure_reasons": [],
        })
        reason = str(item.get("reason") or "degraded source")
        if reason not in entry["failure_reasons"]:
            entry["failure_reasons"].append(reason)

    missing_fields_by_db: dict[str, list[str]] = {}
    for db in sorted(per_db):
        db_records = [r for r in records if r["source_db"] == db]
        if not db_records:
            continue
        absent_all = [field for field in CANONICAL_FIELDS
                      if all(r["states"].get(field) == "absent" for r in db_records)]
        missing_fields_by_db[db] = absent_all

    work_db_membership = [
        {
            "record_id": r["record_id"],
            "doi": r["doi"],
            "title": r["title"],
            "source_dbs": sorted({m["db"] for m in r["provenance"]["members"]}),
        }
        for r in merged_records
    ]
    single_db_only = [
        {
            "record_id": r["record_id"],
            "doi": r["doi"],
            "title": r["title"],
            "pmid": r["pmid"],
            "pmcid": r["pmcid"],
            "db": r["source_dbs"][0],
            "sources": r["sources"],
        }
        for r in merged_records if len(r["source_dbs"]) == 1
    ]

    expected_missing: list[dict[str, Any]] = []
    present_kinds = {str(item.get("kind")) for item in inventory if item.get("parsed")}
    for name in expected_databases:
        normalized = str(name).strip()
        if normalized and normalized.lower() not in {p.lower() for p in present_kinds}:
            expected_missing.append({
                "database": normalized,
                "detail": f"case listed database {normalized} but no local files were classified as that source",
                "uncertainty": next((item for item in (parent_missing_database or [])
                                     if normalized.lower() in json.dumps(item, ensure_ascii=False).lower()),
                                    None),
            })

    coverage = {
        "per_db": [per_db[db] for db in sorted(per_db)],
        "work_db_membership": work_db_membership,
        "single_db_only": single_db_only,
        "missing_fields_by_db": missing_fields_by_db,
        "expected_missing": expected_missing,
        "summary": {
            "db_count": len([db for db in per_db if per_db[db]["parsed_record_count"]]),
            "file_count": len(inventory),
            "raw_record_count": len(records),
            "work_count": len(merged_records),
            "single_db_only_count": len(single_db_only),
            "expected_missing_count": len(expected_missing),
        },
    }

    # ---- review queue -------------------------------------------------------
    review_queue: list[dict[str, Any]] = []
    queue_index: dict[str, int] = {}

    def queue_add(subject: str, reason: str, rule_id: str, source: Any, detail: str) -> None:
        key = subject
        if key in queue_index:
            entry = review_queue[queue_index[key]]
            if reason not in entry["reasons"]:
                entry["reasons"].append(reason)
            if rule_id and rule_id not in entry["rule_ids"]:
                entry["rule_ids"].append(rule_id)
            for locator in ([source] if isinstance(source, str) else list(source or [])):
                if locator and locator not in entry["sources"]:
                    entry["sources"].append(locator)
            if detail and detail not in entry["details"]:
                entry["details"].append(detail)
            return
        queue_index[key] = len(review_queue)
        review_queue.append({
            "queue_id": f"RQ-{len(review_queue) + 1:04d}",
            "subject": subject,
            "reasons": [reason],
            "rule_id": rule_id,
            "rule_ids": [rule_id] if rule_id else [],
            "source": source if isinstance(source, str) else (list(source or [None])[0]),
            "sources": [source] if isinstance(source, str) else list(source or []),
            "details": [detail] if detail else [],
        })

    for review in dedup_review:
        if review["kind"] == "unresolved_field_conflict":
            subject = f"record:{review['record_ids'][0]}" if review.get("record_ids") else f"review:{review['review_id']}"
        else:
            subject = "pair:" + "+".join(sorted(review.get("record_ids") or review["members"]))
        queue_add(subject, review["kind"], review["rule_id"], review["members"], review["review_id"])

    for conflict in conflicts:
        if conflict["resolution"] == "unresolved":
            queue_add(f"record:{conflict['record_id']}", "unresolved_field_conflict",
                      conflict["rule_id"], [conflict["kept_source"], conflict["dropped_source"]],
                      conflict["conflict_id"])

    for item in degraded:
        queue_add(f"source:{item.get('path')}", "degraded_source",
                  "DEGRADE-SOURCE", [str(item.get("path"))], str(item.get("reason")))

    for entry in review_queue:
        entry["rule_id"] = entry["rule_ids"][0] if entry["rule_ids"] else None
        entry["source"] = entry["sources"][0] if entry["sources"] else None

    # ---- evidence + method --------------------------------------------------
    field_map_used = []
    sources_spec = fmap.get("sources") or {}
    for db, field, raw_key in sorted(mapping_usage):
        spec = (((sources_spec.get(db) or {}).get("fields") or {}).get(field)) or {}
        field_map_used.append({
            "source": f"{fmap_path}#sources.{db}.{field}",
            "db": db,
            "canonical_field": field,
            "raw_key": raw_key,
            "semantics": spec.get("semantics"),
            "used_in_records": mapping_usage[(db, field, raw_key)],
        })

    evidence_records_list = [
        {
            "kind": "merged_record",
            "record_id": r["record_id"],
            "source_dbs": r["source_dbs"],
            "sources": r["sources"],
            "field_sources": r["field_sources"],
            "dedup_decision_ids": r["dedup_decision_ids"],
            "merge_rule_ids": r["provenance"]["merge_rule_ids"],
        }
        for r in merged_records
    ]

    method = {
        "name": "local-multidb-merge-v1",
        "version": "v1.1.0-归并溯源",
        "deterministic": True,
        "network": "none; local files only",
        "boundary": {
            "not": [
                "不是在线检索服务",
                "不是文献管理器",
                "不做全文阅读",
                "不做全球新颖性或最新发表断言",
            ],
            "comparison_objects": [
                "manual multi-database search",
                "single-database agent",
                "reference manager dedup",
            ],
            "limits": [
                "只对本地响应文件负责，不推断库的真实全量覆盖。",
                "灰区对进仲裁不自动合并。",
                "年份语义以 field_map.json 的优先级为准。",
            ],
        },
        "dedup_strategy": ["DEDUP-DOI", "DEDUP-EXACT-ID", "DEDUP-TITLE-AUTHOR-YEAR", "DEDUP-ARBITRATE"],
        "field_priority": (fmap.get("field_priority") or {}),
        "field_map": fmap_path,
    }

    evidence_records = {
        "records": evidence_records_list,
        "field_map": field_map_used,
        "method": method,
        "dedup_decisions": dedup_decisions,
        "dedup_review": dedup_review,
        "conflicts": conflicts,
    }

    raw_record_count = len(records)
    merged_away_count = raw_record_count - len(merged_records)

    return {
        "records": merged_records,
        "dedup_decisions": dedup_decisions,
        "dedup_review": dedup_review,
        "conflicts": conflicts,
        "coverage": coverage,
        "degraded_sources": degraded,
        "review_queue": review_queue,
        "human_review_item_count": len(review_queue),
        "evidence_records": evidence_records,
        "evidence": evidence_records_list,
        "method": method,
        "field_map_path": fmap_path,
        "field_map_used": field_map_used,
        "missing_fields_by_db": missing_fields_by_db,
        "raw_record_count": raw_record_count,
        "record_count": len(merged_records),
        "merged_away_count": merged_away_count,
        "notes": map_notes,
        "limits": [
            "Merged from local response files only; no live remote query was issued and no database's global coverage is inferred.",
            "Duplicates are judged by DOI, then PMID/PMCID, then normalised title + first-author family + year; grey-zone pairs are routed to the review queue instead of being merged.",
            "Field values follow the priority declared in resources/field_map.json; every overridden value is recorded in conflicts[].",
            "Fields a database never supplied are reported as absent and fields it supplied but that could not be parsed are reported as unknown.",
        ],
    }


def _compare_key(field: str, value: Any) -> Any:
    if field == "authors":
        return tuple(str(a).lower() for a in (value or []))
    if field == "year":
        return int(value) if value is not None else None
    return re.sub(r"\s+", " ", str(value)).strip().lower()


def merge_main(argv: list[str] | None = None) -> int:
    """Standalone entry point: merge a JSON job description for local inspection."""
    import argparse
    parser = argparse.ArgumentParser(description="Merge local multi-database response records")
    parser.add_argument("--job", required=True, help="JSON file with raw_records / extracted / inventory")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    job = json.loads(Path(args.job).read_text(encoding="utf-8"))
    result = run_merge(
        raw_records=job.get("raw_records") or [],
        extracted=job.get("extracted") or [],
        inventory=job.get("inventory") or [],
        expected_databases=job.get("expected_databases") or [],
        resources_dir=Path(job["resources_dir"]) if job.get("resources_dir") else None,
        degraded_sources=job.get("degraded_sources") or [],
    )
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
                              encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(merge_main())
