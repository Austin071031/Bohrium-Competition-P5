#!/usr/bin/env python3
"""Normalization helpers: text, DOI, title key, authors, year, encoding.

Every helper is pure and deterministic.  Original strings are preserved for
quotation; the normalized forms are only used for comparison and clustering.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

STOP = {
    "a", "an", "the", "and", "or", "of", "in", "on", "for", "to", "with",
    "from", "by", "at", "as", "is", "are", "was", "were", "be", "been",
    "this", "that", "these", "those", "into", "about", "over", "under",
    "than", "then", "its", "their", "his", "her", "our", "your", "vs",
    "via", "using", "used", "use", "study", "studies", "paper", "article",
}

DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")

# English -> light stem suffix stripping (no lemmatization).
STEM_SUFFIXES = ("ing", "ies", "es", "ed", "s")

PREPRINT_HOSTS = ("arxiv", "biorxiv", "medrxiv", "ssrn", "research square", "preprint", "preprints")


def read_text_with_encoding(path: Path) -> tuple[str, str | None]:
    """Read a UTF-8 text file; fall back to utf-8-sig / gb18030.

    Returns (text, note_or_None).  If no supported encoding decodes the file
    strictly, the bytes are decoded with replacement and a note is returned so
    the caller can record an interface/record error.  Never raises on content.
    """
    data = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return data.decode(enc), None
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "not-utf8-gb18030-decoded-with-replacement"


def norm_text(value: str) -> str:
    """NFKC, strip, collapse whitespace, unify dashes and quotes."""
    s = unicodedata.normalize("NFKC", value).strip()
    s = re.sub(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d\u2500]", "-", s)
    s = re.sub(r"[\u2018\u2019\u2032\u02b9\u02bc]", "'", s)
    s = re.sub(r"[\u201c\u201d\u2033\u02ba\u02dd]", '"', s)
    s = re.sub(r"\s+", " ", s)
    return s


def norm_ws(value: str) -> str:
    """Collapse all whitespace runs to a single space and strip."""
    return re.sub(r"\s+", " ", value).strip()


def norm_doi(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text)
    text = re.sub(r"^doi:\s*", "", text)
    text = text.rstrip(".,;")
    return text.strip()


def doi_valid(value: Any) -> bool:
    return bool(DOI_RE.match(norm_doi(value)))


def title_key(value: Any) -> str:
    text = str(value or "")
    for prefix in ("preprint:", "biorxiv:", "medrxiv:", "arxiv:", "ssrn:"):
        text = re.sub(rf"^{re.escape(prefix)}\s*", "", text, flags=re.IGNORECASE)
    t = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text.lower())
    return re.sub(r"\s+", " ", t).strip()


def stem(word: str) -> str:
    lower = word.lower()
    if len(lower) <= 4:
        return lower
    for suffix in STEM_SUFFIXES:
        if lower.endswith(suffix) and len(lower) - len(suffix) >= 3:
            return lower[: -len(suffix)]
    return lower


def tokenize(text: str) -> list[str]:
    """English tokens (light stem) plus Chinese bigrams."""
    out: list[str] = []
    lower = (text or "").lower()
    for m in re.finditer(r"[a-z0-9]+(?:-[a-z0-9]+)?", lower):
        w = m.group(0)
        if w not in STOP and len(w) > 1:
            out.append(stem(w))
    for m in re.finditer(r"[\u4e00-\u9fff]{2,}", lower):
        seq = m.group(0)
        if len(seq) == 2:
            out.append(seq)
        else:
            out.extend(seq[i : i + 2] for i in range(len(seq) - 1))
    return out


def token_set(text: str) -> set[str]:
    return set(tokenize(text))


def first_author_key(rec: dict[str, Any]) -> str:
    authors = rec.get("authors") or rec.get("author") or rec.get("first_author") or ""
    if isinstance(authors, list):
        first = authors[0] if authors else ""
        if isinstance(first, dict):
            first = first.get("name") or first.get("family") or first.get("full_name") or ""
        elif isinstance(first, dict):  # pragma: no cover
            first = ""
        authors = first
    text = str(authors).split(",")[0].split(";")[0].strip()
    # "Last, F." -> "last" ; "F. Last" -> "last"
    parts = re.split(r"[\s.]+", text)
    parts = [p for p in parts if p]
    if not parts:
        return ""
    # Detect "Last, F" comma form: parts[-1] is a single initial -> last name is parts[0]
    if len(parts) >= 2 and re.fullmatch(r"[A-Za-z]", parts[-1]) and "," in text:
        return parts[0].lower().strip(".,")
    return parts[-1].lower().strip(".,")


def last_names(authors: Any) -> list[str]:
    """Return lowercased last names for author list (list or string)."""
    out: list[str] = []
    if isinstance(authors, str):
        raw_list = re.split(r"[;,]", authors)
    elif isinstance(authors, list):
        raw_list = authors
    else:
        return out
    for a in raw_list:
        if isinstance(a, dict):
            a = a.get("name") or a.get("family") or a.get("full_name") or ""
        name = str(a).strip()
        if not name:
            continue
        # "Last, F." or "F. Last" -> last token that is not a single-letter initial
        parts = re.split(r"[\s.,]+", name.replace(",", " , "))
        parts = [p for p in parts if p]
        if not parts:
            continue
        candidates = [p for p in parts if len(p) > 1 and p.isalpha()]
        if candidates:
            # comma form: family name comes first
            if "," in name:
                out.append(parts[0].lower())
            else:
                out.append(candidates[-1].lower())
        else:
            out.append(parts[-1].lower())
    return out


def author_overlap(authors_a: Any, authors_b: Any) -> int:
    a = set(last_names(authors_a))
    b = set(last_names(authors_b))
    return len(a & b)


def year_of(rec: dict[str, Any]) -> int | None:
    for key in ("year", "publication_year", "pub_year", "published_year", "date", "年份"):
        raw = rec.get(key)
        if raw is None or raw == "":
            continue
        match = re.search(r"(19|20)\d{2}", str(raw))
        if match:
            return int(match.group(0))
    return None


def parse_year_window(blob: Any) -> tuple[int | None, int | None]:
    if not blob:
        return None, None
    text = blob if isinstance(blob, str) else _json_blob(blob)
    years = sorted({int(y) for y in re.findall(r"(?:19|20)\d{2}", text)})
    if not years:
        return None, None
    return years[0], years[-1]


def _json_blob(obj: Any) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False)


def title_similarity(title_a: Any, title_b: Any) -> float:
    a = title_key(title_a)
    b = title_key(title_b)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def is_preprint_venue(venue: Any) -> bool:
    v = str(venue or "").lower()
    return any(h in v for h in PREPRINT_HOSTS)


def record_field(rec: dict[str, Any], *keys: str) -> Any:
    """First non-empty matching key, honouring English and Chinese aliases."""
    for key in keys:
        val = rec.get(key)
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        return val
    return None


TITLE_KEYS = ("title", "article_title", "name", "标题", "篇名")
ABSTRACT_KEYS = ("abstract", "summary", "摘要", "abstract_text")
DOI_KEYS = ("doi", "DOI", "Doi")
AUTHOR_KEYS = ("authors", "author", "first_author", "作者")
YEAR_KEYS = ("year", "publication_year", "pub_year", "published_year", "年份")
VENUE_KEYS = ("venue", "journal", "source", "container_title", "期刊")
TYPE_KEYS = ("document_type", "type", "record_type", "文献类型")


def text_of(rec: dict[str, Any], *keys: str) -> str:
    parts: list[str] = []
    for key in keys:
        val = rec.get(key)
        if val is None or val == "":
            continue
        if isinstance(val, list):
            parts.extend(str(x) for x in val)
        else:
            parts.append(str(val))
    return " ".join(parts)