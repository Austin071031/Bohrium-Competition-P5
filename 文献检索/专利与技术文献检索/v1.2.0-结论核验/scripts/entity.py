#!/usr/bin/env python3
"""Entity resolution for v1.2.0: record -> document -> family.

Number typing rules (NUM-*), document merging (ENTITY-DOC), family relations
(FAM-PRIORITY-SHARED / FAM-OBSERVED-LINK / FAM-PRIORITY-EDGE) and near-miss
audit (FAM-NEAR-MISS). No HTTP, no model requests; pure local computation.

Precedence for number_type (documented in docs/FIELDS.md):
  1. series-specific formats are definitive (provisional 60/61/62, design 29,
     reexam 90, PCT, WO year/serial, US year/serial publication, EP);
  2. field_label resolves otherwise-ambiguous shapes (7-digit US without kind);
  3. kind code (B -> grant, A -> publication);
  4. plain format inference.
Every label/format disagreement is logged in number_conflicts[].
After per-occurrence typing, each number core is resolved globally to ONE
number_type (NUM-CORE-CONSISTENCY): the strongest evidence wins, so the same
core never carries two types across records and queries.
"""

from __future__ import annotations

import re
from typing import Any

COUNTRY_RE = r"(?:WO|EP|US|CN|JP|KR|DE|FR|GB|CA|AU|IN|TW|RU|EA|IB)"
KIND_RE = r"(?:A\d|B\d|C\d|U\d|S\d|E\d|P\d|H\d|F\d|A|B|C|U|S|E|P|H|F)"

PCT_RE = re.compile(r"\bPCT\s*/\s*([A-Z]{2})\s*(\d{4})\s*/\s*(\d+)\b", re.I)
WO_RE = re.compile(r"\bWO\s*(\d{4})\s*/\s*(\d{1,6})\s*(" + KIND_RE + r")?\b", re.I)
EP_RE = re.compile(r"\bEP\s*(\d[\d\s]{5,9}\d)\s*(" + KIND_RE + r")?\b", re.I)
US_YEAR_RE = re.compile(r"\bUS\s*(\d{4})\s*/\s*(\d{6,7})\s*(" + KIND_RE + r")?\b", re.I)
US_APPL_RE = re.compile(r"\b(?:US\s*)?(\d{2})\s*/\s*(\d{3})\s*,?\s*(\d{3})\b")
US_GRANT_RE = re.compile(r"\bUS\s*([\d][\d,\s]{4,10}\d)\s*(" + KIND_RE + r")?\b", re.I)
GENERIC_RE = re.compile(r"\b(" + COUNTRY_RE + r")\s*0*\s*([\d,\s]{3,12}\d)\s*(" + KIND_RE + r")?\b", re.I)
BARE_DIGITS_RE = re.compile(r"\b(\d{5,9})\s*(" + KIND_RE + r")?\b")

PROVISIONAL_SERIES = {"60", "61", "62"}
DESIGN_SERIES = {"29"}
REEXAM_SERIES = {"90"}

# types that identify ONE document (merge keys); priority/provisional/PCT
# cores are family evidence, never cross-record document-identity evidence.
MERGE_TYPES = {
    "grant", "publication", "application", "grant_or_publication",
    "ep_publication", "ep_grant", "design_application", "reexam",
    "wo_publication",
}
# PCT numbers identify their own record but do not merge a national-phase
# record into the international publication.
IDENTITY_TYPES = MERGE_TYPES | {"pct_application"}
PRIORITY_TYPES = {"provisional"}

ROLE_BY_TYPE = {
    "grant": "granted_patent",
    "publication": "pre_grant_publication",
    "application": "non_provisional_application",
    "provisional": "provisional_application",
    "design_application": "design_patent",
    "reexam": "reexamination",
    "pct_application": "international_application",
    "wo_publication": "international_publication",
    "ep_publication": None,
    "ep_grant": None,
    "grant_or_publication": None,
}

LABEL_TYPE = {
    "grant": "grant",
    "publication": "publication",
    "application": "application",
    "provisional": "provisional",
    "priority": None,  # priority is a role, not a number type
}
LABEL_ROLE = {
    "grant": "granted_patent",
    "publication": "pre_grant_publication",
    "application": "non_provisional_application",
    "provisional": "provisional_application",
    "priority": "priority_claimed",
}

CONF_RANK = {"high": 3, "medium": 2, "low": 1}
BASIS_RANK = {"field_label": 3, "kind_code": 3, "format": 2, "inferred": 1}


def _clean_raw(raw: str) -> str:
    text = re.sub(r"\s+", " ", str(raw)).strip()
    text = re.sub(
        r"(?i)\b(patent\s*(no\.?|number)?|pub(lication)?\s*(no\.?|number)?|"
        r"appl(ication)?\.?\s*(no\.?|number)?|priority\s*(no\.?|data)?|"
        r"provisional\s*(application)?\s*(no\.?|number)?)\s*:?\s*",
        "",
        text,
    ).strip()
    return text


def _mk(raw: str, normalized: str, core: str, country: str, serial: str,
        kind: str, number_type: str, role: str | None, basis: str,
        confidence: str, field: str | None) -> dict[str, Any]:
    return {
        "raw": str(raw),
        "normalized": normalized,
        "core": core,
        "country": country,
        "serial": serial,
        "kind": kind,
        "number_type": number_type,
        "document_role": role,
        "type_basis": basis,
        "type_confidence": confidence,
        "field": field,
    }


def parse_number(raw: Any, field: str | None = None) -> dict[str, Any] | None:
    """Type one number occurrence by shape + kind + field label."""
    if raw is None:
        return None
    text = _clean_raw(raw)
    if not text:
        return None
    label = (field or "").lower()
    label_type = None
    for key, typ in LABEL_TYPE.items():
        if key in label:
            label_type = typ
            break
    label_role = None
    for key, role in LABEL_ROLE.items():
        if key in label:
            label_role = role
            break

    m = PCT_RE.search(text)
    if m:
        core = f"PCT/{m.group(1).upper()}{m.group(2)}/{m.group(3)}"
        return _mk(raw, core, core, m.group(1).upper(), f"{m.group(2)}/{m.group(3)}",
                   "", "pct_application", "international_application", "format", "high", field)

    m = WO_RE.search(text)
    if m:
        kind = (m.group(3) or "").upper()
        core = f"WO{m.group(1)}/{m.group(2)}"
        conf = "high" if kind else "medium"
        basis = "kind_code" if kind else "format"
        return _mk(raw, core + kind, core, "WO", f"{m.group(1)}/{m.group(2)}",
                   kind, "wo_publication", "international_publication", basis, conf, field)

    m = EP_RE.search(text)
    if m:
        kind = (m.group(2) or "").upper()
        ep_digits = re.sub(r"\D", "", m.group(1))
        core = f"EP{ep_digits}"
        if kind.startswith("B"):
            typ, basis, conf = "ep_grant", "kind_code", "high"
        elif kind.startswith("A"):
            typ, basis, conf = "ep_publication", "kind_code", "high"
        else:
            typ, basis, conf = "ep_publication", "format", "medium"
        return _mk(raw, core + kind, core, "EP", ep_digits, kind, typ,
                   ROLE_BY_TYPE.get(typ), basis, conf, field)

    m = US_YEAR_RE.search(text)
    if m:
        kind = (m.group(3) or "").upper()
        serial = f"{m.group(1)}/{m.group(2)}"
        core = f"US{serial}"
        basis = "kind_code" if kind else "format"
        return _mk(raw, core + kind, core, "US", serial, kind, "publication",
                   "pre_grant_publication", basis, "high", field)

    m = US_APPL_RE.search(text)
    if m:
        series = f"{int(m.group(1)):02d}"
        serial = f"{series}/{m.group(2)}{m.group(3)}"
        core = f"US{serial}"
        if series in PROVISIONAL_SERIES:
            typ, role = "provisional", "provisional_application"
        elif series in DESIGN_SERIES:
            typ, role = "design_application", "design_patent"
        elif series in REEXAM_SERIES:
            typ, role = "reexam", "reexamination"
        else:
            typ, role = "application", "non_provisional_application"
        return _mk(raw, core, core, "US", serial, "", typ, role, "format", "high", field)

    m = US_GRANT_RE.search(text)
    if m:
        digits = re.sub(r"\D", "", m.group(1))
        kind = (m.group(2) or "").upper()
        core = f"US{digits}"
        if kind.startswith("B"):
            return _mk(raw, core + kind, core, "US", digits, kind, "grant",
                       "granted_patent", "kind_code", "high", field)
        if kind == "A" and int(digits) < 7000000:
            # pre-2001 US grants carry kind A; the serial range disambiguates
            return _mk(raw, core + kind, core, "US", digits, kind, "grant",
                       "granted_patent", "kind_code", "high", field)
        if kind.startswith("A"):
            return _mk(raw, core + kind, core, "US", digits, kind, "publication",
                       "pre_grant_publication", "kind_code", "high", field)
        if kind:
            return _mk(raw, core + kind, core, "US", digits, kind, "grant",
                       "granted_patent", "kind_code", "high", field)
        if label_type in ("grant", "publication", "application"):
            return _mk(raw, core, core, "US", digits, "", label_type,
                       LABEL_ROLE.get(label_type), "field_label", "high", field)
        if int(digits) >= 7000000:
            return _mk(raw, core, core, "US", digits, "", "grant_or_publication",
                       None, "format", "medium", field)
        return _mk(raw, core, core, "US", digits, "", "grant",
                   "granted_patent", "format", "medium", field)

    m = GENERIC_RE.search(text)
    if m:
        country = m.group(1).upper()
        digits = re.sub(r"\D", "", m.group(2))
        kind = (m.group(3) or "").upper()
        core = f"{country}{digits}"
        if kind.startswith(("B", "C")):
            typ, basis, conf = "grant", "kind_code", "high"
        elif kind.startswith("A"):
            typ, basis, conf = "publication", "kind_code", "high"
        elif kind:
            typ, basis, conf = "grant", "kind_code", "medium"
        elif label_type:
            typ, basis, conf = label_type, "field_label", "high"
        else:
            typ, basis, conf = "grant_or_publication", "format", "medium"
        return _mk(raw, core + kind, core, country, digits, kind, typ,
                   ROLE_BY_TYPE.get(typ), basis, conf, field)

    m = BARE_DIGITS_RE.search(text)
    if m:
        digits = m.group(1)
        kind = (m.group(2) or "").upper()
        if kind.startswith("B"):
            typ, basis, conf = "grant", "kind_code", "high"
        elif kind.startswith("A"):
            typ, basis, conf = "publication", "kind_code", "high"
        elif label_type:
            typ, basis, conf = label_type, "field_label", "medium"
        else:
            typ, basis, conf = "grant_or_publication", "inferred", "low"
        return _mk(raw, digits + kind, digits, "", digits, kind, typ,
                   ROLE_BY_TYPE.get(typ), basis, conf, field)
    return None


def line_label(line: str) -> str | None:
    """Infer a field label from a facsimile/text line (INID codes included)."""
    low = line.lower()
    if "provisional" in low:
        return "provisional"
    if re.search(r"\(60\)|\(61\)|\(62\)|priority", low):
        return "priority"
    if re.search(r"\(21\)|appl\.?\s*no|application\s*(no|number)|ser\.\s*no", low):
        return "application"
    if re.search(r"\(10\)|patent\s*no|patent\s*number|grant", low):
        return "grant"
    if re.search(r"\(11\)|pub(lication)?\.?\s*no|laid.open", low):
        return "publication"
    return None


def extract_numbers_from_text(text: str) -> list[dict[str, Any]]:
    """Scan free text line by line; each hit keeps its line context label.

    Overlapping matches collapse to the longest span, so a generic
    country+digits pattern never chops a prefix off a WO/EP/PCT number.
    """
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for lineno, line in enumerate((text or "").splitlines(), start=1):
        label = line_label(line)
        cands = []
        for regex in (PCT_RE, WO_RE, EP_RE, US_YEAR_RE, US_APPL_RE, US_GRANT_RE, GENERIC_RE):
            for m in regex.finditer(line):
                cands.append((m.start(), m.end(), m.group(0)))
        cands.sort(key=lambda c: (c[0], -(c[1] - c[0])))
        taken: list[tuple[int, int]] = []
        for s, e, raw in cands:
            if any(s < te and ts < e for ts, te in taken):
                continue
            taken.append((s, e))
            parsed = parse_number(raw, label)
            if parsed and parsed["normalized"] not in seen:
                parsed["line"] = lineno
                if label == "priority":
                    parsed["document_role"] = "priority_claimed"
                    parsed["fields_seen_in"] = ["priority_number", f"text_line_{lineno}"]
                else:
                    parsed["fields_seen_in"] = [f"text_line_{lineno}"]
                seen.add(parsed["normalized"])
                found.append(parsed)
    return found


def retype_record_numbers(rec: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Re-parse a record's numbers with the v1.2.0 rules.

    Bibliographic records keep their structured field labels; free-text
    records are re-scanned line by line so context labels are recovered.
    Returns (numbers, conflicts).
    """
    conflicts: list[dict[str, Any]] = []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    kind = rec.get("record_kind")
    if kind in ("facsimile_text",) and rec.get("text_full"):
        out = extract_numbers_from_text(rec["text_full"])
    else:
        for num in rec.get("numbers") or []:
            raw = num.get("raw")
            field = num.get("field") or num.get("number_type")
            parsed = parse_number(raw, field)
            if not parsed:
                continue
            parsed["fields_seen_in"] = [field or "unknown_field"]
            if parsed["normalized"] not in seen:
                seen.add(parsed["normalized"])
                out.append(parsed)
        # free text inside structured records (abstract etc.) is NOT a number
        # source; only declared fields count.
    for n in out:
        fmt = parse_number(n["raw"], None)
        if fmt and fmt["number_type"] != n["number_type"]:
            conflicts.append({
                "raw": n["raw"],
                "field": n.get("field"),
                "by_label": n["number_type"] if n.get("type_basis") == "field_label" else None,
                "by_format": fmt["number_type"],
                "resolved_as": n["number_type"],
                "rule_id": "NUM-LABEL-FORMAT",
            })
    return out, conflicts


def resolve_cores(all_numbers: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """One number_type per core across the whole result (NUM-CORE-CONSISTENCY)."""
    best: dict[str, dict[str, Any]] = {}
    for n in all_numbers:
        core = n.get("core")
        if not core:
            continue
        cur = best.get(core)
        key = (CONF_RANK.get(n.get("type_confidence"), 0),
               BASIS_RANK.get(n.get("type_basis"), 0))
        if cur is None or key > cur["_key"]:
            best[core] = {**n, "_key": key}
    return best


def apply_core_consistency(documents: list[dict[str, Any]],
                           queries: list[dict[str, Any]],
                           records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rewrite every occurrence of a core to the canonical type; log changes."""
    pool: list[dict[str, Any]] = []
    for d in documents:
        pool.extend(d.get("numbers") or [])
    for q in queries:
        pool.extend(q.get("numbers") or [])
    for r in records:
        pool.extend(r.get("numbers") or [])
    best = resolve_cores(pool)
    conflicts: list[dict[str, Any]] = []
    targets = []
    for d in documents:
        targets.extend(d.get("numbers") or [])
    for q in queries:
        targets.extend(q.get("numbers") or [])
    for r in records:
        targets.extend(r.get("numbers") or [])
    for n in targets:
        canon = best.get(n.get("core"))
        if not canon:
            continue
        if n["number_type"] != canon["number_type"]:
            conflicts.append({
                "raw": n["raw"],
                "field": n.get("field") or (n.get("fields_seen_in") or [None])[0],
                "by_label": None,
                "by_format": n["number_type"],
                "resolved_as": canon["number_type"],
                "rule_id": "NUM-CORE-CONSISTENCY",
            })
        n["number_type"] = canon["number_type"]
        n["type_basis"] = canon["type_basis"]
        n["type_confidence"] = canon["type_confidence"]
        if canon.get("document_role") and not n.get("document_role"):
            n["document_role"] = canon["document_role"]
    return conflicts


def _merge_key_types(n: dict[str, Any]) -> bool:
    return n.get("number_type") in MERGE_TYPES


def _find_line(path: Any, needle: str, start: int = 1) -> str | None:
    if not path or not needle:
        return None
    try:
        raw = open(str(path), "rb").read()
    except OSError:
        return None
    for enc in ("utf-8-sig", "utf-8"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    for i, line in enumerate(text.splitlines(), start=1):
        if i >= start and needle in line:
            return f"{path}:{i}"
    return None


def build_documents(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge records into documents on shared pub/grant/application cores (or DOI)."""
    records = [r for r in records if r.get("record_kind") != "unreadable"]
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
            parent[max(ri, rj)] = min(ri, rj)

    core_owner: dict[str, int] = {}
    doi_owner: dict[str, int] = {}
    for i, rec in enumerate(records):
        for num in rec.get("numbers") or []:
            if _merge_key_types(num) and num.get("core"):
                key = str(num["core"])
                if key in core_owner:
                    union(i, core_owner[key])
                else:
                    core_owner[key] = i
        doi = rec.get("doi")
        if doi:
            if doi in doi_owner:
                union(i, doi_owner[doi])
            else:
                doi_owner[doi] = i

    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    documents: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    type_order = {"grant": 0, "ep_grant": 1, "publication": 2, "ep_publication": 3,
                  "wo_publication": 4, "pct_application": 5, "application": 6,
                  "design_application": 7, "reexam": 8, "grant_or_publication": 9}
    for root in sorted(groups):
        idxs = groups[root]
        recs = [records[i] for i in idxs]
        numbers: list[dict[str, Any]] = []
        seen: set[str] = set()
        for rec in recs:
            for num in rec.get("numbers") or []:
                key = num.get("normalized")
                if key and key not in seen:
                    seen.add(key)
                    numbers.append(dict(num))
                elif key:
                    for existing in numbers:
                        if existing.get("normalized") == key:
                            for f in num.get("fields_seen_in") or []:
                                if f not in (existing.get("fields_seen_in") or []):
                                    existing.setdefault("fields_seen_in", []).append(f)
        is_patent = any(r.get("record_kind") in ("bibliographic", "facsimile_text")
                        and (r.get("document_type") or "").lower() in ("patent", "patent_text")
                        for r in recs) or any(_merge_key_types(x) for x in numbers)
        doc_type = "patent" if is_patent else "technical"
        title = next((r.get("title") for r in recs if r.get("title")), None)
        primary = sorted(
            [x for x in numbers if x.get("number_type") in IDENTITY_TYPES],
            key=lambda x: (type_order.get(x["number_type"], 99), x["normalized"]),
        )
        if primary:
            doc_id = "DOC-" + primary[0]["normalized"]
        elif any(r.get("doi") for r in recs):
            doc_id = "DOC-DOI-" + re.sub(r"[^a-z0-9]+", "-", next(r["doi"] for r in recs if r.get("doi")).lower())
        else:
            doc_id = f"DOC-REC-{recs[0].get('record_id')}"

        def first_field(*keys: str) -> Any:
            for r in recs:
                for k in keys:
                    if r.get(k):
                        return r[k]
            return None

        def union_list(key: str) -> list[str]:
            out: list[str] = []
            for r in recs:
                for v in r.get(key) or []:
                    if v and v not in out:
                        out.append(v)
            return out

        ipc: list[str] = []
        for r in recs:
            for c in r.get("ipc_cpc") or []:
                if c not in ipc:
                    ipc.append(c)
        doc = {
            "doc_id": doc_id,
            "document_type": doc_type,
            "title": title,
            "record_ids": [r.get("record_id") for r in recs],
            "numbers": numbers,
            "primary_number": primary[0]["normalized"] if primary else None,
            "doi": first_field("doi"),
            "ipc_cpc": ipc,
            "applicants": union_list("applicants"),
            "inventors": union_list("inventors"),
            "authors": union_list("authors"),
            "abstract": first_field("abstract"),
            "filing_date": first_field("filed", "filing_date"),
            "grant_date": first_field("grant_date"),
            "publication_date": first_field("publication_date"),
            "priority_date": first_field("priority_date"),
            "pta_days": first_field("pta_days"),
            "sources": [r.get("source") for r in recs],
            "license": first_field("license"),
            "family_id_local": first_field("family_id"),
        }
        documents.append(doc)
    documents.sort(key=lambda d: d["doc_id"])
    return documents, conflicts


def _priority_cores(doc: dict[str, Any]) -> dict[str, list[str]]:
    """core -> locators where this doc claims that priority."""
    out: dict[str, list[str]] = {}
    for num in doc.get("numbers") or []:
        is_priority = (
            num.get("number_type") in PRIORITY_TYPES
            or num.get("document_role") == "priority_claimed"
            or any("priority" in str(f).lower() for f in num.get("fields_seen_in") or [])
        )
        if is_priority and num.get("core"):
            out.setdefault(str(num["core"]), [])
    return out


def build_families(documents: list[dict[str, Any]],
                   records: list[dict[str, Any]]) -> dict[str, Any]:
    """Simple families from shared priority; observed links; near misses."""
    by_id = {d["doc_id"]: d for d in documents}
    rec_by_id = {r.get("record_id"): r for r in records}

    # priority core -> [(doc_id, locator)]
    priority_map: dict[str, list[tuple[str, str]]] = {}
    for d in documents:
        cores = _priority_cores(d)
        for core in cores:
            locators = []
            for rid in d["record_ids"]:
                rec = rec_by_id.get(rid) or {}
                for num in rec.get("numbers") or []:
                    if num.get("core") == core:
                        loc = None
                        if num.get("line") and rec.get("source_file"):
                            loc = f"{rec.get('source_file')}:{num['line']}"
                        if not loc:
                            start = 1
                            m = re.search(r":(\d+)$", str(rec.get("source") or ""))
                            if m:
                                start = int(m.group(1))
                            loc = _find_line(rec.get("source_file"), num.get("raw") or "", start)
                        locators.append(loc or rec.get("source") or "")
            if not locators:
                locators = [d["sources"][0] if d.get("sources") else ""]
            for loc in dict.fromkeys(locators):
                priority_map.setdefault(core, []).append((d["doc_id"], loc))

    # union docs sharing any priority core
    doc_list = [d["doc_id"] for d in documents]
    parent = {x: x for x in doc_list}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    shared_cores: dict[str, set[str]] = {}
    for core, pairs in priority_map.items():
        docs = sorted({p[0] for p in pairs})
        if len(docs) >= 2:
            for other in docs[1:]:
                a, b = find(docs[0]), find(other)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            shared_cores.setdefault(find(docs[0]), set()).add(core)

    groups: dict[str, list[str]] = {}
    for x in doc_list:
        groups.setdefault(find(x), []).append(x)

    families: list[dict[str, Any]] = []
    priority_links: list[dict[str, Any]] = []
    fam_no = 0
    for root in sorted(groups):
        members = sorted(groups[root])
        if len(members) < 2:
            continue
        fam_no += 1
        family_id = f"FAM-{fam_no:03d}"
        cores = sorted(shared_cores.get(root, set()))
        basis_parts = []
        evidence = []
        for core in cores:
            for doc_id, loc in priority_map[core]:
                if doc_id in members:
                    basis_parts.append(f"{core} @ {loc}")
                    evidence.append({"number_core": core, "doc_id": doc_id, "locator": loc})
        families.append({
            "family_id": family_id,
            "relation": "simple_family",
            "family_scope": "simple_family_local",
            "basis": "共享优先权号 " + "; ".join(sorted(set(basis_parts))),
            "members": [
                {"doc_id": m, "role": "member",
                 "numbers": [n["normalized"] for n in by_id[m].get("numbers") or []]}
                for m in members
            ],
            "member_count": len(members),
            "exhaustive": False,
            "equal_claim_scope": False,
            "rule_id": "FAM-PRIORITY-SHARED",
            "evidence": evidence,
        })
        # edges: star from first member, one edge per shared core per pair
        for core in cores:
            pairs = [(doc_id, loc) for doc_id, loc in priority_map[core] if doc_id in members]
            anchor = pairs[0]
            for other in pairs[1:]:
                if other[0] == anchor[0]:
                    continue
                priority_links.append({
                    "family_id": family_id,
                    "priority_number_core": core,
                    "from": {"doc_id": anchor[0], "locator": anchor[1]},
                    "to": {"doc_id": other[0], "locator": other[1]},
                    "rule_id": "FAM-PRIORITY-EDGE",
                })

    # observed links: a text record mentions another doc's number, no structured priority
    observed_links: list[dict[str, Any]] = []
    doc_of_core: dict[str, str] = {}
    for d in documents:
        for num in d.get("numbers") or []:
            if _merge_key_types(num) and num.get("core"):
                doc_of_core.setdefault(str(num["core"]), d["doc_id"])
    for rec in records:
        if rec.get("record_kind") != "facsimile_text":
            continue
        own_doc = None
        for d in documents:
            if rec.get("record_id") in d["record_ids"]:
                own_doc = d["doc_id"]
                break
        text = rec.get("text_full") or ""
        for num in extract_numbers_from_text(text):
            other = doc_of_core.get(str(num.get("core")))
            if other and other != own_doc:
                # structured priority evidence would already have made a family
                observed_links.append({
                    "relation": "observed_link",
                    "family_scope": "observed_link_local",
                    "from_doc_id": own_doc,
                    "to_doc_id": other,
                    "number": num.get("normalized"),
                    "basis": "仅正文互引，未见结构化优先权字段",
                    "locator": f"{rec.get('source_file')}:{num.get('line', 1)}",
                    "exhaustive": False,
                    "equal_claim_scope": False,
                    "rule_id": "FAM-OBSERVED-LINK",
                })

    # near misses: pairs that share ONLY applicant / inventor / IPC / title
    near_misses: list[dict[str, Any]] = []
    fam_of = {m: f["family_id"] for f in families for m in [x["doc_id"] for x in f["members"]]}
    patents = [d for d in documents if d["document_type"] == "patent"]
    for i in range(len(patents)):
        for j in range(i + 1, len(patents)):
            a, b = patents[i], patents[j]
            if fam_of.get(a["doc_id"]) and fam_of.get(a["doc_id"]) == fam_of.get(b["doc_id"]):
                continue
            checks = [
                ("shared_applicant_only", set(a["applicants"]) & set(b["applicants"])),
                ("shared_inventor_only", set(a["inventors"]) & set(b["inventors"])),
                ("shared_ipc_only", set(a["ipc_cpc"]) & set(b["ipc_cpc"])),
            ]
            for reason, shared in checks:
                if shared:
                    near_misses.append({
                        "doc_ids": [a["doc_id"], b["doc_id"]],
                        "reason": reason,
                        "shared": sorted(shared),
                        "not_family_because": "只共享申请人/发明人/IPC 不构成同族；同族需要共享优先权证据",
                        "rule_id": "FAM-NEAR-MISS",
                    })
            ta = {t.lower() for t in re.split(r"\W+", a.get("title") or "") if len(t) >= 3}
            tb = {t.lower() for t in re.split(r"\W+", b.get("title") or "") if len(t) >= 3}
            if ta and tb and len(ta & tb) / len(ta | tb) >= 0.8:
                near_misses.append({
                    "doc_ids": [a["doc_id"], b["doc_id"]],
                    "reason": "similar_title_only",
                    "shared": sorted(ta & tb),
                    "not_family_because": "题名相似不构成同族；同族需要共享优先权证据",
                    "rule_id": "FAM-NEAR-MISS",
                })

    return {
        "families": families,
        "priority_links": priority_links,
        "observed_links": observed_links,
        "near_misses": near_misses,
    }
