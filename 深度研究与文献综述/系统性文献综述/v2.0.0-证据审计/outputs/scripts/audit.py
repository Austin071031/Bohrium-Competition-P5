"""The four audit passes. Each is a pure function over already-loaded data."""
from __future__ import annotations

import re

from common import fold, locate, page_of

NUMERIC = re.compile(r"\d+(?:\.\d+)?\s*%|\b\d+\.\d+\b|\b\d{2,}\b")

CLAIM_TEXT_KEYS = ("text", "claim", "statement", "assertion", "sentence", "conclusion")
QUOTE_KEYS = ("quote", "verbatim", "evidence", "excerpt", "supporting_quote", "quote_text")
SOURCE_KEYS = ("source", "source_id", "file", "document", "pdf", "doc")
PAGE_KEYS = ("page", "locator", "page_number", "pageNum")
LINE_KEYS = ("line", "line_number", "lineNum")


def _first(row, keys):
    for key in keys:
        if key in row and row[key] not in (None, "", []):
            return row[key]
    return None


def extract_claims(envelope_claims, draft):
    """Collect claim rows from an explicit list, or from a nested draft."""
    rows = []
    if isinstance(envelope_claims, list):
        rows.extend(r for r in envelope_claims if isinstance(r, dict))
    elif isinstance(envelope_claims, dict):
        for value in envelope_claims.values():
            if isinstance(value, list):
                rows.extend(r for r in value if isinstance(r, dict))
    if not rows and draft is not None:
        rows.extend(_claims_from(draft))
    return rows


def _claims_from(node):
    """Any dict carrying a quote or a claim sentence is a claim."""
    found = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            has_quote = _first(cur, QUOTE_KEYS) is not None
            has_text = _first(cur, CLAIM_TEXT_KEYS) is not None
            if has_quote or has_text:
                found.append(cur)
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return found


def audit_claims(sources, claim_rows, aliases=None):
    """One verdict row per claim. Deterministic, no repair of the quote."""
    rows = []
    for index, raw in enumerate(claim_rows, 1):
        text = _first(raw, CLAIM_TEXT_KEYS) or ""
        quote = _first(raw, QUOTE_KEYS) or ""
        source_hint = _first(raw, SOURCE_KEYS)
        page = page_of(_first(raw, PAGE_KEYS))
        line = _first(raw, LINE_KEYS)
        claim_id = raw.get("claim_id") or raw.get("id") or "C%03d" % index

        if not str(quote).strip():
            verdict, found_page, note = "unsupported_no_quote", None, "claim carries no quote"
        else:
            verdict, found_page, note = locate(sources, quote, source_hint, page, aliases)

        # A verbatim quote can still fail the number it was cited to support.
        if verdict in ("supported", "locator_mismatch"):
            claimed_numbers = NUMERIC.findall(str(text))
            quote_folded = fold(quote)
            stray = [n for n in claimed_numbers if fold(n) not in quote_folded]
            if stray:
                verdict = "quantitative_mismatch"
                note = "claim states %s not present in the quote" % ", ".join(stray)

        rows.append({
            "claim_id": str(claim_id),
            "claim": str(text),
            "quote": str(quote),
            "source": str(source_hint) if source_hint else None,
            "recorded_page": page,
            "recorded_line": line,
            "verdict": verdict,
            "locator_recovered": found_page,
            "note": note,
        })
    return rows


def claim_rates(rows):
    total = len(rows)
    if not total:
        return {"claims": 0, "supported": 0, "support_rate": None,
                "quote_veracity": None, "locator_veracity": None}
    supported = sum(1 for r in rows if r["verdict"] == "supported")
    has_quote = [r for r in rows if r["verdict"] not in ("unsupported_no_quote", "source_missing")]
    verbatim = [r for r in has_quote if r["verdict"] in
                ("supported", "locator_mismatch", "quantitative_mismatch")]
    located = [r for r in verbatim if r["verdict"] == "supported"]
    return {
        "claims": total,
        "supported": supported,
        "support_rate": round(supported / total, 4),
        "quote_veracity": round(len(verbatim) / len(has_quote), 4) if has_quote else None,
        "locator_veracity": round(len(located) / len(verbatim), 4) if verbatim else None,
    }


STAGES = {"title": "title_abstract", "title_abstract": "title_abstract", "ta": "title_abstract",
          "abstract": "title_abstract", "full": "full_text", "full_text": "full_text",
          "ft": "full_text"}


def normalise_stage(value):
    if not value:
        return None
    return STAGES.get(str(value).strip().lower())


def screening_records(envelope_screening):
    if isinstance(envelope_screening, list):
        return [r for r in envelope_screening if isinstance(r, dict)]
    if isinstance(envelope_screening, dict):
        rows = envelope_screening.get("records") or envelope_screening.get("log")
        if isinstance(rows, list):
            return [r for r in rows if isinstance(r, dict)]
    return []


def recompute_inclusion(records):
    """A record is included only if it survives both rounds.

    Rows without a stage count as the round their decision implies: an include
    needs both rounds, an exclude at any round is enough to drop it.
    """
    decisions = {}
    for row in records:
        rid = str(row.get("id") or row.get("record_id") or row.get("study") or "").strip()
        if not rid:
            continue
        decision = str(row.get("decision") or "").strip().lower()
        stage = normalise_stage(row.get("stage") or row.get("round"))
        bucket = decisions.setdefault(rid, {"title_abstract": None, "full_text": None})
        if stage in bucket:
            bucket[stage] = decision
        elif decision in ("include", "exclude"):
            # Unlabelled stage: treat as the last gate it must clear.
            bucket["full_text"] = decision
    included = []
    excluded = {}
    for rid, bucket in decisions.items():
        # An include needs both rounds; an explicit exclude at either round drops it.
        if bucket["title_abstract"] == "exclude" or bucket["full_text"] == "exclude":
            excluded[rid] = "excluded at %s" % (
                "full_text" if bucket["full_text"] == "exclude" else "title_abstract")
        elif bucket["title_abstract"] == "include" and bucket["full_text"] == "include":
            included.append(rid)
        elif bucket["title_abstract"] == "include" and bucket["full_text"] is None:
            excluded[rid] = "no full-text decision recorded"
        else:
            excluded[rid] = "no title/abstract include recorded"
    return sorted(included), excluded


def screening_audit(records, declared_included):
    recomputed, excluded = recompute_inclusion(records)
    declared = sorted({str(x).strip() for x in declared_included if str(x).strip()})
    issues = []
    if not records:
        issues.append({"issue": "screening_records_missing", "severity": "major",
                       "detail": "no screening records to recompute the inclusion set from"})
    if declared and recomputed:
        missing = [r for r in recomputed if r not in declared]
        extra = [r for r in declared if r not in recomputed]
        if missing:
            issues.append({"issue": "declared_missing_included", "severity": "blocking",
                           "detail": "screening includes these but the draft does not: %s"
                                     % ", ".join(missing)})
        if extra:
            issues.append({"issue": "declared_extra_included", "severity": "blocking",
                           "detail": "draft includes these but screening does not: %s"
                                     % ", ".join(extra)})
    agree = len(set(declared) & set(recomputed))
    denominator = len(set(declared) | set(recomputed)) or 1
    return {
        "records": len(records),
        "recomputed_included": recomputed,
        "declared_included": declared,
        "excluded": sorted(excluded),
        "issues": issues,
        "consistency_rate": round(agree / denominator, 4) if declared else None,
    }


def prisma_audit(counts, recomputed_included):
    """Each arithmetic identity is checked separately; a None operand fails it."""
    def num(key):
        value = (counts or {}).get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
        return None

    identified = num("identified")
    after_dupes = num("after_duplicates") if "after_duplicates" in (counts or {}) else num("screened")
    screened = num("screened")
    assessed = num("full_text_assessed")
    excluded_ft = num("excluded_full_text")
    included = num("included")

    checks = []

    def check(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok) if ok is not None else False, "detail": detail})

    check("identified >= after_duplicates",
          None if None in (identified, after_dupes) else identified >= after_dupes,
          "%s vs %s" % (identified, after_dupes))
    check("after_duplicates >= screened",
          None if None in (after_dupes, screened) else after_dupes >= screened,
          "%s vs %s" % (after_dupes, screened))
    check("included == assessed - excluded_full_text",
          None if None in (included, assessed, excluded_ft) else included == assessed - excluded_ft,
          "%s vs %s - %s" % (included, assessed, excluded_ft))
    if included is not None and recomputed_included:
        check("included == recomputed inclusion",
              included == len(recomputed_included),
              "%s vs %s" % (included, len(recomputed_included)))
    if not counts:
        checks.append({"check": "prisma_present", "pass": False, "detail": "no PRISMA counts declared"})
    return {"declared": counts or {}, "checks": checks,
            "arithmetic_ok": bool(checks) and all(c["pass"] for c in checks)}


def criteria_audit(criteria, records):
    declared_ids = set()
    incomplete = []
    if isinstance(criteria, dict):
        for key in ("criteria", "clauses", "inclusion", "exclusion"):
            block = criteria.get(key)
            if isinstance(block, list):
                for clause in block:
                    if isinstance(clause, dict):
                        cid = clause.get("id") or clause.get("clause_id")
                        if cid:
                            declared_ids.add(str(cid))
                    elif isinstance(clause, str):
                        declared_ids.add(clause)
        if not criteria.get("priority_order") and not criteria.get("priority"):
            incomplete.append("no priority_order among clauses")
        if not (criteria.get("conflict_handling") or criteria.get("conflict_rule")):
            incomplete.append("no conflict_handling rule")
    else:
        incomplete.append("eligibility criteria absent")

    unknown, reasonless = [], []
    for row in records:
        cid = row.get("clause_id") or row.get("clause")
        decision = str(row.get("decision") or "").lower()
        if cid and declared_ids and str(cid) not in declared_ids:
            unknown.append(str(row.get("id") or row.get("record_id") or "?"))
        if decision == "exclude" and not str(row.get("reason") or "").strip():
            reasonless.append(str(row.get("id") or row.get("record_id") or "?"))
    issues = []
    if unknown:
        issues.append({"issue": "unknown_clause", "severity": "major",
                       "detail": "exclusion cites an undeclared clause: %s" % ", ".join(sorted(set(unknown)))})
    if reasonless:
        issues.append({"issue": "reason_missing", "severity": "blocking",
                       "detail": "excluded with no reason: %s" % ", ".join(sorted(set(reasonless)))})
    for detail in incomplete:
        issues.append({"issue": "criteria_incomplete", "severity": "major", "detail": detail})
    return {"declared_clause_ids": sorted(declared_ids), "issues": issues,
            "criteria_decidable": not incomplete and not unknown and not reasonless}
