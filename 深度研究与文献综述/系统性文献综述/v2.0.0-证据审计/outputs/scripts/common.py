"""Shared helpers: reading the case envelope, extracting material, verifying quotes.

Everything here is standard library except the optional pypdf fallback.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import unicodedata

LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
WS = re.compile(r"\s+")


def normalise(text):
    """Fold presentation differences that a human would never count as a mismatch."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    for bad, good in LIGATURES.items():
        text = text.replace(bad, good)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)  # de-hyphenate wrapped words
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return WS.sub(" ", text).strip()


def fold(text):
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", normalise(text).lower())


def tokens(text):
    return set(re.findall(r"[a-z0-9][a-z0-9.\-]{1,}", normalise(text).lower()))


# ------------------------------------------------------------ case envelope ----

CASE_ALIASES = {
    "case_id": ("case_id", "caseId", "id", "case", "name"),
    "research_question": ("research_question", "question", "topic", "objective", "aim", "title"),
    "output_contract": ("output_contract", "contract", "expected_outputs", "required_fields"),
    "draft": ("draft", "review", "review_draft", "manuscript", "report", "summary"),
    "claims": ("claims", "statements", "assertions", "conclusions"),
    "screening": ("screening", "screening_records", "screening_log"),
    "prisma": ("prisma", "prisma_counts", "flow", "counts"),
    "criteria": ("eligibility_criteria", "criteria", "inclusion_exclusion"),
    "materials": ("materials", "sources", "documents", "files", "candidates"),
}


def _walk(obj):
    """Yield every dict in a nested structure."""
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk(item)


def find_key(envelope, role):
    """First value for a role, searched schema-agnostically at any depth."""
    wanted = {a.lower() for a in CASE_ALIASES[role]}
    for node in _walk(envelope):
        for key, value in node.items():
            if key.lower() in wanted and value not in (None, "", [], {}):
                return value
    return None


def read_case(input_dir):
    path = os.path.join(input_dir, "case.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_task(input_dir):
    path = os.path.join(input_dir, "task.md")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def contract_keys(envelope):
    """The output_contract may be a list of names or a list/dict of objects."""
    raw = find_key(envelope, "output_contract")
    if not raw:
        return []
    keys = []
    if isinstance(raw, dict):
        raw = list(raw.keys())
    for item in raw:
        if isinstance(item, str):
            keys.append(item)
        elif isinstance(item, dict):
            for alt in ("key", "name", "field", "id", "path"):
                if isinstance(item.get(alt), str):
                    keys.append(item[alt])
                    break
    return keys


# ------------------------------------------------------------- material read ---

def _pdftotext(path, layout=False):
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + [path, "-"]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    pages = proc.stdout.decode("utf-8", "replace").split("\x0c")
    return [p for p in pages if p.strip()]


def _pypdf_pages(path):
    try:
        from pypdf import PdfReader  # optional
    except ImportError:
        return None
    try:
        reader = PdfReader(path)
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception:  # noqa: BLE001 - a broken PDF must degrade, not crash
        return None
    pages = [p for p in pages if p.strip()]
    return pages or None


def load_material(input_dir):
    """Return {relpath: {"pages": [...], "quotable": bool, "method": str}}.

    Page index is 1-based; pages[i] is page i+1. A source with no extractable
    text stays in the map with quotable=False so the audit can say why.
    Files are found recursively so a `materials/` subdirectory works.
    """
    sources = {}
    for root, dirs, names in os.walk(input_dir):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            path = os.path.join(root, name)
            if not os.path.isfile(path) or name in ("case.json", "task.md"):
                continue
            rel = os.path.relpath(path, input_dir).replace(os.sep, "/")
            entry = {"pages": [], "quotable": False, "method": "none", "kind": "text"}
            low = name.lower()
            if low.endswith(".pdf"):
                entry["kind"] = "pdf"
                pages = _pdftotext(path)
                method = "pdftotext"
                if not pages:
                    pages = _pypdf_pages(path)
                    method = "pypdf"
                if pages:
                    entry.update(pages=pages, quotable=True, method=method)
            elif low.endswith((".txt", ".md", ".csv", ".tsv")):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as fh:
                        text = fh.read()
                except OSError:
                    text = ""
                pieces = [p for p in text.split("\x0c") if p.strip()]
                if pieces:
                    entry.update(pages=pieces, quotable=True, method="raw")
            else:  # json / metadata: provenance only, never quotable evidence
                entry["kind"] = "metadata"
            sources[rel] = entry
    return sources


def source_alias_map(envelope):
    """Map declared source ids (S01, ...) onto their real filenames.

    Cases that carry a sources table reference material by id, not path; without
    this every such claim would be misjudged as source_missing.
    """
    aliases = {}
    for node in _walk(envelope):
        for key in ("sources", "materials", "documents", "files"):
            rows = node.get(key)
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                sid = row.get("source_id") or row.get("id")
                rel = (row.get("rel") or row.get("path") or row.get("file")
                       or row.get("filename") or row.get("source"))
                if sid and isinstance(rel, str):
                    aliases[str(sid)] = rel
    return aliases


def resolve_source(sources, hint, aliases=None):
    """Map a claim's source hint onto a material relpath, or None."""
    if not hint:
        return None
    hint = os.path.basename(str(hint)).lower()
    for name in sources:  # exact file name at any depth
        if os.path.basename(name).lower() == hint:
            return name
    for name in sources:
        base = os.path.basename(name).lower()
        if hint in base or base in hint:
            return name
    stem = os.path.splitext(hint)[0]
    for name in sources:
        if stem and stem == os.path.splitext(os.path.basename(name).lower())[0]:
            return name
    return None


def resolve_with_alias(sources, hint, aliases):
    """Try the hint directly, then via a declared id -> path alias."""
    direct = resolve_source(sources, hint)
    if direct:
        return direct
    if aliases and hint:
        mapped = aliases.get(str(hint).strip())
        if mapped:
            return resolve_source(sources, mapped)
    return None


def page_of(value):
    """Read a page number out of an int, a digit string, or 'file.pdf p3'."""
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        match = re.search(r"(?:^|\bp)\s*(\d+)\b", value.strip(), re.I)
        if match:
            return int(match.group(1))
        if value.strip().isdigit():
            return int(value.strip())
    return None


def locate(sources, quote, source_hint=None, page=None, aliases=None):
    """Return (verdict, found_page, note) for a quote against the material."""
    folded = fold(quote)
    if len(folded) < 12:
        return "unsupported_no_quote", None, "quote too short to verify"
    name = resolve_with_alias(sources, source_hint, aliases)
    if name is None:
        return "source_missing", None, "source not present in material"
    entry = sources[name]
    if not entry["quotable"]:
        return "source_not_quotable", None, "source has no extractable text"
    hits = []
    for number, text in enumerate(entry["pages"], 1):
        if folded in fold(text):
            hits.append(number)
    if not hits:
        return "quote_not_verbatim", None, "quote not found in any page of the source"
    if page is not None and page in hits:
        return "supported", page, "quote verbatim on the recorded page"
    return "locator_mismatch", hits[0], "quote verbatim on page %d, not the recorded page" % hits[0]
