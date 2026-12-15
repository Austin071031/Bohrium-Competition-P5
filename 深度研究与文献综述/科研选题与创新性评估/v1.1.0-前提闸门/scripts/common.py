"""Shared helpers for the premise audit: case reading, material loading, gate.

Standard library only; `pdftotext` is used when present, `pypdf` is an
optional fallback. No network access.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import unicodedata

LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
WS = re.compile(r"\s+")
PAGE_BREAK = "\f"
TEXT_EXT = (".txt", ".md", ".markdown", ".text", ".csv")


# ------------------------------------------------------------------ folding ---

def normalise(text):
    """Fold presentation differences a reader would never count as a mismatch."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    for bad, good in LIGATURES.items():
        text = text.replace(bad, good)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)   # de-hyphenate wraps
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return WS.sub(" ", text).strip()


def fold(text):
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", normalise(text).lower())


def stem(word):
    for suffix in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def content_tokens(text):
    stop = {
        "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
        "is", "are", "was", "were", "be", "been", "we", "our", "this", "that",
        "it", "as", "at", "from", "will", "can", "not", "than", "then", "which",
    }
    out = set()
    for raw in re.findall(r"[a-z0-9][a-z0-9\-]{2,}", normalise(text).lower()):
        if raw in stop:
            continue
        out.add(stem(raw))
    return out


def overlap(premise_tokens, passage_tokens):
    if not premise_tokens:
        return 0.0
    return len(premise_tokens & passage_tokens) / float(len(premise_tokens))


# --------------------------------------------------------------- envelope -----

CASE_ALIASES = {
    "case_id": ("case_id", "caseId", "id", "case", "name"),
    "research_question": ("research_question", "question", "topic", "objective",
                          "aim", "title"),
    "output_contract": ("output_contract", "contract", "expected_outputs",
                        "required_fields"),
    "proposal": ("proposal", "research_proposal", "research_idea", "idea", "plan",
                 "hypothesis", "proposed_work", "abstract_text", "summary"),
    "premises": ("premises", "assumptions", "prerequisites", "requirements",
                 "preconditions", "constraints_list"),
    "constraints": ("constraints", "budget", "resources", "conditions", "limits"),
    "materials": ("materials", "sources", "documents", "files", "corpus"),
}


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk(item)


def find_key(envelope, role):
    wanted = {alias.lower() for alias in CASE_ALIASES[role]}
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


def contract_keys(envelope, fallback):
    declared = find_key(envelope, "output_contract")
    keys = []
    if isinstance(declared, list):
        keys = [str(k) for k in declared if isinstance(k, (str, int))]
    elif isinstance(declared, dict):
        keys = [str(k) for k in declared.keys()]
    if not keys:
        return list(fallback)
    for key in fallback:
        if key not in keys:
            keys.append(key)
    return keys


# ---------------------------------------------------------------- material ----

def material_paths(input_dir, envelope):
    """Every file under /input that is material, plus anything case.json names."""
    found = []
    for root, dirs, names in os.walk(input_dir):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            if name.lower() in ("case.json", "task.md"):
                continue
            found.append(os.path.join(root, name))
    declared = find_key(envelope, "materials")
    if isinstance(declared, list):
        for item in declared:
            rel = item if isinstance(item, str) else (item or {}).get("path")
            if not rel:
                continue
            candidate = rel if os.path.isabs(rel) else os.path.join(input_dir, rel)
            if os.path.exists(candidate) and candidate not in found:
                found.append(candidate)
    return found


def _pdftotext(path, layout):
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + [path, "-"]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=120)
    except Exception as exc:                                  # noqa: BLE001
        return None, "%s: %s" % (type(exc).__name__, exc)
    if proc.returncode != 0:
        return None, (proc.stderr or "pdftotext exit %d" % proc.returncode).strip()
    return proc.stdout, None


def _pypdf(path):
    try:
        from pypdf import PdfReader                            # noqa: F401
    except Exception:                                          # noqa: BLE001
        return None, "pypdf unavailable"
    try:
        reader = _pypdf_reader(path)
        return reader, None
    except Exception as exc:                                   # noqa: BLE001
        return None, "%s: %s" % (type(exc).__name__, exc)


def _pypdf_reader(path):
    from pypdf import PdfReader
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:                                      # noqa: BLE001
            pages.append("")
    return PAGE_BREAK.join(pages)


def load_material(path):
    """Return (text, readable, method, attempts). Pages are form-feed separated."""
    attempts = []
    lower = path.lower()
    if lower.endswith(".pdf"):
        for layout in (False, True):
            text, err = _pdftotext(path, layout)
            attempts.append({"tool": "pdftotext" + (" -layout" if layout else ""),
                             "status": "ok" if text else "failed", "error": err})
            if text and text.strip():
                return text, True, "pdftotext" + (" -layout" if layout else ""), attempts
        text, err = _pypdf(path)
        attempts.append({"tool": "pypdf", "status": "ok" if text else "failed",
                         "error": err})
        if text and text.strip():
            return text, True, "pypdf", attempts
        return "", False, None, attempts
    if lower.endswith(TEXT_EXT):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except Exception as exc:                               # noqa: BLE001
            attempts.append({"tool": "text", "status": "failed",
                             "error": "%s: %s" % (type(exc).__name__, exc)})
            return "", False, None, attempts
        attempts.append({"tool": "text", "status": "ok", "error": None})
        return text, bool(text.strip()), "text", attempts
    attempts.append({"tool": "unsupported", "status": "skipped",
                     "error": "unsupported extension"})
    return "", False, None, attempts


def index_pages(text):
    """Split on form feed; each page carries its own numbered lines."""
    pages = []
    for page_no, chunk in enumerate(text.split(PAGE_BREAK), start=1):
        lines = [line.rstrip() for line in chunk.split("\n")]
        pages.append({"page": page_no, "lines": lines,
                      "text": "\n".join(lines)})
    if not pages:
        pages = [{"page": 1, "lines": [], "text": ""}]
    return pages


def passage_windows(pages, min_words=6, max_words=90):
    """Sentence-ish passages with a real page+line locator."""
    out = []
    for page in pages:
        for idx, line in enumerate(page["lines"], start=1):
            clean = normalise(line)
            if not clean:
                continue
            sentences = re.split(r"(?<=[.!?;])\s+", clean)
            buffer = ""
            for sentence in sentences:
                words = len(sentence.split())
                if words < min_words and buffer:
                    buffer = (buffer + " " + sentence).strip()
                    continue
                candidate = (buffer + " " + sentence).strip() if buffer else sentence
                buffer = ""
                if len(candidate.split()) < min_words:
                    continue
                if len(candidate.split()) > max_words:
                    candidate = " ".join(candidate.split()[:max_words])
                out.append({"text": candidate, "page": page["page"], "line": idx})
            if buffer and len(buffer.split()) >= min_words:
                out.append({"text": buffer, "page": page["page"], "line": idx})
    return out
