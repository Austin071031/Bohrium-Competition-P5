"""Shared helpers for trend-frontier-dossier: text normalisation, case envelope,
material discovery, page text access, year evidence extraction.

Standard library only. PDF text comes from external `pdftotext` when present,
else optional `pypdf`, else the file is listed unreadable (never guessed).
"""

import json
import os
import re
import shutil
import subprocess
import unicodedata

_LIG = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
    "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00a0": " ",
}


def norm(s):
    """NFKC + ligature/dash folding + join line-break hyphens + collapse spaces + casefold.

    Both page text and quotes pass through this function, so a verbatim quote is
    the same string whether it was copied from a wrapped PDF line or from a
    digest snippet.
    """
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    for a, b in _LIG.items():
        s = s.replace(a, b)
    s = re.sub(r"-\s*\n\s*", "", s)
    return re.sub(r"\s+", " ", s).strip().casefold()


def contains_verbatim(page_norm, quote):
    q = norm(quote)
    return len(q) >= 8 and q in page_norm


# ------------------------------------------------------------------ envelope

CASE_ID_KEYS = ("case_id", "caseId", "id", "case", "name")
QUESTION_KEYS = ("research_question", "question", "topic", "objective", "title")
CONTRACT_KEYS = ("output_contract", "contract", "required_fields", "expected_outputs")
MATERIAL_KEYS = ("materials", "sources", "documents", "files")
RECORD_KEYS = ("records", "metadata", "bibliography", "entries")
TIMERANGE_KEYS = ("time_range", "timerange", "years", "period")
CONSTRAINT_KEYS = ("constraints", "rules", "limits")


def _find(obj, keys):
    if isinstance(obj, dict):
        low = {str(k).lower(): k for k in obj}
        for want in keys:
            if want.lower() in low:
                return obj[low[want.lower()]]
        for v in obj.values():
            hit = _find(v, keys)
            if hit is not None:
                return hit
    return None


def load_case(input_dir):
    path = os.path.join(input_dir, "case.json")
    raw, note = {}, ""
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except Exception as exc:
            raw, note = {}, "case_json_unreadable:%s" % type(exc).__name__
    task_md = ""
    tp = os.path.join(input_dir, "task.md")
    if os.path.isfile(tp):
        with open(tp, "r", encoding="utf-8", errors="replace") as fh:
            task_md = fh.read()
    case_id = _find(raw, CASE_ID_KEYS)
    if not isinstance(case_id, str) or not case_id:
        case_id = os.path.basename(os.path.abspath(input_dir)) or "case"
    question = _find(raw, QUESTION_KEYS) or ""
    if not question and task_md:
        for line in task_md.splitlines():
            if line.startswith("#"):
                question = line.lstrip("# ").strip()
                break
    contract = _find(raw, CONTRACT_KEYS) or {}
    if isinstance(contract, list):
        contract = {str(k): "" for k in contract}
    return {
        "case_id": case_id,
        "research_question": question,
        "time_range": _find(raw, TIMERANGE_KEYS) or "",
        "materials": _find(raw, MATERIAL_KEYS) or [],
        "records": _find(raw, RECORD_KEYS) or None,
        "constraints": _find(raw, CONSTRAINT_KEYS) or {},
        "output_contract": contract,
        "raw": raw,
        "task_md": task_md,
        "envelope_note": note,
    }


TEXT_EXT = (".txt", ".md", ".json", ".csv", ".tsv")
DOC_NAMES = ("case.json", "task.md", "annotations.json", "trend_annotations.json",
             "expected_output.md", "README.md", "SUBMISSION.md")


def discover_materials(input_dir):
    """Material files: the materials/ subtree when it exists, else every non-doc file."""
    base = os.path.join(input_dir, "materials")
    root = base if os.path.isdir(base) else input_dir
    out = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for fn in sorted(files):
            if fn in DOC_NAMES or fn.startswith("."):
                continue
            out.append(os.path.relpath(os.path.join(cur, fn), input_dir))
    return out


def is_metadata_file(rel):
    return rel.lower().endswith(".json")


# ---------------------------------------------------------------- page text

def _pdftotext(path, page=None, layout=False):
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    # default reading-order mode: -layout splices the two columns of a paper page
    # onto one line and produces cross-column garble in quotes (tested on real PDFs)
    cmd = [exe] + (["-layout"] if layout else [])
    if page is not None:
        cmd += ["-f", str(page), "-l", str(page)]
    cmd += [path, "-"]
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=60)
    except Exception:
        return None
    return res.stdout.decode("utf-8", "replace") if res.returncode == 0 else None


def _page_count(path):
    exe = shutil.which("pdfinfo")
    if exe:
        try:
            res = subprocess.run([exe, path], capture_output=True, timeout=30)
            m = re.search(r"Pages:\s*(\d+)", res.stdout.decode("utf-8", "replace"))
            if m:
                return int(m.group(1))
        except Exception:
            pass
    try:
        from pypdf import PdfReader
        return len(PdfReader(path).pages)
    except Exception:
        return 0


_PAGE_MARK = re.compile(r"^\s*\[\[\s*page\s+(\d+)\s*\]\]\s*$", re.I)


def load_pages(path, rel):
    """Return ({page:int -> raw text}, note). Empty dict + note when unreadable."""
    low = rel.lower()
    if low.endswith(TEXT_EXT):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                body = fh.read()
        except Exception as exc:
            return {}, "read_error:%s" % type(exc).__name__
        pages, cur, num = {}, [], 1
        for line in body.splitlines():
            m = _PAGE_MARK.match(line)
            if m:
                pages[num] = "\n".join(cur)
                num = int(m.group(1))
                cur = []
            else:
                cur.append(line)
        pages[num] = "\n".join(cur)
        return {k: v for k, v in pages.items() if v.strip()}, ""
    if low.endswith(".pdf"):
        n = _page_count(path)
        if n > 0:
            for layout in (False, True):
                pages = {}
                ok = True
                for i in range(1, n + 1):
                    txt = _pdftotext(path, i, layout=layout)
                    if txt is None:
                        ok = False
                        break
                    if txt.strip():
                        pages[i] = txt
                if ok and pages:
                    return pages, ""
        try:
            from pypdf import PdfReader
            reader = PdfReader(path)
            pages = {i + 1: (pg.extract_text() or "") for i, pg in enumerate(reader.pages)}
            pages = {k: v for k, v in pages.items() if v.strip()}
            if pages:
                return pages, ""
        except Exception:
            pass
        return {}, "pdf_text_layer_unavailable"
    return {}, "unsupported_material_type"


# -------------------------------------------------------------------- years

ARXIV_RE = re.compile(r"arXiv[:\s]*(\d{2})(\d{2})\.\d{4,5}", re.I)
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b")
VENUE_WORDS = ("conference", "proceedings", "neurips", "nips", "icml", "iclr", "aaai",
               "acl", "emnlp", "kdd", "sigir", "published", "journal", "ieee", "acm",
               "springer", "preprint", "arxiv", "transactions", "symposium", "workshop")
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


def arxiv_first_posting(pages):
    for pg in sorted(pages)[:2]:
        m = ARXIV_RE.search(pages[pg])
        if m:
            yy = int(m.group(1))
            return (1900 + yy if yy >= 90 else 2000 + yy), pg, m.group(0)
    return None, None, None


def _year_tokens_outside_arxiv(line):
    """4-digit years on a line, ignoring the YYMM inside an arXiv identifier and URLs."""
    stripped = ARXIV_RE.sub(" ", line)
    stripped = re.sub(r"https?://\S+", " ", stripped)
    return [int(m.group(0)) for m in YEAR_RE.finditer(stripped)]


def venue_year(pages, max_page=2):
    """A year printed on the same line as a venue word in the first two pages.

    arXiv stamp lines ('arXiv:2012.07436v3 ... 28 Mar 2021') are excluded: the
    YYMM inside the identifier is not a venue year and the stamp date is the
    arXiv posting date, already captured by arxiv_first_posting().
    """
    for pg in sorted(pages):
        if pg > max_page:
            break
        nonempty = [ln.strip() for ln in pages[pg].splitlines() if ln.strip()]
        for line in nonempty[:18]:
            low = line.lower()
            if len(line) > 90 or len(line.split()) > 14:
                continue
            if ARXIV_RE.search(line):
                continue
            if low.startswith(("abstract", "a b s t r a c t")):
                continue
            hit_at = None
            for w in VENUE_WORDS:
                pos = low.find(w)
                if pos >= 0:
                    hit_at = pos
                    break
            if hit_at is None:
                continue
            years = _year_tokens_outside_arxiv(line)
            if years:
                # the year must sit next to the venue word, not elsewhere in a sentence
                if any(abs(m.start() - hit_at) <= 40 for m in YEAR_RE.finditer(line)):
                    return years[0], pg, line[:120]
    return None, None, None


def doi_of(text):
    m = DOI_RE.search(text or "")
    return m.group(0).rstrip(".").lower() if m else None


def arxiv_id_of(text):
    m = ARXIV_RE.search(text or "")
    return m.group(0).lower() if m else None


def tokens(s):
    return re.findall(r"[a-z0-9][a-z0-9\-]*", norm(s))


STOP = set("""a an the of on in for to and with via using towards toward from at by is are be as into over under new novel
we our this that these those it its their there which what when where how why not no can may will shall would could
paper we here present propose introduce show results result approach method methods model models data use used using
""".split())


def content_tokens(s):
    return [t for t in tokens(s) if t not in STOP and len(t) > 2]
