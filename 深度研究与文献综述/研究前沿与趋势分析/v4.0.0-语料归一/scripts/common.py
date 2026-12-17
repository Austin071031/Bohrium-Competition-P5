"""Shared helpers: paths, hashing, atomic IO, text normalisation, tool ledger.

No network, no model calls. Pure local, deterministic unless a timestamp is
explicitly requested.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import unicodedata

SCHEMA_VERSION = "1.0.0"

# ---------------------------------------------------------------- paths ----

DEFAULT_INPUT = os.environ.get("DEEP_RESEARCH_INPUT", "/input")
DEFAULT_WORK = os.environ.get("DEEP_RESEARCH_WORK", "/app/work")
DEFAULT_OUTPUT = os.environ.get("DEEP_RESEARCH_OUTPUT", "/app/output")


def ensure_dir(path):
    if path:
        os.makedirs(path, exist_ok=True)
    return path


def skill_root():
    """Prefer the installed skill path, else the directory holding this file."""
    env = os.environ.get("DEEP_RESEARCH_SKILL")
    if env and os.path.isdir(env):
        return env
    installed = "/skills/weekly-skill"
    if os.path.isdir(installed):
        return installed
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------------- io ----

def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            while True:
                block = fh.read(chunk)
                if not block:
                    break
                h.update(block)
    except OSError as exc:
        return "unreadable:%s" % exc.__class__.__name__
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def atomic_write_text(path, text, encoding="utf-8"):
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def atomic_write_json(path, obj):
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n")


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def read_text(path, limit=None):
    try:
        with open(path, "rb") as fh:
            raw = fh.read() if limit is None else fh.read(limit)
    except OSError:
        return None
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# ---------------------------------------------------------- text utils ----

_WS = re.compile(r"\s+")
_HYPHEN_BREAK = re.compile(r"(\w)-\s*\n\s*(\w)")
_LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}


def normalise(text):
    """Normalise for verbatim comparison: unicode NFKC, join hyphen breaks,
    collapse whitespace. Applied to BOTH the material and the quote, so a quote
    that survives this cannot have been invented."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    for src, dst in _LIGATURES.items():
        text = text.replace(src, dst)
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return _WS.sub(" ", text).strip()


def norm_fold(text):
    """Case- and hard-punctuation-insensitive fold for quote recovery."""
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", normalise(text).lower())


_STOP = {
    "the", "a", "an", "of", "and", "or", "for", "to", "in", "on", "with", "by",
    "is", "are", "was", "were", "be", "been", "that", "this", "these", "those",
    "we", "our", "it", "its", "as", "at", "from", "than", "then", "can", "not",
    "do", "does", "did", "has", "have", "had", "but", "which", "while", "also",
    "such", "using", "used", "use", "based", "however", "show", "shows",
}


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-\.]*", (text or "").lower())
            if t not in _STOP and len(t) > 1]


# ------------------------------------------------------- cue matching ----
# Cue lists are matched with word awareness. Naive substring matching made
# "cast" (from "cast doubt") fire inside "forecast", which flipped stance
# labels on a whole forecasting corpus, so short tokens match as whole words
# and longer tokens match only at a word start.

_TERM_CACHE = {}
_WORDISH = re.compile(r"[A-Za-z_\-]+$")
_PHRASEISH = re.compile(r"[A-Za-z_\- ]+$")
_NEVER = re.compile(r"(?!)")


def _term_pattern(term):
    t = (term or "").strip()
    if not t:
        return _NEVER
    if _PHRASEISH.fullmatch(t) and " " in t:
        parts = [re.escape(p) for p in t.split()]
        return re.compile(r"\b" + r"\s+".join(parts) + r"\b", re.I)
    if _WORDISH.fullmatch(t):
        if len(t) <= 4:
            return re.compile(r"\b" + re.escape(t) + r"\b", re.I)
        return re.compile(r"\b" + re.escape(t), re.I)
    return re.compile(re.escape(t), re.I)


def term_hit_list(text, terms):
    """Which of `terms` occur in `text`, with word-aware matching."""
    hits = []
    for t in terms:
        pat = _TERM_CACHE.get(t)
        if pat is None:
            pat = _term_pattern(t)
            _TERM_CACHE[t] = pat
        if pat.search(text or ""):
            hits.append(t)
    return hits


def term_hits(text, terms):
    return len(term_hit_list(text, terms))


def sentences(text):
    """Split into candidate evidence sentences, keeping order."""
    if not text:
        return []
    parts = re.split(r"(?<=[.!?。！？])\s+(?=[A-Z0-9\u4e00-\u9fff(\[])|\n{2,}", text)
    return [normalise(p) for p in parts if normalise(p)]


# ------------------------------------------------------------- ledger ----

class Ledger:
    """Real tool-call log: params, returned summary, status, retries, error class."""

    FAILURE_CLASSES = {
        "not_found": "missing_input",
        "permission": "permission_denied",
        "timeout": "tool_timeout",
        "parse": "parse_failure",
        "rate": "rate_limited",
        "network": "network_denied",
        "empty": "empty_result",
    }

    def __init__(self):
        self.entries = []
        self.retries = {}

    @staticmethod
    def classify_error(exc):
        if isinstance(exc, PermissionError):
            return "permission_denied"
        if isinstance(exc, FileNotFoundError):
            return "missing_input"
        if isinstance(exc, TimeoutError):
            return "tool_timeout"
        name = exc.__class__.__name__
        if "Pdf" in name or "PDF" in name:
            return "parse_failure"
        text = str(exc).lower()
        for needle, label in (("rate limit", "rate_limited"), ("429", "rate_limited"),
                              ("permission denied", "permission_denied"),
                              ("network", "network_denied"), ("timed out", "tool_timeout"),
                              ("not found", "missing_input")):
            if needle in text:
                return label
        return "tool_error"

    def call(self, tool, params=None, result=None, status="ok", error=None,
             retries=0, attempt=None, duration_ms=None):
        entry = {
            "seq": len(self.entries) + 1,
            "tool": tool,
            "params": params or {},
            "status": status,
            "error_class": error,
            "retries": int(retries),
            "result": result if isinstance(result, (str, int, float, bool, type(None))) else result,
        }
        if attempt is not None:
            entry["stage"] = attempt
        if duration_ms is not None:
            entry["duration_ms"] = duration_ms
        self.entries.append(entry)
        return entry

    def failed(self):
        return [e for e in self.entries if e["status"] != "ok"]

    def summary(self):
        by_status = {}
        for e in self.entries:
            by_status[e["status"]] = by_status.get(e["status"], 0) + 1
        return {
            "total": len(self.entries),
            "by_status": by_status,
            "failure_classes": sorted({e["error_class"] for e in self.failed() if e["error_class"]}),
            "total_retries": sum(e["retries"] for e in self.entries),
        }


# --------------------------------------------------------- misc helpers ----

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}
TEXT_EXT = {".txt", ".md", ".markdown", ".json", ".jsonl", ".csv", ".tsv",
            ".xml", ".html", ".htm", ".yaml", ".yml", ".bib", ".tex", ".rst"}
DOC_EXT = {".pdf", ".docx", ".doc", ".pptx", ".xlsx", ".xls"}
SKIP_NAMES = {"case.json", "task.md", "task.txt", "readme.md",
              # documentation of an example, never corpus material: v1 counted
              # expected_output.md as a 2021 paper in its own minimal example
              "expected_output.md", "expected_output.txt"}


def human_bytes(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit)
        n /= 1024.0


def which(binary):
    return shutil.which(binary)


def clip(text, n=240):
    text = normalise(text)
    return text if len(text) <= n else text[: n - 1] + "\u2026"
