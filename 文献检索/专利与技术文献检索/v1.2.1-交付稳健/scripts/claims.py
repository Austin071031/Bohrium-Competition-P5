#!/usr/bin/env python3
"""Claim extraction for v1.2.0: headers, numbered items, versions, layout risk.

Rules:
  CLAIM-HEADER   header list includes "The invention claimed is" (USPTO grants).
  CLAIM-ITEM     ^\\s*(\\d{1,3})[.)]\\s+  or  "Claim N"; first item -> claim_no 1.
  CLAIM-VERSION  one version_id per (doc_id, document_kind, date); A-text and
                 B-text of the same document are never merged.
  CLAIM-LAYOUT   >=30% of non-empty lines with a >=4-space inner gap ->
                 two_column_suspected; PDFs are re-extracted with -raw and the
                 raw variant is chosen when the two differ beyond whitespace.
  CLAIM-OCR      boundary markers (e.g. "WO merged OCR boundary") stay verbatim
                 inside quotes; quote_integrity = includes_boundary_marker.
Abstract sentences ("we claim ..." inside an abstract) are never used as claims.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

HEADER_RE = re.compile(
    r"(?i)(what\s+is\s+claimed|we\s+claim|i\s+claim|"
    r"the\s+invention\s+claimed\s+is|^\s*claims\s*:?\s*$|"
    r"\bclaim\s*\d+\b|权利要求)"
)
ITEM_RE = re.compile(r"^\s*(\d{1,3})[.)]\s+(.*)$")
CLAIM_N_RE = re.compile(r"^\s*Claim\s+(\d+)\s*[:.)]?\s*(.*)$", re.I)
WIDE_GAP_RE = re.compile(r"\S {4,}\S")
OCR_BOUNDARY_RE = re.compile(
    r"(?i)(WO\s*merged\s*OCR\s*boundary|merged\s*OCR\s*boundary|OCR\s*boundary|粘连)"
)
QUOTE_LIMIT = 220


def _read_text(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _pdf_raw(path: Path) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    try:
        proc = subprocess.run(
            ["pdftotext", "-raw", "-enc", "UTF-8", str(path), "-"],
            check=False, capture_output=True, timeout=60,
        )
        if proc.returncode == 0:
            return proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def _ws_norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def layout_risk_of(text: str) -> tuple[str | None, float]:
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if not lines:
        return None, 0.0
    ratio = sum(1 for l in lines if WIDE_GAP_RE.search(l)) / len(lines)
    if ratio > 0.30:
        return "two_column_suspected", round(ratio, 3)
    return None, round(ratio, 3)


def _record_kind_date(rec: dict[str, Any], doc: dict[str, Any]) -> tuple[str, str]:
    kinds = [str(n.get("kind") or "").upper() for n in rec.get("numbers") or []]
    types = [str(n.get("number_type") or "") for n in rec.get("numbers") or []]
    if any(k.startswith("B") for k in kinds) or "grant" in types:
        kind = "grant"
        date = rec.get("grant_date") or doc.get("grant_date") or rec.get("filed") or "undated"
    elif any(k.startswith("A") for k in kinds) or "publication" in types:
        kind = "publication"
        date = (rec.get("publication_date") or doc.get("publication_date")
                or rec.get("filed") or "undated")
    else:
        kind = "unspecified"
        date = rec.get("grant_date") or rec.get("publication_date") or rec.get("filed") or "undated"
    return kind, str(date)


def _items_from_lines(lines: list[str], start: int) -> list[dict[str, Any]]:
    """Collect numbered claim items after a header line (0-based start)."""
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for i in range(start, len(lines)):
        line = lines[i]
        m = ITEM_RE.match(line) or CLAIM_N_RE.match(line)
        if m:
            if current:
                items.append(current)
            rest = m.group(2).strip() if m.group(2) else ""
            current = {"claim_no": int(m.group(1)), "line": i + 1,
                       "parts": [rest] if rest else []}
            continue
        if i > start and HEADER_RE.search(line):
            break
        if current is not None and line.strip():
            current["parts"].append(line.strip())
    if current:
        items.append(current)
    return items


def extract_claims(documents: list[dict[str, Any]],
                   records: list[dict[str, Any]]) -> dict[str, Any]:
    rec_by_id = {r.get("record_id"): r for r in records}
    claims: list[dict[str, Any]] = []
    meta: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []

    for doc in documents:
        if doc["document_type"] != "patent":
            continue
        doc_claims: list[dict[str, Any]] = []
        for rid in doc["record_ids"]:
            rec = rec_by_id.get(rid) or {}
            source_file = rec.get("source_file")
            text = rec.get("text_full") or ""
            from_structured = False
            if not text and rec.get("claims_excerpt"):
                text = str(rec["claims_excerpt"])
                from_structured = True
            if not text:
                continue
            kind, date = _record_kind_date(rec, doc)
            version_id = f"{doc['doc_id']}:{kind}:{date}"
            risk, ratio = layout_risk_of(text)
            variants = None
            chosen = None
            if risk and source_file and str(source_file).lower().endswith(".pdf"):
                raw_text = _pdf_raw(Path(source_file))
                if raw_text is not None:
                    variants = [
                        {"mode": "layout", "sha256_16": hashlib.sha256(_ws_norm(text).encode()).hexdigest()[:16], "chars": len(text)},
                        {"mode": "raw", "sha256_16": hashlib.sha256(_ws_norm(raw_text).encode()).hexdigest()[:16], "chars": len(raw_text)},
                    ]
                    if _ws_norm(raw_text) != _ws_norm(text):
                        chosen = "raw"
                        text = raw_text
                    else:
                        chosen = "layout"
            m = {"doc_id": doc["doc_id"], "version_id": version_id,
                 "record_id": rid, "wide_gap_ratio": ratio}
            if risk:
                m["layout_risk"] = risk
            if variants:
                m["extraction_variants"] = variants
                m["chosen"] = chosen
            meta.append(m)

            lines = text.splitlines()
            if text.count("\ufffd") > max(3, len(text) * 0.05):
                notes.append({"kind": "claim_text_garbled",
                              "detail": f"replacement characters dominate claim region of {rid}",
                              "source": rec.get("source")})
                continue
            header_lines = [i for i, l in enumerate(lines) if HEADER_RE.search(l)]
            if from_structured and not header_lines:
                # a structured claims field without header: items only
                header_lines = [-1]
            found_items = False
            for hi in header_lines:
                scan_from = hi
                if hi >= 0 and not (ITEM_RE.match(lines[hi]) or CLAIM_N_RE.match(lines[hi])):
                    scan_from = hi + 1
                items = _items_from_lines(lines, scan_from)
                for item in items:
                    found_items = True
                    quote = " ".join(p for p in item["parts"] if p)
                    if not quote:
                        quote = lines[item["line"] - 1].strip()
                    if len(quote) > QUOTE_LIMIT:
                        quote = quote[:QUOTE_LIMIT]
                    integrity = ("includes_boundary_marker"
                                 if OCR_BOUNDARY_RE.search(quote) else "verbatim")
                    if from_structured:
                        needle = quote[:60]
                        locator = rec.get("source") or f"{source_file}:1"
                        full = _read_text(Path(source_file)) if source_file else ""
                        for i, l in enumerate(full.splitlines(), start=1):
                            if needle and needle in l:
                                locator = f"{source_file}:{i}"
                                break
                    else:
                        locator = f"{source_file}:{item['line']}"
                    doc_claims.append({
                        "doc_id": doc["doc_id"],
                        "claim_no": item["claim_no"],
                        "version_id": version_id,
                        "document_kind": kind,
                        "locator": locator,
                        "quote": quote,
                        "quote_integrity": integrity,
                        "equal_scope": False,
                        "rule_id": "CLAIM-VERSION" if kind != "unspecified" else "CLAIM-LOCATE",
                    })
            if not found_items and header_lines and header_lines != [-1]:
                notes.append({"kind": "claim_text_garbled",
                              "detail": f"claim header present but no numbered items parsed for {rid}",
                              "source": rec.get("source")})
        # dedupe identical (version, claim_no) keeping first
        seen: set[tuple[str, int]] = set()
        uniq: list[dict[str, Any]] = []
        for c in doc_claims:
            key = (c["version_id"], c["claim_no"])
            if key not in seen:
                seen.add(key)
                uniq.append(c)
        claims.extend(uniq)
        if not uniq:
            notes.append({"kind": "claim_text_absent",
                          "detail": f"no locatable claim text for {doc['doc_id']} in local materials",
                          "source": (doc.get("sources") or [None])[0]})

    claim_diff = build_claim_diff(documents, claims)
    return {"claims": claims, "claim_diff": claim_diff,
            "claim_extraction": meta, "notes": notes}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]+", (text or "").lower()) if len(t) >= 2}


def build_claim_diff(documents: list[dict[str, Any]],
                     claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    kind_order = {"publication": 0, "grant": 1, "unspecified": 2}
    for doc in documents:
        if doc["document_type"] != "patent":
            continue
        mine = [c for c in claims if c["doc_id"] == doc["doc_id"] and c["claim_no"] == 1]
        versions: dict[str, dict[str, Any]] = {}
        for c in mine:
            versions.setdefault(c["version_id"], c)
        if len(versions) < 2:
            if any(c["doc_id"] == doc["doc_id"] for c in claims):
                out.append({"doc_id": doc["doc_id"], "single_version": True,
                            "note": "只有一个可定位版本，不推测版本间差异"})
            continue
        ordered = sorted(versions.values(),
                         key=lambda c: (kind_order.get(c["document_kind"], 9), c["version_id"]))
        early, late = ordered[0], ordered[1]
        te, tl = _tokens(early["quote"]), _tokens(late["quote"])
        added = sorted(tl - te)
        removed = sorted(te - tl)
        if added and not removed:
            verdict = "narrowed"
        elif removed and not added:
            verdict = "broadened"
        elif not added and not removed:
            verdict = "unchanged"
        else:
            verdict = "indeterminate"
        out.append({
            "doc_id": doc["doc_id"],
            "early_version": early["version_id"],
            "late_version": late["version_id"],
            "added_terms": added,
            "removed_terms": removed,
            "length_change": len(late["quote"]) - len(early["quote"]),
            "verdict": verdict,
            "basis": "claim_1_token_diff",
            "note": "文本差异，不构成权利要求范围的法律判断",
            "single_version": False,
        })
    return out
