"""Material discovery and text extraction with locators.

Two PDF views are extracted per source and kept side by side:

* **reading order** (`pdftotext`, default) - clean prose for two-column papers;
* **layout** (`pdftotext -layout`) - keeps benchmark table rows readable.

Extraction ladder: reading-order PDF text -> layout PDF text -> pypdf -> a
`.txt` sidecar for office formats. Every rung lands in the tool ledger with its
real exit status. A source that cannot be read is kept with `readable=false` and
a reason; it is never silently dropped and never invented.

Passages are sentence-grained for prose and line-grained for tables/captions, so
a quote is a real claim rather than a column fragment. Because each passage is
cut from a normalised view of its own source, a kept quote is a substring of
that view by construction - which is exactly what the gate re-checks.
"""
from __future__ import annotations

import json
import os
import re
import subprocess

from common import (DOC_EXT, IMAGE_EXT, Ledger, SKIP_NAMES, TEXT_EXT, clip, ensure_dir,
                    norm_fold, normalise, read_json, read_text, sha256_file)

MIN_PASSAGE_CHARS = 24
MAX_PASSAGE_CHARS = 700
NUM_TOKEN = re.compile(r"\d+(?:\.\d+)?")
CAPTION = re.compile(r"^\s*(table|figure|fig\.|algorithm)\s*\d+", re.I)


# ------------------------------------------------------------ discovery ----

def discover_files(input_dir):
    out = []
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for name in sorted(files):
            if name.startswith("."):
                continue
            path = os.path.join(root, name)
            if not os.path.isfile(path):
                continue
            rel = os.path.relpath(path, input_dir)
            out.append({"path": path, "rel": rel, "name": name,
                        "ext": os.path.splitext(name)[1].lower()})
    return out


def material_files(input_dir):
    files = []
    for f in discover_files(input_dir):
        if f["name"].lower() in SKIP_NAMES:
            continue
        if f["rel"].replace(os.sep, "/").lower() in ("case.json", "task.md"):
            continue
        files.append(f)
    return files


# -------------------------------------------------------------- running ----

def _run_cmd(cmd, timeout=180):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout, check=False)
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError as exc:
        return 127, b"", str(exc).encode()
    except subprocess.TimeoutExpired:
        return 124, b"", b"timeout"
    except PermissionError as exc:
        return 126, b"", str(exc).encode()


def _split_pages(text):
    pages = []
    for i, chunk in enumerate(text.split("\x0c"), 1):
        if chunk.strip():
            pages.append({"page": i, "text": chunk})
    return pages


def _pdftotext(path, layout, ledger, source_id, attempt):
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + [path, "-"]
    label = "pdftotext" + (" -layout" if layout else "")
    code, out, err = _run_cmd(cmd)
    pages = _split_pages(out.decode("utf-8", "replace")) if code == 0 and out.strip() else []
    status = "ok" if pages else ("failed" if code else "empty")
    ledger.call(label, {"path": path, "source_id": source_id, "attempt": attempt},
                {"pages": len(pages), "chars": sum(len(p["text"]) for p in pages)},
                status, None if pages else "parse_failure", retries=attempt - 1)
    return pages


def _pypdf(path, ledger, source_id):
    try:
        from pypdf import PdfReader  # noqa
    except ImportError:
        ledger.call("pypdf.PdfReader", {"path": path}, None, "skipped", "tool_unavailable", retries=2)
        return [], "pypdf unavailable"
    try:
        reader = PdfReader(path)
        pages, errors = [], []
        for i, page in enumerate(reader.pages, 1):
            try:
                pages.append({"page": i, "text": page.extract_text() or ""})
            except Exception as exc:  # noqa: BLE001 - one bad page must not kill the source
                pages.append({"page": i, "text": ""})
                errors.append("page %d: %s" % (i, exc.__class__.__name__))
        if any(p["text"].strip() for p in pages):
            ledger.call("pypdf.PdfReader", {"path": path}, {"pages": len(pages)}, "ok", retries=2)
            return pages, "; ".join(errors)
        ledger.call("pypdf.PdfReader", {"path": path}, None, "empty", "empty_result", retries=2)
        return [], ("pypdf empty; " + "; ".join(errors)).strip("; ")
    except Exception as exc:  # noqa: BLE001
        ledger.call("pypdf.PdfReader", {"path": path}, None, "failed",
                    Ledger.classify_error(exc), retries=2)
        return [], "pypdf %s" % exc.__class__.__name__


def extract_pdf(path, ledger, source_id):
    """Return (page_views, method, errors); page_views = [{page, reading, layout}]."""
    reading = _pdftotext(path, False, ledger, source_id, 1)
    layout = _pdftotext(path, True, ledger, source_id, 2)
    errors = []
    if not reading:
        errors.append("reading-order text empty")
    if not layout:
        errors.append("layout text empty")
    if not reading and not layout:
        reading, err = _pypdf(path, ledger, source_id)
        if reading:
            return [{"page": p["page"], "reading": p["text"], "layout": ""} for p in reading], \
                "pypdf", ([err] if err else [])
        errors.append(err or "pypdf empty")
        return [], "none", errors
    if not reading:
        reading = layout
        errors.append("fell back to layout view for reading order")
    lp = {p["page"]: p["text"] for p in layout} if layout else {}
    views = [{"page": p["page"], "reading": p["text"], "layout": lp.get(p["page"], "")}
             for p in reading]
    method = "pdftotext+layout" if layout else "pdftotext"
    return views, method, errors


# ------------------------------------------------------------ extraction ----

def _looks_like_metadata(path):
    obj = read_json(path)
    if isinstance(obj, dict):
        for key in ("records", "references", "entries", "items", "sources", "materials"):
            v = obj.get(key)
            if isinstance(v, list) and v and isinstance(v[0], dict) and any(
                    k in v[0] for k in ("title", "arxiv_id", "doi", "year", "authors")):
                return True
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and any(
            k in obj[0] for k in ("title", "arxiv_id", "doi", "year", "authors")):
        return True
    return False


def extract_source(f, ledger, source_id):
    ext = f["ext"]
    rec = {
        "source_id": source_id, "path": f["path"], "rel": f["rel"], "name": f["name"],
        "ext": ext, "bytes": os.path.getsize(f["path"]) if os.path.exists(f["path"]) else 0,
        "sha256": sha256_file(f["path"]), "readable": False, "extraction_method": None,
        "pages": 0, "chars": 0, "errors": [], "kind": "document", "searchable": False,
    }
    if ext in IMAGE_EXT:
        rec.update(kind="image", errors=["image: no OCR tool bound in this run"])
        ledger.call("extract.image", {"path": f["path"]}, None, "skipped", "tool_unavailable")
        return rec
    if ext == ".json" and _looks_like_metadata(f["path"]):
        text = read_text(f["path"]) or ""
        rec.update(kind="metadata", extraction_method="native-json", readable=bool(text.strip()),
                   chars=len(text), pages=1, searchable=False)
        rec["_views"] = [{"page": 1, "reading": text, "layout": ""}]
        ledger.call("extract.metadata", {"path": f["path"]},
                    {"chars": len(text), "role": "provenance metadata, not quotable evidence"})
        return rec
    if ext in DOC_EXT and ext != ".pdf":
        sidecar = os.path.splitext(f["path"])[0] + ".txt"
        if os.path.exists(sidecar):
            text = read_text(sidecar) or ""
            rec.update(kind="office", extraction_method="sidecar-txt", readable=bool(text.strip()),
                       chars=len(text), pages=1, searchable=bool(text.strip()))
            rec["_views"] = [{"page": 1, "reading": text, "layout": ""}]
            ledger.call("extract.sidecar", {"path": sidecar}, {"chars": len(text)}, "ok")
            return rec
        rec.update(kind="office", errors=["office binary: no offline parser bound; supply a .txt sidecar"])
        ledger.call("extract.office", {"path": f["path"]}, None, "skipped", "tool_unavailable")
        return rec
    if ext == ".pdf":
        views, method, errors = extract_pdf(f["path"], ledger, source_id)
        rec["errors"] = errors
        if views:
            rec.update(readable=True, extraction_method=method, pages=len(views), kind="pdf",
                       searchable=True,
                       chars=sum(len(v["reading"]) + len(v["layout"]) for v in views))
            rec["_views"] = views
        return rec
    text = read_text(f["path"])
    if text is None:
        rec["errors"].append("read failed")
        ledger.call("extract.text", {"path": f["path"]}, None, "failed", "missing_input")
        return rec
    rec.update(kind="text", extraction_method="native-text", readable=bool(text.strip()),
               chars=len(text), pages=1, searchable=bool(text.strip()))
    rec["_views"] = [{"page": 1, "reading": text, "layout": ""}]
    ledger.call("extract.text", {"path": f["path"]}, {"chars": len(text)},
                "ok" if text.strip() else "empty", None if text.strip() else "empty_result")
    return rec


# ------------------------------------------------------------- passages ----

def _line_index(text):
    """char offset -> 1-based line number"""
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())
    return starts


def _line_of(starts, offset):
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= offset:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


SENT_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\u4e00-\u9fff(\[])|(?<=[.!?])$")
REF_LIKE = re.compile(r"^\[?\d+\]?\s+[A-Z][A-Za-z\-]+[,\s]")
HEADER_LIKE = re.compile(r"^(arxiv:|published as|preprint|under review|proceedings of|"
                         r"supplementary|appendix\b)", re.I)


def _alpha_ratio(s):
    return sum(1 for c in s if c.isalpha()) / max(1, len(s))


def _digit_dump(s):
    """True when a 'sentence' is mostly figure axis ticks and numbers."""
    toks = s.split()
    if len(toks) < 6:
        return False
    numeric = sum(1 for t in toks if re.fullmatch(r"[-+]?\d+(?:[.,]\d+)*", t))
    return numeric / len(toks) > 0.35


def _strip_numeric_tail(s):
    """Drop figure axis ticks that got glued onto the end of a real sentence."""
    toks = s.rstrip().split(" ")
    while toks and re.fullmatch(r"[-+]?\d+(?:[.,]\d+)*", toks[-1]):
        toks.pop()
    return " ".join(toks)


def _line_of_sentence(sent, folded_lines):
    """Which page line carries the start of this sentence."""
    for probe_len in (40, 24, 14):
        probe = norm_fold(sent)[:probe_len]
        if not probe:
            continue
        for idx, folded in folded_lines:
            if probe in folded:
                return idx
    return None


def _prose_passages(page_no, text, kind="prose"):
    """Paragraph-aware, sentence-grained passages.

    Wrapped lines are re-joined into paragraphs before sentence splitting, so a
    quote is a whole claim instead of a column-width fragment; each sentence is
    then mapped back to the page line that starts it. Every returned text is a
    substring of `normalise(page text)`, which is what the gate re-checks.
    """
    out = []
    lines = text.split("\n")
    starts, acc = [], 0
    for ln in lines:
        starts.append(acc)
        acc += len(ln) + 1
    folded_lines = [(i + 1, norm_fold(ln)) for i, ln in enumerate(lines) if ln.strip()]
    i, n = 0, len(lines)
    while i < n:
        if not lines[i].strip():
            i += 1
            continue
        start_i = i
        while i < n and lines[i].strip():
            i += 1
        end_i = i - 1
        # a bare section heading glued to the first sentence is not a claim
        if end_i > start_i:
            head = lines[start_i].strip()
            if len(head) < 70 and not head.endswith((".", "?", "!", ":", ";")):
                start_i += 1
        para = text[starts[start_i]: starts[end_i] + len(lines[end_i])]
        # Drop page-furniture lines (arXiv stamps, copyright, "published as ...")
        # instead of skipping the whole paragraph: an abstract block glued to a
        # header would otherwise vanish, taking its findings with it.
        kept = []
        for k in range(start_i, end_i + 1):
            ln = lines[k]
            if HEADER_LIKE.match(ln.strip()):
                continue
            kept.append(ln)
        if not kept:
            continue
        norm_para = normalise("\n".join(kept))
        first = kept[0].strip()
        if CAPTION.match(first):
            cleaned = _strip_numeric_tail(norm_para)
            if len(cleaned) >= 12:
                out.append({"page": page_no, "line": start_i + 1, "kind": "caption",
                            "text": cleaned[:MAX_PASSAGE_CHARS]})
            # a long caption is several statements; each sentence is its own
            # quotable claim, and truncating the blob would otherwise cut them off
            if len(cleaned) > MAX_PASSAGE_CHARS:
                for sent in re.split(r"(?<=[.!?])\s+", cleaned):
                    s = sent.strip()
                    if MIN_PASSAGE_CHARS <= len(s) <= MAX_PASSAGE_CHARS and not _digit_dump(s):
                        out.append({"page": page_no, "line": start_i + 1,
                                    "kind": "caption", "text": s})
            continue
        for sent in re.split(r"(?<=[.!?])\s+", norm_para):
            s = sent.strip()
            if len(s) < MIN_PASSAGE_CHARS or len(s) > MAX_PASSAGE_CHARS:
                continue
            if _alpha_ratio(s) < 0.55:
                continue
            # a sentence salted with figure axis ticks is page furniture, not a claim
            if _digit_dump(s):
                continue
            s = _strip_numeric_tail(s)
            if len(s) < MIN_PASSAGE_CHARS:
                continue
            if REF_LIKE.match(s):
                continue
            line = _line_of_sentence(s, folded_lines) or (start_i + 1)
            out.append({"page": page_no, "line": line, "kind": kind, "text": s})
    return out


def _table_passages(page_no, layout_text):
    out = []
    for line_no, line in enumerate(layout_text.split("\n"), 1):
        raw = line.strip()
        if len(raw) < MIN_PASSAGE_CHARS:
            continue
        nums = NUM_TOKEN.findall(raw)
        dens = sum(len(n) for n in nums) / max(1, len(raw))
        if len(nums) >= 3 and dens >= 0.18 and raw.count("  ") >= 1:
            # figures also produce dense numeral rows; a row whose text before the
            # numerals is not a sentence is axis ticks, not tabulated evidence
            text_part = _strip_numeric_tail(normalise(raw))
            if len(text_part) < MIN_PASSAGE_CHARS or _digit_dump(normalise(raw)):
                continue
            out.append({"page": page_no, "line": line_no, "kind": "table",
                        "text": text_part})
    return out


def build_passages(source, start_index=0):
    passages = []
    idx = start_index
    seen = set()
    for view in source.get("_views", []):
        page_no = view["page"]
        for p in _prose_passages(page_no, view.get("reading") or ""):
            key = (page_no, p["text"][:160])
            if key in seen:
                continue
            seen.add(key)
            p["passage_id"] = "P%05d" % idx
            p["source_id"] = source["source_id"]
            passages.append(p)
            idx += 1
        for p in _table_passages(page_no, view.get("layout") or ""):
            key = (page_no, p["text"][:160])
            if key in seen:
                continue
            seen.add(key)
            p["passage_id"] = "P%05d" % idx
            p["source_id"] = source["source_id"]
            passages.append(p)
            idx += 1
    return passages, idx


def view_text(source, which="reading"):
    return "\n".join(v.get(which) or "" for v in source.get("_views", []))


def normalised_views(source):
    return {w: normalise(view_text(source, w)) for w in ("reading", "layout")}


def page_views(source):
    """{page: {'reading': raw, 'layout': raw}} for the locator gate."""
    return {v["page"]: {"reading": v.get("reading") or "", "layout": v.get("layout") or ""}
            for v in source.get("_views", [])}


def build_corpus(input_dir, ledger):
    files = material_files(input_dir)
    sources, passages, pages_by_source = [], [], {}
    cursor = 0
    for i, f in enumerate(files, 1):
        source_id = "S%02d" % i
        rec = extract_source(f, ledger, source_id)
        # Only searchable sources may yield quotable passages. Metadata JSON,
        # office sidecars and images are provenance: they are readable and are
        # reported in `sources`, but a raw JSON fragment must never become an
        # evidence row (SKILL.md: "never used as quotable evidence").
        if rec.get("searchable"):
            pl, cursor = build_passages(rec, cursor)
        else:
            pl = []
            ledger.call("source.not_searchable",
                        {"source_id": source_id, "rel": rec["rel"], "kind": rec.get("kind")},
                        {"passages": 0},
                        "skipped", "not_quotable_evidence")
        rec["passage_count"] = len(pl)
        views = normalised_views(rec)
        rec["full_text_normalised"] = (views["reading"] + " " + views["layout"]).strip()
        rec["reading_text_normalised"] = views["reading"]
        pages_by_source[source_id] = page_views(rec)
        rec.pop("_views", None)
        if not rec["readable"]:
            ledger.call("source.unreadable", {"source_id": source_id, "rel": rec["rel"]},
                        {"errors": rec["errors"]}, "failed", "parse_failure")
        sources.append(rec)
        passages.extend(pl)
    return sources, passages, files, pages_by_source


def source_digest(sources):
    return [{"source_id": s["source_id"], "rel": s["rel"], "sha256": s["sha256"],
             "bytes": s["bytes"], "readable": s["readable"], "kind": s["kind"],
             "extraction_method": s["extraction_method"], "passages": s.get("passage_count", 0)}
            for s in sources]
